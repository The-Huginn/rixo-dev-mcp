"""Protocol adapters — wire ToolDefs onto FastMCP / FastAPI instances."""

from .http_adapter import mount_http_tools
from .mcp_adapter import register_mcp_tools

__all__ = [
    "mount_http_tools",
    "register_mcp_tools",
]
