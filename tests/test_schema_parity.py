"""Tests that prove MCP and HTTP schemas match the pre-refactor snapshots."""

import json
from typing import Any, Dict

import pytest


class TestMCPSchemaParity:
    """Assert MCP tool list (names + input schemas) matches pre-refactor snapshot."""

    def test_mcp_tool_names_match(self, mcp_tools_snapshot: Dict[str, Any]) -> None:
        from servers.mcp_server import mcp

        current_tools = {t.name for t in mcp._tool_manager.list_tools()}
        expected_tools = set(mcp_tools_snapshot.keys())
        assert current_tools == expected_tools

    def test_mcp_tool_schemas_match(self, mcp_tools_snapshot: Dict[str, Any]) -> None:
        from servers.mcp_server import mcp

        for tool in mcp._tool_manager.list_tools():
            expected = mcp_tools_snapshot[tool.name]
            actual = {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            }
            assert actual == expected, (
                f"Schema mismatch for MCP tool '{tool.name}':\n"
                f"Expected: {json.dumps(expected, indent=2)}\n"
                f"Actual:   {json.dumps(actual, indent=2)}"
            )


class TestHTTPSchemaParity:
    """Assert HTTP routes (paths, methods, request/response models) match pre-refactor."""

    def test_http_paths_match(self, openapi_snapshot: Dict[str, Any]) -> None:
        from servers.http_server import app

        current_schema = app.openapi()
        current_paths = set(current_schema["paths"].keys())
        expected_paths = set(openapi_snapshot["paths"].keys())
        assert current_paths == expected_paths

    def test_http_request_schemas_match(self, openapi_snapshot: Dict[str, Any]) -> None:
        """Verify request body schemas have same fields, types, and required flags."""
        from servers.http_server import app

        current_schema = app.openapi()
        old_schemas = openapi_snapshot.get("components", {}).get("schemas", {})
        new_schemas = current_schema.get("components", {}).get("schemas", {})

        # Map old model names to new (renamed during refactor)
        name_map = {
            "LoadRulesRequest": "LoadRulesParams",
            "GetRuleGroupRequest": "GetRuleGroupHTTPParams",
            "GetPRDetailsRequest": "GetPRDetailsParams",
            "GetPRFileRequest": "GetPRFileDiffParams",
            "GetPRFileIterationRequest": "GetPRFileDiffAtIterationParams",
            "AddPRCommentRequest": "AddPRCommentParams",
            "SetPRApprovalRequest": "SetPRApprovalParams",
            "GetPRCommentsRequest": "GetPRCommentsHTTPParams",
            "ReplyToThreadRequest": "ReplyToThreadParams",
            "QueryCodebaseRAGRequest": "QueryCodebaseRAGHTTPParams",
            "QueryCodebaseCypherRequest": "QueryCodebaseCypherParams",
        }

        for old_name, new_name in name_map.items():
            old = old_schemas.get(old_name, {})
            new = new_schemas.get(new_name, {})

            old_props = old.get("properties", {})
            new_props = new.get("properties", {})
            assert old_props == new_props, (
                f"Properties mismatch for {old_name} -> {new_name}:\n"
                f"Old: {json.dumps(old_props, indent=2)}\n"
                f"New: {json.dumps(new_props, indent=2)}"
            )

            old_req = set(old.get("required", []))
            new_req = set(new.get("required", []))
            assert old_req == new_req, (
                f"Required mismatch for {old_name} -> {new_name}: {old_req} != {new_req}"
            )

    def test_http_methods_match(self, openapi_snapshot: Dict[str, Any]) -> None:
        """Every route uses the same HTTP method as before."""
        from servers.http_server import app

        current_schema = app.openapi()
        for path, methods in openapi_snapshot["paths"].items():
            current_methods = set(current_schema["paths"][path].keys())
            expected_methods = set(methods.keys())
            assert current_methods == expected_methods, (
                f"Method mismatch at {path}: {current_methods} != {expected_methods}"
            )
