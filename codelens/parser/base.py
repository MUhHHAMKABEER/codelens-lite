"""Common interface for every language parser."""

import logging
from abc import ABC, abstractmethod
from pathlib import Path

from codelens.parser.models import ProjectModel

LOGGER = logging.getLogger(__name__)

DEFAULT_EXCLUDED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".tox",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    "node_modules",
    "build",
    "dist",
    "site-packages",
    ".codelens",
    ".eggs",
}


class CodeParser(ABC):
    """Turns source files of one language into a ProjectModel."""

    extensions = ()

    def __init__(self, excluded_dirs=None):
        self.excluded_dirs = set(excluded_dirs or DEFAULT_EXCLUDED_DIRS)

    @abstractmethod
    def parse_file(self, path, root):
        """Parse one file and return a ModuleInfo.

        Raises SyntaxError when the file cannot be parsed.
        """

    def find_files(self, root):
        """Return all source files under root, skipping excluded folders."""
        root = Path(root)
        files = []
        for extension in self.extensions:
            for path in root.rglob(f"*{extension}"):
                relative_parts = path.relative_to(root).parts[:-1]
                if not self.excluded_dirs.intersection(relative_parts):
                    files.append(path)
        return sorted(files)

    def parse_project(self, root):
        """Parse every file under root. Broken files are logged and skipped."""
        project = ProjectModel(root=str(root))
        for path in self.find_files(root):
            try:
                project.modules.append(self.parse_file(path, root))
            except (SyntaxError, ValueError) as error:
                LOGGER.warning("Skipped %s: %s", path, error)
                project.skipped_files.append(
                    {"file": str(Path(path).relative_to(root)), "error": str(error)}
                )
        return project
