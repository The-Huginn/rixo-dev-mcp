#!/usr/bin/env python
"""HTTP (FastAPI) server — thin wrapper that mounts tools from the shared registry."""

import logging
import os
from typing import Dict

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from common import setup_logging
from servers.registry import ServiceContainer, build_tools
from servers.adapters import mount_http_tools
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
    if not isinstance(exc, HTTPException):
        logger.exception(f"Unhandled exception on {request.method} {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error", "error": str(exc)}
    )


# Health check
@app.get("/health")
async def health() -> Dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy", "service": "rixo-dev-mcp"}


# Shared service container
container = ServiceContainer(
    rules_service=RulesService(),
    comment_service=CommentService(),
    rag_service=RAGService(),
    pr_reviewer_factory=PRReviewer,
)

# Mount all tools from the registry
mount_http_tools(app, build_tools(container))


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HTTP_API_HOST", "0.0.0.0")
    port = int(os.getenv("HTTP_API_PORT", "8080"))

    logger.info(f"Starting HTTP API server on {host}:{port}...")
    uvicorn.run(app, host=host, port=port)
