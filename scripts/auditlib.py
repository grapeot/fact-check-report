#!/usr/bin/env python3
"""Shared inventory and validation logic for fact-check-report."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "1.0"
ACCESS_STATUSES = {
    "open",
    "partial_paywall",
    "paywalled",
    "access_controlled",
    "bot_blocked",
    "broken",
    "not_checked",
}
SUPPORT_STATUSES = {"full", "partial", "none", "contradicted", "not_verifiable"}
EVIDENCE_TYPES = {
    "primary_fact",
    "secondary_fact",
    "derived_calculation",
    "attributed_statement",
    "forecast",
    "opinion",
    "allegation",
    "author_inference",
    "mixed",
}
CONFIDENCE_LEVELS = {"high", "medium", "low"}


class AuditValidationError(ValueError):
    """Raised when an inventory or audit ledger violates the contract."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("\n".join(errors))


def load_json(path: str | Path) -> dict[str, Any]:
    with Path(path).open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise AuditValidationError([f"{path}: top-level JSON value must be an object"])
    return value


def write_json(path: str | Path, value: dict[str, Any]) -> None:
    Path(path).write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def report_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _fenced_code_ranges(text: str) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    offset = 0
    opened_at: int | None = None
    fence_char: str | None = None
    fence_len = 0
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            marker = stripped[0]
            count = len(stripped) - len(stripped.lstrip(marker))
            if opened_at is None:
                opened_at = offset
                fence_char = marker
                fence_len = count
            elif marker == fence_char and count >= fence_len:
                ranges.append((opened_at, offset + len(line)))
                opened_at = None
                fence_char = None
                fence_len = 0
        offset += len(line)
    if opened_at is not None:
        ranges.append((opened_at, len(text)))
    return ranges


def _inside_ranges(position: int, ranges: list[tuple[int, int]]) -> bool:
    return any(start <= position < end for start, end in ranges)


def _inside_inline_code(text: str, position: int) -> bool:
    line_start = text.rfind("\n", 0, position) + 1
    prefix = text[line_start:position]
    return prefix.count("`") % 2 == 1


def _find_label_end(text: str, start: int) -> int | None:
    escaped = False
    for index in range(start + 1, len(text)):
        char = text[index]
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
        elif char == "]" and index + 1 < len(text) and text[index + 1] == "(":
            return index
    return None


def _find_url_end(text: str, start: int) -> int | None:
    depth = 0
    escaped = False
    for index in range(start, len(text)):
        char = text[index]
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
        elif char == "(":
            depth += 1
        elif char == ")":
            if depth == 0:
                return index
            depth -= 1
        elif char in "\r\n" and depth == 0:
            return None
    return None


def extract_markdown_links(text: str) -> list[dict[str, Any]]:
    """Extract external Markdown link occurrences outside code fences/spans."""

    links: list[dict[str, Any]] = []
    fenced = _fenced_code_ranges(text)
    index = 0
    while index < len(text):
        if text[index] != "[" or (index > 0 and text[index - 1] == "!"):
            index += 1
            continue
        if _inside_ranges(index, fenced) or _inside_inline_code(text, index):
            index += 1
            continue
        label_end = _find_label_end(text, index)
        if label_end is None:
            index += 1
            continue
        url_start = label_end + 2
        url_end = _find_url_end(text, url_start)
        if url_end is None:
            index += 1
            continue
        url = text[url_start:url_end].strip()
        if not url.startswith(("http://", "https://")):
            index = url_end + 1
            continue
        links.append(
            {
                "label": text[index + 1 : label_end],
                "url": url,
                "start": index,
                "end": url_end + 1,
                "line": text.count("\n", 0, index) + 1,
            }
        )
        index = url_end + 1
    return links


def _claim_context(text: str, start: int) -> str:
    line_start = text.rfind("\n", 0, start) + 1
    line_end = text.find("\n", start)
    if line_end == -1:
        line_end = len(text)
    line = text[line_start:line_end]
    if "|" in line:
        return line.strip()

    block_start = text.rfind("\n\n", 0, start)
    block_start = 0 if block_start == -1 else block_start + 2
    block_end = text.find("\n\n", start)
    block_end = len(text) if block_end == -1 else block_end
    return " ".join(part.strip() for part in text[block_start:block_end].splitlines()).strip()


def _report_title(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return "Fact-check report"


def build_inventory(text: str, report_path: str = "report.md") -> dict[str, Any]:
    raw_links = extract_markdown_links(text)
    source_ids: dict[str, str] = {}
    source_citations: dict[str, list[str]] = {}
    citations: list[dict[str, Any]] = []

    for ordinal, link in enumerate(raw_links, start=1):
        url = link["url"]
        if url not in source_ids:
            source_id = f"src-{len(source_ids) + 1:03d}"
            source_ids[url] = source_id
            source_citations[source_id] = []
        source_id = source_ids[url]
        citation_id = f"cite-{ordinal:03d}"
        source_citations[source_id].append(citation_id)
        citations.append(
            {
                "citation_id": citation_id,
                "source_id": source_id,
                "ordinal": ordinal,
                "label": link["label"],
                "url": url,
                "line": link["line"],
                "start": link["start"],
                "end": link["end"],
                "claim_context": _claim_context(text, link["start"]),
            }
        )

    sources = [
        {
            "source_id": source_id,
            "url": url,
            "citation_ids": source_citations[source_id],
        }
        for url, source_id in source_ids.items()
    ]
    return {
        "schema_version": SCHEMA_VERSION,
        "report": {
            "path": report_path,
            "sha256": report_sha256(text),
            "title": _report_title(text),
        },
        "citation_count": len(citations),
        "unique_source_count": len(sources),
        "citations": citations,
        "sources": sources,
    }


def validate_inventory_for_report(
    text: str, inventory: dict[str, Any]
) -> list[str]:
    errors: list[str] = []
    expected = build_inventory(text, inventory.get("report", {}).get("path", "report.md"))
    if inventory.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"inventory.schema_version must be {SCHEMA_VERSION!r}")
    report = inventory.get("report")
    if not isinstance(report, dict):
        return errors + ["inventory.report must be an object"]
    if report.get("sha256") != expected["report"]["sha256"]:
        errors.append("inventory report hash does not match report.md; rebuild the inventory")
    actual_citations = inventory.get("citations")
    if not isinstance(actual_citations, list):
        return errors + ["inventory.citations must be an array"]
    fields = ("citation_id", "source_id", "ordinal", "label", "url", "line", "start", "end")
    expected_rows = [{key: row[key] for key in fields} for row in expected["citations"]]
    actual_rows = [
        {key: row.get(key) for key in fields} if isinstance(row, dict) else row
        for row in actual_citations
    ]
    if actual_rows != expected_rows:
        errors.append("inventory citation sequence does not match report.md; rebuild the inventory")
    if inventory.get("citation_count") != len(expected_rows):
        errors.append("inventory.citation_count is incorrect")
    if inventory.get("unique_source_count") != len(expected["sources"]):
        errors.append("inventory.unique_source_count is incorrect")
    return errors


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _unknown_keys(value: dict[str, Any], allowed: set[str], label: str) -> list[str]:
    extras = sorted(set(value) - allowed)
    return [f"{label} has unsupported field {key!r}" for key in extras]


def validate_audit(inventory: dict[str, Any], audit: dict[str, Any]) -> None:
    errors: list[str] = []
    errors += _unknown_keys(
        audit,
        {"schema_version", "report_sha256", "audit_date", "summary", "findings"},
        "audit",
    )
    if audit.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"audit.schema_version must be {SCHEMA_VERSION!r}")
    expected_hash = inventory.get("report", {}).get("sha256")
    if audit.get("report_sha256") != expected_hash:
        errors.append("audit.report_sha256 does not match the inventory")
    try:
        parsed_date = date.fromisoformat(audit.get("audit_date", ""))
        if parsed_date.isoformat() != audit.get("audit_date"):
            raise ValueError
    except (TypeError, ValueError):
        errors.append("audit.audit_date must be an ISO date (YYYY-MM-DD)")

    summary = audit.get("summary")
    if not isinstance(summary, dict):
        errors.append("audit.summary must be an object")
    else:
        errors += _unknown_keys(summary, {"overall_assessment", "methodology_note"}, "audit.summary")
        for key in ("overall_assessment", "methodology_note"):
            if not _nonempty(summary.get(key)):
                errors.append(f"audit.summary.{key} must be a non-empty string")

    inventory_citations = inventory.get("citations", [])
    expected_by_id = {
        item["citation_id"]: item for item in inventory_citations if isinstance(item, dict)
    }
    findings = audit.get("findings")
    if not isinstance(findings, list):
        errors.append("audit.findings must be an array")
        findings = []
    seen: set[str] = set()
    allowed_finding = {
        "citation_id",
        "source_id",
        "url",
        "claim",
        "checked_url",
        "access",
        "support",
        "evidence_type",
        "confidence",
        "notes",
    }
    for index, finding in enumerate(findings):
        label = f"audit.findings[{index}]"
        if not isinstance(finding, dict):
            errors.append(f"{label} must be an object")
            continue
        errors += _unknown_keys(finding, allowed_finding, label)
        citation_id = finding.get("citation_id")
        if not _nonempty(citation_id):
            errors.append(f"{label}.citation_id must be a non-empty string")
            continue
        if citation_id in seen:
            errors.append(f"duplicate finding for {citation_id}")
        seen.add(citation_id)
        expected = expected_by_id.get(citation_id)
        if expected is None:
            errors.append(f"{label} references unknown citation_id {citation_id!r}")
        else:
            if finding.get("source_id") != expected["source_id"]:
                errors.append(f"{citation_id}: source_id does not match inventory")
            if finding.get("url") != expected["url"]:
                errors.append(f"{citation_id}: url does not match inventory")
        for key in ("source_id", "url", "claim"):
            if not _nonempty(finding.get(key)):
                errors.append(f"{label}.{key} must be a non-empty string")
        checked_url = finding.get("checked_url")
        if checked_url is not None and not (
            isinstance(checked_url, str) and checked_url.startswith(("http://", "https://"))
        ):
            errors.append(f"{label}.checked_url must be null or an HTTP(S) URL")

        access = finding.get("access")
        if not isinstance(access, dict):
            errors.append(f"{label}.access must be an object")
        else:
            errors += _unknown_keys(access, {"status", "http_status", "detail"}, f"{label}.access")
            if access.get("status") not in ACCESS_STATUSES:
                errors.append(f"{label}.access.status is invalid")
            http_status = access.get("http_status")
            if http_status is not None and not (
                isinstance(http_status, int) and not isinstance(http_status, bool) and 100 <= http_status <= 599
            ):
                errors.append(f"{label}.access.http_status must be null or 100..599")
            if not _nonempty(access.get("detail")):
                errors.append(f"{label}.access.detail must be a non-empty string")

        support = finding.get("support")
        if not isinstance(support, dict):
            errors.append(f"{label}.support must be an object")
        else:
            errors += _unknown_keys(support, {"status", "source_says", "gap"}, f"{label}.support")
            if support.get("status") not in SUPPORT_STATUSES:
                errors.append(f"{label}.support.status is invalid")
            for key in ("source_says", "gap"):
                if not _nonempty(support.get(key)):
                    errors.append(f"{label}.support.{key} must be a non-empty string")

        if finding.get("evidence_type") not in EVIDENCE_TYPES:
            errors.append(f"{label}.evidence_type is invalid")
        confidence = finding.get("confidence")
        if not isinstance(confidence, dict):
            errors.append(f"{label}.confidence must be an object")
        else:
            errors += _unknown_keys(confidence, {"level", "rationale"}, f"{label}.confidence")
            if confidence.get("level") not in CONFIDENCE_LEVELS:
                errors.append(f"{label}.confidence.level is invalid")
            if not _nonempty(confidence.get("rationale")):
                errors.append(f"{label}.confidence.rationale must be a non-empty string")
        notes = finding.get("notes", [])
        if not isinstance(notes, list) or any(not _nonempty(note) for note in notes):
            errors.append(f"{label}.notes must be an array of non-empty strings")

    missing = sorted(set(expected_by_id) - seen)
    if missing:
        errors.append("missing findings for: " + ", ".join(missing))
    if errors:
        raise AuditValidationError(errors)


def classify_finding(finding: dict[str, Any]) -> str:
    """Derive the visual card class without agent-supplied severity."""

    support = finding["support"]["status"]
    access = finding["access"]["status"]
    if support == "contradicted":
        return "contradicted"
    if access == "broken":
        return "broken"
    if access in {"partial_paywall", "paywalled", "access_controlled", "bot_blocked"}:
        return "restricted"
    if support == "full" and access == "open":
        return "supported"
    return "partial"

