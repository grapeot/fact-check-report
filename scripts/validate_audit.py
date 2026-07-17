#!/usr/bin/env python3
"""Validate an agent-authored audit ledger against a citation inventory."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from auditlib import AuditValidationError, load_json, validate_audit


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("audit", type=Path)
    args = parser.parse_args()
    try:
        inventory = load_json(args.inventory)
        audit = load_json(args.audit)
        validate_audit(inventory, audit)
    except (OSError, ValueError, AuditValidationError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(
        f"PASS: {len(audit['findings'])} findings cover "
        f"{inventory['citation_count']} citations"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
