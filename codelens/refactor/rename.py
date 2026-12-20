"""Rename refactoring: rename an identifier in every .py file."""

import ast
import io
import keyword
import tokenize
from pathlib import Path

from codelens.parser.base import DEFAULT_EXCLUDED_DIRS
from codelens.refactor.command import RefactorCommand, RefactorError


def _name_positions(source, name):
    """(row, col) of every NAME token equal to name (strings/comments skipped)."""
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    return [tok.start for tok in tokens if tok.type == tokenize.NAME and tok.string == name]


def rename_in_source(source, old, new):
    """Return source with every identifier `old` replaced by `new`."""
    lines = source.splitlines(keepends=True)
    for row, col in sorted(_name_positions(source, old), reverse=True):
        line = lines[row - 1]
        lines[row - 1] = line[:col] + new + line[col + len(old) :]
    return "".join(lines)


class RenameCommand(RefactorCommand):
    """Rename a class, function, method or variable across the project."""

    kind = "rename"

    def __init__(self, root, old, new, only_file=None):
        super().__init__()
        for name in (old, new):
            if not name.isidentifier() or keyword.iskeyword(name):
                raise RefactorError(f"'{name}' is not a valid Python name.")
        self.root, self.old, self.new = Path(root), old, new
        self.only_file = Path(only_file) if only_file else None
        self.description = f"Rename {old} -> {new}"

    def _files(self):
        if self.only_file:
            return [self.only_file]
        return [
            path
            for path in sorted(self.root.rglob("*.py"))
            if not DEFAULT_EXCLUDED_DIRS.intersection(path.relative_to(self.root).parts)
        ]

    def _apply(self):
        changes = {}
        for path in self._files():
            source = path.read_text(encoding="utf-8")
            try:
                if _name_positions(source, self.new):
                    raise RefactorError(f"'{self.new}' is already used in {path}.")
                if _name_positions(source, self.old):
                    changes[path] = rename_in_source(source, self.old, self.new)
            except (tokenize.TokenError, SyntaxError):
                continue  # file cannot be tokenized: leave it alone
        if not changes:
            raise RefactorError(f"'{self.old}' was not found.")
        for path, new_source in changes.items():
            ast.parse(new_source)  # safety check before writing
            self._write(path, new_source)
