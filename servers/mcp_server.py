#!/usr/bin/env python

import json
import logging
import os
from typing import Optional

from mcp.server.fastmcp import FastMCP

from common import setup_logging
from services import RulesService, CommentService, RAGService
from tools.pr_reviewer import PRReviewer

setup_logging(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

mcp_port = int(os.getenv("MCP_SERVER_PORT", "8000"))
mcp = FastMCP("rixo-dev-mcp", host="0.0.0.0", port=mcp_port)

rules_service = RulesService()
comment_service = CommentService()
rag_service = RAGService()


@mcp.tool()
async def load_rules(agent_type: str) -> str:
    """
    Loads and returns the consolidated RIXO project guidelines for a specific agent type.
    Retrieves rules dynamically from the rules directory structure using group-based organization.

    Args:
        agent_type: The type of agent (planner, coder, reviewer, test-writer, or all for all rules)

    Returns:
        The complete content of RIXO project standards for the specified agent
    """
    return rules_service.load_rules(agent_type)


@mcp.tool()
async def get_rule_group(group: str, framework: Optional[str] = "spring") -> str:
    """
    Retrieve content from a specific rule group directory (not merged).

    Args:
        group: Rule group name (e.g., "core", "architecture", "style", "implementation", "coder", "reviewer", "testing")
        framework: Framework name (default: spring)

    Returns:
        JSON with group info and list of files with their content
    """
    result = rules_service.get_rule_group(group, framework)
    return json.dumps(result, indent=2)


@mcp.prompt()
async def plan_enhanced(
    complexity_level: int,
    task_description: str,
    task_id: str
) -> str:
    """
    Generate planning task configuration with appropriate thinking level.

    Args:
        complexity_level: Planning depth (1-5):
            1 = No enhancement
            2 = Basic thinking
            3 = Hard thinking
            4 = Harder thinking
            5 = Ultra thinking
        task_description: The task to plan
        task_id: Task/branch ID

    Returns:
        JSON configuration for Task tool invocation
    """
    # Map complexity to thinking instruction
    thinking_map = {
        1: "",
        2: "think",
        3: "think hard",
        4: "think harder",
        5: "ultrathink"
    }

    thinking = thinking_map.get(complexity_level, "")

    # Build the prompt
    base_prompt = f"Create plan for: {task_description} on task/{task_id}"
    if thinking:
        prompt = f"{thinking}. {base_prompt}"
    else:
        prompt = base_prompt

    # Return configuration for orchestrator
    config = {
        "subagent_type": "rixo-planner",
        "description": "Plan implementation",
        "prompt": prompt
    }

    return json.dumps(config, indent=2)


@mcp.tool()
async def get_pr_details(pr_url: str) -> str:
    """
    Get Azure DevOps PR metadata.
    Input: pr_url - Full Azure DevOps PR URL
    Returns: JSON with title, status, description (first 500 chars), branches, author, repository
    """
    reviewer = PRReviewer()
    details = reviewer.get_pr_details(pr_url)
    return json.dumps(details, indent=2)


@mcp.tool()
async def get_pr_diff(pr_url: str) -> str:
    """
    Get complete PR diff showing all code changes.

    Input: pr_url - Full Azure DevOps PR URL

    Returns: Complete diff output for all changed files.
    Note: For large PRs, consider using get_pr_files and get_pr_file_diff instead.
    """
    reviewer = PRReviewer()
    diff = reviewer.get_pr_diff(pr_url)
    return diff


@mcp.tool()
async def get_pr_files(pr_url: str) -> str:
    """
    Get list of changed files in a PR with metadata.

    Input: pr_url - Full Azure DevOps PR URL

    Returns: JSON with:
    - total_files: Total number of changed files
    - repository: Repository info (id, name)
    - files: Array of file objects with:
      - path: Full file path in repository
      - changeType: Type of change (add, edit, delete, rename)
      - changeTrackingId: File identifier
      - fileExtension: File extension for filtering

    Use this to filter files and get metadata before fetching individual diffs.
    """
    reviewer = PRReviewer()
    files_data = reviewer.get_pr_files(pr_url)
    return json.dumps(files_data, indent=2)


@mcp.tool()
async def get_pr_file_diff(pr_url: str, file_path: str) -> str:
    """
    Get diff for a specific file in a PR.

    Args:
        pr_url: Full Azure DevOps PR URL
        file_path: Full path to file (must start with /)

    Returns: JSON with:
    - path: File path
    - changeTrackingId: File identifier
    - changeType: Type of change (add, edit, delete, rename)
    - diff: Unified diff content

    Use this to review the actual code changes in a specific file.
    """
    reviewer = PRReviewer()
    diff_data = reviewer.get_pr_file_diff(pr_url, file_path)
    return json.dumps(diff_data, indent=2)


@mcp.tool()
async def get_pr_file_diff_at_iteration(pr_url: str, file_path: str, iteration: int) -> str:
    """
    Get diff for a specific file at a specific PR iteration.

    Args:
        pr_url: Full Azure DevOps PR URL
        file_path: Full path to file (must start with /)
        iteration: Specific iteration number (e.g., 1, 2, 3)

    Returns: JSON with:
    - path: File path
    - changeTrackingId: File identifier at that iteration
    - changeType: Type of change (add, edit, delete, rename, not_found)
    - diff: Unified diff content at that iteration
    - iteration: The iteration number requested

    Use this to see what the code looked like at a specific iteration,
    especially when checking if comments from earlier iterations are still valid.
    """
    reviewer = PRReviewer()
    diff_data = reviewer.get_pr_file_diff_at_iteration(pr_url, file_path, iteration)
    return json.dumps(diff_data, indent=2)


@mcp.tool()
async def add_pr_comment(
    pr_url: str,
    file_path: str,
    line_start: int,
    comment: str,
    change_tracking_id: int
) -> str:
    """
    Add inline comment at specific line in the PR's new file version.

    Args:
        pr_url: Azure DevOps PR URL
        file_path: File path in repository (e.g. /src/main/File.java)
        line_start: Line number where comment should appear in the new file
        comment: Comment text
        change_tracking_id: File identifier from get_pr_files or get_pr_file_diff

    Returns:
        JSON with thread_id, file_path, line
    """
    # Prefix comment with robot emoji
    prefixed_comment = comment_service.prefix_comment(comment)

    reviewer = PRReviewer()
    result = reviewer.add_pr_comment(pr_url, file_path, line_start, prefixed_comment, change_tracking_id)
    return json.dumps(result, indent=2)


@mcp.tool()
async def set_pr_approval(pr_url: str, vote: str = "approve") -> str:
    """
    Sets the approval vote for a PR. Different vote types have specific meanings in the RIXO workflow.
    Valid votes: approve, approve-with-suggestions, wait-for-author, reject, reset

    Args:
        pr_url: Azure DevOps PR URL
        vote: Vote type (default "approve")
              - "approve": PR is ready to merge (vote value: 10)
              - "approve-with-suggestions": Approved but has minor suggestions (vote value: 5)
              - "wait-for-author": Author needs to make changes (vote value: -5)
              - "reject": PR should not be merged (vote value: -10)
              - "reset": Remove your vote (vote value: 0)

    Returns:
        JSON with vote confirmation, reviewer name, PR ID
    """
    reviewer = PRReviewer()
    result = await reviewer.set_pr_approval(pr_url, vote)
    return json.dumps(result, indent=2)


@mcp.tool()
async def get_pr_comments(pr_url: str, only_bot_comments: bool = False) -> str:
    """
    Retrieves only unresolved (active) comments and threads for a PR.

    Args:
        pr_url: Azure DevOps PR URL
        only_bot_comments: If True, return only threads created by the current user (bot). Default: False

    Returns:
        JSON array of unresolved threads with:
        - comments (content, author, dates)
        - status (active - only unresolved threads are returned)
        - file locations (filePath, line numbers)
        - iterationContext (which iteration the comment was made on)
        - changeTrackingId (Azure DevOps file tracking ID)
    """
    reviewer = PRReviewer()
    comments = await reviewer.get_pr_comments(pr_url, only_bot_comments)
    return json.dumps(comments, indent=2)


@mcp.tool()
async def reply_to_pr_thread(pr_url: str, thread_id: int, comment: str, resolve: bool = False) -> str:
    """
    Reply to an existing PR thread, optionally marking it as resolved.
    ONLY allows replying to threads created by the bot - refuses to reply to threads created by other users.

    Args:
        pr_url: Azure DevOps PR URL
        thread_id: Thread ID to reply to (from get_pr_comments)
        comment: Reply text as single string
        resolve: If True, mark thread as resolved

    Returns:
        JSON with thread_id, comment_id, status, and resolution_note

    Raises:
        RuntimeError: If thread was not created by the bot
    """
    # Prefix comment with robot emoji
    prefixed_comment = comment_service.prefix_comment(comment)

    reviewer = PRReviewer()
    result = await reviewer.reply_to_pr_thread(pr_url, thread_id, prefixed_comment, resolve)
    return json.dumps(result, indent=2)


@mcp.tool()
async def get_indexed_repositories() -> str:
    """
    List all repositories currently indexed in the RIXO Code Knowledge Base.

    Use this to check which repositories are available for querying before
    calling query_codebase_rag or query_codebase_cypher with a repo_name filter.

    Returns:
        JSON array of repository names
    """
    repos = await rag_service.get_repositories()
    return json.dumps(repos, indent=2)


@mcp.tool()
async def query_codebase_rag(query: str, query_context: str | None = None, repo_name: str | None = None, time_budget: int = 480) -> str:
    """
    Query the RIXO Agentic Code Graph RAG system using natural language. The RAG contains information about all codebases.
    The agent has capabilities to traverse and search code. It does not have RIXO coding guidelines and codestyle and those
    should be provided explicitly in the query_context for the agent.

    Args:
        query: Natural language question about the codebase
        query_context: Additional context explaining technical terms, coding guidelines, and domain concepts. This helps the RAG agent understand specialized terminology and project-specific patterns.
        repo_name: Optional repository name to filter results (e.g., 'rixo-service-b')
        time_budget: Optional time budget in seconds for the RAG agent to process the query before creating final answer (default: 60 seconds)

    Returns:
        JSON with query response from RAG agent
    """
    result = await rag_service.query_codebase(query, query_context, repo_name, time_budget)
    return json.dumps(result, indent=2)


@mcp.tool()
async def query_codebase_cypher(query: str, repo_name: str | None = None) -> str:
    """
    Query the RIXO Code Graph using natural language. Translates to Cypher and executes against the graph database.

    Examples:
        - "How many microservices consume ContractCreatedMessage?"
        - "Which classes extend BaseRepository?"
        - "Where is ContractEntity used as input parameter?"
        - "Find all REST controllers in rixo-service-b"

    Args:
        query: Natural language query about code structure
        repo_name: Optional repository name to filter results (e.g., 'rixo-service-b')

    Returns:
        JSON with cypher_query, results, count, success, and error (if any)
    """
    result = await rag_service.query_cypher(query, repo_name)
    return json.dumps(result, indent=2)


def main() -> None:
    """Start the MCP server."""
    port: int = int(os.getenv("MCP_SERVER_PORT", "8001"))
    host: str = os.getenv("MCP_SERVER_HOST", "0.0.0.0")

    logger.info(f"Starting rixo-dev-mcp server on {host}:{port}...")
    logger.info("Tools available:")
    logger.info("  - load_rules, get_rule_group")
    logger.info("  - plan_enhanced (prompt)")
    logger.info("  - get_pr_details, get_pr_diff, get_pr_files")
    logger.info("  - get_pr_file_diff, get_pr_file_diff_at_iteration")
    logger.info("  - add_pr_comment, set_pr_approval")
    logger.info("  - get_pr_comments, reply_to_pr_thread")
    logger.info("  - get_indexed_repositories")
    logger.info("  - query_codebase_rag, query_codebase_cypher")

    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
