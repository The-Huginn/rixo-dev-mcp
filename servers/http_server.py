#!/usr/bin/env python

import logging
import os
from typing import Any, Dict

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from common import setup_logging
from services import RulesService, CommentService, RAGService
from tools.pr_reviewer import PRReviewer

setup_logging(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)
app = FastAPI(
    title="rixo-dev-mcp HTTP API",
    description="REST API for RIXO PR review and rules tools",
    version="1.0.0"
)

# Global exception handler to catch unhandled exceptions (not HTTPException)
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch all unhandled exceptions and log with stack trace."""
    # Don't log HTTPException as they're already logged in route handlers
    if not isinstance(exc, HTTPException):
        logger.exception(f"Unhandled exception on {request.method} {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "error": str(exc)}
    )

# Initialize services
rules_service = RulesService()
comment_service = CommentService()
rag_service = RAGService()


class LoadRulesRequest(BaseModel):
    agent_type: str


class GetRuleGroupRequest(BaseModel):
    group: str
    framework: str = "spring"


class GetPRDetailsRequest(BaseModel):
    pr_url: str


class GetPRFileRequest(BaseModel):
    pr_url: str
    file_path: str


class GetPRFileIterationRequest(BaseModel):
    pr_url: str
    file_path: str
    iteration: int


class AddPRCommentRequest(BaseModel):
    pr_url: str
    file_path: str
    line_start: int
    comment: str
    change_tracking_id: int


class SetPRApprovalRequest(BaseModel):
    pr_url: str
    vote: str = "approve"


class ReplyToThreadRequest(BaseModel):
    pr_url: str
    thread_id: int
    comment: str
    resolve: bool = False


class GetPRCommentsRequest(BaseModel):
    pr_url: str
    only_bot_comments: bool = False
    include_resolved: bool = False




# Health check
@app.get("/health")
async def health() -> Dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy", "service": "rixo-dev-mcp"}


# Repository index
@app.get("/api/repositories")
async def api_get_repositories() -> Dict[str, Any]:
    """List repositories indexed in the knowledge base."""
    try:
        repos = await rag_service.get_repositories()
        return {"repositories": repos}
    except Exception as e:
        logger.exception(f"Error fetching repositories: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Rules tools
@app.post("/api/load_rules")
async def api_load_rules(request: LoadRulesRequest) -> Dict[str, str]:
    """Load RIXO project guidelines."""
    try:
        content = rules_service.load_rules(request.agent_type)
        return {"rules": content}
    except ValueError as e:
        logger.warning(f"Invalid agent_type in load_rules: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"Error in load_rules: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/get_rule_group")
async def api_get_rule_group(request: GetRuleGroupRequest) -> Dict[str, str]:
    """Get content from a specific rule group directory."""
    try:
        result = rules_service.get_rule_group(request.group, request.framework)
        return result
    except FileNotFoundError as e:
        logger.warning(f"Rule group not found: {e}")
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception(f"Error in get_rule_group: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# PR Review tools
@app.post("/api/get_pr_details")
async def api_get_pr_details(request: GetPRDetailsRequest) -> Dict[str, Any]:
    """Get PR metadata."""
    try:
        logger.info(f"Getting PR details for: {request.pr_url}")
        reviewer = PRReviewer()
        details = reviewer.get_pr_details(request.pr_url)
        logger.info(f"Successfully retrieved PR details")
        return details
    except Exception as e:
        logger.exception(f"Error getting PR details for {request.pr_url}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/get_pr_diff")
async def api_get_pr_diff(request: GetPRDetailsRequest) -> Dict[str, str]:
    """Get complete PR diff."""
    try:
        reviewer = PRReviewer()
        diff = reviewer.get_pr_diff(request.pr_url)
        return {"diff": diff}
    except Exception as e:
        logger.exception(f"Error getting PR diff for {request.pr_url}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/get_pr_files")
async def api_get_pr_files(request: GetPRDetailsRequest) -> str:
    """Get list of changed files."""
    try:
        reviewer = PRReviewer()
        files_data = reviewer.get_pr_files(request.pr_url)
        return files_data
    except Exception as e:
        logger.exception(f"Error getting PR files for {request.pr_url}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/get_pr_file_diff")
async def api_get_pr_file_diff(request: GetPRFileRequest) -> str:
    """Get diff for specific file."""
    try:
        reviewer = PRReviewer()
        diff_data = reviewer.get_pr_file_diff(request.pr_url, request.file_path)
        return diff_data
    except Exception as e:
        logger.exception(f"Error getting PR file diff for {request.pr_url}, file {request.file_path}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/get_pr_file_diff_at_iteration")
async def api_get_pr_file_diff_at_iteration(request: GetPRFileIterationRequest) -> str:
    """Get diff for specific file at iteration."""
    try:
        reviewer = PRReviewer()
        diff_data = reviewer.get_pr_file_diff_at_iteration(
            request.pr_url, request.file_path, request.iteration
        )
        return diff_data
    except Exception as e:
        logger.exception(f"Error getting PR file diff at iteration for {request.pr_url}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/add_pr_comment")
async def api_add_pr_comment(request: AddPRCommentRequest) -> Dict[str, Any]:
    """Add inline comment to PR."""
    try:
        prefixed_comment = comment_service.prefix_comment(request.comment)
        reviewer = PRReviewer()
        result = reviewer.add_pr_comment(
            request.pr_url,
            request.file_path,
            request.line_start,
            prefixed_comment,
            request.change_tracking_id
        )
        return result
    except Exception as e:
        logger.exception(f"Error adding PR comment for {request.pr_url}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/set_pr_approval")
async def api_set_pr_approval(request: SetPRApprovalRequest) -> Dict[str, Any]:
    """Set PR approval vote."""
    try:
        reviewer = PRReviewer()
        result = await reviewer.set_pr_approval(request.pr_url, request.vote)
        return result
    except Exception as e:
        logger.exception(f"Error setting PR approval for {request.pr_url}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/get_pr_comments")
async def api_get_pr_comments(request: GetPRCommentsRequest) -> Dict[str, Any]:
    """Get PR comments (optionally including resolved threads)."""
    try:
        reviewer = PRReviewer()
        comments = await reviewer.get_pr_comments(request.pr_url, request.only_bot_comments, request.include_resolved)
        return {"comments": comments}
    except Exception as e:
        logger.exception(f"Error getting PR comments for {request.pr_url}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/reply_to_pr_thread")
async def api_reply_to_pr_thread(request: ReplyToThreadRequest) -> Dict[str, Any]:
    """Reply to PR thread."""
    try:
        prefixed_comment = comment_service.prefix_comment(request.comment)
        reviewer = PRReviewer()
        result = await reviewer.reply_to_pr_thread(
            request.pr_url,
            request.thread_id,
            prefixed_comment,
            request.resolve
        )
        return result
    except Exception as e:
        logger.exception(f"Error replying to PR thread for {request.pr_url}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


class QueryCodebaseRAGRequest(BaseModel):
    query: str
    query_context: str | None = None
    repo_name: str | None = None
    time_budget: int | None = None


class QueryCodebaseCypherRequest(BaseModel):
    query: str
    repo_name: str | None = None


@app.post("/query_codebase_rag")
async def query_codebase_rag(request: QueryCodebaseRAGRequest) -> Dict[str, Any]:
    try:
        logger.info(f"Processing RAG query: '{request.query}' (repo_name: {request.repo_name}, time_budget: {request.time_budget}, has_context: {request.query_context is not None})")
        result = await rag_service.query_codebase(request.query, request.query_context, request.repo_name, request.time_budget)
        return result
    except ValueError as e:
        logger.warning(f"Invalid time_budget in RAG query: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"Error processing RAG query: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query_codebase_cypher")
async def query_codebase_cypher(request: QueryCodebaseCypherRequest) -> Dict[str, Any]:
    """Query the code graph using natural language translated to Cypher."""
    try:
        logger.info(f"Processing Cypher query: '{request.query}' (repo_name: {request.repo_name})")
        result = await rag_service.query_cypher(request.query, request.repo_name)
        return result
    except Exception as e:
        logger.exception(f"Error processing Cypher query: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HTTP_API_HOST", "0.0.0.0")
    port = int(os.getenv("HTTP_API_PORT", "8080"))

    logger.info(f"Starting HTTP API server on {host}:{port}...")
    uvicorn.run(app, host=host, port=port)
