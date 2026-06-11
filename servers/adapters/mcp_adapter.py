"""MCP adapter — registers ToolDef entries on a FastMCP instance."""

import inspect
import json
import logging
from typing import Any, List

from mcp.server.fastmcp import FastMCP

from servers.registry.types import ToolDef

logger = logging.getLogger(__name__)


def register_mcp_tools(mcp: FastMCP, tools: List[ToolDef]) -> None:
    """Register every non-excluded ToolDef as an MCP tool.

    For each tool the adapter creates an async wrapper whose
    ``inspect.signature`` exactly mirrors the Pydantic model fields so
    that FastMCP generates the same JSON schema as before.
    """
    for tool_def in tools:
        if tool_def.mcp_exclude:
            continue
        _register_one(mcp, tool_def)
        logger.debug("Registered MCP tool: %s", tool_def.name)


def _register_one(mcp: FastMCP, tool_def: ToolDef) -> None:
    """Create and register a single MCP tool wrapper."""

    td = tool_def

    # Build an inspect.Parameter list from the Pydantic model fields so that
    # FastMCP's introspection sees the exact same signature as the old
    # hand-written @mcp.tool() functions.
    params: list[inspect.Parameter] = []
    for field_name, field_info in td.params_model.model_fields.items():
        annotation = field_info.annotation
        default = (
            field_info.default
            if field_info.default is not None or not field_info.is_required()
            else inspect.Parameter.empty
        )
        params.append(
            inspect.Parameter(
                field_name,
                kind=inspect.Parameter.POSITIONAL_OR_KEYWORD,
                default=default,
                annotation=annotation,
            )
        )

    async def _wrapper(**kwargs: Any) -> Any:
        model = td.params_model(**kwargs)
        result = await td.handler(model)
        if td.serialize_json and isinstance(result, (dict, list)):
            return json.dumps(result, indent=2)
        return result

    # Patch the wrapper so FastMCP sees the right name, docstring, and sig.
    _wrapper.__name__ = td.name
    _wrapper.__qualname__ = td.name
    _wrapper.__doc__ = td.description
    _wrapper.__signature__ = inspect.Signature(parameters=params)  # type: ignore[attr-defined]

    mcp.tool()(_wrapper)
