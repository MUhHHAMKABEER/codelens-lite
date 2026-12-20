"""Extract Method refactoring.

Moves a block of whole statements out of a function into a new
function (or method, when inside a class) and replaces the block with
a call. Variables the block reads become parameters; variables it sets
that are used later become return values.
"""

import ast
import textwrap
from pathlib import Path

from codelens.refactor.command import RefactorCommand, RefactorError


def _names(nodes, context):
    """Ordered unique variable names used with the given context."""
    found = []
    for node in nodes:
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name) and isinstance(sub.ctx, context):
                found.append(sub.id)
    return list(dict.fromkeys(found))


def _find_function(tree, name):
    """Return (function_node, class_node_or_None) for 'func' or 'Class.method'."""
    class_name, _, func_name = name.rpartition(".")
    for node in tree.body:
        if class_name and isinstance(node, ast.ClassDef) and node.name == class_name:
            for item in node.body:
                if (
                    isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and item.name == func_name
                ):
                    return item, node
        if (
            not class_name
            and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name == func_name
        ):
            return node, None
    raise RefactorError(f"Function '{name}' not found.")


def _data_flow(func, cls, block, before, after):
    """Work out (parameters, return values, is_method) for the new function."""
    args = [a.arg for a in func.args.posonlyargs + func.args.args + func.args.kwonlyargs]
    known = set(args) | set(_names(before, ast.Store))
    params = [n for n in _names(block, ast.Load) if n in known]
    outputs = [n for n in _names(block, ast.Store) if n in _names(after, ast.Load)]
    is_method = cls is not None and args[:1] == ["self"]
    if is_method:
        params = [p for p in params if p != "self"]
    return params, outputs, is_method


class ExtractMethodCommand(RefactorCommand):
    """Extract lines start..end of a function into a new function."""

    kind = "extract_method"

    def __init__(self, file, function, start, end, new_name):
        super().__init__()
        if not new_name.isidentifier():
            raise RefactorError(f"'{new_name}' is not a valid Python name.")
        self.file, self.function = Path(file), function
        self.start, self.end, self.new_name = int(start), int(end), new_name
        self.description = (
            f"Extract {self.file.name} lines {self.start}-{self.end} "
            f"of {function} into {new_name}()"
        )

    def _block(self, func):
        block = [
            stmt for stmt in func.body if stmt.lineno >= self.start and stmt.end_lineno <= self.end
        ]
        if not block:
            raise RefactorError("No whole statements in that line range.")
        first = func.body.index(block[0])
        if func.body[first : first + len(block)] != block:
            raise RefactorError("Selected statements are not next to each other.")
        if any(
            isinstance(sub, (ast.Return, ast.Yield, ast.YieldFrom))
            for stmt in block
            for sub in ast.walk(stmt)
        ):
            raise RefactorError("Cannot extract a block that contains return/yield.")
        if any(
            isinstance(sub, (ast.Break, ast.Continue))
            for stmt in block
            for sub in ast.walk(stmt)
            if not isinstance(stmt, (ast.For, ast.While))
        ):
            raise RefactorError("Cannot extract break/continue outside its loop.")
        return block, func.body[:first], func.body[first + len(block) :]

    def _first_line(self, lines, block_start):
        """Include comment lines that sit inside the range just above the block."""
        first = block_start
        while first > self.start and lines[first - 2].strip().startswith("#"):
            first -= 1
        return first

    def _apply(self):
        source = self.file.read_text(encoding="utf-8")
        tree = ast.parse(source)
        func, cls = _find_function(tree, self.function)
        if any(
            self.new_name == node.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        ):
            raise RefactorError(f"'{self.new_name}' already exists.")
        block, before, after = self._block(func)
        params, outputs, is_method = _data_flow(func, cls, block, before, after)

        lines = source.splitlines(keepends=True)
        first = self._first_line(lines, block[0].lineno)
        block_text = textwrap.dedent("".join(lines[first - 1 : block[-1].end_lineno]))
        body_indent = " " * block[0].col_offset
        def_indent = " " * func.col_offset

        signature = ", ".join((["self"] if is_method else []) + params)
        new_lines = [f"{def_indent}def {self.new_name}({signature}):\n"]
        new_lines.append(f'{body_indent}"""Extracted from {func.name}."""\n')
        new_lines.extend(textwrap.indent(block_text, body_indent))
        if outputs:
            new_lines.append(f"{body_indent}return {', '.join(outputs)}\n")

        target = "self." if is_method else ""
        call = f"{target}{self.new_name}({', '.join(params)})"
        if outputs:
            call = f"{', '.join(outputs)} = {call}"
        new_source = (
            lines[: first - 1]
            + [f"{body_indent}{call}\n"]
            + lines[block[-1].end_lineno : func.end_lineno]
            + ["\n"]
            + (["\n"] if not cls else [])
            + new_lines
            + lines[func.end_lineno :]
        )
        result = "".join(new_source)
        try:
            ast.parse(result)
        except SyntaxError as error:
            raise RefactorError(f"Extraction would break the file: {error}") from error
        self._write(self.file, result)
