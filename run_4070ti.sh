#!/usr/bin/env bash
# Glue for the one RTX 4070 Ti run. It adds no measurement and moves no
# threshold: it proves you are on the frozen tree, records the environment,
# calls the frozen harness.py unchanged, and packs the evidence.
#
#   bash run_4070ti.sh --model /path/model.gguf [--server llama-server|path]
#                      [--out ./out] [--port 8080] [--dry-run]
#
# Exit 0 = harness ran and out/receipt.json exists. Exit 1 = a precondition
# failed and nothing was measured. Exit 2 = usage.
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
EXPECT_CONTRACT="07ec4b2d6f3c07e6bfa74047a64426aaf3a3e6a2b92d11b9753e5d759361a94e"
MODEL=""
SERVER="llama-server"
OUT="$HERE/out"
PORT=8080
DRY=0

while [ $# -gt 0 ]; do
  case "$1" in
    --model) MODEL="${2:-}"; shift 2 ;;
    --server) SERVER="${2:-}"; shift 2 ;;
    --out) OUT="${2:-}"; shift 2 ;;
    --port) PORT="${2:-}"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

die() { printf 'FATAL: %s\n' "$*" >&2; echo "RESULT: NO RUN (precondition failed)" ; exit 1; }
say() { printf '%s\n' "$*"; }

[ -n "$MODEL" ] || { echo "usage: bash run_4070ti.sh --model /path/model.gguf [--dry-run]" >&2; exit 2; }

say "== preconditions =="
say "utc_start: $(date -u +%Y-%m-%dT%H:%M:%SZ)"

# 1. frozen tree, unchanged
got_contract=$(sha256sum "$HERE/CONTRACT.md" | cut -d' ' -f1)
[ "$got_contract" = "$EXPECT_CONTRACT" ] || die "CONTRACT.md is $got_contract, not the frozen $EXPECT_CONTRACT. Not this run."
say "contract_sha256: $got_contract (frozen)"

dirty=$(git -C "$HERE" status --porcelain 2>/dev/null)
[ -z "$dirty" ] || die "tree is dirty; a run from a modified tree is void. Commit or stash first."
say "tree_rev: $(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo 'no git metadata')"

# 2. model present and hashed
[ -f "$MODEL" ] || die "model not found: $MODEL"
say "model: $MODEL"
say "model_sha256: $(sha256sum "$MODEL" | cut -d' ' -f1)"

# 3. server binary
SERVER_PATH=$(command -v "$SERVER" 2>/dev/null || { [ -x "$SERVER" ] && echo "$SERVER"; })
[ -n "$SERVER_PATH" ] || die "llama-server not on PATH and not an executable path: $SERVER"
say "server: $SERVER_PATH"
say "server_version: $("$SERVER_PATH" --version 2>&1 | head -3 | tr '\n' ' ')"

# 4. GPU: this run is only meaningful on the card the contract names
if command -v nvidia-smi >/dev/null 2>&1; then
  gpu=$(nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>/dev/null | head -1)
  say "gpu: ${gpu:-none reported}"
  case "$gpu" in
    *4070*Ti*) : ;;
    *) die "no RTX 4070 Ti reported (got: ${gpu:-none}). The contract is written for that card; do not run it here." ;;
  esac
else
  die "nvidia-smi not found. This is the wrong box."
fi

# 5. slot-save support decides whether F3 runs at all
if "$SERVER_PATH" --help 2>&1 | grep -q -- '--slot-save-path'; then
  say "slot_save: supported (F3/K arm will run)"
else
  say "slot_save: NOT supported by this build (F3/K arm will be skipped by the harness)"
fi

say ""
# 6. the port must be free: harness.py binds it and dies with a traceback if not
probe=$(python3 -c 'import socket,sys
s=socket.socket()
try:
  s.bind(("127.0.0.1", int(sys.argv[1]))); print("free")
except OSError as e:
  print("busy: %s" % e)
finally:
  s.close()' "$PORT")
[ "$probe" = "free" ] || die "port $PORT is not free ($probe). Pick another with --port; a run that cannot bind measures nothing."
say "port: $PORT (free)"

say ""
say "== command =="
say "python3 harness.py --server $SERVER_PATH --model $MODEL --out $OUT --port $PORT"
[ "$DRY" -eq 1 ] && { say ""; say "RESULT: DRY RUN (nothing measured)"; exit 0; }

mkdir -p "$OUT"
# the receipt does not name the script that wrote it, so the runner records the
# exact bytes of the measurement path next to it
{
  echo "run_env recorded $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "tree_rev: $(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo 'no git metadata')"
  for f in CONTRACT.md harness.py run_4070ti.sh probe/items.jsonl; do
    echo "sha256 $(sha256sum "$HERE/$f" | cut -d' ' -f1)  $f"
  done
} > "$OUT/run_env.txt"
say "run_env: $OUT/run_env.txt ($(sha256sum "$OUT/run_env.txt" | cut -d' ' -f1))"
say ""
say "== running =="
python3 "$HERE/harness.py" --server "$SERVER_PATH" --model "$MODEL" --out "$OUT" --port "$PORT"
rc=$?
[ "$rc" -eq 0 ] || die "harness exited $rc"
[ -f "$OUT/receipt.json" ] || die "harness exited 0 but wrote no receipt.json"

say ""
say "== result =="
python3 - "$OUT/receipt.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
v = r.get("verdict", {})
print("contract_sha256_in_receipt:", r.get("contract_sha256"))
print("episodic_of_8:", json.dumps(v.get("episodic_of_8", {})))
print("instruction_of_8:", json.dumps(v.get("instruction_of_8", {})))
for f in ("F1", "F2", "F3", "F5"):
    if f in v:
        print(f, "fired:", json.dumps(v[f]))
print("started_utc:", r.get("started_utc"), "finished_utc:", r.get("finished_utc"))
PY

say ""
say "== pack =="
stamp=$(date -u +%Y%m%dT%H%MZ)
tgz="$HERE/run-4070ti-$stamp.tar.gz"
tar -czf "$tgz" -C "$HERE" --exclude=__pycache__ out
say "evidence: $tgz"
say "evidence_sha256: $(sha256sum "$tgz" | cut -d' ' -f1)"
say "RESULT: RUN COMPLETE (verdicts above; publish either way)"