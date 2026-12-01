#!/usr/bin/env python3
"""Verify a receipt from run_4070ti.sh / harness.py without trusting it.

Usage:
    python verify_receipt.py out/receipt.json            # expects siblings in same dir
    python verify_receipt.py receipt.json --dir out

Checks (each prints PASS or FAIL):
  C1 contract_sha256 equals the frozen value (the contract this run was pre-registered against)
  C2 started_utc and finished_utc are present, parse as UTC, and finish after start
  C3 items_sha256 and script_sha256 are present (the probes are pinned)
  C4 arms A, T_cold, T_hot, N, C each carry all 24 frozen items
  C5 nvidia-smi-start.txt is raw nvidia-smi output that names a card, and is not a stub
  C6 F2 recomputed from the raw arm texts matches the receipt's F2 block

Exit 0 only if every check passes. Exit 1 otherwise. Stdlib only.

What this does NOT check: whether the card is a 4070 Ti, whether the run was
honest, or whether F1/F3/F5 verdicts were scored correctly. It checks the
receipt against its own frozen contract and against the raw arm outputs.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

FROZEN_CONTRACT = "07ec4b2d6f3c07e6bfa74047a64426aaf3a3e6a2b92d11b9753e5d759361a94e"
REQUIRED_ARMS = ["A", "T_cold", "T_hot", "N", "C"]
N_ITEMS = 24

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print("%-4s %s%s" % ("PASS" if ok else "FAIL", name, (": " + detail) if detail else ""))


def parse_utc(s):
    if not isinstance(s, str) or not s:
        return None
    t = s.strip().replace(" ", "T")
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    try:
        d = datetime.fromisoformat(t)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def norm(s):
    """Whitespace/trailing-punctuation normaliser. A diff that dies here is not a diff."""
    if not isinstance(s, str):
        return ""
    s = re.sub(r"\s+", " ", s).strip()
    return s.rstrip(" .")


def fmt_dt(d):
    return d.strftime("%Y-%m-%dT%H:%M:%SZ") if d else "?"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("receipt")
    ap.add_argument("--dir", default=None, help="directory holding nvidia-smi-start.txt / run_env.txt (default: receipt's dir)")
    args = ap.parse_args()

    d = args.dir or os.path.dirname(os.path.abspath(args.receipt))
    try:
        with open(args.receipt, encoding="utf-8") as f:
            r = json.load(f)
    except Exception as e:
        print("FATAL cannot read receipt: %s" % e)
        return 2

    # C1
    got = r.get("contract_sha256", "")
    check("C1 contract_sha256", got == FROZEN_CONTRACT,
          "%s (want %s)" % (got[:12] or "missing", FROZEN_CONTRACT[:12]))

    # C2
    s, e = parse_utc(r.get("started_utc")), parse_utc(r.get("finished_utc"))
    ok2 = bool(s and e and e >= s)
    check("C2 UTC window", ok2, "%s -> %s" % (fmt_dt(s), fmt_dt(e)))
    if s and e:
        print("     duration %ds" % int((e - s).total_seconds()))

    # C3
    i, sc = r.get("items_sha256", ""), r.get("script_sha256", "")
    check("C3 probe pins", bool(len(i) == 64 and len(sc) == 64),
          "items %s script %s" % (i[:12] or "missing", sc[:12] or "missing"))

    # C4
    arms = r.get("arms") or {}
    missing = []
    for a in REQUIRED_ARMS:
        n = len([k for k in (arms.get(a) or {}) if isinstance(arms.get(a, {}).get(k), dict)])
        if n != N_ITEMS:
            missing.append("%s(%d)" % (a, n))
    if "K" in arms:
        print("     K (slot restore) present")
    check("C4 arms complete", not missing, "short: %s" % ", ".join(missing) if missing else "A/T_cold/T_hot/N/C all %d" % N_ITEMS)

    # C5 card named, from the raw nvidia-smi output only
    # harness.py writes `nvidia-smi -q`, whose card line is "Product Name : NVIDIA ...".
    # Accept the query-gpu csv form and a plain table too, but never the banner line.
    STUB_MARKERS = ("stub mode", "shakeout mode", "fake nvidia-smi", "no gpu present", "no gpu")
    BRANDS = r"(?:NVIDIA|AMD|Tesla|GeForce|Quadro|RTX|GTX|A\d{4}|H\d{2}|L\d{2})"

    def find_card(txt):
        m = re.search(r"Product Name\s*:\s*([^\n]+)", txt)
        if m:
            return m.group(1).strip()
        for line in txt.splitlines():
            if "NVIDIA-SMI" in line.upper():
                continue
            m = re.search(r"\b(" + BRANDS + r"[^\n,|]*)", line)
            if m:
                return m.group(1).strip().rstrip("|").strip()
        return None

    card, why = None, ""
    p = os.path.join(d, "nvidia-smi-start.txt")
    if not os.path.isfile(p):
        why = "no nvidia-smi-start.txt in %s" % d
    else:
        try:
            txt = open(p, encoding="utf-8", errors="replace").read()
        except Exception as e:
            txt, why = "", "cannot read nvidia-smi-start.txt: %s" % e
        if txt:
            hit = [m for m in STUB_MARKERS if m in txt.lower()]
            if hit:
                why = "nvidia-smi-start.txt is a stub (%r), not a card" % hit[0]
            else:
                card = find_card(txt)
                if not card:
                    why = "nvidia-smi-start.txt names no card"
    # run_env.txt is supplementary only: a card name there never satisfies C5 alone,
    # because the runner writes it and a stub can write a plausible one.
    re_p = os.path.join(d, "run_env.txt")
    if os.path.isfile(re_p):
        m2 = re.search(r"^card:\s*([^\n]+)", open(re_p, encoding="utf-8", errors="replace").read(), re.M)
        if m2:
            print("     run_env card: %s (supplementary, not the check)" % m2.group(1).strip())
    check("C5 card named", bool(card), card or why)

    # C6 recompute F2 from raw texts
    tc, th = arms.get("T_cold") or {}, arms.get("T_hot") or {}
    common = sorted(set(tc) & set(th))
    diff_raw, diff_ws = [], []
    for k in common:
        a, b = tc[k].get("text", ""), th[k].get("text", "")
        if a == b:
            continue
        (diff_ws if norm(a) == norm(b) else diff_raw).append(k)
    claimed = (r.get("F2") or {}).get("differing_items")
    ok6 = isinstance(claimed, list) and sorted(claimed) == sorted(diff_raw + diff_ws)
    check("C6 F2 recomputed", ok6,
          "%d different, %d whitespace-only" % (len(diff_raw), len(diff_ws)))
    if diff_raw:
        print("     different: %s" % " ".join(diff_raw))
    if diff_ws:
        print("     whitespace-only: %s" % " ".join(diff_ws))
    if not ok6:
        print("     receipt claims: %r" % (claimed,))

    # report layout and verdict, not pass/fail
    for arm in ("T_cold", "T_hot"):
        rows = arms.get(arm) or {}
        pn = [ (rows[k].get("timings") or {}).get("prompt_n") for k in common if k in rows ]
        cn = [ (rows[k].get("timings") or {}).get("cache_n") for k in common if k in rows ]
        pn = [x for x in pn if isinstance(x, int)]
        cn = [x for x in cn if isinstance(x, int)]
        if pn:
            print("     %s prompt_n %d..%d cache_n %d..%d" %
                  (arm, min(pn), max(pn), min(cn) if cn else -1, max(cn) if cn else -1))
    v = r.get("verdict") or {}
    if v.get("episodic_of_8"):
        print("     episodic_of_8 %s" % json.dumps(v["episodic_of_8"], sort_keys=True))
    if v.get("instruction_of_8"):
        print("     instruction_of_8 %s" % json.dumps(v["instruction_of_8"], sort_keys=True))

    bad = [n for n, ok, _ in results if not ok]
    print()
    if bad:
        print("VERDICT: NOT A VALID RECEIPT (%s failed)" % ", ".join(bad))
        return 1
    print("VERDICT: receipt checks out against contract %s" % FROZEN_CONTRACT[:12])
    return 0


if __name__ == "__main__":
    sys.exit(main())