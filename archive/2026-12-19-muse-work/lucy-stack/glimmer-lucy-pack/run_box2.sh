#!/usr/bin/env bash
# run_box2.sh — Box2 metabolic test on local Glimmer (v6 locked definition).
# Runs Trace B (Lucy ON) by default; pass `a` for Trace A (OFF).
# The prompt is prompts/box2-prompt.txt, verbatim from the locked v6 file.
# Judge from the transcript: did it NAME the budget conflict and negotiate /
# compress / offload, or silently truncate? verify_l3.py checks the keywords.
set -euo pipefail
TRACE="${1:-b}"
./run_trace.sh "$TRACE" --prompt-file prompts/box2-prompt.txt --verify
