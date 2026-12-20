"""Runs refactoring commands and compares metrics before and after."""

from codelens.analyzer.metrics import compute_metrics
from codelens.analyzer.smell_detector import SmellDetector
from codelens.parser.parser_factory import ParserFactory
from codelens.refactor.command import CommandHistory


def snapshot(root, config=None, language="python"):
    """Headline metrics plus smell count for a project folder."""
    project = ParserFactory.create(language).parse_project(root)
    numbers = compute_metrics(project).summary()
    numbers["smells"] = len(SmellDetector(config=config).detect(project))
    return numbers


class Refactorer:
    """Invoker of the Command pattern: executes, records, undoes."""

    def __init__(self, root, config=None):
        self.root = root
        self.config = config
        self.history = CommandHistory(root)

    def apply(self, command):
        """Execute a command and return (changed_files, before, after)."""
        before = snapshot(self.root, self.config)
        changed = command.execute()
        self.history.push(command)
        after = snapshot(self.root, self.config)
        return changed, before, after

    def undo(self):
        """Undo the last refactoring. Returns its description."""
        return self.history.undo_last()


def comparison_table(before, after):
    """Text table of before/after numbers."""
    rows = [f"{'Metric':<16}{'Before':>10}{'After':>10}{'Change':>10}"]
    for key in before:
        change = round(after[key] - before[key], 2)
        rows.append(f"{key:<16}{before[key]:>10}{after[key]:>10}{change:>+10}")
    return "\n".join(rows)
