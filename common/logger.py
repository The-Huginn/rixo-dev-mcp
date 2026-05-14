"""
Centralized logging utilities for RIXO tools.
Provides consistent logging across all Python modules.
"""

import logging
import sys
from pathlib import Path
from typing import Any, Optional


class ColorFormatter(logging.Formatter):
    """Custom formatter with colors for different log levels."""

    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',    # Cyan
        'INFO': '\033[34m',     # Blue
        'WARNING': '\033[33m',  # Yellow
        'ERROR': '\033[31m',    # Red
        'CRITICAL': '\033[35m', # Magenta
        'SUCCESS': '\033[32m',  # Green
        'RESET': '\033[0m'      # Reset
    }

    def format(self, record: logging.LogRecord) -> str:
        """Format log record with colors."""
        # Add color to levelname
        color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
        reset = self.COLORS['RESET']
        record.levelname = f"{color}[{record.levelname}]{reset}"

        return super().format(record)


def setup_logging(level: str = "INFO", use_colors: bool = True) -> None:
    """
    Set up logging configuration for RIXO tools.

    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        use_colors: Whether to use colored output (default: True)
    """
    log_level = getattr(logging, level.upper(), logging.INFO)

    # Create formatter
    if use_colors and sys.stderr.isatty():
        formatter = ColorFormatter(
            fmt='%(levelname)s %(message)s',
            datefmt='%H:%M:%S'
        )
    else:
        formatter = logging.Formatter(
            fmt='[%(levelname)s] %(message)s',
            datefmt='%H:%M:%S'
        )

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Add console handler
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    Get a logger instance for the specified module.

    Args:
        name: Logger name (usually __name__)

    Returns:
        Configured logger instance
    """
    if name is None:
        name = __name__

    return logging.getLogger(name)


class LoggerMixin:
    """Mixin class to add logging capability to any class."""

    @property
    def logger(self) -> logging.Logger:
        """Get logger for this class."""
        return get_logger(f"{self.__class__.__module__}.{self.__class__.__name__}")

    def log_info(self, message: str) -> None:
        """Log info message."""
        self.logger.info(message)

    def log_success(self, message: str) -> None:
        """Log success message (custom level)."""
        # Use info level but with SUCCESS prefix
        self.logger.info(f"\033[32m[SUCCESS]\033[0m {message}")

    def log_warning(self, message: str) -> None:
        """Log warning message."""
        self.logger.warning(message)

    def log_debug(self, message: str) -> None:
        """Log debug message."""
        self.logger.debug(message)
    
    def log_error(self, message: str) -> None:
        """Log error message."""
        self.logger.error(message)


# Add custom log level for success messages
def add_success_level() -> None:
    """Add SUCCESS log level between INFO and WARNING."""
    SUCCESS_LEVEL: int = 25
    logging.addLevelName(SUCCESS_LEVEL, "SUCCESS")

    def success(self: logging.Logger, message: str, *args: Any, **kwargs: Any) -> None:
        if self.isEnabledFor(SUCCESS_LEVEL):
            self._log(SUCCESS_LEVEL, message, args, **kwargs)

    logging.Logger.success = success  # type: ignore[attr-defined]


# Initialize success level
add_success_level()