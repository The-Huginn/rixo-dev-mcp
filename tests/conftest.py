"""Shared fixtures for the test suite."""

import json
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import AsyncMock, MagicMock

import pytest

from servers.registry import ServiceContainer, build_tools
from services import CommentService

SNAPSHOTS_DIR = Path(__file__).parent / "snapshots"


@pytest.fixture()
def mock_rules_service() -> MagicMock:
    svc = MagicMock()
    svc.load_rules.return_value = "# Mock rules content"
    svc.get_rule_group.return_value = {
        "group": "core",
        "framework": "spring",
        "files": [{"name": "01-principles.md", "content": "# Principles"}],
    }
    return svc


@pytest.fixture()
def mock_comment_service() -> CommentService:
    return CommentService()


@pytest.fixture()
def mock_rag_service() -> MagicMock:
    svc = MagicMock()
    svc.query_codebase = AsyncMock(return_value={"answer": "mock answer"})
    svc.query_cypher = AsyncMock(
        return_value={"cypher_query": "MATCH (n) RETURN n", "results": [], "count": 0, "success": True}
    )
    return svc


@pytest.fixture()
def mock_pr_reviewer() -> MagicMock:
    reviewer = MagicMock()
    reviewer.get_pr_details.return_value = {
        "title": "Test PR",
        "status": "active",
        "description": "desc",
    }
    reviewer.get_pr_diff.return_value = "--- a/file\n+++ b/file\n@@ -1 +1 @@"
    reviewer.get_pr_files.return_value = json.dumps(
        {"total_files": 1, "files": [{"path": "/src/Main.java", "changeType": "edit"}]}
    )
    reviewer.get_pr_file_diff.return_value = json.dumps(
        {"path": "/src/Main.java", "diff": "--- a\n+++ b"}
    )
    reviewer.get_pr_file_diff_at_iteration.return_value = json.dumps(
        {"path": "/src/Main.java", "diff": "--- a\n+++ b", "iteration": 1}
    )
    reviewer.add_pr_comment.return_value = {
        "thread_id": 123,
        "file_path": "/src/Main.java",
        "line": 10,
    }
    reviewer.set_pr_approval = AsyncMock(
        return_value={"vote": "approve", "reviewer": "bot", "pr_id": 1}
    )
    reviewer.get_pr_comments = AsyncMock(
        return_value=[{"id": 1, "content": "comment", "status": "active"}]
    )
    reviewer.reply_to_pr_thread = AsyncMock(
        return_value={"thread_id": 1, "comment_id": 2, "status": "active"}
    )
    return reviewer


@pytest.fixture()
def service_container(
    mock_rules_service: MagicMock,
    mock_comment_service: CommentService,
    mock_rag_service: MagicMock,
    mock_pr_reviewer: MagicMock,
) -> ServiceContainer:
    return ServiceContainer(
        rules_service=mock_rules_service,
        comment_service=mock_comment_service,
        rag_service=mock_rag_service,
        pr_reviewer_factory=lambda: mock_pr_reviewer,
    )


@pytest.fixture()
def mcp_tools_snapshot() -> Dict[str, Any]:
    with open(SNAPSHOTS_DIR / "mcp_tools_before.json") as f:
        return json.load(f)


@pytest.fixture()
def openapi_snapshot() -> Dict[str, Any]:
    with open(SNAPSHOTS_DIR / "openapi_before.json") as f:
        return json.load(f)
