"""Tool definitions for the unified registry.

Each tool is declared once. Both the MCP and HTTP adapters generate their
protocol-specific bindings from these definitions.

Where MCP and HTTP need different parameter models or response shapes,
two ToolDef entries share the same ``name`` but differ in their
``mcp_exclude`` / ``http_exclude`` flags.
"""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from .types import ErrorMapping, ServiceContainer, ToolDef


# ---------------------------------------------------------------------------
# Pydantic parameter models
# ---------------------------------------------------------------------------


class LoadRulesParams(BaseModel):
    agent_type: str


class GetRuleGroupParams(BaseModel):
    """MCP variant — framework is Optional[str]."""
    group: str
    framework: Optional[str] = "spring"


class GetRuleGroupHTTPParams(BaseModel):
    """HTTP variant — framework is a plain str."""
    group: str
    framework: str = "spring"


class GetPRDetailsParams(BaseModel):
    pr_url: str


class GetPRDiffParams(BaseModel):
    pr_url: str


class GetPRFilesParams(BaseModel):
    pr_url: str


class GetPRFileDiffParams(BaseModel):
    pr_url: str
    file_path: str


class GetPRFileDiffAtIterationParams(BaseModel):
    pr_url: str
    file_path: str
    iteration: int


class AddPRCommentParams(BaseModel):
    pr_url: str
    file_path: str
    line_start: int
    comment: str
    change_tracking_id: int


class SetPRApprovalParams(BaseModel):
    pr_url: str
    vote: str = "approve"


class GetPRCommentsParams(BaseModel):
    """MCP variant — no ``include_resolved`` parameter."""
    pr_url: str
    only_bot_comments: bool = False


class GetPRCommentsHTTPParams(BaseModel):
    """HTTP variant — includes the ``include_resolved`` parameter."""
    pr_url: str
    only_bot_comments: bool = False
    include_resolved: bool = False


class ReplyToThreadParams(BaseModel):
    pr_url: str
    thread_id: int
    comment: str
    resolve: bool = False


class QueryCodebaseRAGParams(BaseModel):
    """MCP variant — time_budget has a concrete default."""
    query: str
    query_context: str | None = None
    repo_name: str | None = None
    time_budget: int = 480


class QueryCodebaseRAGHTTPParams(BaseModel):
    """HTTP variant — time_budget is optional/nullable."""
    query: str
    query_context: str | None = None
    repo_name: str | None = None
    time_budget: int | None = None


class QueryCodebaseCypherParams(BaseModel):
    query: str
    repo_name: str | None = None


# ---------------------------------------------------------------------------
# build_tools — constructs ToolDef list bound to a ServiceContainer
# ---------------------------------------------------------------------------


def build_tools(container: ServiceContainer) -> List[ToolDef]:
    """Build the full tool list, closing over the shared *ServiceContainer*."""

    c = container

    # -- Rules handlers -------------------------------------------------------

    async def _load_rules(params: LoadRulesParams) -> str:
        return c.rules_service.load_rules(params.agent_type)

    async def _get_rule_group(params: GetRuleGroupParams) -> Dict[str, str]:
        return c.rules_service.get_rule_group(params.group, params.framework)

    async def _get_rule_group_http(params: GetRuleGroupHTTPParams) -> Dict[str, str]:
        return c.rules_service.get_rule_group(params.group, params.framework)

    # -- PR review handlers ---------------------------------------------------

    async def _get_pr_details(params: GetPRDetailsParams) -> Dict[str, Any]:
        reviewer = c.pr_reviewer_factory()  # type: ignore[misc]
        return reviewer.get_pr_details(params.pr_url)

    async def _get_pr_diff(params: GetPRDiffParams) -> str:
        reviewer = c.pr_reviewer_factory()  # type: ignore[misc]
        return reviewer.get_pr_diff(params.pr_url)

    async def _get_pr_files(params: GetPRFilesParams) -> str:
        reviewer = c.pr_reviewer_factory()  # type: ignore[misc]
        return reviewer.get_pr_files(params.pr_url)

    async def _get_pr_file_diff(params: GetPRFileDiffParams) -> str:
        reviewer = c.pr_reviewer_factory()  # type: ignore[misc]
        return reviewer.get_pr_file_diff(params.pr_url, params.file_path)

    async def _get_pr_file_diff_at_iteration(
        params: GetPRFileDiffAtIterationParams,
    ) -> str:
        reviewer = c.pr_reviewer_factory()  # type: ignore[misc]
        return reviewer.get_pr_file_diff_at_iteration(
            params.pr_url, params.file_path, params.iteration
        )

    async def _add_pr_comment(params: AddPRCommentParams) -> Dict[str, Any]:
        prefixed = c.comment_service.prefix_comment(params.comment)
        reviewer = c.pr_reviewer_factory()  # type: ignore[misc]
        return reviewer.add_pr_comment(
            params.pr_url,
            params.file_path,
            params.line_start,
            prefixed,
            params.change_tracking_id,
        )

    async def _set_pr_approval(params: SetPRApprovalParams) -> Dict[str, Any]:
        reviewer = c.pr_reviewer_factory()  # type: ignore[misc]
        return await reviewer.set_pr_approval(params.pr_url, params.vote)

    async def _get_pr_comments_mcp(params: GetPRCommentsParams) -> Any:
        reviewer = c.pr_reviewer_factory()  # type: ignore[misc]
        return await reviewer.get_pr_comments(params.pr_url, params.only_bot_comments)

    async def _get_pr_comments_http(params: GetPRCommentsHTTPParams) -> Dict[str, Any]:
        reviewer = c.pr_reviewer_factory()  # type: ignore[misc]
        comments = await reviewer.get_pr_comments(
            params.pr_url, params.only_bot_comments, params.include_resolved
        )
        return {"comments": comments}

    async def _reply_to_pr_thread(params: ReplyToThreadParams) -> Dict[str, Any]:
        prefixed = c.comment_service.prefix_comment(params.comment)
        reviewer = c.pr_reviewer_factory()  # type: ignore[misc]
        return await reviewer.reply_to_pr_thread(
            params.pr_url, params.thread_id, prefixed, params.resolve
        )

    # -- RAG handlers ---------------------------------------------------------

    async def _query_codebase_rag_mcp(params: QueryCodebaseRAGParams) -> Dict[str, Any]:
        return await c.rag_service.query_codebase(
            params.query, params.query_context, params.repo_name, params.time_budget
        )

    async def _query_codebase_rag_http(params: QueryCodebaseRAGHTTPParams) -> Dict[str, Any]:
        return await c.rag_service.query_codebase(
            params.query, params.query_context, params.repo_name, params.time_budget
        )

    async def _query_codebase_cypher(params: QueryCodebaseCypherParams) -> Dict[str, Any]:
        return await c.rag_service.query_cypher(params.query, params.repo_name)

    # -- Tool definitions -----------------------------------------------------

    return [
        # Rules
        ToolDef(
            name="load_rules",
            description=(
                "\nLoads and returns the consolidated RIXO project guidelines for a specific agent type.\n"
                "Retrieves rules dynamically from the rules directory structure using group-based organization.\n\n"
                "Args:\n    agent_type: The type of agent (planner, coder, reviewer, test-writer, or all for all rules)\n\n"
                "Returns:\n    The complete content of RIXO project standards for the specified agent\n"
            ),
            params_model=LoadRulesParams,
            handler=_load_rules,
            http_path="/api/load_rules",
            errors=[ErrorMapping(exception_type=ValueError, http_status=400)],
            http_response_wrapper=lambda r: {"rules": r},
        ),
        # get_rule_group — MCP variant (Optional[str] framework)
        ToolDef(
            name="get_rule_group",
            description=(
                "\nRetrieve content from a specific rule group directory (not merged).\n\n"
                'Args:\n    group: Rule group name (e.g., "core", "architecture", "style", '
                '"implementation", "coder", "reviewer", "testing")\n'
                "    framework: Framework name (default: spring)\n\n"
                "Returns:\n    JSON with group info and list of files with their content\n"
            ),
            params_model=GetRuleGroupParams,
            handler=_get_rule_group,
            http_path="/api/get_rule_group",
            serialize_json=True,
            errors=[ErrorMapping(exception_type=FileNotFoundError, http_status=404)],
            http_exclude=True,
        ),
        # get_rule_group — HTTP variant (str framework)
        ToolDef(
            name="get_rule_group",
            description="Get content from a specific rule group directory.",
            params_model=GetRuleGroupHTTPParams,
            handler=_get_rule_group_http,
            http_path="/api/get_rule_group",
            errors=[ErrorMapping(exception_type=FileNotFoundError, http_status=404)],
            mcp_exclude=True,
        ),

        # PR review
        ToolDef(
            name="get_pr_details",
            description=(
                "\nGet Azure DevOps PR metadata.\n"
                "Input: pr_url - Full Azure DevOps PR URL\n"
                "Returns: JSON with title, status, description (first 500 chars), branches, author, repository\n"
            ),
            params_model=GetPRDetailsParams,
            handler=_get_pr_details,
            http_path="/api/get_pr_details",
            serialize_json=True,
        ),
        ToolDef(
            name="get_pr_diff",
            description=(
                "\nGet complete PR diff showing all code changes.\n\n"
                "Input: pr_url - Full Azure DevOps PR URL\n\n"
                "Returns: Complete diff output for all changed files.\n"
                "Note: For large PRs, consider using get_pr_files and get_pr_file_diff instead.\n"
            ),
            params_model=GetPRDiffParams,
            handler=_get_pr_diff,
            http_path="/api/get_pr_diff",
            http_response_wrapper=lambda r: {"diff": r},
        ),
        ToolDef(
            name="get_pr_files",
            description=(
                "\nGet list of changed files in a PR with metadata.\n\n"
                "Input: pr_url - Full Azure DevOps PR URL\n\n"
                "Returns: JSON with:\n"
                "- total_files: Total number of changed files\n"
                "- repository: Repository info (id, name)\n"
                "- files: Array of file objects with:\n"
                "  - path: Full file path in repository\n"
                "  - changeType: Type of change (add, edit, delete, rename)\n"
                "  - changeTrackingId: File identifier\n"
                "  - fileExtension: File extension for filtering\n\n"
                "Use this to filter files and get metadata before fetching individual diffs.\n"
            ),
            params_model=GetPRFilesParams,
            handler=_get_pr_files,
            http_path="/api/get_pr_files",
            serialize_json=True,
        ),
        ToolDef(
            name="get_pr_file_diff",
            description=(
                "\nGet diff for a specific file in a PR.\n\n"
                "Args:\n    pr_url: Full Azure DevOps PR URL\n"
                "    file_path: Full path to file (must start with /)\n\n"
                "Returns: JSON with:\n"
                "- path: File path\n"
                "- changeTrackingId: File identifier\n"
                "- changeType: Type of change (add, edit, delete, rename)\n"
                "- diff: Unified diff content\n\n"
                "Use this to review the actual code changes in a specific file.\n"
            ),
            params_model=GetPRFileDiffParams,
            handler=_get_pr_file_diff,
            http_path="/api/get_pr_file_diff",
            serialize_json=True,
        ),
        ToolDef(
            name="get_pr_file_diff_at_iteration",
            description=(
                "\nGet diff for a specific file at a specific PR iteration.\n\n"
                "Args:\n    pr_url: Full Azure DevOps PR URL\n"
                "    file_path: Full path to file (must start with /)\n"
                "    iteration: Specific iteration number (e.g., 1, 2, 3)\n\n"
                "Returns: JSON with:\n"
                "- path: File path\n"
                "- changeTrackingId: File identifier at that iteration\n"
                "- changeType: Type of change (add, edit, delete, rename, not_found)\n"
                "- diff: Unified diff content at that iteration\n"
                "- iteration: The iteration number requested\n\n"
                "Use this to see what the code looked like at a specific iteration,\n"
                "especially when checking if comments from earlier iterations are still valid.\n"
            ),
            params_model=GetPRFileDiffAtIterationParams,
            handler=_get_pr_file_diff_at_iteration,
            http_path="/api/get_pr_file_diff_at_iteration",
            serialize_json=True,
        ),
        ToolDef(
            name="add_pr_comment",
            description=(
                "\nAdd inline comment at specific line in the PR's new file version.\n\n"
                "Args:\n    pr_url: Azure DevOps PR URL\n"
                "    file_path: File path in repository (e.g. /src/main/File.java)\n"
                "    line_start: Line number where comment should appear in the new file\n"
                "    comment: Comment text\n"
                "    change_tracking_id: File identifier from get_pr_files or get_pr_file_diff\n\n"
                "Returns:\n    JSON with thread_id, file_path, line\n"
            ),
            params_model=AddPRCommentParams,
            handler=_add_pr_comment,
            http_path="/api/add_pr_comment",
            serialize_json=True,
        ),
        ToolDef(
            name="set_pr_approval",
            description=(
                "\nSets the approval vote for a PR. Different vote types have specific meanings in the RIXO workflow.\n"
                "Valid votes: approve, approve-with-suggestions, wait-for-author, reject, reset\n\n"
                "Args:\n    pr_url: Azure DevOps PR URL\n"
                "    vote: Vote type (default \"approve\")\n"
                '          - "approve": PR is ready to merge (vote value: 10)\n'
                '          - "approve-with-suggestions": Approved but has minor suggestions (vote value: 5)\n'
                '          - "wait-for-author": Author needs to make changes (vote value: -5)\n'
                '          - "reject": PR should not be merged (vote value: -10)\n'
                '          - "reset": Remove your vote (vote value: 0)\n\n'
                "Returns:\n    JSON with vote confirmation, reviewer name, PR ID\n"
            ),
            params_model=SetPRApprovalParams,
            handler=_set_pr_approval,
            http_path="/api/set_pr_approval",
            serialize_json=True,
        ),

        # get_pr_comments — MCP variant (2 params)
        ToolDef(
            name="get_pr_comments",
            description=(
                "\nRetrieves only unresolved (active) comments and threads for a PR.\n\n"
                "Args:\n    pr_url: Azure DevOps PR URL\n"
                "    only_bot_comments: If True, return only threads created by the current user (bot). Default: False\n\n"
                "Returns:\n    JSON array of unresolved threads with:\n"
                "    - comments (content, author, dates)\n"
                "    - status (active - only unresolved threads are returned)\n"
                "    - file locations (filePath, line numbers)\n"
                "    - iterationContext (which iteration the comment was made on)\n"
                "    - changeTrackingId (Azure DevOps file tracking ID)\n"
            ),
            params_model=GetPRCommentsParams,
            handler=_get_pr_comments_mcp,
            http_path="/api/get_pr_comments",
            serialize_json=True,
            http_exclude=True,
        ),
        # get_pr_comments — HTTP variant (3 params, wrapped response)
        ToolDef(
            name="get_pr_comments",
            description="Get PR comments (optionally including resolved threads).",
            params_model=GetPRCommentsHTTPParams,
            handler=_get_pr_comments_http,
            http_path="/api/get_pr_comments",
            mcp_exclude=True,
        ),

        ToolDef(
            name="reply_to_pr_thread",
            description=(
                "\nReply to an existing PR thread, optionally marking it as resolved.\n"
                "ONLY allows replying to threads created by the bot - refuses to reply to threads created by other users.\n\n"
                "Args:\n    pr_url: Azure DevOps PR URL\n"
                "    thread_id: Thread ID to reply to (from get_pr_comments)\n"
                "    comment: Reply text as single string\n"
                "    resolve: If True, mark thread as resolved\n\n"
                "Returns:\n    JSON with thread_id, comment_id, status, and resolution_note\n\n"
                "Raises:\n    RuntimeError: If thread was not created by the bot\n"
            ),
            params_model=ReplyToThreadParams,
            handler=_reply_to_pr_thread,
            http_path="/api/reply_to_pr_thread",
            serialize_json=True,
        ),

        # RAG — MCP variant (time_budget defaults to 480)
        ToolDef(
            name="query_codebase_rag",
            description=(
                "\nQuery the RIXO Agentic Code Graph RAG system using natural language. "
                "The RAG contains information about all codebases.\n"
                "The agent has capabilities to traverse and search code. It does not have RIXO coding guidelines "
                "and codestyle and those\nshould be provided explicitly in the query_context for the agent.\n\n"
                "Args:\n    query: Natural language question about the codebase\n"
                "    query_context: Additional context explaining technical terms, coding guidelines, "
                "and domain concepts. "
                "This helps the RAG agent understand specialized terminology and project-specific patterns.\n"
                "    repo_name: Optional repository name to filter results (e.g., 'rixo-service-b')\n"
                "    time_budget: Optional time budget in seconds for the RAG agent to process the query "
                "before creating final answer (default: 60 seconds)\n\n"
                "Returns:\n    JSON with query response from RAG agent\n"
            ),
            params_model=QueryCodebaseRAGParams,
            handler=_query_codebase_rag_mcp,
            http_path="/query_codebase_rag",
            serialize_json=True,
            errors=[ErrorMapping(exception_type=ValueError, http_status=400)],
            http_exclude=True,
        ),
        # RAG — HTTP variant (time_budget nullable)
        ToolDef(
            name="query_codebase_rag",
            description="Query the code graph RAG system.",
            params_model=QueryCodebaseRAGHTTPParams,
            handler=_query_codebase_rag_http,
            http_path="/query_codebase_rag",
            errors=[ErrorMapping(exception_type=ValueError, http_status=400)],
            mcp_exclude=True,
        ),

        ToolDef(
            name="query_codebase_cypher",
            description=(
                "\nQuery the RIXO Code Graph using natural language. "
                "Translates to Cypher and executes against the graph database.\n\n"
                "Examples:\n"
                '    - "How many microservices consume ContractCreatedMessage?"\n'
                '    - "Which classes extend BaseRepository?"\n'
                '    - "Where is ContractEntity used as input parameter?"\n'
                '    - "Find all REST controllers in rixo-service-b"\n\n'
                "Args:\n    query: Natural language query about code structure\n"
                "    repo_name: Optional repository name to filter results (e.g., 'rixo-service-b')\n\n"
                "Returns:\n    JSON with cypher_query, results, count, success, and error (if any)\n"
            ),
            params_model=QueryCodebaseCypherParams,
            handler=_query_codebase_cypher,
            http_path="/query_codebase_cypher",
            serialize_json=True,
        ),
    ]
