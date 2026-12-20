"""Smell rules (Strategy pattern).

Every rule has the same ``check(project, config)`` method, so the
SmellDetector can run any mix of rules without knowing their details.
"""

import hashlib
import re
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass


@dataclass
class Smell:
    """One detected code smell."""

    kind: str
    location: str
    message: str
    value: float
    threshold: float

    def to_dict(self):
        """Plain dict for JSON output."""
        return asdict(self)


class SmellRule(ABC):
    """A single smell-detection strategy."""

    name = "Smell"
    config_key = ""

    @abstractmethod
    def check(self, project, config):
        """Return a list of Smell objects found in the project."""

    def settings(self, config):
        """This rule's section of the configuration."""
        return config.get(self.config_key, {})


class LongMethodRule(SmellRule):
    """Method too long or too complex."""

    name = "Long Method"
    config_key = "long_method"

    def check(self, project, config):
        limits = self.settings(config)
        max_lines, max_cc = limits.get("max_lines", 30), limits.get("max_complexity", 10)
        smells = []
        for module in project.modules:
            owners = [(cls.name + ".", cls.methods) for cls in module.classes]
            owners.append(("", module.functions))
            for prefix, methods in owners:
                for method in methods:
                    where = f"{module.path}:{method.start_line} {prefix}{method.name}"
                    if method.loc > max_lines:
                        smells.append(
                            Smell(
                                self.name,
                                where,
                                f"{method.loc} lines (limit {max_lines})",
                                method.loc,
                                max_lines,
                            )
                        )
                    elif method.complexity > max_cc:
                        smells.append(
                            Smell(
                                self.name,
                                where,
                                f"complexity {method.complexity} (limit {max_cc})",
                                method.complexity,
                                max_cc,
                            )
                        )
        return smells


class GodClassRule(SmellRule):
    """Class with too many methods or lines."""

    name = "God Class"
    config_key = "god_class"

    def check(self, project, config):
        limits = self.settings(config)
        max_methods, max_loc = limits.get("max_methods", 15), limits.get("max_loc", 400)
        smells = []
        for module in project.modules:
            for cls in module.classes:
                where = f"{module.path}:{cls.start_line} {cls.name}"
                if len(cls.methods) > max_methods:
                    smells.append(
                        Smell(
                            self.name,
                            where,
                            f"{len(cls.methods)} methods (limit {max_methods})",
                            len(cls.methods),
                            max_methods,
                        )
                    )
                elif cls.loc > max_loc:
                    smells.append(
                        Smell(
                            self.name, where, f"{cls.loc} lines (limit {max_loc})", cls.loc, max_loc
                        )
                    )
        return smells


class HighCouplingRule(SmellRule):
    """Module that imports too many other modules."""

    name = "High Coupling"
    config_key = "high_coupling"

    def check(self, project, config):
        max_imports = self.settings(config).get("max_imports", 8)
        return [
            Smell(
                self.name,
                module.path,
                f"imports {len(module.imports)} modules (limit {max_imports})",
                len(module.imports),
                max_imports,
            )
            for module in project.modules
            if len(module.imports) > max_imports
        ]


_COMMENT = re.compile(r"\s*#.*$")


def normalized_lines(source):
    """Return (line_number, text) for code lines without blanks or comments."""
    result = []
    for number, line in enumerate(source.splitlines(), start=1):
        text = _COMMENT.sub("", line).strip()
        if text:
            result.append((number, text))
    return result


class DuplicateCodeRule(SmellRule):
    """Identical blocks of N normalized lines in two places."""

    name = "Duplicate Code"
    config_key = "duplicate_code"

    def check(self, project, config):
        size = self.settings(config).get("min_lines", 5)
        windows = {}
        for module in project.modules:
            lines = normalized_lines(module.source)
            for index in range(len(lines) - size + 1):
                block = [text for _, text in lines[index : index + size]]
                if sum(len(text) for text in block) < 60:
                    continue  # too trivial (closing brackets, 'else:', ...)
                key = hashlib.md5("\n".join(block).encode()).hexdigest()
                windows.setdefault(key, []).append((module.path, index, lines[index][0]))
        pairs = set()
        for places in windows.values():
            for first_pos, first in enumerate(places):
                for second in places[first_pos + 1 :]:
                    if first[0] != second[0] or abs(first[1] - second[1]) >= size:
                        pairs.add((first, second))
        return self._merge_runs(pairs, size)

    def _merge_runs(self, pairs, size):
        """Join overlapping windows so one long copy gives one smell."""
        index = {(a[0], a[1], b[0], b[1]): (a, b) for a, b in pairs}
        starts = [key for key in index if (key[0], key[1] - 1, key[2], key[3] - 1) not in index]
        smells = []
        for key in sorted(starts):
            length = size
            while (key[0], key[1] + length - size + 1, key[2], key[3] + length - size + 1) in index:
                length += 1
            first, second = index[key]
            smells.append(
                Smell(
                    self.name,
                    f"{first[0]}:{first[2]}",
                    f"{length} lines duplicated at {second[0]}:{second[2]}",
                    length,
                    size,
                )
            )
        return smells


ALL_RULES = (LongMethodRule, GodClassRule, HighCouplingRule, DuplicateCodeRule)
