#!/usr/bin/env python
"""MCP server — thin wrapper that registers tools from the shared registry."""

import json
import logging
import os

from mcp.server.fastmcp import FastMCP

from common import setup_logging
from servers.registry import ServiceContainer, build_tools
from servers.adapters import register_mcp_tools
from services import RulesService, CommentService, RAGService
from tools.pr_reviewer import PRReviewer

setup_logging(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

mcp_port = int(os.getenv("MCP_SERVER_PORT", "8000"))
mcp = FastMCP("rixo-dev-mcp", host="0.0.0.0", port=mcp_port)

# Shared service container
container = ServiceContainer(
    rules_service=RulesService(),
    comment_service=CommentService(),
    rag_service=RAGService(),
    pr_reviewer_factory=PRReviewer,
)

# Register all tools from the registry
register_mcp_tools(mcp, build_tools(container))


# Prompt (not a tool — kept here as it has no HTTP equivalent)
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
    thinking_map = {
        1: "",
        2: "think",
        3: "think hard",
        4: "think harder",
        5: "ultrathink"
    }
    thinking = thinking_map.get(complexity_level, "")
    base_prompt = f"Create plan for: {task_description} on task/{task_id}"
    prompt = f"{thinking}. {base_prompt}" if thinking else base_prompt

    config = {
        "subagent_type": "rixo-planner",
        "description": "Plan implementation",
        "prompt": prompt
    }
    return json.dumps(config, indent=2)


def main() -> None:
    """Start the MCP server."""
    port: int = int(os.getenv("MCP_SERVER_PORT", "8001"))
    host: str = os.getenv("MCP_SERVER_HOST", "0.0.0.0")

    logger.info(f"Starting rixo-dev-mcp server on {host}:{port}...")
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
