"""End-to-end tests exercising tools through both adapters with mocked services.

Covers:
- Rules tools (load_rules, get_rule_group) via MCP and HTTP
- PR review tool (get_pr_details) via MCP and HTTP
- Error paths for both adapters
"""

import json
from typing import Any, Dict
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from servers.adapters import mount_http_tools, register_mcp_tools
from servers.registry import ServiceContainer, build_tools


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_mcp(container: ServiceContainer) -> FastMCP:
    mcp = FastMCP("test-mcp", host="127.0.0.1", port=0)
    register_mcp_tools(mcp, build_tools(container))
    return mcp


def _make_http_client(container: ServiceContainer) -> TestClient:
    app = FastAPI()
    mount_http_tools(app, build_tools(container))
    return TestClient(app)


async def _call_mcp_tool(mcp: FastMCP, name: str, kwargs: Dict[str, Any]) -> Any:
    """Invoke an MCP tool handler directly (bypasses transport)."""
    for tool in mcp._tool_manager.list_tools():
        if tool.name == name:
            return await tool.run(kwargs)
    raise ValueError(f"Tool {name!r} not found")


# ---------------------------------------------------------------------------
# Rules tools
# ---------------------------------------------------------------------------


class TestLoadRules:
    """Exercise load_rules through both adapters."""

    @pytest.mark.asyncio
    async def test_mcp_load_rules(self, service_container: ServiceContainer) -> None:
        mcp = _make_mcp(service_container)
        result = await _call_mcp_tool(mcp, "load_rules", {"agent_type": "coder"})
        assert "Mock rules content" in str(result)

    def test_http_load_rules(self, service_container: ServiceContainer) -> None:
        client = _make_http_client(service_container)
        resp = client.post("/api/load_rules", json={"agent_type": "coder"})
        assert resp.status_code == 200
        body = resp.json()
        assert "rules" in body
        assert "Mock rules content" in body["rules"]

    @pytest.mark.asyncio
    async def test_mcp_load_rules_error(
        self, service_container: ServiceContainer, mock_rules_service: MagicMock
    ) -> None:
        mock_rules_service.load_rules.side_effect = ValueError("Invalid agent_type: bad")
        mcp = _make_mcp(service_container)
        with pytest.raises(ToolError, match="Invalid agent_type"):
            await _call_mcp_tool(mcp, "load_rules", {"agent_type": "bad"})

    def test_http_load_rules_error(
        self, service_container: ServiceContainer, mock_rules_service: MagicMock
    ) -> None:
        mock_rules_service.load_rules.side_effect = ValueError("Invalid agent_type: bad")
        client = _make_http_client(service_container)
        resp = client.post("/api/load_rules", json={"agent_type": "bad"})
        assert resp.status_code == 400
        assert "Invalid agent_type" in resp.json()["detail"]


class TestGetRuleGroup:
    """Exercise get_rule_group through both adapters."""

    @pytest.mark.asyncio
    async def test_mcp_get_rule_group(self, service_container: ServiceContainer) -> None:
        mcp = _make_mcp(service_container)
        result = await _call_mcp_tool(mcp, "get_rule_group", {"group": "core"})
        parsed = json.loads(str(result))
        assert parsed["group"] == "core"

    def test_http_get_rule_group(self, service_container: ServiceContainer) -> None:
        client = _make_http_client(service_container)
        resp = client.post("/api/get_rule_group", json={"group": "core"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["group"] == "core"

    @pytest.mark.asyncio
    async def test_mcp_get_rule_group_not_found(
        self, service_container: ServiceContainer, mock_rules_service: MagicMock
    ) -> None:
        mock_rules_service.get_rule_group.side_effect = FileNotFoundError("Group 'x' not found")
        mcp = _make_mcp(service_container)
        with pytest.raises(ToolError, match="not found"):
            await _call_mcp_tool(mcp, "get_rule_group", {"group": "x"})

    def test_http_get_rule_group_not_found(
        self, service_container: ServiceContainer, mock_rules_service: MagicMock
    ) -> None:
        mock_rules_service.get_rule_group.side_effect = FileNotFoundError("Group 'x' not found")
        client = _make_http_client(service_container)
        resp = client.post("/api/get_rule_group", json={"group": "x"})
        assert resp.status_code == 404
        assert "not found" in resp.json()["detail"].lower()


# ---------------------------------------------------------------------------
# PR review tool
# ---------------------------------------------------------------------------


class TestGetPRDetails:
    """Exercise get_pr_details through both adapters."""

    @pytest.mark.asyncio
    async def test_mcp_get_pr_details(self, service_container: ServiceContainer) -> None:
        mcp = _make_mcp(service_container)
        result = await _call_mcp_tool(
            mcp, "get_pr_details", {"pr_url": "https://dev.azure.com/org/proj/_git/repo/pullrequest/1"}
        )
        parsed = json.loads(str(result))
        assert parsed["title"] == "Test PR"

    def test_http_get_pr_details(self, service_container: ServiceContainer) -> None:
        client = _make_http_client(service_container)
        resp = client.post(
            "/api/get_pr_details",
            json={"pr_url": "https://dev.azure.com/org/proj/_git/repo/pullrequest/1"},
        )
        assert resp.status_code == 200
        assert resp.json()["title"] == "Test PR"

    @pytest.mark.asyncio
    async def test_mcp_get_pr_details_error(
        self, service_container: ServiceContainer, mock_pr_reviewer: MagicMock
    ) -> None:
        mock_pr_reviewer.get_pr_details.side_effect = Exception("Azure API failed")
        mcp = _make_mcp(service_container)
        with pytest.raises(ToolError, match="Azure API failed"):
            await _call_mcp_tool(
                mcp, "get_pr_details", {"pr_url": "https://dev.azure.com/bad"}
            )

    def test_http_get_pr_details_error(
        self, service_container: ServiceContainer, mock_pr_reviewer: MagicMock
    ) -> None:
        mock_pr_reviewer.get_pr_details.side_effect = Exception("Azure API failed")
        client = _make_http_client(service_container)
        resp = client.post("/api/get_pr_details", json={"pr_url": "https://dev.azure.com/bad"})
        assert resp.status_code == 500
        assert "Azure API failed" in resp.json()["detail"]


# ---------------------------------------------------------------------------
# Reply to PR thread (tests RuntimeError -> 403 mapping)
# ---------------------------------------------------------------------------


class TestReplyToThread:
    """Exercise reply_to_pr_thread error mapping."""

    def test_http_reply_forbidden(
        self, service_container: ServiceContainer, mock_pr_reviewer: MagicMock
    ) -> None:
        mock_pr_reviewer.reply_to_pr_thread = MagicMock(
            side_effect=RuntimeError("Thread not owned by bot")
        )
        client = _make_http_client(service_container)
        resp = client.post(
            "/api/reply_to_pr_thread",
            json={"pr_url": "https://x", "thread_id": 1, "comment": "hi"},
        )
        assert resp.status_code == 403
        assert "not owned by bot" in resp.json()["detail"].lower()
