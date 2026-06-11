"""Core types for the unified tool registry."""

from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional, Type

from pydantic import BaseModel


@dataclass(frozen=True)
class ErrorMapping:
    """Maps an exception type to an HTTP status code."""
    exception_type: Type[BaseException]
    http_status: int


@dataclass(frozen=True)
class ToolDef:
    """Protocol-agnostic tool definition.

    Each tool is declared once with all the information both servers need
    to generate their protocol-specific bindings.

    Attributes:
        name: Tool name (used as MCP tool name and HTTP route suffix).
        description: Docstring exposed to MCP clients.
        params_model: Pydantic model for input parameters.
        handler: Async callable that takes a params_model instance.
        http_path: Full HTTP path (e.g. "/api/load_rules").
        http_method: HTTP method (default POST).
        errors: Tool-specific error mappings (checked before global defaults).
        serialize_json: If True, MCP adapter wraps dict results via json.dumps.
        mcp_exclude: If True, skip registering on the MCP server.
        http_exclude: If True, skip mounting on the HTTP server.
        http_response_wrapper: Optional callable to transform the handler result
            before returning it from the HTTP endpoint.
    """
    name: str
    description: str
    params_model: Type[BaseModel]
    handler: Callable[..., Awaitable[Any]]
    http_path: str
    http_method: str = "POST"
    errors: List[ErrorMapping] = field(default_factory=list)
    serialize_json: bool = False
    mcp_exclude: bool = False
    http_exclude: bool = False
    http_response_wrapper: Optional[Callable[[Any], Any]] = None


@dataclass
class ServiceContainer:
    """Holds shared service instances so both servers use the same objects."""
    rules_service: Any = None
    comment_service: Any = None
    rag_service: Any = None
    pr_reviewer_factory: Optional[Callable[[], Any]] = None
