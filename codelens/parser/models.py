"""Project model: the parser fills it, every other package reads it.

Each model class has an ``accept`` method so that a ``ModelVisitor``
(Visitor pattern) can walk the whole tree without the model knowing
what the visitor computes.
"""

from dataclasses import dataclass, field


@dataclass
class MethodInfo:
    """A function or method found in the code."""

    name: str
    start_line: int
    end_line: int
    complexity: int = 1
    params: list = field(default_factory=list)

    @property
    def loc(self):
        """Number of lines in the method."""
        return self.end_line - self.start_line + 1

    @property
    def is_private(self):
        """True when the name starts with an underscore."""
        return self.name.startswith("_") and not self.name.startswith("__")

    def accept(self, visitor):
        """Let a visitor process this method."""
        visitor.visit_method(self)


@dataclass
class ClassInfo:
    """A class found in the code."""

    name: str
    start_line: int
    end_line: int
    bases: list = field(default_factory=list)
    methods: list = field(default_factory=list)
    attributes: list = field(default_factory=list)
    associations: list = field(default_factory=list)

    @property
    def loc(self):
        """Number of lines in the class."""
        return self.end_line - self.start_line + 1

    def accept(self, visitor):
        """Let a visitor process this class and its methods."""
        visitor.visit_class(self)
        for method in self.methods:
            method.accept(visitor)
        visitor.leave_class(self)


@dataclass
class ModuleInfo:
    """One source file."""

    name: str
    path: str
    classes: list = field(default_factory=list)
    functions: list = field(default_factory=list)
    imports: list = field(default_factory=list)
    source: str = ""

    @property
    def loc(self):
        """Number of lines in the file."""
        return len(self.source.splitlines())

    @property
    def package(self):
        """Dotted package name ('' for a top-level module)."""
        return self.name.rpartition(".")[0]

    def accept(self, visitor):
        """Let a visitor process this module, its classes and functions."""
        visitor.visit_module(self)
        for cls in self.classes:
            cls.accept(visitor)
        for function in self.functions:
            function.accept(visitor)
        visitor.leave_module(self)


@dataclass
class ProjectModel:
    """Everything parsed from the repository."""

    root: str = ""
    modules: list = field(default_factory=list)
    skipped_files: list = field(default_factory=list)

    def all_classes(self):
        """Return every class in the project."""
        return [cls for module in self.modules for cls in module.classes]

    def accept(self, visitor):
        """Let a visitor walk the whole project."""
        visitor.visit_project(self)
        for module in self.modules:
            module.accept(visitor)
        visitor.leave_project(self)


class ModelVisitor:
    """Base visitor. Subclasses override only the hooks they need."""

    def visit_project(self, project):
        """Called before the modules are visited."""

    def leave_project(self, project):
        """Called after all modules were visited."""

    def visit_module(self, module):
        """Called for each module."""

    def leave_module(self, module):
        """Called after a module's classes and functions were visited."""

    def visit_class(self, cls):
        """Called for each class."""

    def leave_class(self, cls):
        """Called after a class's methods were visited."""

    def visit_method(self, method):
        """Called for each method and top-level function."""
