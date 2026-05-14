"""
PR review operations for Azure DevOps.
"""

import argparse
import asyncio
import json
import logging
import sys
from typing import Any, Dict, List

from common import AzureDevOpsClient, LoggerMixin, setup_logging
from common.azure_pr_diff import AzurePRDiff


class PRReviewer(LoggerMixin):
    """PR review operations for Azure DevOps."""

    def __init__(self) -> None:
        """
        Initialize PRReviewer.

        Uses DefaultAzureCredential for automatic authentication.
        Supports: Environment variables, Workload Identity, Managed Identity,
                 Azure CLI, VS Code, Azure PowerShell, etc.
        """
        self.client: AzureDevOpsClient = AzureDevOpsClient()

    def get_pr_details(self, pr_url: str) -> Dict[str, Any]:
        """
        Get pull request details.

        Args:
            pr_url: Pull request URL

        Returns:
            PR details dictionary

        Raises:
            AzureDevOpsError: If operation fails
        """
        self.log_info(f"Fetching PR details from: {pr_url}")

        try:
            components = self.client.parse_pr_url(pr_url)
            pr_id = components["pr_id"]

            self.log_info(f"Parsed PR URL:")
            self.log_info(f"  Organization: {components['organization']}")
            self.log_info(f"  Project: {components['project']}")
            self.log_info(f"  Repository: {components['repository']}")
            self.log_info(f"  PR ID: {pr_id}")

            details = self.client.get_pr_details(pr_url)
            self.log_success("Successfully retrieved PR details")
            return details

        except Exception as e:
            self.log_error(f"Failed to retrieve PR details: {e}")
            raise

    def get_pr_diff(self, pr_url: str) -> str:
        """
        Get pull request diff/changes.

        Args:
            pr_url: Pull request URL

        Returns:
            Diff content as string

        Raises:
            AzureDevOpsError: If operation fails
        """
        self.log_info(f"Fetching PR diff from: {pr_url}")

        try:
            components = self.client.parse_pr_url(pr_url)
            pr_id = components["pr_id"]

            self.log_info(f"Processing PR #{pr_id}")

            diff_content = self.client.get_pr_diff(pr_url)
            self.log_success("Successfully retrieved PR diff")
            return diff_content

        except Exception as e:
            self.log_error(f"Failed to retrieve PR diff: {e}")
            raise

    def add_pr_comment(
        self,
        pr_url: str,
        file_path: str,
        line_start: int,
        comment: str,
        change_tracking_id: int
    ) -> Dict[str, Any]:
        """
        Add inline comment to PR.

        Args:
            pr_url: Pull request URL
            file_path: File path for inline comment
            line_start: Starting line number
            comment: Comment text
            change_tracking_id: Azure DevOps changeTrackingId for the file

        Returns:
            Created comment data

        Raises:
            AzureDevOpsError: If operation fails
        """
        try:
            result = self.client.add_pr_comment(
                pr_url, comment, file_path, line_start, change_tracking_id
            )
            return result

        except Exception as e:
            self.log_error(f"Failed to add comment: {e}")
            raise
    
    def get_pr_files(self, pr_url: str) -> str:
        """Get changed files list with changeTrackingIds."""
        diff_handler = AzurePRDiff(self.client)
        result = diff_handler.get_pr_files(pr_url)
        return json.dumps(result, indent=2, ensure_ascii=False)

    def get_pr_file_diff(self, pr_url: str, file_path: str) -> str:
        """Get single file diff."""
        diff_handler = AzurePRDiff(self.client)
        result = diff_handler.get_pr_file_diff(pr_url, file_path)
        return json.dumps(result, indent=2, ensure_ascii=False)

    def get_pr_file_diff_at_iteration(self, pr_url: str, file_path: str, iteration: int) -> str:
        """Get single file diff at specific iteration."""
        diff_handler = AzurePRDiff(self.client)
        result = diff_handler.get_pr_file_diff_at_iteration(pr_url, file_path, iteration)
        return json.dumps(result, indent=2, ensure_ascii=False)

    async def reply_to_pr_thread(self, pr_url: str, thread_id: int, comment: str, resolve: bool = False) -> Dict[str, Any]:
        """
        Reply to an existing PR thread, optionally marking it as resolved.

        Args:
            pr_url: Pull request URL
            thread_id: Thread ID to reply to
            comment: Reply text
            resolve: If True, mark thread as resolved (status 2), otherwise active (status 1)

        Returns:
            Reply response data

        Raises:
            AzureDevOpsError: If operation fails
        """
        try:
            result = await self.client.reply_to_pr_thread(pr_url, thread_id, comment, resolve)
            return result
        except Exception as e:
            self.log_error(f"Failed to reply to thread: {e}")
            raise

    async def set_pr_approval(self, pr_url: str, vote: str = "approve") -> Dict[str, Any]:
        """
        Set PR approval vote.

        Args:
            pr_url: Pull request URL
            vote: Vote type (approve, approve-with-suggestions, wait-for-author, reject)

        Returns:
            Vote response data

        Raises:
            AzureDevOpsError: If operation fails
        """
        try:
            result = await self.client.set_pr_approval(pr_url, vote)
            return result

        except Exception as e:
            self.log_error(f"Failed to set approval: {e}")
            raise

    async def get_pr_comments(self, pr_url: str, only_bot_comments: bool = False, include_resolved: bool = False) -> List[Dict[str, Any]]:
        """
        Get comments and threads for a PR.

        Args:
            pr_url: Pull request URL
            only_bot_comments: If True, return only threads created by the current user (bot)
            include_resolved: If True, include resolved threads; if False, only return active (unresolved) threads

        Returns:
            List of comment threads

        Raises:
            AzureDevOpsError: If operation fails
        """
        try:
            comments = await self.client.get_pr_comments(pr_url, only_bot_comments, include_resolved)
            return comments

        except Exception as e:
            self.log_error(f"Failed to retrieve comments: {e}")
            raise


async def async_main() -> None:
    """Async main entry point for PR reviewer CLI."""
    parser = argparse.ArgumentParser(
        description="RIXO Agent Reviewer - Azure DevOps PR review operations",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Operations:
  get_pr_details <pr-url>                     - Get PR details
  get_pr_diff <pr-url>                        - Get PR diff/changes (with changeTrackingIds)
  get_pr_files <pr-url>                       - Get list of changed files with changeTrackingIds
  get_pr_file_diff <pr-url> <file-path>       - Get diff for specific file (latest iteration)
  get_pr_file_diff_at_iteration <pr-url> <file-path> <iteration>  - Get diff at specific iteration
  add_pr_comment <pr-url> <file-path> <line-start> <comment> <change-tracking-id>
  reply_to_pr_thread <pr-url> <thread-id> <comment> [--resolve]  - Reply to thread (optionally resolve it)
  set_pr_approval <pr-url> [vote]             - Set PR approval (approve, approve-with-suggestions, wait-for-author, reject)
  get_pr_comments <pr-url>                    - Get all PR comments/threads

Examples:
  %(prog)s get_pr_details 'https://dev.azure.com/your-org/apps/_git/acme-service-a/pullrequest/23570'
  %(prog)s add_pr_comment 'https://...' '/src/main/File.java' 97 'Review comment' 3 2
  %(prog)s reply_to_pr_thread 'https://...' 93013 'Reply to thread'
  %(prog)s reply_to_pr_thread 'https://...' 93013 '✅ Opraveno.' --resolve
  %(prog)s set_pr_approval 'https://...' 'approve-with-suggestions'
        """
    )

    parser.add_argument("operation", help="Operation to perform")
    parser.add_argument("args", nargs=argparse.REMAINDER, help="Operation arguments")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")

    args = parser.parse_args()

    # Setup logging
    log_level = "DEBUG" if args.verbose else "INFO"
    setup_logging(log_level)
    logger = logging.getLogger(__name__)

    try:
        reviewer = PRReviewer()

        if args.operation == "get_pr_details":
            if len(args.args) != 1:
                logger.error("get_pr_details requires 1 argument: <pr-url>")
                sys.exit(1)

            result = reviewer.get_pr_details(args.args[0])
            print(json.dumps(result, indent=2, ensure_ascii=False))

        elif args.operation == "get_pr_diff":
            if len(args.args) != 1:
                logger.error("get_pr_diff requires 1 argument: <pr-url>")
                sys.exit(1)

            result = reviewer.get_pr_diff(args.args[0])
            print(result)

        elif args.operation == "get_pr_files":
            if len(args.args) != 1:
                logger.error("get_pr_files requires 1 argument: <pr-url>")
                sys.exit(1)

            result = reviewer.get_pr_files(args.args[0])
            print(result)

        elif args.operation == "get_pr_file_diff":
            if len(args.args) != 2:
                logger.error("get_pr_file_diff requires 2 arguments: <pr-url> <file-path>")
                sys.exit(1)

            result = reviewer.get_pr_file_diff(args.args[0], args.args[1])
            print(result)

        elif args.operation == "get_pr_file_diff_at_iteration":
            if len(args.args) != 3:
                logger.error("get_pr_file_diff_at_iteration requires 3 arguments: <pr-url> <file-path> <iteration>")
                sys.exit(1)

            result = reviewer.get_pr_file_diff_at_iteration(args.args[0], args.args[1], int(args.args[2]))
            print(result)

        elif args.operation == "add_pr_comment":
            if len(args.args) != 5:
                logger.error("add_pr_comment requires 5 arguments: <pr-url> <file-path> <line-start> <comment> <change-tracking-id>")
                sys.exit(1)

            pr_url = args.args[0]
            file_path = args.args[1]
            line_start = int(args.args[2])
            comment = args.args[3]
            change_tracking_id = int(args.args[4])

            result = reviewer.add_pr_comment(
                pr_url, file_path, line_start, comment, change_tracking_id
            )
            print(json.dumps(result, indent=2, ensure_ascii=False))

        elif args.operation == "reply_to_pr_thread":
            if len(args.args) < 3:
                logger.error("reply_to_pr_thread requires at least 3 arguments: <pr-url> <thread-id> <comment> [--resolve]")
                sys.exit(1)

            pr_url = args.args[0]
            thread_id = int(args.args[1])
            comment = args.args[2]
            resolve = "--resolve" in args.args[3:] if len(args.args) > 3 else False

            result = await reviewer.reply_to_pr_thread(pr_url, thread_id, comment, resolve)
            print(json.dumps(result, indent=2, ensure_ascii=False))

        elif args.operation == "set_pr_approval":
            if len(args.args) < 1:
                logger.error("set_pr_approval requires at least 1 argument: <pr-url>")
                sys.exit(1)

            pr_url = args.args[0]
            vote = args.args[1] if len(args.args) > 1 else "approve"

            result = await reviewer.set_pr_approval(pr_url, vote)
            print(json.dumps(result, indent=2, ensure_ascii=False))

        elif args.operation == "get_pr_comments":
            if len(args.args) != 1:
                logger.error("get_pr_comments requires 1 argument: <pr-url>")
                sys.exit(1)

            result = await reviewer.get_pr_comments(args.args[0])
            print(json.dumps(result, indent=2, ensure_ascii=False))

        else:
            logger.error(f"Unknown operation '{args.operation}'")
            parser.print_help()
            sys.exit(1)

    except KeyboardInterrupt:
        logger.warning("Operation cancelled by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"ERROR: {e}")
        sys.exit(1)


def main() -> None:
    """Main entry point for PR reviewer CLI."""
    asyncio.run(async_main())


if __name__ == "__main__":
    main()