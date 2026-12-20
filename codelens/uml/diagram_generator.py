"""Builds diagram data from the project model and hands it to a writer."""

from dataclasses import dataclass, field

from codelens.parser.models import ModelVisitor


@dataclass
class ClassBox:
    """What one class looks like in a class diagram."""

    name: str
    module: str
    attributes: list = field(default_factory=list)
    methods: list = field(default_factory=list)  # (name, params, is_private)
    bases: list = field(default_factory=list)
    associations: list = field(default_factory=list)


class ClassDiagramBuilder(ModelVisitor):
    """Visitor that collects classes, inheritance and associations."""

    def __init__(self):
        self.boxes = []
        self._module = None

    def visit_module(self, module):
        self._module = module.name

    def visit_class(self, cls):
        self.boxes.append(
            ClassBox(
                name=cls.name,
                module=self._module,
                attributes=list(cls.attributes),
                methods=[
                    (m.name, [p for p in m.params if p not in ("self", "cls")], m.is_private)
                    for m in cls.methods
                ],
                bases=list(cls.bases),
                associations=list(cls.associations),
            )
        )

    def leave_project(self, project):
        """Keep only relations that point to classes inside the project."""
        known = {box.name for box in self.boxes}
        for box in self.boxes:
            box.bases = [b for b in box.bases if b in known and b != box.name]
            box.associations = [
                a for a in box.associations if a in known and a != box.name and a not in box.bases
            ]


def resolve_import(name, module_names):
    """Map an import like 'pkg.mod.Class' to a project module, or None."""
    parts = name.split(".")
    while parts:
        candidate = ".".join(parts)
        for module in module_names:
            if module == candidate or module.endswith("." + candidate):
                return module
        parts.pop()
    return None


def module_dependencies(project):
    """Sorted (from_module, to_module) pairs between project modules."""
    names = [m.name for m in project.modules]
    edges = set()
    for module in project.modules:
        for imported in module.imports:
            target = resolve_import(imported, names)
            if target and target != module.name:
                edges.add((module.name, target))
    return sorted(edges)


class DiagramGenerator:
    """Creates class and package diagrams with any writer (PlantUML/Mermaid)."""

    def __init__(self, project):
        self.project = project
        builder = ClassDiagramBuilder()
        project.accept(builder)
        self.classes = builder.boxes
        self.dependencies = module_dependencies(project)

    def packages(self):
        """{package_name: [module names]} for grouping in package diagrams."""
        groups = {}
        for module in self.project.modules:
            groups.setdefault(module.package or "(root)", []).append(module.name)
        return groups

    def class_diagram(self, writer):
        """Diagram text for the classes."""
        return writer.class_diagram(self.classes)

    def package_diagram(self, writer):
        """Diagram text for module/package dependencies."""
        return writer.package_diagram(self.packages(), self.dependencies)
