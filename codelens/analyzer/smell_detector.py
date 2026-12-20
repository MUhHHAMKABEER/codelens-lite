"""Runs a set of SmellRule strategies over a project."""

import copy
import json
from pathlib import Path

from codelens.analyzer.rules import ALL_RULES

DEFAULT_CONFIG = {
    "long_method": {"max_lines": 30, "max_complexity": 10},
    "god_class": {"max_methods": 15, "max_loc": 400},
    "high_coupling": {"max_imports": 8},
    "duplicate_code": {"min_lines": 5},
}


def load_config(path=None, overrides=None):
    """Merge defaults, an optional JSON config file and CLI overrides.

    ``overrides`` looks like {"long_method": {"max_lines": 50}}.
    """
    config = copy.deepcopy(DEFAULT_CONFIG)
    sections = []
    if path and Path(path).exists():
        sections.append(json.loads(Path(path).read_text(encoding="utf-8") or "{}"))
    sections.append(overrides or {})
    for section in sections:
        for key, values in section.items():
            if isinstance(values, dict):
                config.setdefault(key, {}).update(
                    {name: value for name, value in values.items() if value is not None}
                )
            else:
                config[key] = values
    return config


class SmellDetector:
    """Context of the Strategy pattern: holds rules and runs them."""

    def __init__(self, rules=None, config=None):
        self.rules = list(rules) if rules is not None else [rule() for rule in ALL_RULES]
        self.config = config or copy.deepcopy(DEFAULT_CONFIG)

    def add_rule(self, rule):
        """Plug in another rule at run time."""
        self.rules.append(rule)

    def detect(self, project):
        """Return all smells, grouped in rule order."""
        smells = []
        for rule in self.rules:
            smells.extend(rule.check(project, self.config))
        return smells
