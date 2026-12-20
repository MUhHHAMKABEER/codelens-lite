"""Metrics computed by walking the model with a visitor."""

from dataclasses import asdict, dataclass, field

from codelens.parser.models import ModelVisitor


@dataclass
class ModuleMetrics:
    """Numbers for one module."""

    module: str
    loc: int = 0
    classes: int = 0
    methods: int = 0
    coupling: int = 0
    max_complexity: int = 0
    total_complexity: int = 0

    @property
    def avg_complexity(self):
        """Average cyclomatic complexity of the module's methods."""
        return round(self.total_complexity / self.methods, 2) if self.methods else 0.0


@dataclass
class ProjectMetrics:
    """Numbers for the whole project."""

    modules: list = field(default_factory=list)
    methods: list = field(default_factory=list)

    @property
    def total_loc(self):
        """Lines of code in all modules."""
        return sum(m.loc for m in self.modules)

    @property
    def total_classes(self):
        """Number of classes."""
        return sum(m.classes for m in self.modules)

    @property
    def total_methods(self):
        """Number of methods and functions."""
        return len(self.methods)

    @property
    def avg_complexity(self):
        """Average complexity over all methods."""
        if not self.methods:
            return 0.0
        return round(sum(m["complexity"] for m in self.methods) / len(self.methods), 2)

    @property
    def max_complexity(self):
        """Highest method complexity."""
        return max((m["complexity"] for m in self.methods), default=0)

    def summary(self):
        """Headline numbers used in reports and before/after tables."""
        return {
            "modules": len(self.modules),
            "loc": self.total_loc,
            "classes": self.total_classes,
            "methods": self.total_methods,
            "avg_complexity": self.avg_complexity,
            "max_complexity": self.max_complexity,
        }

    def to_dict(self):
        """Everything as plain data for JSON."""
        return {
            "summary": self.summary(),
            "modules": [dict(asdict(m), avg_complexity=m.avg_complexity) for m in self.modules],
            "methods": self.methods,
        }


class MetricsCollector(ModelVisitor):
    """Visitor that fills a ProjectMetrics object."""

    def __init__(self):
        self.result = ProjectMetrics()
        self._module = None
        self._class = None

    def visit_module(self, module):
        self._module = ModuleMetrics(
            module=module.name,
            loc=module.loc,
            classes=len(module.classes),
            coupling=len(module.imports),
        )
        self.result.modules.append(self._module)

    def visit_class(self, cls):
        self._class = cls

    def leave_class(self, cls):
        self._class = None

    def visit_method(self, method):
        owner = f"{self._class.name}." if self._class else ""
        self._module.methods += 1
        self._module.total_complexity += method.complexity
        self._module.max_complexity = max(self._module.max_complexity, method.complexity)
        self.result.methods.append(
            {
                "module": self._module.module,
                "name": owner + method.name,
                "line": method.start_line,
                "loc": method.loc,
                "complexity": method.complexity,
            }
        )


def compute_metrics(project):
    """Return ProjectMetrics for a parsed project."""
    collector = MetricsCollector()
    project.accept(collector)
    return collector.result
