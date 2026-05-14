"""Service for loading and managing RIXO project rules."""

import tempfile
from pathlib import Path
from typing import Any, Dict, Optional, Union

from tools.rules import RuleMerger


class RulesService:
    """Service for loading RIXO project rules."""

    def __init__(self, rules_dir: Optional[Union[str, Path]] = None) -> None:
        if rules_dir is None:
            # Default to ./rules in the project root
            project_root = Path(__file__).parent.parent
            rules_dir = project_root / "rules"

        self.rules_dir: Path = Path(rules_dir)
        self.merger: RuleMerger = RuleMerger(self.rules_dir)

    def load_rules(self, agent_type: str, framework: str = "spring") -> str:
        if agent_type == "all":
            # Merge all rules
            with tempfile.TemporaryDirectory() as temp_dir:
                output_file = self.merger.merge_all_rules(
                    framework=framework,
                    output_file=Path(temp_dir) / "merged_rules.md"
                )
                return Path(output_file).read_text()

        # Validate agent type
        valid_agents = ["planner", "coder", "reviewer", "test-writer"]
        if agent_type not in valid_agents:
            raise ValueError(
                f"Invalid agent_type: {agent_type}. "
                f"Must be one of: {', '.join(valid_agents)} or 'all'"
            )

        # Merge agent-specific rules
        with tempfile.TemporaryDirectory() as temp_dir:
            output_file = self.merger.merge_agent_rules(
                agent_type=agent_type,
                framework=framework,
                output_dir=temp_dir
            )
            return output_file.read_text()

    def get_rule_group(self, group: str, framework: str = "spring") -> Dict[str, str]:
        return self.merger.get_rule_group(group, framework)
