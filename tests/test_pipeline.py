from __future__ import annotations

import copy
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from auditlib import (  # noqa: E402
    AuditValidationError,
    build_inventory,
    classify_finding,
    validate_audit,
    validate_inventory_for_report,
)
from render_audit import render_document, render_markdown  # noqa: E402


REPORT = """# Small evidence report

Revenue rose 20% according to [company data](https://example.com/data).

The same page forecasts 31–38% growth ([forecast](https://example.com/data)).

A corrected release supports the timing ([release](https://example.com/release.)).
"""


def make_audit(inventory: dict) -> dict:
    configurations = [
        ("full", "open", "primary_fact"),
        ("contradicted", "open", "forecast"),
        ("full", "broken", "primary_fact"),
    ]
    findings = []
    for citation, (support_status, access_status, evidence_type) in zip(
        inventory["citations"], configurations, strict=True
    ):
        findings.append(
            {
                "citation_id": citation["citation_id"],
                "source_id": citation["source_id"],
                "url": citation["url"],
                "claim": citation["claim_context"],
                "checked_url": "https://example.com/release" if access_status == "broken" else None,
                "access": {
                    "status": access_status,
                    "http_status": 404 if access_status == "broken" else 200,
                    "detail": "Observed directly during the audit.",
                },
                "support": {
                    "status": support_status,
                    "source_says": "The accessible source provides the audited value.",
                    "gap": "None." if support_status == "full" else "The source states a different range.",
                },
                "evidence_type": evidence_type,
                "confidence": {
                    "level": "high",
                    "rationale": "The relevant text was directly accessible and unambiguous.",
                },
                "notes": [],
            }
        )
    return {
        "schema_version": "1.0",
        "report_sha256": inventory["report"]["sha256"],
        "audit_date": "2026-07-16",
        "summary": {
            "overall_assessment": "One claim is contradicted and one exact URL is broken.",
            "methodology_note": "Confidence measures citation-match certainty.",
        },
        "findings": findings,
    }


class PipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.inventory = build_inventory(REPORT)
        self.audit = make_audit(self.inventory)

    def test_inventory_tracks_occurrences_and_unique_sources(self) -> None:
        self.assertEqual(self.inventory["citation_count"], 3)
        self.assertEqual(self.inventory["unique_source_count"], 2)
        self.assertEqual(self.inventory["citations"][0]["source_id"], "src-001")
        self.assertEqual(self.inventory["citations"][1]["source_id"], "src-001")
        self.assertNotEqual(
            self.inventory["citations"][0]["citation_id"],
            self.inventory["citations"][1]["citation_id"],
        )

    def test_validation_rejects_missing_and_stale_evidence(self) -> None:
        incomplete = copy.deepcopy(self.audit)
        incomplete["findings"].pop()
        with self.assertRaisesRegex(AuditValidationError, "missing findings for: cite-003"):
            validate_audit(self.inventory, incomplete)
        self.assertTrue(validate_inventory_for_report(REPORT + "\nChanged.\n", self.inventory))

    def test_status_is_derived_from_access_and_support(self) -> None:
        statuses = [classify_finding(item) for item in self.audit["findings"]]
        self.assertEqual(statuses, ["supported", "contradicted", "broken"])

    def test_render_is_deterministic_and_wires_every_citation(self) -> None:
        validate_audit(self.inventory, self.audit)
        report_html = render_markdown(REPORT, self.inventory)
        first = render_document(report_html, self.inventory, self.audit)
        second = render_document(report_html, self.inventory, self.audit)
        self.assertEqual(hashlib.sha256(first.encode()).digest(), hashlib.sha256(second.encode()).digest())
        for citation in self.inventory["citations"]:
            citation_id = citation["citation_id"]
            self.assertIn(f'data-audit="{citation_id}"', first)
            self.assertIn(f'data-target="{citation_id}"', first)
        self.assertIn("https://example.com/release.", first)
        self.assertIn("https://example.com/release", first)


if __name__ == "__main__":
    unittest.main()
