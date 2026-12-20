"""Command-line entry point: ``codelens <command> ...``."""

import argparse
import logging
import sys
from pathlib import Path

from codelens.analyzer.metrics import compute_metrics
from codelens.analyzer.smell_detector import SmellDetector, load_config
from codelens.git_ops.repo_manager import RepoError, RepoManager
from codelens.parser.parser_factory import ParserFactory
from codelens.refactor.command import RefactorError
from codelens.refactor.extract_method import ExtractMethodCommand
from codelens.refactor.refactorer import Refactorer, comparison_table
from codelens.refactor.rename import RenameCommand
from codelens.report.summary import AnalysisResult, text_summary, write_reports
from codelens.uml.diagram_generator import DiagramGenerator
from codelens.uml.plantuml_writer import MermaidWriter, PlantUMLWriter


def _config(args):
    overrides = {
        "long_method": {"max_lines": args.max_method_lines, "max_complexity": args.max_complexity},
        "god_class": {"max_methods": args.max_methods, "max_loc": args.max_class_loc},
        "high_coupling": {"max_imports": args.max_imports},
        "duplicate_code": {"min_lines": args.duplicate_lines},
    }
    return load_config(args.config, overrides)


def resolve_source(target, workspace):
    """Return a local folder: clone/pull a GitHub URL, or use a local path."""
    if target.startswith(("http://", "https://", "git@")):
        return RepoManager(workspace).clone(target)
    path = Path(target)
    if not path.is_dir():
        raise RepoError(f"'{target}' is neither a GitHub URL nor a folder.")
    return path


def analyze(source, name, config, language="python"):
    """Parse, measure, detect smells and build diagrams for a folder."""
    project = ParserFactory.create(language).parse_project(source)
    metrics = compute_metrics(project)
    smells = SmellDetector(config=config).detect(project)
    generator = DiagramGenerator(project)
    diagrams = {}
    for writer in (PlantUMLWriter(), MermaidWriter()):
        diagrams["class_diagram" + writer.extension] = generator.class_diagram(writer)
        diagrams["package_diagram" + writer.extension] = generator.package_diagram(writer)
    return AnalysisResult(name, project, metrics, smells, diagrams)


def cmd_analyze(args):
    """analyze <url-or-folder>"""
    source = resolve_source(args.target, args.workspace)
    name = Path(source).resolve().name
    result = analyze(source, name, _config(args), args.language)
    out_dir = Path(args.out) / name
    write_reports(result, out_dir)
    print(text_summary(result))
    print(f"Reports and diagrams written to {out_dir.resolve()}")
    print(f"Open {(out_dir / 'report.html').resolve()} in a browser.")


def cmd_branches(args):
    """branches <url>"""
    manager = RepoManager(args.workspace)
    path = manager.clone(args.url)
    for branch in manager.list_branches(path):
        print(branch)


def cmd_pull(args):
    """pull <folder>"""
    RepoManager().pull(args.path)
    print(f"Updated {args.path}")


def _run_refactoring(args, command):
    refactorer = Refactorer(args.path, load_config(args.config))
    changed, before, after = refactorer.apply(command)
    print(command.description)
    print("Changed files:\n  " + "\n  ".join(changed))
    print()
    print(comparison_table(before, after))
    print("\nRun 'codelens undo <folder>' to revert.")


def cmd_rename(args):
    """rename <folder> <old> <new>"""
    _run_refactoring(args, RenameCommand(args.path, args.old, args.new, args.file))


def cmd_extract(args):
    """extract <folder> <file> <function> <start> <end> <new_name>"""
    command = ExtractMethodCommand(
        Path(args.path) / args.file, args.function, args.start, args.end, args.new_name
    )
    _run_refactoring(args, command)


def cmd_undo(args):
    """undo <folder>"""
    print("Undone: " + Refactorer(args.path).undo())


def build_parser():
    """All commands and options."""
    parser = argparse.ArgumentParser(
        prog="codelens",
        description="Analyze a GitHub Python repository: UML, smells, metrics, refactoring.",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="show log messages")
    commands = parser.add_subparsers(dest="command", required=True)

    analyze_cmd = commands.add_parser("analyze", help="analyze a GitHub URL or local folder")
    analyze_cmd.add_argument("target", help="GitHub URL or path to a folder")
    analyze_cmd.add_argument("--out", default="codelens_output", help="output folder")
    analyze_cmd.add_argument("--workspace", default="workspace", help="where repos are cloned")
    analyze_cmd.add_argument("--language", default="python", choices=ParserFactory.languages())
    analyze_cmd.add_argument("--config", default="config.json", help="thresholds file")
    for option in (
        "max-method-lines",
        "max-complexity",
        "max-methods",
        "max-class-loc",
        "max-imports",
        "duplicate-lines",
    ):
        analyze_cmd.add_argument(f"--{option}", type=int, help="override the config value")
    analyze_cmd.set_defaults(func=cmd_analyze)

    branches = commands.add_parser("branches", help="list branches of a GitHub repo")
    branches.add_argument("url")
    branches.add_argument("--workspace", default="workspace")
    branches.set_defaults(func=cmd_branches)

    pull = commands.add_parser("pull", help="pull the latest changes of a cloned repo")
    pull.add_argument("path")
    pull.set_defaults(func=cmd_pull)

    rename = commands.add_parser("rename", help="rename an identifier everywhere")
    rename.add_argument("path", help="project folder")
    rename.add_argument("old")
    rename.add_argument("new")
    rename.add_argument("--file", help="only change this file")
    rename.add_argument("--config", default="config.json")
    rename.set_defaults(func=cmd_rename)

    extract = commands.add_parser("extract", help="extract lines into a new function")
    extract.add_argument("path", help="project folder")
    extract.add_argument("file", help="file path relative to the project folder")
    extract.add_argument("function", help="function name, or Class.method")
    extract.add_argument("start", type=int)
    extract.add_argument("end", type=int)
    extract.add_argument("new_name")
    extract.add_argument("--config", default="config.json")
    extract.set_defaults(func=cmd_extract)

    undo = commands.add_parser("undo", help="undo the last refactoring")
    undo.add_argument("path", help="project folder")
    undo.set_defaults(func=cmd_undo)
    return parser


def main(argv=None):
    """Run the CLI. Returns the exit code."""
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s: %(message)s"
    )
    try:
        args.func(args)
    except (RepoError, RefactorError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
