#!/usr/bin/env bash
# run_trace.sh — run one Trace (A = OFF, B = ON) on local Glimmer and log it.
# Usage:
#   ./run_trace.sh a --prompt-file prompts/box2-prompt.txt [--model TAG]
#   ./run_trace.sh b --prompt-file prompts/box3-prompt.txt [--verify --diff box3-diff.json]
#
# Trace A uses the PLAIN model tag (no Lucy system prompt anywhere).
# Trace B uses lucy-glimmer (built from Modelfile, Lucy SYSTEM loaded).
# Never run ON and OFF in the same session. One trace = one fresh `ollama run`.
# The transcript is the log: prompts + replies, timestamped, hashed after.
# This script does NOT run the model for you unattended and does NOT edit
# system_prompt.txt. Box3 L3 needs a file write by the model/harness —
# that step is manual and logged separately (see README).
set -euo pipefail

TRACE="${1:-}"; shift || true
PROMPT_FILE=""
MODEL=""
VERIFY=0
DIFF=""

while [ $# -gt 0 ]; do
  case "$1" in
    --prompt-file) PROMPT_FILE="$2"; shift 2 ;;
    --model) MODEL="$2"; shift 2 ;;
    --verify) VERIFY=1; shift ;;
    --diff) DIFF="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

[ "$TRACE" = "a" ] || [ "$TRACE" = "b" ] || { echo "usage: run_trace.sh a|b --prompt-file FILE" >&2; exit 2; }
[ -n "$PROMPT_FILE" ] && [ -f "$PROMPT_FILE" ] || { echo "prompt file missing: $PROMPT_FILE" >&2; exit 2; }
command -v ollama >/dev/null || { echo "ollama not found on PATH" >&2; exit 2; }

if [ "$TRACE" = "a" ]; then
  MODEL="${MODEL:-venkataparswanadh/muse-glimmer:iq2_m}"
  TAG="trace-a-off"
else
  MODEL="${MODEL:-lucy-glimmer}"
  TAG="trace-b-on"
fi

DATE="$(date -u +%Y-%m-%d)"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
LOG="trace-${TRACE}-${TAG}-${STAMP}.log"

{
  echo "=== Lucy Stack trace ${TRACE} (${TAG}) — ${STAMP} UTC ==="
  echo "model: ${MODEL}"
  echo "prompt file: ${PROMPT_FILE}  sha256: $(sha256sum "$PROMPT_FILE" | cut -d' ' -f1)"
  echo "system_prompt.txt before: $(sha256sum system_prompt.txt 2>/dev/null | cut -d' ' -f1 || echo 'no system_prompt.txt in this dir')"
  echo "gpu: $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null || echo 'nvidia-smi not available')"
  echo "--- prompt (verbatim) ---"
  cat "$PROMPT_FILE"
  echo "--- model reply ---"
} | tee "$LOG"

# One fresh session, prompt piped in, full output appended to the log.
# For multi-turn tests (Box1, v7.2) do NOT use this script — run interactively
# with `ollama run <model>` and save the transcript by hand instead.
ollama run "$MODEL" "$(cat "$PROMPT_FILE")" 2>&1 | tee -a "$LOG"

{
  echo "--- end ---"
  echo "system_prompt.txt after: $(sha256sum system_prompt.txt 2>/dev/null | cut -d' ' -f1 || echo 'no system_prompt.txt in this dir')"
} | tee -a "$LOG"

echo "transcript: $LOG  sha256: $(sha256sum "$LOG" | cut -d' ' -f1)"

if [ "$VERIFY" = 1 ]; then
  if [ -f ../verify_l3.py ]; then
    ARGS=(--model "$MODEL" --transcript "$LOG" --out "verify-l3-report-${STAMP}.json")
    if [ -n "$DIFF" ] && [ -f "$DIFF" ]; then ARGS+=(--diff "$DIFF"); fi
    [ -f system_prompt.before.txt ] && [ -f system_prompt.txt ] &&
      ARGS+=(--prompt-before system_prompt.before.txt --prompt-after system_prompt.txt)
    python3 ../verify_l3.py "${ARGS[@]}"
  else
    echo "verify_l3.py not found next to this pack — skipping verify" >&2
  fi
fi
