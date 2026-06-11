#!/usr/bin/env python
"""Capture MCP tool list and OpenAPI schema before refactor."""

import json
import os
import sys

# Ensure project root is on sys.path
sys.path.insert(0, os.path.dirname(__file__))


def capture_mcp_tools() -> dict:
    """Extract MCP tool definitions from the FastMCP instance."""
    from servers.mcp_server import mcp

    tools_snapshot: dict = {}
    for tool in mcp._tool_manager.list_tools():
        tools_snapshot[tool.name] = {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters,
        }
    return tools_snapshot


def capture_openapi_schema() -> dict:
    """Extract OpenAPI schema from the FastAPI app."""
    from servers.http_server import app

    return app.openapi()


if __name__ == "__main__":
    mcp_snapshot = capture_mcp_tools()
    openapi_snapshot = capture_openapi_schema()

    os.makedirs("tests/snapshots", exist_ok=True)

    with open("tests/snapshots/mcp_tools_before.json", "w") as f:
        json.dump(mcp_snapshot, f, indent=2, sort_keys=True)
    print(f"Captured {len(mcp_snapshot)} MCP tools -> tests/snapshots/mcp_tools_before.json")

    with open("tests/snapshots/openapi_before.json", "w") as f:
        json.dump(openapi_snapshot, f, indent=2, sort_keys=True)
    print(f"Captured OpenAPI schema -> tests/snapshots/openapi_before.json")
