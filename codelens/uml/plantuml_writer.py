"""Writers that turn diagram data into PlantUML or Mermaid text."""

import re


def _safe_id(name):
    """Identifier usable as a node id in both languages."""
    return re.sub(r"\W", "_", name)


def _method_label(name, params, is_private):
    sign = "-" if is_private else "+"
    return f"{sign}{name}({', '.join(params)})"


class PlantUMLWriter:
    """PlantUML text (render with plantuml.jar or any PlantUML viewer)."""

    extension = ".puml"

    @staticmethod
    def class_diagram(classes):
        """@startuml ... @enduml class diagram."""
        lines = ["@startuml", "skinparam classAttributeIconSize 0", "hide empty members"]
        for box in classes:
            lines.append(f"class {box.name} <<{box.module}>> {{")
            lines.extend(f"  -{attribute}" for attribute in box.attributes)
            lines.extend(f"  {_method_label(*m)}" for m in box.methods)
            lines.append("}")
        for box in classes:
            lines.extend(f"{base} <|-- {box.name}" for base in box.bases)
            lines.extend(f"{box.name} --> {target}" for target in box.associations)
        lines.append("@enduml")
        return "\n".join(lines) + "\n"

    @staticmethod
    def package_diagram(packages, dependencies):
        """Packages containing modules, with import arrows."""
        lines = ["@startuml", "skinparam packageStyle folder"]
        for package, modules in sorted(packages.items()):
            lines.append(f'package "{package}" {{')
            lines.extend(f'  [{m.rpartition(".")[2]}] as {_safe_id(m)}' for m in modules)
            lines.append("}")
        lines.extend(f"{_safe_id(a)} ..> {_safe_id(b)} : imports" for a, b in dependencies)
        lines.append("@enduml")
        return "\n".join(lines) + "\n"


class MermaidWriter:
    """Mermaid text (GitHub and the HTML report render it directly)."""

    extension = ".mmd"

    @staticmethod
    def class_diagram(classes):
        """classDiagram block."""
        lines = ["classDiagram"]
        for box in classes:
            lines.append(f"  class {box.name} {{")
            lines.append(f"    <<{box.module}>>")
            lines.extend(f"    -{attribute}" for attribute in box.attributes)
            lines.extend(f"    {_method_label(*m)}" for m in box.methods)
            lines.append("  }")
        for box in classes:
            lines.extend(f"  {base} <|-- {box.name}" for base in box.bases)
            lines.extend(f"  {box.name} --> {target}" for target in box.associations)
        return "\n".join(lines) + "\n"

    @staticmethod
    def package_diagram(packages, dependencies):
        """flowchart with one subgraph per package."""
        lines = ["flowchart LR"]
        for package, modules in sorted(packages.items()):
            lines.append(f'  subgraph {_safe_id("pkg_" + package)}["{package}"]')
            lines.extend(f'    {_safe_id(m)}["{m.rpartition(".")[2]}"]' for m in modules)
            lines.append("  end")
        lines.extend(f"  {_safe_id(a)} --> {_safe_id(b)}" for a, b in dependencies)
        return "\n".join(lines) + "\n"
