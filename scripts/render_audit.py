#!/usr/bin/env python3
"""Render a validated report and audit ledger as deterministic standalone HTML."""

from __future__ import annotations

import argparse
import html
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from auditlib import (
    AuditValidationError,
    classify_finding,
    load_json,
    validate_audit,
    validate_inventory_for_report,
)


ROOT = Path(__file__).resolve().parent.parent
TOKEN_RE = re.compile(r"@@FCR_CITE_(\d{4,})@@")
TABLE_SEPARATOR_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?(?:\s*\|\s*:?-{3,}:?)+\s*\|?\s*$")


def _inject_citation_tokens(text: str, citations: list[dict[str, Any]]) -> str:
    output = text
    for citation in reversed(citations):
        token = f"@@FCR_CITE_{citation['ordinal']:04d}@@"
        output = output[: citation["start"]] + token + output[citation["end"] :]
    return output


def _inline(text: str, citation_by_ordinal: dict[int, dict[str, Any]]) -> str:
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"__([^_]+)__", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)

    def replace_token(match: re.Match[str]) -> str:
        ordinal = int(match.group(1))
        citation = citation_by_ordinal[ordinal]
        return (
            f'<a class="source-link" data-audit="{html.escape(citation["citation_id"], quote=True)}" '
            f'href="{html.escape(citation["url"], quote=True)}" target="_blank" '
            f'rel="noopener noreferrer">{html.escape(citation["label"])}</a>'
        )

    return TOKEN_RE.sub(replace_token, escaped)


def _split_table_row(line: str) -> list[str]:
    stripped = line.strip().strip("|")
    return [cell.strip() for cell in stripped.split("|")]


def _is_block_start(lines: list[str], index: int) -> bool:
    line = lines[index]
    stripped = line.lstrip()
    if not stripped:
        return True
    if stripped.startswith(("#", "```", "~~~", "> ", "- ", "* ", "+ ")):
        return True
    if re.match(r"\d+\.\s+", stripped):
        return True
    return index + 1 < len(lines) and "|" in line and TABLE_SEPARATOR_RE.match(lines[index + 1]) is not None


def render_markdown(text: str, inventory: dict[str, Any]) -> str:
    citations = inventory["citations"]
    citation_by_ordinal = {item["ordinal"]: item for item in citations}
    tokenized = _inject_citation_tokens(text, citations)
    lines = tokenized.splitlines()
    output: list[str] = []
    index = 0

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            index += 1
            continue

        if stripped.startswith(("```", "~~~")):
            fence = stripped[:3]
            language = stripped[3:].strip()
            index += 1
            code_lines: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith(fence):
                code_lines.append(lines[index])
                index += 1
            if index < len(lines):
                index += 1
            language_attr = f' class="language-{html.escape(language, quote=True)}"' if language else ""
            output.append(f"<pre><code{language_attr}>{html.escape(chr(10).join(code_lines))}</code></pre>")
            continue

        heading = re.match(r"^(#{1,6})\s+(.+)$", line)
        if heading:
            level = len(heading.group(1))
            output.append(f"<h{level}>{_inline(heading.group(2), citation_by_ordinal)}</h{level}>")
            index += 1
            continue

        if index + 1 < len(lines) and "|" in line and TABLE_SEPARATOR_RE.match(lines[index + 1]):
            headers = _split_table_row(line)
            index += 2
            rows: list[list[str]] = []
            while index < len(lines) and "|" in lines[index] and lines[index].strip():
                rows.append(_split_table_row(lines[index]))
                index += 1
            head_html = "".join(f"<th>{_inline(cell, citation_by_ordinal)}</th>" for cell in headers)
            body_html = "".join(
                "<tr>" + "".join(f"<td>{_inline(cell, citation_by_ordinal)}</td>" for cell in row) + "</tr>"
                for row in rows
            )
            output.append(f"<div class=\"table-wrap\"><table><thead><tr>{head_html}</tr></thead><tbody>{body_html}</tbody></table></div>")
            continue

        if re.match(r"^\s*[-*+]\s+", line):
            items: list[str] = []
            while index < len(lines):
                item = re.match(r"^\s*[-*+]\s+(.+)$", lines[index])
                if not item:
                    break
                items.append(f"<li>{_inline(item.group(1), citation_by_ordinal)}</li>")
                index += 1
            output.append("<ul>" + "".join(items) + "</ul>")
            continue

        if re.match(r"^\s*\d+\.\s+", line):
            items = []
            while index < len(lines):
                item = re.match(r"^\s*\d+\.\s+(.+)$", lines[index])
                if not item:
                    break
                items.append(f"<li>{_inline(item.group(1), citation_by_ordinal)}</li>")
                index += 1
            output.append("<ol>" + "".join(items) + "</ol>")
            continue

        if line.lstrip().startswith("> "):
            quoted: list[str] = []
            while index < len(lines) and lines[index].lstrip().startswith("> "):
                quoted.append(lines[index].lstrip()[2:])
                index += 1
            output.append(f"<blockquote>{_inline(' '.join(quoted), citation_by_ordinal)}</blockquote>")
            continue

        paragraph = [line.strip()]
        index += 1
        while index < len(lines) and lines[index].strip() and not _is_block_start(lines, index):
            paragraph.append(lines[index].strip())
            index += 1
        output.append(f"<p>{_inline(' '.join(paragraph), citation_by_ordinal)}</p>")

    rendered = "\n".join(output)
    rendered_ids = set(re.findall(r'data-audit="(cite-\d+)"', rendered))
    expected_ids = {item["citation_id"] for item in citations}
    if rendered_ids != expected_ids:
        raise AuditValidationError(["rendered report citation wiring is incomplete"])
    return rendered


def _card_status_label(status: str) -> str:
    return {
        "supported": "Supported",
        "partial": "Partial / qualified",
        "contradicted": "Contradicted",
        "broken": "Broken link",
        "restricted": "Access restricted",
    }[status]


def _pretty(value: str) -> str:
    return value.replace("_", " ").replace("paywall", "paywall").title()


def _render_card(finding: dict[str, Any], ordinal: int, total: int) -> str:
    status = classify_finding(finding)
    checked_url = finding.get("checked_url")
    checked_link = ""
    if checked_url and checked_url != finding["url"]:
        checked_link = (
            f'<a class="checked-link" href="{html.escape(checked_url, quote=True)}" '
            f'target="_blank" rel="noopener noreferrer">Open checked alternative ↗</a>'
        )
    return f"""
<article class="audit-card" data-target="{html.escape(finding['citation_id'], quote=True)}" data-status="{status}" tabindex="0" role="button">
  <div class="card-top"><span class="status-badge">{_card_status_label(status)}</span><span class="source-num">{ordinal} / {total}</span></div>
  <h3>{html.escape(finding['claim'])}</h3>
  <dl class="finding"><dt>Source says</dt><dd>{html.escape(finding['support']['source_says'])}</dd></dl>
  <dl class="finding gap"><dt>Gap</dt><dd>{html.escape(finding['support']['gap'])}</dd></dl>
  <dl class="finding"><dt>Access</dt><dd><b>{_pretty(finding['access']['status'])}</b> · {html.escape(finding['access']['detail'])}</dd></dl>
  <div class="card-foot">
    <span>{_pretty(finding['evidence_type'])} · {finding['confidence']['level'].title()} confidence</span>
    <span class="jump-hint">Locate citation →</span>
  </div>
  <p class="confidence-note">{html.escape(finding['confidence']['rationale'])}</p>
  {checked_link}
</article>""".strip()


def render_document(report_html: str, inventory: dict[str, Any], audit: dict[str, Any]) -> str:
    css = (ROOT / "assets" / "audit.css").read_text(encoding="utf-8")
    javascript = (ROOT / "assets" / "audit.js").read_text(encoding="utf-8")
    findings_by_id = {item["citation_id"]: item for item in audit["findings"]}
    severity = {"contradicted": 0, "broken": 1, "partial": 2, "restricted": 3, "supported": 4}
    ordered_citations = sorted(
        inventory["citations"],
        key=lambda item: (severity[classify_finding(findings_by_id[item["citation_id"]])], item["ordinal"]),
    )
    cards = "\n".join(
        _render_card(findings_by_id[item["citation_id"]], item["ordinal"], inventory["citation_count"])
        for item in ordered_citations
    )
    counts = Counter(classify_finding(item) for item in audit["findings"])
    summary_chips = "".join(
        f'<span class="summary-chip {status}"><b>{counts.get(status, 0)}</b> {_card_status_label(status).lower()}</span>'
        for status in ("contradicted", "broken", "partial", "restricted", "supported")
    )
    title = inventory["report"]["title"]
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Interactive citation audit for {html.escape(title, quote=True)}">
  <title>Citation Audit · {html.escape(title)}</title>
  <style>\n{css}\n  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand"><div class="brand-mark">FC</div><div><strong>Citation Audit Desk</strong><span>{html.escape(audit['audit_date'])} · {inventory['citation_count']} citations · {inventory['unique_source_count']} sources</span></div></div>
    <div class="summary" aria-label="Audit summary">{summary_chips}</div>
  </header>
  <main class="workspace">
    <section class="pane report-pane" aria-labelledby="report-title">
      <header class="pane-head"><div><p class="eyebrow">Original report</p><h2 id="report-title">{html.escape(title)}</h2><p>Links open the cited webpages in a new tab.</p></div></header>
      <div class="report-scroll" id="reportScroll"><article class="report">{report_html}</article></div>
    </section>
    <aside class="pane audit-pane" aria-labelledby="audit-title">
      <header class="pane-head"><div><p class="eyebrow">Evidence review</p><h2 id="audit-title">Claim-to-source findings</h2><p>{html.escape(audit['summary']['overall_assessment'])}</p></div></header>
      <div class="audit-scroll">
        <div class="audit-tools"><label class="search-wrap"><span class="sr-only">Search findings</span><input id="auditSearch" type="search" placeholder="Search claims, sources, or gaps…" autocomplete="off"></label>
          <div class="filters" role="group" aria-label="Filter findings">
            <button class="filter" type="button" data-filter="all" aria-pressed="true">All</button>
            <button class="filter" type="button" data-filter="contradicted" aria-pressed="false">Contradicted</button>
            <button class="filter" type="button" data-filter="broken" aria-pressed="false">Broken</button>
            <button class="filter" type="button" data-filter="partial" aria-pressed="false">Partial</button>
            <button class="filter" type="button" data-filter="restricted" aria-pressed="false">Restricted</button>
            <button class="filter" type="button" data-filter="supported" aria-pressed="false">Supported</button>
          </div>
        </div>
        <div class="audit-list" id="auditList">{cards}</div>
        <div class="empty" id="emptyState">No findings match this filter.</div>
        <p class="method-note">{html.escape(audit['summary']['methodology_note'])}</p>
      </div>
    </aside>
  </main>
  <script>\n{javascript}\n  </script>
</body>
</html>\n"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("audit", type=Path)
    parser.add_argument("--output", "-o", type=Path, default=Path("review.html"))
    args = parser.parse_args()
    try:
        report_text = args.report.read_text(encoding="utf-8")
        inventory = load_json(args.inventory)
        audit = load_json(args.audit)
        inventory_errors = validate_inventory_for_report(report_text, inventory)
        if inventory_errors:
            raise AuditValidationError(inventory_errors)
        validate_audit(inventory, audit)
        report_html = render_markdown(report_text, inventory)
        document = render_document(report_html, inventory, audit)
        args.output.write_text(document, encoding="utf-8")
    except (OSError, ValueError, AuditValidationError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {args.output} ({len(document.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

