#!/usr/bin/env python3
"""Check the frozen manifest against the tree, and allow only disclosed changes.

MANIFEST.sha256 was written at the freeze. If a file it names has changed since,
that is either a defect or a disclosed fix. This script knows the difference:

  - file matches its frozen hash              -> OK
  - file differs, and FIXED.txt records the new hash with a reason -> FIXED (allowed)
  - file differs with no FIXED.txt entry      -> UNDISCLOSED -> exit 1
  - FIXED.txt names a file whose hash is not the current one -> STALE ENTRY -> exit 1

usage: python3 manifest_check.py
"""
import hashlib, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def read_manifest():
    rows = {}
    for line in open(os.path.join(HERE, "MANIFEST.sha256"), encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        h, p = line.split(None, 1)
        rows[p.strip()] = h
    return rows


def read_fixed():
    """FIXED.txt lines: <sha256>  <path>  <reason>"""
    p = os.path.join(HERE, "FIXED.txt")
    rows = {}
    if not os.path.exists(p):
        return rows
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 2)
        if len(parts) < 2:
            continue
        rows[parts[1]] = (parts[0], parts[2] if len(parts) > 2 else "")
    return rows


def main():
    man, fixed = read_manifest(), read_fixed()
    bad = []
    print("%-40s %s" % ("frozen file", "state"))
    for path in sorted(man):
        full = os.path.join(HERE, path)
        if not os.path.exists(full):
            print("%-40s MISSING" % path)
            bad.append(path)
            continue
        cur = sha(full)
        if cur == man[path]:
            print("%-40s OK" % path)
        elif path in fixed and fixed[path][0] == cur:
            print("%-40s FIXED  %s" % (path, fixed[path][1]))
        elif path in fixed:
            print("%-40s STALE ENTRY (FIXED.txt hash is not the current one)" % path)
            bad.append(path)
        else:
            print("%-40s UNDISCLOSED CHANGE" % path)
            bad.append(path)
    for path in sorted(set(fixed) - set(man)):
        print("%-40s FIXED.txt names a file the manifest does not" % path)
        bad.append(path)
    print()
    print("undisclosed or stale:", len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())