# CodeLens Lite

GitHub repository analyzer and refactoring advisor for Python code.
SCD semester project (BS Software Engineering, 5th semester).

Give it a GitHub URL and it will:

1. **Clone** the repository (or pull it if already cloned).
2. **Parse** every `.py` file with Python's `ast` module. Files with syntax errors are skipped and logged.
3. **Draw UML**: class diagram and package diagram, in PlantUML (`.puml`) and Mermaid (`.mmd`).
4. **Find code smells**: Long Method, God Class, High Coupling, Duplicate Code (thresholds configurable).
5. **Measure**: lines of code, classes, methods, cyclomatic complexity per method, coupling per module.
6. **Refactor** automatically: Rename and Extract Method, with undo and a before/after metrics table.
7. **Report**: `report.html`, `report.txt`, `metrics.json`, `smells.json`.

## Install

Requires Python 3.10+ and Git.

```bash
git clone https://github.com/MUhHHAMKABEER/codelens-lite.git
cd codelens-lite
pip install -e ".[dev]"
```

## Use

```bash
# analyze a GitHub repository (or a local folder)
codelens analyze https://github.com/tartley/colorama

# change thresholds from the command line (or edit config.json)
codelens analyze ./my_project --max-method-lines 40 --max-complexity 12

# git helpers
codelens branches https://github.com/tartley/colorama
codelens pull workspace/colorama

# refactorings (each prints a before/after metrics table)
codelens rename  workspace/colorama old_name new_name
codelens extract workspace/colorama colorama/initialise.py just_fix_windows_console 79 87 _wrap_streams
codelens undo    workspace/colorama
```

Results are written to `codelens_output/<repo>/`. Open `report.html` in a browser to see the
smells, metrics and rendered diagrams.

## Configuration (`config.json`)

| Key | CLI option | Default |
|---|---|---|
| `long_method.max_lines` | `--max-method-lines` | 30 |
| `long_method.max_complexity` | `--max-complexity` | 10 |
| `god_class.max_methods` | `--max-methods` | 15 |
| `god_class.max_loc` | `--max-class-loc` | 400 |
| `high_coupling.max_imports` | `--max-imports` | 8 |
| `duplicate_code.min_lines` | `--duplicate-lines` | 5 |

## Design

```
codelens/
  cli/        main.py                      # entry point and commands
  git_ops/    repo_manager.py              # clone, pull, branches
  parser/     models.py, base.py, python_parser.py, parser_factory.py
  analyzer/   metrics.py, rules.py, smell_detector.py
  refactor/   command.py, rename.py, extract_method.py, refactorer.py
  uml/        diagram_generator.py, plantuml_writer.py
  report/     summary.py
tests/
docs/         SCD document, slides, diagrams, case study data
```

Design patterns:

| Pattern | Where |
|---|---|
| Factory | `ParserFactory` returns the parser for a language |
| Strategy | each smell is a `SmellRule` plugged into `SmellDetector` |
| Visitor | `ModelVisitor` subclasses compute metrics and build the class diagram |
| Command | each refactoring is a `RefactorCommand` with `execute()` and `undo()` |

## Quality checks

```bash
black --check codelens tests
pylint codelens            # 9.99/10
pytest --cov=codelens      # 43 tests, 97% coverage
```

GitHub Actions runs all three on every push and pull request (`.github/workflows/ci.yml`).

## Screenshots

Add screenshots here: the console summary and `report.html` (see `docs/self_analysis/`).

## Documents

- `docs/SCD_Document_CodeLens_Lite.docx`: SCD document
- `docs/CodeLens_Lite_Presentation.pptx`: presentation
- `docs/diagrams/`: diagram sources (`.mmd`) and images
- `docs/case_study/`: before/after analysis of the colorama refactoring case study

## Acknowledgement

An AI assistant (Claude, by Anthropic) helped write the code, tests and documents.
Both team members reviewed the work.
