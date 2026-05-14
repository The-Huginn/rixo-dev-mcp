"""
Rule file merging for RIXO development guidelines.
Python replacement for merge_rules.sh and merge_all_rules.sh functionality.
"""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union

from common import FileUtils, LoggerMixin, setup_logging


class RuleMerger(LoggerMixin):
    """Rule file merger for RIXO development guidelines."""

    def __init__(self, rules_base_dir: Optional[Union[str, Path]] = None):
        """
        Initialize RuleMerger.

        Args:
            rules_base_dir: Base directory for rules (default: ./rules in project root)
        """
        if rules_base_dir:
            self.rules_dir = Path(rules_base_dir)
        else:
            # Default to ./rules in the project root
            project_root = Path(__file__).parent.parent.parent
            self.rules_dir = project_root / "rules"

    def merge_agent_rules(
        self,
        agent_type: str,
        framework: str = "spring",
        output_dir: Optional[Union[str, Path]] = None
    ) -> Path:
        """
        Merge rules for specific agent type using group-based structure.

        Args:
            agent_type: Agent type (planner, coder, reviewer, test-writer)
            framework: Framework name (default: spring)
            output_dir: Output directory (default: current directory)

        Returns:
            Path to generated file

        Raises:
            FileNotFoundError: If directories don't exist
            ValueError: If agent type is invalid
        """
        # Define rule groups for each agent type
        agent_groups = {
            "planner": ["core", "architecture", "style"],
            # Coder also gets testing rules to understand test structure when debugging
            "coder": ["core", "architecture", "style", "implementation", "coder", "testing", "sql", "security"],
            # Reviewer gets both review guidance and specific enforcement rules
            "reviewer": ["core", "architecture", "style", "review", "reviewer", "security"],
            "test-writer": ["core", "architecture", "style", "testing"]
        }

        if agent_type not in agent_groups:
            raise ValueError(
                f"Invalid agent_type: {agent_type}. "
                f"Must be one of: {', '.join(agent_groups.keys())}"
            )

        if output_dir is None:
            output_dir = Path.cwd()
        else:
            output_dir = Path(output_dir)

        framework_dir = self.rules_dir / framework

        # Validate framework directory
        if not framework_dir.exists():
            raise FileNotFoundError(f"Framework directory not found: {framework_dir}")

        # Ensure output directory exists
        FileUtils.ensure_dir(output_dir)

        output_file = output_dir / f"CLAUDE_{framework}_{agent_type}.md"

        # Create header
        groups_list = ", ".join(agent_groups[agent_type])
        content_lines = [
            f"# Claude Rules for {framework} {agent_type}",
            "",
            f"This file contains consolidated rules for the {agent_type} agent in {framework} projects.",
            f"Rule groups: {groups_list}",
            "",
            f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Agent: {agent_type}",
            f"Framework: {framework}",
            "",
            "---"
        ]

        total_count = 0
        group_stats = {}

        # Process each rule group
        for group in agent_groups[agent_type]:
            group_dir = framework_dir / group

            if not group_dir.exists():
                self.log_warning(f"Group directory not found: {group_dir}")
                continue

            self.log_info(f"Processing {group} rules...")
            group_count = self._append_files_from_dir(
                group_dir,
                f"{group.title()} Rules",
                content_lines
            )
            group_stats[group] = group_count
            total_count += group_count

        # Add footer
        content_lines.extend([
            "",
            "# End of Merged Rules",
            "",
            f"Total files merged: {total_count}"
        ])

        # Write output file
        content = "\n".join(content_lines)
        FileUtils.safe_write_file(output_file, content)

        # Log statistics
        self.log_success(f"Merged rules saved to: {output_file}")
        self.log_info("📊 Statistics:")
        for group, count in group_stats.items():
            self.log_info(f"  - {group} rules: {count} files")
        self.log_info(f"  - Total files merged: {total_count}")

        file_size = FileUtils.get_file_size(output_file)
        self.log_info(f"  - Output size: {file_size} bytes")

        return output_file

    def merge_all_rules(
        self,
        framework: str = "spring",
        output_file: Optional[Union[str, Path]] = None
    ) -> str:
        """
        Merge ALL rules into a single file (for complete RIXO rules).

        Args:
            framework: Framework name (default: spring)
            output_file: Output file path (default: CLAUDE_spring_RIXO.md)

        Returns:
            Content of merged rules

        Raises:
            FileNotFoundError: If framework directory doesn't exist
        """
        framework_dir = self.rules_dir / framework

        if not framework_dir.exists():
            raise FileNotFoundError(f"Framework directory not found: {framework_dir}")

        if output_file is None:
            output_path = Path.cwd() / f"CLAUDE_{framework}_RIXO.md"
        else:
            output_path = Path(output_file)

        # Create header
        content_lines = [
            f"# RIXO Complete Rules for {framework.title()}",
            "",
            f"This file contains ALL consolidated rules for {framework.title()} projects.",
            "",
            "---"
        ]

        # Track processed files to avoid duplicates from symlinks
        processed_files: Set[Path] = set()

        # Find all .md files (including symlinks)
        md_files = FileUtils.find_files(framework_dir, "*.md", recursive=True)

        for file_path in md_files:
            # Resolve symlinks to avoid duplicates
            real_path = FileUtils.resolve_symlinks(file_path)

            if real_path not in processed_files:
                processed_files.add(real_path)

                # Get relative path for display
                try:
                    relative_path = file_path.relative_to(framework_dir)
                except ValueError:
                    relative_path = file_path.name

                # Add file content
                try:
                    content = FileUtils.safe_read_file(file_path)
                    content_lines.extend([
                        "",
                        f"## From: {relative_path}",
                        "",
                        content,
                        "",
                        "---"
                    ])
                except Exception as e:
                    self.log_warning(f"Failed to read file {file_path}: {e}")

        # Add footer
        content_lines.extend([
            "",
            "# End of RIXO Complete Rules"
        ])

        # Generate content
        full_content = "\n".join(content_lines)

        # Write temporary file (if output_file specified) or return content
        if output_file:
            FileUtils.safe_write_file(output_path, full_content)
            self.log_success(f"Complete rules saved to: {output_path}")

            # Return content for backward compatibility
            return full_content
        else:
            # Return content directly (matches shell script behavior)
            return full_content

    def get_rule_group(
        self,
        group: str,
        framework: str = "spring"
    ) -> Dict[str, str]:
        """
        Retrieve content from a specific rule group directory (not merged).

        Args:
            group: Rule group name (e.g., "core", "architecture", "style", "implementation", etc.)
            framework: Framework name (default: spring)

        Returns:
            Dictionary with filenames as keys and content as values

        Raises:
            FileNotFoundError: If group directory doesn't exist
        """
        framework_dir = self.rules_dir / framework
        group_dir = framework_dir / group

        if not framework_dir.exists():
            raise FileNotFoundError(f"Framework directory not found: {framework_dir}")

        if not group_dir.exists():
            available_groups = [d.name for d in framework_dir.iterdir() if d.is_dir()]
            raise FileNotFoundError(
                f"Rule group directory not found: {group_dir}\n"
                f"Available groups in {framework}: {', '.join(available_groups)}"
            )

        # Find all markdown files in the group directory
        md_files = FileUtils.find_files(group_dir, "*.md", recursive=False, file_type="file")

        files_dict = {}
        for file_path in sorted(md_files):
            try:
                content = FileUtils.safe_read_file(file_path)
                files_dict[file_path.name] = content
            except Exception as e:
                self.log_warning(f"Failed to read file {file_path}: {e}")

        return files_dict

    def _validate_directories(self, framework_dir: Path, agent_dir: Path) -> None:
        """
        Validate that required directories exist.

        Args:
            framework_dir: Framework directory path
            agent_dir: Agent directory path

        Raises:
            FileNotFoundError: If directories don't exist
        """
        if not self.rules_dir.exists():
            raise FileNotFoundError(f"Rules directory not found at {self.rules_dir}")

        if not framework_dir.exists():
            available = [d.name for d in self.rules_dir.iterdir() if d.is_dir()]
            raise FileNotFoundError(
                f"Framework directory not found: {framework_dir}\n"
                f"Available frameworks: {', '.join(available)}"
            )

        if not agent_dir.exists():
            available = [d.name for d in framework_dir.iterdir() if d.is_dir()]
            raise FileNotFoundError(
                f"Agent directory not found: {agent_dir}\n"
                f"Available agents in {framework_dir.name}: {', '.join(available)}"
            )

    def _append_files_from_dir(
        self,
        directory: Path,
        section_name: str,
        content_lines: List[str]
    ) -> int:
        """
        Append files from directory to content.

        Args:
            directory: Directory to read files from
            section_name: Section header name
            content_lines: List to append content to

        Returns:
            Number of files processed
        """
        if not directory.exists():
            return 0

        # Find markdown files
        md_files = FileUtils.find_files(directory, "*.md", recursive=False, file_type="file")

        if not md_files:
            return 0

        # Add section header
        content_lines.extend([
            "",
            f"# {section_name}",
            ""
        ])

        file_count = 0
        for file_path in sorted(md_files):
            try:
                content = FileUtils.safe_read_file(file_path)
                content_lines.extend([
                    "",
                    f"## From: {file_path.name}",
                    "",
                    content,
                    "",
                    "---"
                ])
                file_count += 1
            except Exception as e:
                self.log_warning(f"Failed to read file {file_path}: {e}")

        return file_count


def merge_rules_cli() -> None:
    """CLI entry point for merge_rules functionality."""
    parser = argparse.ArgumentParser(
        description="Merge rule files for specific agents",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s coder                # Merge rules for coder (spring framework, current dir)
  %(prog)s planner spring        # Merge rules for planner (spring framework)
  %(prog)s reviewer spring /tmp/ # Merge rules for reviewer to /tmp/

Available agent types: planner, coder, reviewer, test-writer
Available frameworks: spring
        """
    )

    parser.add_argument("agent_type", help="Agent type (planner, coder, reviewer, test-writer)")
    parser.add_argument("framework", nargs="?", default="spring", help="Framework (default: spring)")
    parser.add_argument("output_dir", nargs="?", default=".", help="Output directory (default: current)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")

    args = parser.parse_args()

    # Setup logging
    log_level = "DEBUG" if args.verbose else "INFO"
    setup_logging(log_level)
    logger = logging.getLogger(__name__)

    try:
        merger = RuleMerger()
        output_file = merger.merge_agent_rules(
            args.agent_type,
            args.framework,
            args.output_dir
        )
        logger.info(f"Rules merged successfully: {output_file}")

    except Exception as e:
        logger.error(f"ERROR: {e}")
        sys.exit(1)


def merge_all_rules_cli() -> None:
    """CLI entry point for merge_all_rules functionality."""
    # Setup logging (no arguments for this simple script)
    setup_logging("INFO")
    logger = logging.getLogger(__name__)

    try:
        merger = RuleMerger()
        content = merger.merge_all_rules()

        # Print content to stdout (matches shell script behavior)
        print(content)

    except Exception as e:
        logger.error(f"ERROR: {e}")
        sys.exit(1)


if __name__ == "__main__":
    # Default to merge_rules behavior if called directly
    merge_rules_cli()