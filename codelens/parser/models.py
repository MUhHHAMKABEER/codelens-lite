"""Data model that the parser fills and every other package reads."""
from dataclasses import dataclass, field


@dataclass
class MethodInfo:
    """A function or method found in the code."""
    name: str
    start_line: int
    end_line: int
    complexity: int = 1

    @property
    def loc(self):
        """Number of lines in the method."""
        return self.end_line - self.start_line + 1


@dataclass
class ClassInfo:
    """A class found in the code."""
    name: str
    start_line: int
    end_line: int
    bases: list = field(default_factory=list)
    methods: list = field(default_factory=list)
    attributes: list = field(default_factory=list)

    @property
    def loc(self):
        """Number of lines in the class."""
        return self.end_line - self.start_line + 1


@dataclass
class ModuleInfo:
    """One .py file."""
    name: str
    path: str
    classes: list = field(default_factory=list)
    functions: list = field(default_factory=list)
    imports: list = field(default_factory=list)
    source: str = ""


@dataclass
class ProjectModel:
    """Everything parsed from the repository."""
    modules: list = field(default_factory=list)
    skipped_files: list = field(default_factory=list)