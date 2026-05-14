"""
Azure DevOps REST API client for PR operations.
Uses Azure DevOps SDK with DefaultAzureCredential for automatic authentication.
"""

import logging
import os
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx
from azure.devops.connection import Connection
from azure.devops.v7_0.git.git_client import GitClient
from azure.devops.v7_0.git.models import (
    Comment,
    CommentPosition,
    CommentThreadContext,
    GitPullRequestCommentThread,
)
from azure.identity import DefaultAzureCredential
from msrest.authentication import BasicTokenAuthentication

from .azure_pr_diff import AzurePRDiff
from .logger import LoggerMixin


class AzureDevOpsError(Exception):
    """Custom exception for Azure DevOps API errors."""
    pass


class AzureDevOpsClient(LoggerMixin):
    """
    Client for Azure DevOps REST API operations using SDK.

    Automatically authenticates using DefaultAzureCredential which tries:
    1. Environment variables (AZURE_CLIENT_ID, AZURE_TENANT_ID, AZURE_CLIENT_SECRET)
    2. Workload Identity (Kubernetes, GitHub Actions OIDC)
    3. Managed Identity (Azure VMs, App Service, Container Instances, etc.)
    4. Azure CLI (az login)
    5. Visual Studio Code
    6. Azure PowerShell
    7. Interactive browser (optional)
    """

    def __init__(self) -> None:
        """
        Initialize Azure DevOps client.

        Automatically uses DefaultAzureCredential for authentication.
        """
        self.base_url: str = "https://dev.azure.com"
        self._connection: Optional[Connection] = None
        self._git_client: Optional[GitClient] = None

        # Trim whitespace from environment variables (common issue when copying secrets)
        client_id = os.getenv("AZURE_CLIENT_ID", "").strip()
        tenant_id = os.getenv("AZURE_TENANT_ID", "").strip()
        client_secret = os.getenv("AZURE_CLIENT_SECRET", "").strip()

        # Set them back as trimmed values
        if client_id:
            os.environ["AZURE_CLIENT_ID"] = client_id
        if tenant_id:
            os.environ["AZURE_TENANT_ID"] = tenant_id
        if client_secret:
            os.environ["AZURE_CLIENT_SECRET"] = client_secret

        # Disable verbose logging from azure.identity
        logging.getLogger("azure.identity").setLevel(logging.WARNING)
        logging.getLogger("azure.core.pipeline.policies.http_logging_policy").setLevel(logging.WARNING)

        self._identity_credential: DefaultAzureCredential = DefaultAzureCredential()
        self._wrapped_credential: Optional[BasicTokenAuthentication] = None

    def _get_credentials(self) -> BasicTokenAuthentication:
        """
        Get credentials for Azure DevOps.
        Wraps DefaultAzureCredential token in BasicTokenAuthentication for compatibility.

        Returns:
            BasicTokenAuthentication instance with Azure DevOps token
        """
        # Azure DevOps resource ID scope
        AZURE_DEVOPS_SCOPE = "499b84ac-1321-427f-aa17-267ca6975798/.default"

        # Get token from DefaultAzureCredential
        token = self._identity_credential.get_token(AZURE_DEVOPS_SCOPE)

        # Wrap it in BasicTokenAuthentication for Azure DevOps SDK compatibility
        self._wrapped_credential = BasicTokenAuthentication({"access_token": token.token})

        return self._wrapped_credential

    def _get_git_client(self, organization: str) -> GitClient:
        """
        Get or create GitClient for the organization.

        Args:
            organization: Azure DevOps organization name

        Returns:
            GitClient instance
        """
        org_url = f"{self.base_url}/{organization}"

        if self._connection is None or self._connection.base_url != org_url:
            credentials = self._get_credentials()
            self._connection = Connection(base_url=org_url, creds=credentials)
            self._git_client = self._connection.clients.get_git_client()

        return self._git_client

    def parse_pr_url(self, pr_url: str) -> Dict[str, str]:
        """
        Parse Azure DevOps PR URL to extract components.

        Args:
            pr_url: Pull request URL

        Returns:
            Dictionary with organization, project, repository, and pr_id

        Raises:
            AzureDevOpsError: If URL format is invalid
        """
        # Remove query parameters if present
        clean_url = pr_url.split('?')[0]

        # Pattern for Azure DevOps PR URLs
        pattern = r"https://dev\.azure\.com/([^/]+)/([^/]+)/_git/([^/]+)/pullrequest/(\d+)"
        match = re.match(pattern, clean_url)

        if not match:
            raise AzureDevOpsError(f"Invalid Azure DevOps PR URL format: {pr_url}")

        return {
            "organization": match.group(1),
            "project": match.group(2),
            "repository": match.group(3),
            "pr_id": match.group(4)
        }

    def get_pr_details(self, pr_url: str) -> Dict[str, Any]:
        """
        Get pull request details.

        Args:
            pr_url: Pull request URL

        Returns:
            PR details dictionary with essential fields only

        Raises:
            AzureDevOpsError: If API call fails
        """
        try:
            components = self.parse_pr_url(pr_url)
            git_client = self._get_git_client(components['organization'])

            # Azure DevOps API accepts repository name directly
            pr = git_client.get_pull_request(
                repository_id=components['repository'],  # Can be name or ID
                pull_request_id=int(components['pr_id']),
                project=components['project']
            )

            # Extract only essential fields for agent context
            essential = {
                "pullRequestId": pr.pull_request_id,
                "status": pr.status,
                "title": pr.title,
                "description": (pr.description or "")[:500],  # First 500 chars
                "sourceRefName": pr.source_ref_name,
                "targetRefName": pr.target_ref_name,
                "repository": {
                    "id": pr.repository.id,
                    "name": pr.repository.name
                },
                "createdBy": {
                    "displayName": pr.created_by.display_name,
                    "id": pr.created_by.id
                },
                "reviewers": [
                    {
                        "displayName": r.display_name,
                        "uniqueName": r.unique_name,
                        "vote": r.vote
                    }
                    for r in (pr.reviewers or [])
                ],
                "lastMergeSourceCommit": {
                    "commitId": pr.last_merge_source_commit.commit_id
                } if pr.last_merge_source_commit else {},
                "lastMergeTargetCommit": {
                    "commitId": pr.last_merge_target_commit.commit_id
                } if pr.last_merge_target_commit else {}
            }

            return essential

        except Exception as e:
            raise AzureDevOpsError(f"Failed to get PR details: {e}")

    def get_pr_diff(self, pr_url: str) -> str:
        """
        Get pull request diff/changes.

        Args:
            pr_url: Pull request URL

        Returns:
            Diff content as string

        Raises:
            AzureDevOpsError: If API call fails
        """
        # Delegate to specialized diff handler
        diff_handler = AzurePRDiff(self)
        return diff_handler.get_pr_diff(pr_url)

    def add_pr_comment(
        self,
        pr_url: str,
        comment: str,
        file_path: str,
        line_start: int,
        change_tracking_id: int
    ) -> Dict[str, Any]:
        """
        Add inline comment to PR.

        Args:
            pr_url: Pull request URL
            comment: Comment text
            file_path: File path for inline comment
            line_start: Starting line number
            change_tracking_id: Azure DevOps changeTrackingId for the file

        Returns:
            Created comment data

        Raises:
            AzureDevOpsError: If API call fails
        """
        try:
            components = self.parse_pr_url(pr_url)
            git_client = self._get_git_client(components['organization'])

            # Get PR details to find repository ID
            pr_details = self.get_pr_details(pr_url)
            repo_id = pr_details.get("repository", {}).get("id")
            pr_id = int(components['pr_id'])

            # Get latest iteration internally
            diff_handler = AzurePRDiff(self)
            iteration = diff_handler._get_latest_iteration(pr_url, repo_id)

            # Generate unique ID and timestamps
            timestamp = datetime.utcnow().isoformat() + "Z"
            unique_id = str(uuid.uuid4())

            # Try to get the actual line length for proper offset
            end_offset = 1  # Default
            source_commit = pr_details.get("lastMergeSourceCommit", {}).get("commitId")
            if source_commit:
                file_lines = diff_handler._fetch_file(components, repo_id, source_commit, file_path)
                if file_lines and line_start <= len(file_lines):
                    # Get the actual line content (line_start is 1-based)
                    actual_line = file_lines[line_start - 1]
                    end_offset = len(actual_line) if actual_line else 100

            # Create thread using SDK
            thread_comment = Comment(
                content=comment,
                comment_type=1  # 1 = text
            )

            thread_context = CommentThreadContext(
                file_path=file_path,
                right_file_start=CommentPosition(line=line_start, offset=1),
                right_file_end=CommentPosition(line=line_start, offset=end_offset)
            )

            thread = GitPullRequestCommentThread(
                comments=[thread_comment],
                status=1,  # 1 = active
                thread_context=thread_context,
                properties={
                    "Microsoft.TeamFoundation.Discussion.SupportsMarkdown": {
                        "type": "System.Int32",
                        "value": 1
                    },
                    "Microsoft.TeamFoundation.Discussion.UniqueID": {
                        "type": "System.String",
                        "value": unique_id
                    }
                }
            )

            # Set pull request thread context manually (SDK doesn't have direct property)
            thread.additional_properties = {
                "pullRequestThreadContext": {
                    "changeTrackingId": change_tracking_id,
                    "iterationContext": {
                        "firstComparingIteration": iteration,
                        "secondComparingIteration": iteration
                    }
                }
            }

            response = git_client.create_thread(
                comment_thread=thread,
                repository_id=repo_id,
                pull_request_id=pr_id,
                project=components['project']
            )

            # Return only essential information
            return {
                "success": True,
                "thread_id": response.id,
                "file_path": file_path,
                "line": line_start,
                "comment": comment[:100] + "..." if len(comment) > 100 else comment
            }

        except Exception as e:
            raise AzureDevOpsError(f"Failed to add PR comment: {e}")

    async def _get_current_user_id(self, organization: str) -> str:
        """
        Get the Azure DevOps identity ID of the currently authenticated user.
        Uses the ConnectionData endpoint which returns the correct identity ID
        for use with PR reviewer APIs.

        Args:
            organization: Azure DevOps organization name

        Returns:
            User identity ID (UUID string)

        Raises:
            AzureDevOpsError: If unable to retrieve user info
        """
        try:
            AZURE_DEVOPS_SCOPE = "499b84ac-1321-427f-aa17-267ca6975798/.default"
            token = self._identity_credential.get_token(AZURE_DEVOPS_SCOPE)

            headers = {
                "Authorization": f"Bearer {token.token}",
                "Content-Type": "application/json"
            }

            # Use ConnectionData endpoint to get the authenticated user's identity
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"https://dev.azure.com/{organization}/_apis/connectiondata",
                    headers=headers,
                    timeout=10
                )
                response.raise_for_status()

            connection_data = response.json()
            authenticated_user = connection_data.get("authenticatedUser", {})
            user_id = authenticated_user.get("id")

            if not user_id:
                raise AzureDevOpsError("User ID not found in ConnectionData response")

            self.log_debug(f"Current user identity ID: {user_id}")
            return user_id

        except httpx.RequestError as e:
            raise AzureDevOpsError(f"Failed to get current user ID: {e}")

    async def set_pr_approval(self, pr_url: str, vote: str = "approve") -> Dict[str, Any]:
        """
        Set PR approval vote using Azure DevOps SDK.

        Args:
            pr_url: Pull request URL
            vote: Vote type (approve, approve-with-suggestions, wait-for-author, reject, reset)

        Returns:
            Vote response data with essential fields only

        Raises:
            AzureDevOpsError: If API call fails
        """
        from azure.devops.v7_0.git.models import IdentityRefWithVote

        components = self.parse_pr_url(pr_url)
        pr_id = int(components['pr_id'])

        # Map vote strings to numeric values
        vote_mapping = {
            "approve": 10,
            "approve-with-suggestions": 5,
            "wait-for-author": -5,
            "reject": -10,
            "reset": 0
        }

        if vote not in vote_mapping:
            raise AzureDevOpsError(f"Invalid vote type: {vote}. Must be one of: {', '.join(vote_mapping.keys())}")

        vote_value = vote_mapping[vote]

        try:
            # Get current user ID for the reviewer (needs organization for ConnectionData API)
            user_id = await self._get_current_user_id(components['organization'])

            # Get git client
            git_client = self._get_git_client(components['organization'])

            # Create reviewer object with vote
            reviewer = IdentityRefWithVote(
                id=user_id,
                vote=vote_value
            )

            # Set the vote using SDK
            result = git_client.create_pull_request_reviewer(
                reviewer=reviewer,
                repository_id=components['repository'],
                pull_request_id=pr_id,
                reviewer_id=user_id,
                project=components['project']
            )

            # Return essential information
            return {
                "success": True,
                "vote": vote,
                "vote_value": vote_value,
                "reviewer": result.display_name if result.display_name else "Unknown",
                "pr_id": pr_id,
                "reviewer_id": result.id if result.id else user_id
            }

        except AzureDevOpsError:
            raise
        except Exception as e:
            raise AzureDevOpsError(f"Failed to set PR approval: {e}")

    async def get_pr_comments(self, pr_url: str, only_bot_comments: bool = False, include_resolved: bool = False) -> List[Dict[str, Any]]:
        """
        Get comments and threads for a PR.

        Args:
            pr_url: Pull request URL
            only_bot_comments: If True, return only threads created by the current user (bot)
            include_resolved: If True, include resolved threads; if False, only return active (unresolved) threads

        Returns:
            List of comment threads with essential fields

        Raises:
            AzureDevOpsError: If API call fails
        """
        try:
            components = self.parse_pr_url(pr_url)
            git_client = self._get_git_client(components['organization'])

            # Azure DevOps API accepts repository name directly
            threads = git_client.get_threads(
                repository_id=components['repository'],  # Can be name or ID
                pull_request_id=int(components['pr_id']),
                project=components['project']
            )

            current_user = None
            if only_bot_comments:
                current_user = await self.get_current_user_display_name()

            # Filter and extract essential fields for agent context
            essential_threads = []
            for thread in threads:
                # Skip resolved threads unless include_resolved is True
                if not include_resolved and thread.status != "active":
                    continue

                # Skip deleted threads
                if thread.is_deleted:
                    continue

                # Skip system threads unless they're important
                if thread.thread_context is None:
                    comments = thread.comments or []
                    if comments and comments[0].comment_type == "system":
                        # Skip most system messages
                        continue

                # If filtering by bot comments
                if only_bot_comments:
                    comments = thread.comments or []
                    if not comments:
                        continue
                    thread_author = comments[0].author.display_name if comments[0].author else None
                    if thread_author != current_user:
                        continue

                essential = {
                    "id": thread.id,
                    "status": thread.status,
                    "isDeleted": thread.is_deleted
                }

                # Add thread context if it's a code comment
                if thread.thread_context:
                    essential["threadContext"] = {
                        "filePath": thread.thread_context.file_path,
                        "line": thread.thread_context.right_file_start.line if thread.thread_context.right_file_start else None,
                        "endLine": thread.thread_context.right_file_end.line if thread.thread_context.right_file_end else None
                    }

                # Add iteration and changeTrackingId context from pull_request_thread_context
                if thread.pull_request_thread_context:
                    pr_context = thread.pull_request_thread_context
                    if pr_context.iteration_context:
                        essential["iterationContext"] = {
                            "firstComparingIteration": pr_context.iteration_context.first_comparing_iteration,
                            "secondComparingIteration": pr_context.iteration_context.second_comparing_iteration
                        }
                    if pr_context.change_tracking_id:
                        essential["changeTrackingId"] = pr_context.change_tracking_id

                # Extract comments (keep all for context)
                comments = thread.comments or []
                essential["comments"] = []
                for comment in comments:
                    essential_comment = {
                        "id": comment.id,
                        "content": comment.content,
                        "author": comment.author.display_name if comment.author else None,
                        "commentType": comment.comment_type,
                        "publishedDate": comment.published_date.isoformat() if comment.published_date else None
                    }
                    # For replies, track parent
                    if comment.parent_comment_id and comment.parent_comment_id > 0:
                        essential_comment["parentCommentId"] = comment.parent_comment_id

                    essential["comments"].append(essential_comment)

                essential_threads.append(essential)

            return essential_threads

        except Exception as e:
            raise AzureDevOpsError(f"Failed to get PR comments: {e}")

    async def get_current_user_display_name(self) -> str:
        """
        Get the display name of the currently authenticated user.
        Uses Azure DevOps Profile API to retrieve the user's display name.

        Returns:
            Display name of the current user

        Raises:
            AzureDevOpsError: If unable to retrieve user info
        """
        try:
            # Get Azure DevOps token
            AZURE_DEVOPS_SCOPE = "499b84ac-1321-427f-aa17-267ca6975798/.default"
            token = self._identity_credential.get_token(AZURE_DEVOPS_SCOPE)

            # Use Azure DevOps Profile API to get display name
            headers = {
                "Authorization": f"Bearer {token.token}",
                "Content-Type": "application/json"
            }

            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://app.vssps.visualstudio.com/_apis/profile/profiles/me?api-version=7.0",
                    headers=headers,
                    timeout=10
                )
                response.raise_for_status()

            profile_data = response.json()
            display_name = profile_data.get("displayName", "Unknown")

            self.log_debug(f"Current user display name: {display_name}")
            return display_name

        except Exception as e:
            self.log_warning(f"Could not retrieve current user info: {e}")
            return "Unknown"

    async def reply_to_pr_thread(self, pr_url: str, thread_id: int, comment: str, resolve: bool = False) -> Dict[str, Any]:
        """
        Reply to an existing PR thread, optionally resolving it.
        ONLY allows replying to threads created by the current user (bot).
        Refuses to reply to threads created by other users.

        Args:
            pr_url: Pull request URL
            thread_id: Thread ID to reply to
            comment: Reply text
            resolve: If True, mark thread as resolved

        Returns:
            Response with essential fields

        Raises:
            RuntimeError: If thread was not created by the bot
        """
        try:
            components = self.parse_pr_url(pr_url)
            git_client = self._get_git_client(components['organization'])
            pr_details = self.get_pr_details(pr_url)
            repo_id = pr_details.get("repository", {}).get("id")
            pr_id = int(components['pr_id'])

            # Get the thread to check who created it
            thread = git_client.get_pull_request_thread(
                repository_id=repo_id,
                pull_request_id=pr_id,
                thread_id=thread_id,
                project=components['project']
            )

            # Get first comment author (thread creator)
            comments = thread.comments or []
            if not comments:
                raise RuntimeError(f"Thread {thread_id} has no comments")

            thread_author = comments[0].author.display_name if comments[0].author else None
            current_user = await self.get_current_user_display_name()

            # ONLY allow replying to threads created by the bot
            if thread_author != current_user:
                raise RuntimeError(
                    f"Cannot reply to thread {thread_id}: Thread was created by {thread_author}, "
                    f"bot can only reply to its own threads"
                )

            # Thread was created by bot, proceed with reply
            new_comment = Comment(
                content=comment,
                comment_type=1,  # text
                parent_comment_id=0
            )

            response = git_client.create_comment(
                comment=new_comment,
                repository_id=repo_id,
                pull_request_id=pr_id,
                thread_id=thread_id,
                project=components['project']
            )

            # If resolve flag is set, update thread status
            if resolve:
                updated_thread = GitPullRequestCommentThread(status=2)  # 2 = resolved/fixed
                git_client.update_thread(
                    comment_thread=updated_thread,
                    repository_id=repo_id,
                    pull_request_id=pr_id,
                    thread_id=thread_id,
                    project=components['project']
                )

            # Return only essential information
            result = {
                "success": True,
                "thread_id": thread_id,
                "comment_id": response.id,
                "status": "resolved" if resolve else "active",
                "comment": comment[:100] + "..." if len(comment) > 100 else comment,
                "resolution_note": "Thread created by bot"
            }

            return result

        except Exception as e:
            if isinstance(e, RuntimeError):
                raise
            raise AzureDevOpsError(f"Failed to reply to PR thread: {e}")
