"""Tests for git_ops, uml, report and the CLI."""

import subprocess
from types import SimpleNamespace

import pytest

from codelens.cli.main import main
from codelens.git_ops.repo_manager import RepoError, RepoManager
from codelens.uml.diagram_generator import DiagramGenerator, resolve_import
from codelens.uml.plantuml_writer import MermaidWriter, PlantUMLWriter


class FakeGit:
    """Records git calls and returns a chosen result."""

    def __init__(self, returncode=0, stdout="", stderr=""):
        self.calls = []
        self.result = SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)

    def __call__(self, args, **kwargs):
        self.calls.append(args)
        return self.result


@pytest.mark.parametrize(
    "url,valid",
    [
        ("https://github.com/psf/requests", True),
        ("https://github.com/psf/requests.git", True),
        ("https://gitlab.com/a/b", False),
        ("not a url", False),
    ],
)
def test_url_validation(url, valid):
    assert RepoManager.is_valid_url(url) is valid


def test_clone_runs_git_and_lists_branches(tmp_path):
    fake = FakeGit(stdout="main\norigin/dev\n")
    manager = RepoManager(tmp_path, runner=fake)
    target = manager.clone("https://github.com/owner/project.git")
    assert target == tmp_path / "project"
    assert fake.calls[0][:3] == ["git", "clone", "--quiet"]
    assert manager.list_branches(target) == ["main", "origin/dev"]


def test_clone_existing_repo_pulls(tmp_path):
    (tmp_path / "project" / ".git").mkdir(parents=True)
    fake = FakeGit()
    RepoManager(tmp_path, runner=fake).clone("https://github.com/owner/project")
    assert fake.calls[0][:2] == ["git", "pull"]


@pytest.mark.parametrize(
    "stderr,expected",
    [
        ("fatal: could not resolve host: github.com", "Network error"),
        ("fatal: could not read Username for 'https://github.com'", "private"),
        ("fatal: something else", "something else"),
    ],
)
def test_git_errors_are_explained(tmp_path, stderr, expected):
    manager = RepoManager(tmp_path, runner=FakeGit(returncode=128, stderr=stderr))
    with pytest.raises(RepoError, match=expected):
        manager.clone("https://github.com/owner/project")


def test_invalid_url_and_missing_git(tmp_path):
    with pytest.raises(RepoError, match="Invalid"):
        RepoManager(tmp_path).clone("https://example.com/x")

    def no_git(*_args, **_kwargs):
        raise FileNotFoundError

    def too_slow(*_args, **_kwargs):
        raise subprocess.TimeoutExpired("git", 1)

    for runner, message in ((no_git, "not installed"), (too_slow, "too long")):
        with pytest.raises(RepoError, match=message):
            RepoManager(tmp_path, runner=runner).pull(tmp_path)


def test_resolve_import():
    names = ["pkg.shapes", "pkg.util"]
    assert resolve_import("pkg.util.helper", names) == "pkg.util"
    assert resolve_import("util", names) == "pkg.util"
    assert resolve_import("os", names) is None


def test_diagrams(parsed):
    generator = DiagramGenerator(parsed)
    plant = generator.class_diagram(PlantUMLWriter())
    mermaid = generator.class_diagram(MermaidWriter())
    assert plant.startswith("@startuml") and "Shape <|-- Circle" in plant
    assert "Circle --> Style" in plant
    assert mermaid.startswith("classDiagram") and "+area()" in mermaid
    assert generator.dependencies == [("pkg.shapes", "pkg.util")]
    assert "pkg_shapes ..> pkg_util" in generator.package_diagram(PlantUMLWriter())
    assert "pkg_shapes --> pkg_util" in generator.package_diagram(MermaidWriter())


def test_cli_analyze_local_folder(sample_project, tmp_path, capsys):
    out = tmp_path / "out"
    code = main(["analyze", str(sample_project), "--out", str(out), "--max-imports", "1"])
    assert code == 0
    report_dir = out / sample_project.name
    for name in (
        "report.html",
        "report.txt",
        "metrics.json",
        "smells.json",
        "class_diagram.puml",
        "class_diagram.mmd",
        "package_diagram.puml",
    ):
        assert (report_dir / name).exists()
    assert "High Coupling" in capsys.readouterr().out
    assert "broken.py" in (report_dir / "report.html").read_text(encoding="utf-8")


def test_cli_rename_and_undo(sample_project, capsys):
    assert main(["rename", str(sample_project), "Shape", "BaseShape"]) == 0
    assert "Before" in capsys.readouterr().out
    assert main(["undo", str(sample_project)]) == 0
    assert "Undone" in capsys.readouterr().out


def test_cli_extract(sample_project):
    assert (
        main(["extract", str(sample_project), "pkg/util.py", "helper", "4", "6", "sum_values"]) == 0
    )


def test_cli_errors_return_1(tmp_path, capsys):
    assert main(["analyze", str(tmp_path / "missing")]) == 1
    assert main(["undo", str(tmp_path)]) == 1
    assert "Error" in capsys.readouterr().err
