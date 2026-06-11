"""HTTP adapter — mounts ToolDef entries as FastAPI routes."""

import logging
from typing import Any, Dict, List

from fastapi import FastAPI, HTTPException

from servers.registry.errors import get_http_status_for_exception
from servers.registry.types import ToolDef

logger = logging.getLogger(__name__)


def mount_http_tools(app: FastAPI, tools: List[ToolDef]) -> None:
    """Mount every non-excluded ToolDef as a FastAPI POST route.

    The adapter preserves the original HTTP paths, request models, and
    status codes exactly as the pre-refactor implementation.
    """
    for tool_def in tools:
        if tool_def.http_exclude:
            continue
        _mount_one(app, tool_def)
        logger.debug("Mounted HTTP route: %s %s", tool_def.http_method, tool_def.http_path)


def _mount_one(app: FastAPI, tool_def: ToolDef) -> None:
    """Create and mount a single HTTP route."""

    td = tool_def

    async def _endpoint(request: td.params_model) -> Any:  # type: ignore[valid-type]
        try:
            result = await td.handler(request)
            if td.http_response_wrapper is not None:
                return td.http_response_wrapper(result)
            return result
        except Exception as exc:
            status = get_http_status_for_exception(exc, td.errors)
            if status >= 500:
                logger.exception("Error in %s: %s", td.name, exc)
            else:
                logger.warning("Client error in %s: %s", td.name, exc)
            raise HTTPException(status_code=status, detail=str(exc))

    _endpoint.__name__ = f"api_{td.name}"
    _endpoint.__qualname__ = f"api_{td.name}"
    _endpoint.__doc__ = td.description

    app.add_api_route(
        td.http_path,
        _endpoint,
        methods=[td.http_method],
    )
