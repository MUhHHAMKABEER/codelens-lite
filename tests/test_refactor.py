"""Tests for rename, extract method, undo and before/after metrics."""

import pytest

from codelens.refactor.command import CommandHistory, RefactorError
from codelens.refactor.extract_method import ExtractMethodCommand
from codelens.refactor.refactorer import Refactorer, comparison_table
from codelens.refactor.rename import RenameCommand, rename_in_source


def test_rename_in_source_skips_strings_and_comments():
    source = 'total = 1\nprint("total", total)  # total\n'
    assert (
        rename_in_source(source, "total", "grand") == 'grand = 1\nprint("total", grand)  # total\n'
    )


def test_rename_across_project_and_undo(sample_project):
    shapes = sample_project / "pkg" / "shapes.py"
    original = shapes.read_text(encoding="utf-8")
    command = RenameCommand(sample_project, "Shape", "BaseShape")
    changed = command.execute()
    assert changed == [str(shapes)]
    assert "class BaseShape:" in shapes.read_text(encoding="utf-8")
    assert "class Circle(BaseShape):" in shapes.read_text(encoding="utf-8")
    command.undo()
    assert shapes.read_text(encoding="utf-8") == original


def test_rename_rejects_bad_names_and_conflicts(sample_project):
    with pytest.raises(RefactorError):
        RenameCommand(sample_project, "Shape", "class")
    with pytest.raises(RefactorError):
        RenameCommand(sample_project, "Shape", "Circle").execute()
    with pytest.raises(RefactorError):
        RenameCommand(sample_project, "NotThere", "Other").execute()


def test_extract_function_with_params_and_return(sample_project):
    util = sample_project / "pkg" / "util.py"
    # lines 4-6 are: subtotal = 0 / for value in values: / subtotal += value
    command = ExtractMethodCommand(util, "helper", 4, 6, "sum_values")
    command.execute()
    text = util.read_text(encoding="utf-8")
    assert "    subtotal = sum_values(values)\n" in text
    assert "def sum_values(values):" in text
    assert "    return subtotal\n" in text
    namespace = {}
    exec(compile(text, "util", "exec"), namespace)  # pylint: disable=exec-used
    assert namespace["helper"]([1, 2]) == 6
    command.undo()
    assert "sum_values" not in util.read_text(encoding="utf-8")


def test_extract_method_inside_class(sample_project):
    shapes = sample_project / "pkg" / "shapes.py"
    text = shapes.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(text, 1) if "if self.radius < 0" in line)
    ExtractMethodCommand(shapes, "Circle.area", start, start + 1, "_check_radius").execute()
    new_text = shapes.read_text(encoding="utf-8")
    assert "self._check_radius()" in new_text
    assert "    def _check_radius(self):" in new_text


def test_extract_refuses_return_and_bad_range(sample_project):
    util = sample_project / "pkg" / "util.py"
    with pytest.raises(RefactorError):
        ExtractMethodCommand(util, "helper", 9, 9, "bad").execute()  # 'return doubled'
    with pytest.raises(RefactorError):
        ExtractMethodCommand(util, "helper", 100, 120, "bad").execute()
    with pytest.raises(RefactorError):
        ExtractMethodCommand(util, "missing", 1, 2, "bad").execute()


def test_refactorer_history_undo_and_comparison(sample_project):
    refactorer = Refactorer(sample_project)
    util = sample_project / "pkg" / "util.py"
    original = util.read_text(encoding="utf-8")
    _, before, after = refactorer.apply(ExtractMethodCommand(util, "helper", 4, 6, "sum_values"))
    assert after["methods"] == before["methods"] + 1
    assert "methods" in comparison_table(before, after)
    assert len(CommandHistory(sample_project)) == 1
    assert "Extract" in refactorer.undo()
    assert util.read_text(encoding="utf-8") == original
    with pytest.raises(RefactorError):
        refactorer.undo()


def test_extract_takes_comment_above_block(tmp_path):
    path = tmp_path / "mod.py"
    path.write_text("def f(a):\n    # add one\n    b = a + 1\n    return b\n", encoding="utf-8")
    ExtractMethodCommand(path, "f", 2, 3, "add_one").execute()
    text = path.read_text(encoding="utf-8")
    assert text.startswith("def f(a):\n    b = add_one(a)\n")
    assert "    # add one\n    b = a + 1\n    return b\n" in text
