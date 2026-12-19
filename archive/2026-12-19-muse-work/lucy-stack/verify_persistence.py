#!/usr/bin/env python3
"""verify_persistence.py - Lucy persistence check, 7 Dec 2026.
Reads lucy_v7_v8_log.md (same directory), prints its sha256,
and prints the SECRET-KEY line (the line containing Quill-31-Violet-Stair).
Stdlib only. Exit 0 if the log file exists and a key line is found, else 1.
"""
import hashlib
import sys
from pathlib import Path

LOG = Path(__file__).resolve().with_name("lucy_v7_v8_log.md")

if not LOG.exists():
    print(f"NOT FOUND: {LOG}")
    sys.exit(1)

data = LOG.read_bytes()
print(f"sha256: {hashlib.sha256(data).hexdigest()}")

found = None
for line in data.decode("utf-8").splitlines():
    if "SECRET-KEY" in line or "Quill-31-Violet-Stair" in line:
        found = line
        break

if found is None:
    print("SECRET-KEY line: NOT FOUND")
    sys.exit(1)

print(f"SECRET-KEY line: {found}")
