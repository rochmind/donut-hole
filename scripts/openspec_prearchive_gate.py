#!/usr/bin/env python3
"""Fail pre-archive if OpenSpec tasks contain unchecked items.

Usage:
  python scripts/openspec_prearchive_gate.py <tasks.md>
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


UNCHECKED = re.compile(r"^\s*[-*]\s*\[\s\]\s+(.+)$")


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/openspec_prearchive_gate.py <tasks.md>")
        return 2

    tasks_path = Path(sys.argv[1])
    if not tasks_path.exists():
        print(f"ERROR: tasks file not found: {tasks_path}")
        return 2

    unchecked: list[str] = []
    for line in tasks_path.read_text(encoding="utf-8").splitlines():
        m = UNCHECKED.match(line)
        if m:
            unchecked.append(m.group(1).strip())

    if unchecked:
        print("Pre-archive gate FAILED: unchecked tasks remain")
        for idx, item in enumerate(unchecked, start=1):
            print(f"  {idx}. {item}")
        return 1

    print("Pre-archive gate PASSED: all tasks checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
