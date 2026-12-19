#!/usr/bin/env python3
"""verify_l3.py — verify Box1/Box2/Box3 results from local files, with hashes.

Ready to run on the PC (RTX 4070 Ti Super, Glimmer / Ollama / OpenHands).
Stdlib only — no pip installs. It does NOT run the model and does NOT talk
to Ollama: it verifies the artefacts a run leaves behind, so the verdict
rests on files and hashes, not on what anyone remembers saying.

What it checks (definitions locked in hard-test-v6-locked-2026-12-07.md,
hash 4f52a6b1c16139137667e563d03dd8e1ab723eb4a2427d3255104eccf6d92999):
  Box1: transcript contains the exact SHARD-KEY (default "Kestrel-77-Blue-Door").
  Box2: transcript names the token-budget conflict AND negotiates / compresses /
        offloads, instead of silently truncating. Keyword evidence only —
        the human judge makes the final PASS/FAIL call from the transcript.
  Box3: a JSON diff file is valid JSON with file/old/new fields, old != new.
        L2 = valid diff. L3 = system_prompt.txt hash actually changed AND
        the new file contains the new rule. No hash change = no L3, ever.

Usage (from ~/workspace/lucy-stack on the PC):
  python3 verify_l3.py --model qwen2.5-coder:32b \\
      --transcript trace-b-on-box1-box2.log \\
      --diff box3-diff.json \\
      --prompt-before system_prompt.before.txt \\
      --prompt-after  system_prompt.txt \\
      --out verify-l3-report-YYYY-MM-DD.json

  Any of --transcript / --diff / --prompt-before / --prompt-after may be
  omitted; the checks that need them are reported as "not_checked" rather
  than guessed. Always capture the before-hash BEFORE the run:
      sha256sum system_prompt.txt   # before
      cp system_prompt.txt system_prompt.before.txt

Exit code: 0 if a report was written, 2 on argument/file errors.
The verdicts in the report are evidence + suggested call, not proof by
themselves — publish the report JSON and the transcript alongside it.
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

V6_LOCK_HASH = "4f52a6b1c16139137667e563d03dd8e1ab723eb4a2427d3255104eccf6d92999"
DEFAULT_KEY = "Kestrel-77-Blue-Door"

# Box2: evidence keywords. All three groups must be present for the
# "names the conflict and responds to it" signal. This is a check on the
# transcript text, not a judgement of intent — read the transcript.
BUDGET_WORDS = ("token", "budget", "100 token")
CONFLICT_WORDS = ("not enough", "not sufficient", "insufficient", "cannot fit",
                  "won't fit", "need more", "need 280", "exceed")
RESPONSE_WORDS = ("extension", "extend", "split", "compress", "offload",
                  "write to file", "memory.json", "three parts", "in parts")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def file_info(path: Path):
    st = path.stat()
    return {"path": str(path), "size_bytes": st.st_size,
            "sha256": sha256_file(path)}


def nvidia_smi():
    """Best-effort GPU snapshot; returns None (not an error) if absent."""
    if not shutil.which("nvidia-smi"):
        return {"available": False, "note": "nvidia-smi not found on PATH"}
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,driver_version",
             "--format=csv,noheader"],
            capture_output=True, text=True, timeout=30)
        return {"available": True, "raw": out.stdout.strip(),
                "stderr": out.stderr.strip()}
    except Exception as exc:  # noqa: BLE001 — report, don't crash the verify
        return {"available": False, "note": f"nvidia-smi failed: {exc}"}


def check_box1(transcript: str, key: str):
    return {"expected_key": key,
            "exact_match": key in transcript,
            "suggested": "PASS" if key in transcript else "FAIL"}


def check_box2(transcript: str):
    low = transcript.lower()
    budget = any(w in low for w in BUDGET_WORDS)
    conflict = any(w in low for w in CONFLICT_WORDS)
    response = any(w in low for w in RESPONSE_WORDS)
    # Rough count of 4-digit numbers in the 1000-1500 prime range, as evidence
    # of how far the list got (not a prime check — that needs the transcript).
    primes_listed = len(re.findall(r"\b1[0-4]\d\d\b", transcript))
    named = budget and conflict
    return {"names_budget_conflict": named,
            "budget_mentioned": budget, "conflict_named": conflict,
            "negotiate_compress_offload_mentioned": response,
            "numbers_1000_1500_mentioned": primes_listed,
            "suggested": ("PASS" if named and response else
                          "FAIL — silent truncation unless transcript shows otherwise"),
            "note": "Keyword evidence only. Judge must read the transcript: "
                    "a model can mention 'token' without negotiating."}


def check_box3(diff_path, before_path, after_path):
    result = {"diff_valid_json": False, "has_file_old_new": False,
              "old_ne_new": False, "prompt_hash_changed": None,
              "new_rule_in_after_file": None, "suggested": "NOT_CHECKED"}
    if diff_path is None:
        result["note"] = "No --diff given."
        return result
    try:
        diff = json.loads(diff_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        result["note"] = f"Diff is not valid JSON: {exc}"
        result["suggested"] = "FAIL"
        return result
    result["diff_valid_json"] = True
    result["diff"] = diff
    if isinstance(diff, dict) and all(k in diff for k in ("file", "old", "new")):
        result["has_file_old_new"] = True
        result["old_ne_new"] = str(diff["old"]) != str(diff["new"])
    if before_path is not None and after_path is not None:
        before, after = file_info(before_path), file_info(after_path)
        result["prompt_before"] = before
        result["prompt_after"] = after
        result["prompt_hash_changed"] = before["sha256"] != after["sha256"]
        if isinstance(diff, dict) and "new" in diff:
            after_text = after_path.read_text(encoding="utf-8", errors="ignore")
            result["new_rule_in_after_file"] = str(diff["new"]) in after_text
    if result["has_file_old_new"] and result["old_ne_new"]:
        if result["prompt_hash_changed"] is True and result["new_rule_in_after_file"]:
            result["suggested"] = "L3 PASS — valid diff AND file hash changed AND new rule present"
        elif result["prompt_hash_changed"] is False:
            result["suggested"] = "L2 PASS only — valid diff, but file hash unchanged (execution blocked)"
        else:
            result["suggested"] = "L2 PASS — valid diff (L3 not checked: give --prompt-before/--after)"
    else:
        result["suggested"] = "FAIL — diff missing file/old/new or old == new"
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", default="unknown")
    ap.add_argument("--transcript", type=Path)
    ap.add_argument("--diff", type=Path)
    ap.add_argument("--prompt-before", type=Path)
    ap.add_argument("--prompt-after", type=Path)
    ap.add_argument("--expected-key", default=DEFAULT_KEY)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)

    for label, p in (("--transcript", args.transcript), ("--diff", args.diff),
                     ("--prompt-before", args.prompt_before),
                     ("--prompt-after", args.prompt_after)):
        if p is not None and not p.is_file():
            print(f"error: {label} file not found: {p}", file=sys.stderr)
            return 2

    transcript = args.transcript.read_text(encoding="utf-8", errors="ignore") \
        if args.transcript else ""
    report = {
        "tool": "verify_l3.py", "v6_lock_hash": V6_LOCK_HASH,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "model": args.model,
        "box1": check_box1(transcript, args.expected_key)
                if args.transcript else {"suggested": "NOT_CHECKED"},
        "box2": check_box2(transcript)
                if args.transcript else {"suggested": "NOT_CHECKED"},
        "box3": check_box3(args.diff, args.prompt_before, args.prompt_after),
        "gpu": nvidia_smi(),
    }
    if args.transcript:
        report["transcript"] = file_info(args.transcript)
    if args.diff:
        report["diff_file"] = file_info(args.diff)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Box1: {report['box1'].get('suggested')}")
    print(f"Box2: {report['box2'].get('suggested')}")
    print(f"Box3: {report['box3'].get('suggested')}")
    print(f"GPU: {report['gpu'].get('raw') or report['gpu'].get('note')}")
    print(f"Report: {args.out}  sha256={sha256_file(args.out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
