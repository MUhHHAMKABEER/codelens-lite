"""Tests for metrics, smell rules and the detector."""

import json

from codelens.analyzer.metrics import compute_metrics
from codelens.analyzer.rules import (
    DuplicateCodeRule,
    GodClassRule,
    HighCouplingRule,
    LongMethodRule,
    normalized_lines,
)
from codelens.analyzer.smell_detector import DEFAULT_CONFIG, SmellDetector, load_config
from codelens.parser.parser_factory import ParserFactory


def test_metrics_summary(parsed):
    metrics = compute_metrics(parsed)
    summary = metrics.summary()
    assert summary["modules"] == 3
    assert summary["classes"] == 3
    assert summary["methods"] == 5
    assert summary["max_complexity"] == 3
    shapes = next(m for m in metrics.modules if m.module == "pkg.shapes")
    assert shapes.coupling == 2
    assert shapes.avg_complexity > 1
    assert json.dumps(metrics.to_dict())


def test_long_method_by_lines_and_complexity(parsed):
    config = {"long_method": {"max_lines": 5, "max_complexity": 2}}
    smells = LongMethodRule().check(parsed, config)
    names = {s.location.split(" ")[-1] for s in smells}
    assert {"total", "helper", "Circle.area"} <= names


def test_god_class(parsed):
    smells = GodClassRule().check(parsed, {"god_class": {"max_methods": 1, "max_loc": 999}})
    assert [s.location.split(" ")[-1] for s in smells] == ["Circle"]
    smells = GodClassRule().check(parsed, {"god_class": {"max_methods": 99, "max_loc": 5}})
    assert "Circle" in smells[0].location


def test_high_coupling(parsed):
    smells = HighCouplingRule().check(parsed, {"high_coupling": {"max_imports": 1}})
    assert [s.location for s in smells] == ["pkg/shapes.py"]


def test_no_smells_with_default_config(parsed):
    assert SmellDetector().detect(parsed) == []


def test_normalized_lines_drop_comments_and_blanks():
    assert normalized_lines("a = 1  # x\n\n   # only comment\nb = 2\n") == [
        (1, "a = 1"),
        (4, "b = 2"),
    ]


def test_duplicate_code_found_and_merged(tmp_path):
    block = "".join(
        f"    value_{i} = compute_something(argument_{i}, other_{i})\n" for i in range(8)
    )
    (tmp_path / "a.py").write_text("def one():\n" + block, encoding="utf-8")
    (tmp_path / "b.py").write_text("def two():\n" + block, encoding="utf-8")
    project = ParserFactory.create().parse_project(tmp_path)
    smells = DuplicateCodeRule().check(project, DEFAULT_CONFIG)
    assert len(smells) == 1
    assert smells[0].value == 8
    assert "b.py" in smells[0].message


def test_load_config_file_and_overrides(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"long_method": {"max_lines": 50}}), encoding="utf-8")
    config = load_config(path, {"long_method": {"max_complexity": 4, "max_lines": None}})
    assert config["long_method"] == {"max_lines": 50, "max_complexity": 4}
    assert config["god_class"]["max_methods"] == 15


def test_detector_add_rule(parsed):
    detector = SmellDetector(rules=[], config={"high_coupling": {"max_imports": 0}})
    detector.add_rule(HighCouplingRule())
    assert [s.location for s in detector.detect(parsed)] == ["pkg/shapes.py"]
