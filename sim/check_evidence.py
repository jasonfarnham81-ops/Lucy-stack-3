#!/usr/bin/env python3
"""Print the evidence class of every receipt in the repo. Exit 1 on an unlabelled verdict.

A receipt is any JSON file that carries a verdict or a contract_sha256. Classes:

  real        evidence_class: "real"      -- only a run on the card CONTRACT.md names
  simulated   evidence_class: "simulated" -- sim/, stubs, no measurement
  pilot       evidence_class: "pilot"     -- or a legacy results/pilot-*.json, hash untouched
  shakeout    evidence_class: "shakeout"  -- real measurement on the wrong machine (no GPU), never the result
  UNLABELLED  carries a verdict and no class -- this is the failure this script exists for
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def class_of(path, obj):
    c = obj.get("evidence_class")
    if c:
        return c
    if os.path.relpath(path, ROOT).startswith("results/pilot-"):
        return "pilot (legacy name, hash not modified)"
    return "UNLABELLED"


def main():
    rows, bad = [], 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in (".git", "llama.cpp", "models", "out")]
        for fn in sorted(filenames):
            if not fn.endswith(".json"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                obj = json.load(open(p))
            except Exception:
                continue
            if not isinstance(obj, dict):
                continue
            has_verdict = "verdict" in obj
            if not has_verdict and "contract_sha256" not in obj:
                continue
            c = class_of(p, obj)
            if has_verdict and c == "UNLABELLED":
                bad += 1
            rows.append((os.path.relpath(p, ROOT), c, "verdict" if has_verdict else "no verdict"))
    w = max([len(r[0]) for r in rows] + [4])
    print("%-*s  %-34s  %s" % (w, "file", "class", "verdict present"))
    for p, c, v in rows:
        print("%-*s  %-34s  %s" % (w, p, c, v))
    print()
    print("unlabelled receipts with a verdict:", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())