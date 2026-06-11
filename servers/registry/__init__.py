"""Unified tool registry — protocol-agnostic tool definitions."""

from .errors import DEFAULT_ERROR_MAPPINGS, get_http_status_for_exception
from .tools import build_tools
from .types import ErrorMapping, ServiceContainer, ToolDef

__all__ = [
    "DEFAULT_ERROR_MAPPINGS",
    "ErrorMapping",
    "ServiceContainer",
    "ToolDef",
    "build_tools",
    "get_http_status_for_exception",
]
