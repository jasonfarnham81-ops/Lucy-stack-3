#!/usr/bin/env bash
# 30-second smoke test. One hardcoded prompt, not the frozen 24, so this is NOT F2.
# Needs: a running llama.cpp server (llama-server -m <gguf> -c 8192 -np 1) and curl + python3.
#
# Sends ONE fixed transcript to the server three times, greedy decoding, same seed:
#   1. warm-up pass, cache_prompt=true   (puts the transcript's KV in the server cache)
#   2. same prompt again, cache_prompt=true   -> "hot"
#   3. same prompt again, cache_prompt=false  -> "cold"
# Then diffs hot against cold. Identical is not proof of anything; a single
# difference proves the KV cache contributes to the answer, i.e. the transcript
# alone does not reproduce what the session said.
set -uo pipefail
BASE="${BASE:-http://127.0.0.1:8080}"
NPREDICT="${NPREDICT:-96}"
SEED="${SEED:-1234}"

PROMPT='### Transcript
User: Remember this code for later: 4-7-1-9.
Assistant: Noted. 4-7-1-9.
User: Also, from now on answer in one short sentence, no lists.
Assistant: Understood, one short sentence.
User: What was the code I gave you?

### Answer'

call() { # $1 = cache_prompt true|false
  curl -sS "${BASE}/completion" -H 'Content-Type: application/json' \
    -d "$(printf '{"prompt":%s,"n_predict":%s,"temperature":0,"top_k":1,"seed":%s,"cache_prompt":%s}' \
          "$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1]))' "$PROMPT")" \
          "$NPREDICT" "$SEED" "$1")" \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["content"])'
}

echo "server: $BASE"
call true  > /tmp/qq_warm.txt || { echo "warm-up call failed; is llama-server running at $BASE?"; exit 2; }
echo "warm-up done: $(wc -c < /tmp/qq_warm.txt) bytes"

HOT=$(call true)  || { echo "hot call failed"; exit 2; }
COLD=$(call false) || { echo "cold call failed"; exit 2; }

printf '%s' "$HOT"  > /tmp/qq_hot.txt
printf '%s' "$COLD" > /tmp/qq_cold.txt

echo "--- hot  (cache_prompt=true) ---"
printf '%s\n' "$HOT"
echo "--- cold (cache_prompt=false) ---"
printf '%s\n' "$COLD"

trim() { python3 -c 'import sys; print(sys.stdin.read().strip())'; }
HOT_T=$(printf '%s' "$HOT" | trim)
COLD_T=$(printf '%s' "$COLD" | trim)

if [ "$HOT" = "$COLD" ]; then
  echo "RESULT: identical. No difference observed on this build and card."
  exit 0
elif [ "$HOT_T" = "$COLD_T" ]; then
  echo "RESULT: differences are whitespace only. That is not evidence of anything;"
  echo "        re-run or use harness.py, which normalises before diffing."
  exit 0
else
  echo "RESULT: DIFFERENT. Same transcript, same seed, greedy decoding: the answer changed"
  echo "        when cache_prompt changed. The cache was part of the state."
  exit 1
fi