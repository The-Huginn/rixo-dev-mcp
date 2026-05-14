"""
File and path utilities for RIXO tools.
Cross-platform file operations and path handling.
"""

import os
import shutil
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Union
from .logger import LoggerMixin


class FileUtils(LoggerMixin):
    """Utility class for file operations."""

    @staticmethod
    def ensure_dir(path: Union[str, Path]) -> Path:
        """
        Ensure directory exists, creating it if necessary.

        Args:
            path: Directory path

        Returns:
            Path object for the directory
        """
        dir_path = Path(path)
        dir_path.mkdir(parents=True, exist_ok=True)
        return dir_path

    @staticmethod
    def safe_read_file(file_path: Union[str, Path], encoding: str = "utf-8") -> str:
        """
        Safely read file content.

        Args:
            file_path: Path to file
            encoding: File encoding

        Returns:
            File content as string

        Raises:
            FileNotFoundError: If file doesn't exist
            IOError: If file can't be read
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        try:
            return path.read_text(encoding=encoding)
        except Exception as e:
            raise IOError(f"Failed to read file {path}: {e}")

    @staticmethod
    def safe_write_file(
        file_path: Union[str, Path],
        content: str,
        encoding: str = "utf-8",
        create_dirs: bool = True
    ) -> None:
        """
        Safely write content to file.

        Args:
            file_path: Path to file
            content: Content to write
            encoding: File encoding
            create_dirs: Whether to create parent directories

        Raises:
            IOError: If file can't be written
        """
        path = Path(file_path)

        if create_dirs:
            path.parent.mkdir(parents=True, exist_ok=True)

        try:
            path.write_text(content, encoding=encoding)
        except Exception as e:
            raise IOError(f"Failed to write file {path}: {e}")

    @staticmethod
    def get_file_size(file_path: Union[str, Path]) -> int:
        """
        Get file size in bytes.

        Args:
            file_path: Path to file

        Returns:
            File size in bytes

        Raises:
            FileNotFoundError: If file doesn't exist
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        return path.stat().st_size

    @staticmethod
    def find_files(
        directory: Union[str, Path],
        pattern: str = "*",
        recursive: bool = True,
        file_type: Optional[str] = None
    ) -> List[Path]:
        """
        Find files matching pattern.

        Args:
            directory: Directory to search
            pattern: Glob pattern to match
            recursive: Whether to search recursively
            file_type: File type filter ('file', 'dir', or None)

        Returns:
            List of matching file paths
        """
        dir_path = Path(directory)
        if not dir_path.exists():
            return []

        if recursive:
            matches = dir_path.rglob(pattern)
        else:
            matches = dir_path.glob(pattern)

        results = []
        for match in matches:
            if file_type == "file" and not match.is_file():
                continue
            elif file_type == "dir" and not match.is_dir():
                continue
            results.append(match)

        return sorted(results)

    @staticmethod
    def resolve_symlinks(file_path: Union[str, Path]) -> Path:
        """
        Resolve symlinks to get real file path.

        Args:
            file_path: Path that may contain symlinks

        Returns:
            Resolved real path
        """
        return Path(file_path).resolve()
