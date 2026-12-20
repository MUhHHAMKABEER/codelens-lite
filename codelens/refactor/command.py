"""Refactorings as commands with execute() and undo() (Command pattern)."""

import json
from abc import ABC, abstractmethod
from pathlib import Path


class RefactorError(Exception):
    """Raised when a refactoring cannot be applied safely."""


class RefactorCommand(ABC):
    """Base command. Saves original file text so undo() can restore it."""

    kind = "refactor"

    def __init__(self):
        self.snapshots = {}  # path -> original text
        self.description = ""

    @abstractmethod
    def _apply(self):
        """Change the files. Call self._write() for every file changed."""

    def execute(self):
        """Apply the refactoring. On any failure, restore all files."""
        try:
            self._apply()
        except Exception:
            self.undo()
            raise
        if not self.snapshots:
            raise RefactorError(f"Nothing to change: {self.description}")
        return sorted(self.snapshots)

    def _write(self, path, new_text):
        """Save the original once, then write the new text."""
        path = str(path)
        if path not in self.snapshots:
            self.snapshots[path] = Path(path).read_text(encoding="utf-8")
        Path(path).write_text(new_text, encoding="utf-8")

    def undo(self):
        """Put every changed file back the way it was."""
        for path, original in self.snapshots.items():
            Path(path).write_text(original, encoding="utf-8")

    def to_record(self):
        """Data needed to undo this command later, from another run."""
        return {"kind": self.kind, "description": self.description, "snapshots": self.snapshots}

    @classmethod
    def from_record(cls, record):
        """Rebuild an undoable command from a saved record."""
        command = _RestoredCommand()
        command.kind = record["kind"]
        command.description = record["description"]
        command.snapshots = record["snapshots"]
        return command


class _RestoredCommand(RefactorCommand):
    """A command loaded from history: it can only be undone."""

    def _apply(self):
        raise RefactorError("A restored command can only be undone.")


class CommandHistory:
    """Undo stack saved to <project>/.codelens/history.json."""

    def __init__(self, root):
        self.file = Path(root) / ".codelens" / "history.json"

    def _load(self):
        if self.file.exists():
            return json.loads(self.file.read_text(encoding="utf-8"))
        return []

    def _save(self, records):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps(records, indent=2), encoding="utf-8")

    def push(self, command):
        """Remember a command that was executed."""
        records = self._load()
        records.append(command.to_record())
        self._save(records)

    def undo_last(self):
        """Undo the most recent command. Returns its description."""
        records = self._load()
        if not records:
            raise RefactorError("Nothing to undo.")
        command = RefactorCommand.from_record(records.pop())
        command.undo()
        self._save(records)
        return command.description

    def __len__(self):
        return len(self._load())
