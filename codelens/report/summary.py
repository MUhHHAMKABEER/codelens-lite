"""Text and HTML reports of metrics, smells and diagrams."""

import html
import json
from collections import Counter
from pathlib import Path

MERMAID_CDN = "https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"


class AnalysisResult:
    """Everything one analysis run produced."""

    def __init__(self, name, project, metrics, smells, diagrams):
        self.name = name
        self.project = project
        self.metrics = metrics
        self.smells = smells
        self.diagrams = diagrams  # {"class_diagram.puml": text, ...}

    def smell_counts(self):
        """{smell kind: count}."""
        return dict(Counter(smell.kind for smell in self.smells))


def text_summary(result, top=10):
    """Short plain-text report for the console and report.txt."""
    summary = result.metrics.summary()
    lines = [f"CodeLens Lite report: {result.name}", "=" * 50]
    lines.extend(f"{key.replace('_', ' ').title():<18}{value}" for key, value in summary.items())
    lines.append(f"{'Skipped Files':<18}{len(result.project.skipped_files)}")
    lines.append("")
    lines.append(f"Smells found: {len(result.smells)}")
    for kind, count in sorted(result.smell_counts().items()):
        lines.append(f"  {kind:<16}{count}")
    lines.append("")
    lines.append(f"Top {top} smells:")
    for smell in result.smells[:top]:
        lines.append(f"  [{smell.kind}] {smell.location} - {smell.message}")
    worst = sorted(result.metrics.methods, key=lambda m: -m["complexity"])[:5]
    if worst:
        lines.append("")
        lines.append("Most complex methods:")
        lines.extend(
            f"  {m['complexity']:>3}  {m['module']}.{m['name']} (line {m['line']})" for m in worst
        )
    return "\n".join(lines) + "\n"


def _table(headers, rows):
    head = "".join(f"<th>{html.escape(str(h))}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


_STYLE = """
body{font-family:system-ui,Segoe UI,sans-serif;margin:2rem auto;max-width:1100px;
color:#1d1d1f;padding:0 1rem}
h1{margin-bottom:.2rem}.sub{color:#666;margin-top:0}
.cards{display:flex;gap:1rem;flex-wrap:wrap}
.card{border:1px solid #ddd;border-radius:8px;padding:.8rem 1.2rem;min-width:120px}
.card b{display:block;font-size:1.6rem}
table{border-collapse:collapse;width:100%;margin:1rem 0;font-size:.9rem}
th,td{border-bottom:1px solid #e5e5e5;padding:.4rem .6rem;text-align:left}
th{background:#f5f5f7}
.mermaid{border:1px solid #ddd;border-radius:8px;padding:1rem;overflow:auto}
"""


def html_report(result, max_diagram_classes=80):
    """Full HTML report; Mermaid diagrams render in the browser."""
    summary = result.metrics.summary()
    cards = "".join(
        f'<div class="card"><b>{value}</b>{key.replace("_", " ")}</div>'
        for key, value in dict(summary, smells=len(result.smells)).items()
    )
    smell_rows = [(s.kind, s.location, s.message) for s in result.smells]
    module_rows = [
        (m.module, m.loc, m.classes, m.methods, m.coupling, m.avg_complexity, m.max_complexity)
        for m in result.metrics.modules
    ]
    method_rows = [
        (m["module"], m["name"], m["line"], m["loc"], m["complexity"])
        for m in sorted(result.metrics.methods, key=lambda m: -m["complexity"])[:25]
    ]
    skipped_rows = [(s["file"], s["error"]) for s in result.project.skipped_files]

    diagrams = ""
    for name, text in result.diagrams.items():
        if not name.endswith(".mmd"):
            continue
        title = name.removesuffix(".mmd").replace("_", " ").title()
        if name.startswith("class") and len(result.project.all_classes()) > max_diagram_classes:
            diagrams += (
                f"<h3>{title}</h3><p>Too many classes to draw here; "
                f"open <code>{name}</code> or the .puml file.</p>"
            )
            continue
        diagrams += f'<h3>{title}</h3><pre class="mermaid">{html.escape(text)}</pre>'
    files = "".join(f"<li><code>{html.escape(n)}</code></li>" for n in result.diagrams)

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>CodeLens Lite - {html.escape(result.name)}</title>
<style>{_STYLE}</style></head><body>
<h1>CodeLens Lite report</h1><p class="sub">{html.escape(result.name)}</p>
<div class="cards">{cards}</div>
<h2>Code smells ({len(result.smells)})</h2>
{_table(["Smell", "Location", "Details"], smell_rows) if smell_rows else "<p>None found.</p>"}
<h2>Module metrics</h2>
{_table(["Module", "LOC", "Classes", "Methods", "Coupling", "Avg CC", "Max CC"], module_rows)}
<h2>Most complex methods</h2>
{_table(["Module", "Method", "Line", "LOC", "Complexity"], method_rows)}
<h2>Diagrams</h2>{diagrams}<p>Diagram files:</p><ul>{files}</ul>
<h2>Skipped files ({len(skipped_rows)})</h2>
{_table(["File", "Error"], skipped_rows) if skipped_rows else "<p>None.</p>"}
<script src="{MERMAID_CDN}"></script>
<script>mermaid.initialize({{startOnLoad:true,maxTextSize:200000}});</script>
</body></html>
"""


def write_reports(result, out_dir):
    """Write report.html, report.txt, JSON data and diagram files. Returns paths."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, text in result.diagrams.items():
        (out / name).write_text(text, encoding="utf-8")
        written.append(out / name)
    files = {
        "report.html": html_report(result),
        "report.txt": text_summary(result),
        "metrics.json": json.dumps(result.metrics.to_dict(), indent=2),
        "smells.json": json.dumps([s.to_dict() for s in result.smells], indent=2),
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8")
        written.append(out / name)
    return written
