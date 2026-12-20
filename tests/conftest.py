"""Shared test fixtures: a tiny sample project on disk."""

import textwrap

import pytest

from codelens.parser.parser_factory import ParserFactory

SHAPES = '''
"""Shapes module."""
import math
from .util import helper


class Shape:
    """Base shape."""

    def area(self):
        return 0


class Circle(Shape):
    """A circle."""

    color: str = "red"

    def __init__(self, radius):
        self.radius = radius
        self.style = Style()

    def area(self):
        if self.radius < 0 and self.radius != -1:
            raise ValueError("negative")
        return math.pi * self.radius ** 2


class Style:
    """Drawing style."""


def total(shapes):
    result = 0
    for shape in shapes:
        if shape:
            result += shape.area()
    return result
'''

UTIL = '''
def helper(values):
    """Sum then double."""
    subtotal = 0
    for value in values:
        subtotal += value
    doubled = subtotal * 2
    print("doubled is", doubled)
    return doubled
'''


@pytest.fixture
def sample_project(tmp_path):
    """Folder with pkg/shapes.py, pkg/util.py and one broken file."""
    package = tmp_path / "pkg"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "shapes.py").write_text(textwrap.dedent(SHAPES), encoding="utf-8")
    (package / "util.py").write_text(textwrap.dedent(UTIL), encoding="utf-8")
    (tmp_path / "broken.py").write_text("def oops(:\n    pass\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def parsed(sample_project):
    """ProjectModel of the sample project."""
    return ParserFactory.create("python").parse_project(sample_project)
