#!/usr/bin/env python3
"""Build a stable citation inventory from a Markdown report."""

from __future__ import annotations

import argparse
from pathlib import Path

from auditlib import build_inventory, write_json


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--output", "-o", type=Path, default=Path("source_inventory.json"))
    args = parser.parse_args()

    text = args.report.read_text(encoding="utf-8")
    inventory = build_inventory(text, args.report.name)
    write_json(args.output, inventory)
    print(
        f"Wrote {args.output}: {inventory['citation_count']} citations, "
        f"{inventory['unique_source_count']} unique sources"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

