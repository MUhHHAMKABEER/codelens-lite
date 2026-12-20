"""Python parser built on the standard ``ast`` module."""

import ast
from pathlib import Path

from codelens.parser.base import CodeParser
from codelens.parser.models import ClassInfo, MethodInfo, ModuleInfo

_DECISION_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.IfExp,
    ast.ExceptHandler,
    ast.Assert,
    ast.match_case,
)
_NESTED_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)


def cyclomatic_complexity(function_node):
    """McCabe complexity: 1 + number of decision points in the function.

    Nested functions and classes are not counted; they get their own score.
    """
    complexity = 1
    stack = list(ast.iter_child_nodes(function_node))
    while stack:
        node = stack.pop()
        if isinstance(node, _NESTED_SCOPES):
            continue
        if isinstance(node, _DECISION_NODES):
            complexity += 1
        elif isinstance(node, ast.BoolOp):
            complexity += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            complexity += 1 + len(node.ifs)
        stack.extend(ast.iter_child_nodes(node))
    return complexity


def module_name(path, root):
    """Turn 'pkg/sub/mod.py' into 'pkg.sub.mod' ('pkg/__init__.py' -> 'pkg')."""
    parts = list(Path(path).relative_to(root).with_suffix("").parts)
    if parts and parts[-1] == "__init__" and len(parts) > 1:
        parts.pop()
    return ".".join(parts)


def _annotation_name(node):
    """Return the class name used in a simple annotation or call, if any."""
    if isinstance(node, ast.Call):
        node = node.func
    if isinstance(node, ast.Subscript):
        node = node.slice
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


class PythonParser(CodeParser):
    """Reads .py files into the project model."""

    extensions = (".py",)

    def parse_file(self, path, root):
        source = Path(path).read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source, filename=str(path))
        module = ModuleInfo(
            name=module_name(path, root),
            path=str(Path(path).relative_to(root)).replace("\\", "/"),
            source=source,
        )
        module.imports = self._imports(tree, module.name, path)
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                module.classes.append(self._class(node))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                module.functions.append(self._method(node))
        return module

    @staticmethod
    def _method(node):
        params = [arg.arg for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs]
        return MethodInfo(
            name=node.name,
            start_line=node.lineno,
            end_line=node.end_lineno,
            complexity=cyclomatic_complexity(node),
            params=params,
        )

    def _class(self, node):
        cls = ClassInfo(
            name=node.name,
            start_line=node.lineno,
            end_line=node.end_lineno,
            bases=[name for name in map(_annotation_name, node.bases) if name],
        )
        attributes, associations = [], []
        for item in node.body:
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                cls.methods.append(self._method(item))
                self._collect_self_attributes(item, attributes, associations)
            elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                attributes.append(item.target.id)
                associations.append(_annotation_name(item.annotation))
            elif isinstance(item, ast.Assign):
                attributes.extend(t.id for t in item.targets if isinstance(t, ast.Name))
        cls.attributes = list(dict.fromkeys(attributes))
        cls.associations = sorted({name for name in associations if name and name[:1].isupper()})
        return cls

    @staticmethod
    def _collect_self_attributes(function_node, attributes, associations):
        """Find 'self.x = Something(...)' assignments inside a method."""
        for node in ast.walk(function_node):
            targets, value = [], None
            if isinstance(node, ast.Assign):
                targets, value = node.targets, node.value
            elif isinstance(node, ast.AnnAssign):
                targets, value = [node.target], node.annotation
            for target in targets:
                if (
                    isinstance(target, ast.Attribute)
                    and isinstance(target.value, ast.Name)
                    and target.value.id == "self"
                ):
                    attributes.append(target.attr)
                    associations.append(_annotation_name(value))

    @staticmethod
    def _imports(tree, name, path):
        """Return the full names of all imported modules."""
        package = name if Path(path).name == "__init__.py" else name.rpartition(".")[0]
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    parent = package.split(".") if package else []
                    parent = parent[: len(parent) - (node.level - 1)] if node.level > 1 else parent
                    base = ".".join(part for part in parent + [base] if part)
                if node.module:
                    imports.append(base)
                else:
                    imports.extend(f"{base}.{alias.name}".strip(".") for alias in node.names)
        return list(dict.fromkeys(imp for imp in imports if imp))
