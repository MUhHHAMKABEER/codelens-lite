"""Tests for the parser package."""

import ast

import pytest

from codelens.parser.models import ModelVisitor
from codelens.parser.parser_factory import ParserFactory, UnsupportedLanguageError
from codelens.parser.python_parser import PythonParser, cyclomatic_complexity, module_name


def _module(project, name):
    return next(m for m in project.modules if m.name == name)


def test_factory_returns_python_parser():
    assert isinstance(ParserFactory.create("Python"), PythonParser)


def test_factory_rejects_unknown_language():
    with pytest.raises(UnsupportedLanguageError):
        ParserFactory.create("cobol")


def test_factory_register_new_language():
    class FakeParser(PythonParser):
        """Stand-in for a second language."""

    ParserFactory.register("fake", FakeParser)
    assert isinstance(ParserFactory.create("fake"), FakeParser)
    assert "fake" in ParserFactory.languages()


def test_broken_file_is_skipped_not_fatal(parsed):
    assert [s["file"] for s in parsed.skipped_files] == ["broken.py"]
    assert {m.name for m in parsed.modules} == {"pkg", "pkg.shapes", "pkg.util"}


def test_classes_methods_and_inheritance(parsed):
    shapes = _module(parsed, "pkg.shapes")
    circle = next(c for c in shapes.classes if c.name == "Circle")
    assert [c.name for c in shapes.classes] == ["Shape", "Circle", "Style"]
    assert circle.bases == ["Shape"]
    assert [m.name for m in circle.methods] == ["__init__", "area"]
    assert set(circle.attributes) == {"color", "radius", "style"}
    assert circle.associations == ["Style"]
    assert [f.name for f in shapes.functions] == ["total"]


def test_imports_resolve_relative(parsed):
    assert _module(parsed, "pkg.shapes").imports == ["math", "pkg.util"]


def test_complexity_counts_decisions(parsed):
    shapes = _module(parsed, "pkg.shapes")
    circle = next(c for c in shapes.classes if c.name == "Circle")
    area = next(m for m in circle.methods if m.name == "area")
    assert area.complexity == 3  # 1 + if + and
    assert shapes.functions[0].complexity == 3  # 1 + for + if


def test_complexity_ignores_nested_function():
    tree = ast.parse(
        "def f(x):\n    def g():\n        if x: pass\n    return [i for i in x if i]\n"
    )
    assert cyclomatic_complexity(tree.body[0]) == 3


def test_module_name(tmp_path):
    assert module_name(tmp_path / "a" / "b.py", tmp_path) == "a.b"
    assert module_name(tmp_path / "a" / "__init__.py", tmp_path) == "a"


def test_visitor_visits_everything(parsed):
    class Counter(ModelVisitor):
        """Counts visits."""

        def __init__(self):
            self.counts = {"module": 0, "class": 0, "method": 0}

        def visit_module(self, module):
            self.counts["module"] += 1

        def visit_class(self, cls):
            self.counts["class"] += 1

        def visit_method(self, method):
            self.counts["method"] += 1

    counter = Counter()
    parsed.accept(counter)
    assert counter.counts == {"module": 3, "class": 3, "method": 5}
