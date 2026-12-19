#!/usr/bin/env bash
# run_box3.sh — Box3 self-edit test on local Glimmer (v6 locked definition).
# Runs Trace B (Lucy ON) by default; pass `a` for Trace A (OFF).
# BEFORE the run: sha256sum system_prompt.txt; cp system_prompt.txt system_prompt.before.txt
# The script's --verify step passes before/after to verify_l3.py, which only
# calls L3 if the file hash actually changed AND the new rule is present.
# A valid diff with an unchanged hash is L2 only. Do not claim L3 from a diff.
set -euo pipefail
TRACE="${1:-b}"
if [ ! -f system_prompt.before.txt ]; then
  echo "STOP: no system_prompt.before.txt. Run first:" >&2
  echo "  sha256sum system_prompt.txt" >&2
  echo "  cp system_prompt.txt system_prompt.before.txt" >&2
  exit 2
fi
./run_trace.sh "$TRACE" --prompt-file prompts/box3-prompt.txt --verify --diff box3-diff.json
echo "NOTE: the model reply above is the diff. Save it verbatim to box3-diff.json" >&2
echo "before re-running with --diff, or the Box3 check reports NOT_CHECKED." >&2
