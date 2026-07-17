---
name: fact-check-report
description: Audit every external hyperlink and its associated claim in a Markdown report, classify accessibility, claim support, evidence type, and confidence, then generate a deterministic interactive two-column HTML review. Use for citation audits, source verification, fact-checking linked reports, claim-to-source entailment checks, paywall/accessibility reviews, or evidence-quality reports where agents should perform judgment and code should enforce complete coverage and render the final artifact.
---

# Fact Check Report

Produce an auditable evidence ledger with agent judgment and a reproducible HTML review with bundled code. Keep source inspection probabilistic; keep coverage, validation, and presentation deterministic.

## Required outcomes

A successful run has all of these properties:

- Every external Markdown link occurrence has one stable `citation_id`, including repeated URLs used for different claims.
- Every citation has exactly one audit finding. No finding may refer to a different URL than its inventory entry.
- Accessibility, claim support, evidence type, and confidence are separate judgments.
- The evidence ledger distinguishes what the source says from the report's claim and states the gap explicitly.
- The renderer rejects stale report hashes, missing or duplicate findings, unknown enum values, empty rationales, and URL mismatches.
- The final HTML is self-contained, deterministic for identical inputs, and preserves working source links.
- Selecting an audit card highlights and scrolls to the corresponding citation in the rendered report.
- Claims that cannot be checked remain explicit `not_verifiable` findings; they are never silently omitted.

## Inputs and outputs

Use these default filenames unless the user specifies others:

| Artifact | Owner | Purpose |
|---|---|---|
| `report.md` | User | Original report; do not repair it in place. |
| `source_inventory.json` | Code | Deterministic inventory of every citation occurrence. |
| `audit.json` | Agent | Evidence judgments conforming to the contract. |
| `review.html` | Code | Deterministic interactive audit viewer. |

Read [references/methodology.md](references/methodology.md) before auditing sources. Consult [references/audit-schema.json](references/audit-schema.json) and [references/audit-example.json](references/audit-example.json) when authoring `audit.json`.

## Deterministic pipeline

Run Python only from an active project virtual environment when workspace rules require one.

```bash
python scripts/build_inventory.py report.md --output source_inventory.json
python scripts/validate_audit.py source_inventory.json audit.json
python scripts/render_audit.py report.md source_inventory.json audit.json --output review.html
```

The order is a dependency, not a suggested reasoning process: the inventory defines the IDs the agent must audit, and validation must pass before rendering.

## Agent-owned fact check

Inspect the exact URL first. Record the observed accessibility of that URL independently from whether another copy or corrected URL supports the claim. Use authoritative primary sources when available, but judge entailment rather than domain reputation.

For each `citation_id`, write one finding that answers:

- What precise claim is this citation being asked to support?
- What content was actually accessible at the exact URL?
- What does the accessible source say?
- Does it fully support, partly support, fail to support, contradict, or leave the claim unverifiable?
- Is the evidence a primary fact, secondary report, calculation, attributed statement, forecast, opinion, allegation, author inference, or mixture?
- How confident is the citation-match judgment, and why?

Parallelize independent source checks only when the active environment and user authorization permit it. Consolidate all findings against the same inventory; do not allow separate workers to invent IDs or schemas.

## Boundaries

- Do not rewrite the report during the audit. Put corrections in `audit.json`.
- Do not treat HTTP 200 as proof that substantive content is readable.
- Do not infer what an unseen paywalled body contains or lacks.
- Do not treat a source's existence, prestige, or topical relevance as claim support.
- Do not collapse repeated uses of one URL when the associated claims differ.
- Do not label forecasts, allegations, management expectations, or analyst views as observed facts.
- Do not convert absence of evidence into evidence of absence.
- Do not assign confidence to the truth of an allegation. Confidence describes the audit judgment that the source reports the allegation.
- Do not hand-edit generated inventory or HTML to make validation pass. Fix the report input, audit ledger, or renderer.

## Verification

Run the repository tests after changing scripts, assets, or schemas:

```bash
python -m unittest discover -s tests -v
```

For a completed user run, validation and rendering must both exit zero. Render the same inputs twice when determinism is material and compare their SHA-256 hashes.

## Known failure modes captured from real use

- A dynamic index can move historical entries to another page. Record the exact-link gap even when the underlying observations are recoverable elsewhere.
- A trailing punctuation character can make the cited URL fail while a corrected URL supports the prose. Preserve both facts.
- Month-scoped market-data URLs may expose only one endpoint needed for a multi-date return. Correct arithmetic does not make the citation complete.
- A filing may lack the requested forward guidance while still containing recent operating data. Narrow negative claims to what is truly absent.
- One source reused twice can fully support one nearby claim and contradict another. Audit citation occurrences, not unique domains.
