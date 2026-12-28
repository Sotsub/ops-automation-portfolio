"""Render a demo report as HTML and PDF."""

import subprocess
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from reports.narrative import LABELS, describe


def html_report(result, changes, summary, freshness, dashboard):
    if urlsplit(dashboard).scheme not in {"http", "https"} or not urlsplit(dashboard).netloc:
        raise ValueError("Provide the full Metabase dashboard URL.")

    def cell(value):
        return "Unavailable" if value is None else escape(str(value))

    rows = []
    bars = []
    for reading in result.readings:
        label, unit = LABELS[reading.metric]
        rows.append(
            f"<tr><td>{label}{unit}</td><td>{reading.period}</td>"
            f"<td>{cell(reading.value)}</td><td>{cell(reading.previous_period)}</td>"
            f"<td>{cell(reading.previous)}</td></tr>"
        )
        if reading.value is None or reading.previous is None:
            continue
        scale = max(abs(reading.value), abs(reading.previous))
        for period, value in [
            (reading.previous_period, reading.previous),
            (reading.period, reading.value),
        ]:
            width = int(20 * abs(value) / scale) if scale else 0
            bars.append(
                f"<p>{label} · {period} · {value}{unit}<br>"
                f"<span style='color:#186f6a'>{'■' * width}</span></p>"
            )
    overview = (
        " ".join(summary["highlights"])
        if summary
        else ("The table gives the verified figures for this reporting period.")
    )
    items = "".join(f"<li>{escape(describe(item))} ({item.severity})</li>" for item in changes)
    questions = "".join(f"<li>{escape(q)}</li>" for q in summary["questions"]) if summary else ""
    return f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8">
<title>Bluefield {result.definition.department.title()} report</title>
<body style="font-family:Arial,sans-serif;color:#17364a">
<p><strong>BLUEFIELD SUPPLY CO. · DEMO DATA</strong></p>
<h1>{result.definition.department.title()} report</h1>
<p>{escape(overview)}</p>
<p>Reporting tables built at {escape(str(freshness))} UTC.</p>
<h2>Key measures</h2>
<table border="1" cellpadding="6"><tr><th>Measure</th><th>Period</th><th>Value</th>
<th>Comparison period</th><th>Comparison</th></tr>{"".join(rows)}</table>
<h2>Monthly comparisons</h2>
{"".join(bars) or "<p>No comparable monthly values.</p>"}
<h2>Findings</h2><ul>{items or "<li>No findings.</li>"}</ul>
{"<h2>Management questions</h2><ul>" + questions + "</ul>" if questions else ""}
<p><a href="{escape(dashboard, quote=True)}">Open the Metabase dashboard</a></p>
</body></html>"""


def render_pdf(html: str) -> bytes:
    with TemporaryDirectory() as folder:
        root = Path(folder)
        source = root / "report.html"
        source.write_text(html, encoding="utf-8")
        subprocess.run(
            [
                "libreoffice",
                f"-env:UserInstallation={(root / 'profile').as_uri()}",
                "--headless",
                "--convert-to",
                "pdf:writer_web_pdf_Export",
                "--outdir",
                folder,
                str(source),
            ],
            check=True,
            capture_output=True,
            timeout=45,
        )
        pdf = (root / "report.pdf").read_bytes()
        if not pdf.startswith(b"%PDF-"):
            raise ValueError("Renderer returned an invalid PDF.")
        return pdf
