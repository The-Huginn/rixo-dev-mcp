"""Unified error mapping for the tool registry."""

from common import AzureDevOpsError

from .types import ErrorMapping

# Ordered list: first match wins in adapters.
DEFAULT_ERROR_MAPPINGS: list[ErrorMapping] = [
    ErrorMapping(exception_type=ValueError, http_status=400),
    ErrorMapping(exception_type=FileNotFoundError, http_status=404),
    ErrorMapping(exception_type=RuntimeError, http_status=403),
    ErrorMapping(exception_type=AzureDevOpsError, http_status=502),
    ErrorMapping(exception_type=Exception, http_status=500),
]


def get_http_status_for_exception(
    exc: BaseException,
    tool_errors: list[ErrorMapping] | None = None,
) -> int:
    """Return the HTTP status code for a given exception.

    Checks tool-specific mappings first, then falls back to defaults.
    """
    mappings = (tool_errors or []) + DEFAULT_ERROR_MAPPINGS
    for mapping in mappings:
        if isinstance(exc, mapping.exception_type):
            return mapping.http_status
    return 500
