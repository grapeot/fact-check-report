# Fact-check methodology

## Judgment unit

The unit of review is a citation occurrence: one Markdown link in one local claim context. A repeated URL receives a new `citation_id` because support depends on the claim attached to that occurrence.

## Accessibility

Record what happened at the exact cited URL on the audit date.

| Status | Meaning |
|---|---|
| `open` | Substantive content was readable without payment or authentication. |
| `partial_paywall` | Headline, metadata, or excerpt was readable; material content was subscriber-only. |
| `paywalled` | Substantive content required payment or subscription. |
| `access_controlled` | Authentication, region, session, or publisher access control prevented direct reading. |
| `bot_blocked` | Automated retrieval was blocked; ordinary public availability may differ. |
| `broken` | The exact URL failed, returned not found, or resolved to unrelated/error content. |
| `not_checked` | No direct accessibility observation was possible. Explain why. |

HTTP status is supporting detail, not the classification itself. Record a corrected, archived, syndicated, or alternate URL in `checked_url` when it helped validate content, but do not overwrite the exact-URL result.

## Claim support

| Status | Meaning |
|---|---|
| `full` | The accessible content entails the material claim with matching scope, subject, time, and modality. |
| `partial` | It supports only part of the claim or requires a material qualification. |
| `none` | It does not supply evidence for the claim. |
| `contradicted` | It states materially incompatible information. |
| `not_verifiable` | Accessible evidence is insufficient to decide. |

Separate claim support from source quality. A primary filing can fail to support a nearby sentence; a secondary article can accurately support the narrower claim that an allegation was reported.

For composite sentences with multiple citations, allocate each source's contribution. Do not require one citation to support content clearly supplied by another, but state the allocation.

## Evidence type

- `primary_fact`: directly observed official data or a primary document's factual disclosure.
- `secondary_fact`: a secondary source's factual reporting.
- `derived_calculation`: arithmetic derived from cited inputs.
- `attributed_statement`: a statement attributed to a named person or organization.
- `forecast`: a forward-looking estimate or expectation.
- `opinion`: analysis, interpretation, or normative judgment from a source.
- `allegation`: an unadjudicated complaint, accusation, or claim of misconduct.
- `author_inference`: the report author's synthesis not directly entailed by the citation.
- `mixed`: materially combines more than one category.

A company filing is primary evidence that the company made a disclosure. Its forecasts and strategic framing are still forecasts or attributed management assertions, not independently verified outcomes.

## Confidence

Confidence measures the strength of the citation-audit judgment, not whether a forecast will occur or an allegation is true.

- `high`: direct content is accessible and the entailment or mismatch is unambiguous.
- `medium`: the judgment relies on partial access, secondary reproduction, translation, ambiguous scope, or incomplete context.
- `low`: only weak snippets, indirect evidence, or uncertain claim boundaries are available.

Always provide a rationale. “High confidence” without the evidence condition is incomplete.

## Minimum research discipline

- Open the exact URL before relying on search snippets.
- Prefer primary sources for underlying facts and calculations.
- Use secondary or syndicated copies transparently when direct access fails.
- Record dates and distinguish publication, event, market-session, and operating-period dates when material.
- Recalculate numerical claims from displayed inputs when possible.
- Preserve raw status codes and access errors in concise form; do not hide them behind generic failure language.
- Treat legal allegations as allegations until a court or regulator establishes otherwise.

