"""
Azure DevOps PR diff functionality.
Separate module to keep azure_client.py manageable.
"""

import difflib
import re
from typing import Any, Dict, List, Optional

from azure.devops.v7_1.git.models import GitVersionDescriptor

from .logger import LoggerMixin


class AzurePRDiff(LoggerMixin):
    """Handle PR diff operations for Azure DevOps."""

    def __init__(self, client: "AzureDevOpsClient") -> None:
        """Initialize with reference to main Azure client."""
        self.client = client
        self.base_url = client.base_url

    def get_pr_diff(self, pr_url: str) -> str:
        """
        Get pull request diff with all code changes and changeTrackingIds.
        This is now a wrapper around get_pr_files and get_pr_file_diff.

        Args:
            pr_url: Pull request URL

        Returns:
            Formatted diff string with changeTrackingId for each file
        """
        # Get list of all files
        files_data = self.get_pr_files(pr_url)
        files = files_data.get("files", [])

        if not files:
            return "No file changes found"

        output = []
        output.append("=" * 60)
        output.append("")

        # First, provide a summary of changed files with their changeTrackingIds
        output.append("Changed files (with changeTrackingId for PR comments):")
        for file_info in files:
            output.append(f"  [changeTrackingId: {file_info['changeTrackingId']:2}] {file_info['changeType']:6} {file_info['path']}")
        output.append("")
        output.append("NOTE: Use changeTrackingId when adding PR comments.")
        output.append("")

        # Then show actual diffs for source files only
        for file_info in files:
            path = file_info['path']

            # Only show diffs for source files
            if not self._is_source_file(path):
                continue

            output.append(f"\n{'='*60}")
            output.append(f"File: {path}")
            output.append(f"ChangeTrackingId: {file_info['changeTrackingId']}")
            output.append(f"{'='*60}")

            diff_data = self.get_pr_file_diff(pr_url, path)
            diff_content = diff_data.get("diff", "")

            if diff_content:
                # Split diff into lines and show with line numbers
                diff_lines = diff_content.splitlines()
                for line in diff_lines:
                    output.append(line)
            else:
                output.append("[No differences found]")

            output.append("")

        return "\n".join(output)

    def _fetch_file(self, components: Dict[str, str], repo_id: str, commit: str, path: str) -> List[str]:
        """
        Fetch file content at specific commit using SDK.

        Args:
            components: Parsed PR URL components
            repo_id: Repository ID
            commit: Commit SHA
            path: File path

        Returns:
            List of file lines
        """
        git_client = self.client._get_git_client(components['organization'])

        version_descriptor = GitVersionDescriptor(
            version=commit,
            version_type='commit'
        )

        item = git_client.get_item(
            repository_id=repo_id,
            path=path,
            project=components['project'],
            version_descriptor=version_descriptor,
            include_content=True
        )

        content = item.content if hasattr(item, 'content') else ""
        return content.splitlines() if content else []

    def _is_source_file(self, path: str) -> bool:
        """Check if path is a source file."""
        extensions = ('.java', '.kt', '.kts', '.sql', '.xml', '.properties', '.yml',
                     '.yaml', '.json', '.txt', '.md', '.gradle', '.py',
                     '.js', '.ts', '.tsx', '.css', '.html')
        return path.endswith(extensions)

    def _get_entry_path(self, entry: Dict[str, Any]) -> str:
        """
        Get the file path from a change entry.
        For deleted files, path is in originalPath at the entry level.
        For other changes, path is in item.path.
        """
        if entry.get("changeType") == "delete":
            return entry.get("originalPath", "")
        else:
            return entry.get("item", {}).get("path", "")

    def _get_latest_iteration(self, pr_url: str, repo_id: str) -> int:
        """
        Get latest iteration ID for a PR.

        Args:
            pr_url: Pull request URL
            repo_id: Repository ID

        Returns:
            Latest iteration ID
        """
        components = self.client.parse_pr_url(pr_url)
        pr_id = int(components['pr_id'])
        git_client = self.client._get_git_client(components['organization'])

        iterations = git_client.get_pull_request_iterations(
            repository_id=repo_id,
            pull_request_id=pr_id,
            project=components['project']
        )

        return iterations[-1].id if iterations else 1

    def get_pr_files(self, pr_url: str) -> Dict[str, Any]:
        """
        Get list of changed files with metadata using SDK.

        Args:
            pr_url: Pull request URL

        Returns:
            Dictionary with file list and metadata
        """
        # Get PR details
        pr_details = self.client.get_pr_details(pr_url)
        components = self.client.parse_pr_url(pr_url)

        repo_id = pr_details.get("repository", {}).get("id")
        pr_id = int(components['pr_id'])

        if not repo_id:
            raise ValueError("Could not determine repository ID")

        # Get latest iteration (internally, not exposed)
        latest_iteration = self._get_latest_iteration(pr_url, repo_id)

        # Get changes with changeTrackingIds from latest iteration using SDK
        git_client = self.client._get_git_client(components['organization'])

        changes = git_client.get_pull_request_iteration_changes(
            repository_id=repo_id,
            pull_request_id=pr_id,
            iteration_id=latest_iteration,
            project=components['project']
        )

        files = []
        for entry in (changes.change_entries or []):
            item = entry.additional_properties.get('item')

            # Skip directories
            if item and item.get('gitObjectType') == "tree":
                continue

            # Get the file path (handles both deleted and non-deleted files)
            path = (item.get('path') or '') if item else ''
            change_type = entry.additional_properties.get('changeType', '')
            if change_type == "delete":
                # For deleted files, use the path from the entry itself
                path = entry.additional_properties.get('sourceServerItem', path) or path

            # Get file metadata
            files.append({
                "path": path,
                "changeType": change_type,
                "changeTrackingId": entry.change_tracking_id,
                "fileExtension": path.split(".")[-1] if "." in path else ""
            })

        return {
            "total_files": len(files),
            "repository": {
                "id": repo_id,
                "name": pr_details.get("repository", {}).get("name")
            },
            "files": sorted(files, key=lambda x: x["path"])
        }

    def get_pr_file_diff(self, pr_url: str, file_path: str) -> Dict[str, Any]:
        """
        Get diff for specific file - only needed for reviewing content.

        Args:
            pr_url: Pull request URL
            file_path: Path to the file

        Returns:
            Dictionary with diff content and metadata
        """
        if not file_path.startswith('/'):
            file_path = '/' + file_path

        # Get PR details
        pr_details = self.client.get_pr_details(pr_url)
        components = self.client.parse_pr_url(pr_url)

        repo_id = pr_details.get("repository", {}).get("id")
        pr_id = int(components['pr_id'])

        if not repo_id:
            raise ValueError("Could not determine repository ID")

        # Always use latest iteration internally
        latest_iteration = self._get_latest_iteration(pr_url, repo_id)

        # Get changeTrackingId for this file using SDK
        git_client = self.client._get_git_client(components['organization'])

        changes = git_client.get_pull_request_iteration_changes(
            repository_id=repo_id,
            pull_request_id=pr_id,
            iteration_id=latest_iteration,
            project=components['project']
        )

        change_tracking_id = None
        change_type = None
        original_path = None  # Track original path for renames

        for entry in (changes.change_entries or []):
            # Get the file path (handles both deleted and non-deleted files)
            item = entry.additional_properties.get('item')
            entry_path = (item.get('path') or '') if item else ''
            change_type = entry.additional_properties.get('changeType', '')
            if change_type == "delete":
                entry_path = entry.additional_properties.get('sourceServerItem', entry_path) or entry_path

            if entry_path == file_path:
                change_tracking_id = entry.change_tracking_id
                change_type = change_type
                # Capture original path for renamed files
                original_path = entry.additional_properties.get('originalPath')
                break

        if change_tracking_id is None:
            raise ValueError(f"File {file_path} not found in PR")

        # Get commits for diff
        source_commit = pr_details.get("lastMergeSourceCommit", {}).get("commitId")
        target_commit = pr_details.get("lastMergeTargetCommit", {}).get("commitId")

        # Generate diff based on change type
        if change_type == "delete":
            # File only exists in target
            target_content = self._fetch_file(components, repo_id, target_commit, file_path)
            diff = self._create_unified_diff(target_content, [], file_path)
        elif change_type == "add":
            # File only exists in source
            source_content = self._fetch_file(components, repo_id, source_commit, file_path)
            diff = self._create_unified_diff([], source_content, file_path)
        else:  # edit, rename
            # Fetch both versions and create diff
            source_content = self._fetch_file(components, repo_id, source_commit, file_path)
            # For renamed files, use the original path in target commit
            target_path = original_path if original_path and "rename" in change_type else file_path
            target_content = self._fetch_file(components, repo_id, target_commit, target_path)
            diff = self._create_unified_diff(target_content, source_content, file_path)

        return {
            "path": file_path,
            "changeTrackingId": change_tracking_id,
            "changeType": change_type,
            "diff": diff
        }

    def get_pr_file_diff_at_iteration(self, pr_url: str, file_path: str, iteration: int) -> Dict[str, Any]:
        """
        Get cumulative diff for specific file from base branch up to a specific iteration.
        Shows all changes that were visible when viewing the PR at that iteration.

        Args:
            pr_url: Pull request URL
            file_path: Path to the file
            iteration: Specific iteration number to get cumulative diff up to

        Returns:
            Dictionary with cumulative diff content up to that iteration
        """
        if not file_path.startswith('/'):
            file_path = '/' + file_path

        # Get PR details
        pr_details = self.client.get_pr_details(pr_url)
        components = self.client.parse_pr_url(pr_url)

        repo_id = pr_details.get("repository", {}).get("id")
        pr_id = int(components['pr_id'])

        if not repo_id:
            raise ValueError("Could not determine repository ID")

        # Get changes at specific iteration using SDK
        git_client = self.client._get_git_client(components['organization'])

        changes = git_client.get_pull_request_iteration_changes(
            repository_id=repo_id,
            pull_request_id=pr_id,
            iteration_id=iteration,
            project=components['project']
        )

        change_tracking_id = None
        change_type = None

        for entry in (changes.change_entries or []):
            # Get the file path (handles both deleted and non-deleted files)
            item = entry.additional_properties.get('item')
            entry_path = (item.get('path') or '') if item else ''
            change_type = entry.additional_properties.get('changeType', '')
            if change_type == "delete":
                entry_path = entry.additional_properties.get('sourceServerItem', entry_path) or entry_path

            if entry_path == file_path:
                change_tracking_id = entry.change_tracking_id
                change_type = change_type
                break

        if change_tracking_id is None:
            # File might not exist in this iteration
            return {
                "path": file_path,
                "changeTrackingId": None,
                "changeType": "not_found",
                "diff": f"File {file_path} not found in iteration {iteration}",
                "iteration": iteration
            }

        # Get the iteration details to get commit info using SDK
        iter_data = git_client.get_pull_request_iteration(
            repository_id=repo_id,
            pull_request_id=pr_id,
            iteration_id=iteration,
            project=components['project']
        )

        # Get source commit for this iteration (this is the cumulative state at this iteration)
        source_commit = iter_data.source_ref_commit.commit_id if iter_data.source_ref_commit else None

        # Get the target commit (base branch state that this PR is comparing against)
        target_commit = iter_data.target_ref_commit.commit_id if iter_data.target_ref_commit else None

        # For cumulative diff, we always compare against the base branch (target)
        # regardless of the change type, to show all changes up to this iteration
        source_content = []
        target_content = []

        if source_commit:
            source_content = self._fetch_file(components, repo_id, source_commit, file_path)

        if target_commit:
            target_content = self._fetch_file(components, repo_id, target_commit, file_path)

        # Create diff showing all changes from target (base) to source (at iteration)
        diff = self._create_unified_diff(target_content, source_content, file_path)

        return {
            "path": file_path,
            "changeTrackingId": change_tracking_id,
            "changeType": change_type,
            "diff": diff,
            "iteration": iteration,
            "note": f"Cumulative diff from base branch up to iteration {iteration}"
        }

    def _create_unified_diff(self, old_lines: List[str], new_lines: List[str], file_path: str) -> str:
        """Create unified diff from line lists with extended context and line numbers."""
        # Use n=10 to show 10 lines of context around changes
        # This helps reviewers understand the full context (e.g., class annotations)
        diff_lines = list(difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"a{file_path}",
            tofile=f"b{file_path}",
            lineterm="",
            n=10  # Show 10 lines of context (default is 3)
        ))

        if not diff_lines:
            return ""

        # Process diff to add line numbers
        output = []
        old_line_num = 0
        new_line_num = 0

        for line in diff_lines:
            # Pass through header lines unchanged
            if line.startswith('---') or line.startswith('+++'):
                output.append(line)
                continue

            # Parse hunk headers to extract line numbers but don't include in output
            hunk_match = re.match(r'^@@\s+-(\d+)(?:,\d+)?\s+\+(\d+)(?:,\d+)?\s+@@', line)
            if hunk_match:
                old_line_num = int(hunk_match.group(1))
                new_line_num = int(hunk_match.group(2))
                continue

            # Add line numbers to actual diff content
            # Only show new line numbers since PR comments target the new file version
            if line.startswith('-'):
                # Removed line - no line number in new file
                output.append(f"    - {line[1:]}")
                old_line_num += 1
            elif line.startswith('+'):
                # Added line - show new line number
                output.append(f"{new_line_num:4d}+ {line[1:]}")
                new_line_num += 1
            elif line.startswith(' '):
                # Context line - show only new line number
                output.append(f"{new_line_num:4d}  {line[1:]}")
                old_line_num += 1
                new_line_num += 1
            else:
                # Other lines (shouldn't happen in unified diff)
                output.append(line)

        diff_content = "\n".join(output)
        if diff_content:
            return f"--- DIFF WITH LINE NUMBERS ---\n{diff_content}\n--- END DIFF ---"
        return diff_content
