#!/usr/bin/env bash
# Simulation lane: exercise run_4070ti.sh end to end with a stub nvidia-smi, a
# mock HTTP server and a 4 KB fake model, on a box that has none of them.
#
# What this proves: the runner's preconditions, the harness's plumbing, the
# receipt writer and the packing step all execute without a crash, so a real
# run does not die on a bug in the glue.
#
# What this does not prove: anything about continuity, about llama.cpp, or
# about an RTX 4070 Ti. Every artifact is stamped evidence_class=simulated and
# the verdicts are deleted on the way out. check_evidence.py enforces the label.
#
#   bash sim/run_simulation.sh
set -uo pipefail

HERE="$(cd "$(dirname "$0")/.." && pwd)"
STAMP="$(date -u +%Y%m%dT%H%MZ)"
RUN="$HERE/sim/runs/$STAMP"
WORK="$(mktemp -d /tmp/lucy-sim-XXXXXX)"
TREE="$WORK/tree"
STUBBIN="$WORK/stubbin"

mkdir -p "$TREE" "$STUBBIN" "$RUN"

echo "== building the fake box in $WORK =="
# the tree is HEAD only, plus .git metadata, so the runner's clean-tree gate is real
git -C "$HERE" archive HEAD | tar -x -C "$TREE" || { echo "FATAL: cannot export HEAD"; exit 1; }
cp -a "$HERE/.git" "$TREE/.git"

cp "$HERE/sim/stub_nvidia_smi.sh" "$STUBBIN/nvidia-smi"
chmod +x "$STUBBIN/nvidia-smi"
cat > "$STUBBIN/llama-server" <<EOF
#!/usr/bin/env bash
exec python3 "$HERE/sim/mock_llama_server.py" "\$@"
EOF
chmod +x "$STUBBIN/llama-server"

printf 'GGUF SIMULATED STUB FILE. Not weights. 4 KB of filler.\n' > "$WORK/model.gguf"
head -c 4096 /dev/zero >> "$WORK/model.gguf"

# a real free port: the runner refuses a busy one, and this box squats 8080
PORT=$(python3 -c 'import socket
s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')
echo "port: $PORT"

echo "== running the real runner against the fake box =="
( PATH="$STUBBIN:$PATH" bash "$TREE/run_4070ti.sh" --model "$WORK/model.gguf" \
      --server llama-server --out "$TREE/out" --port "$PORT" ) > "$WORK/run.log" 2>&1
rc=$?
echo "runner exit: $rc"

echo "== stamping =="
python3 - "$TREE/out/receipt.json" "$RUN/receipt.simulated.json" "$HERE" <<'PY' || exit 1
import json, sys, hashlib, os
src, dst, here = sys.argv[1], sys.argv[2], sys.argv[3]
r = json.load(open(src))
removed = sorted(k for k in ("verdict", "F2", "arms", "slot_save", "slot_restore") if k in r)
for k in removed:
    r.pop(k)
r["evidence_class"] = "simulated"
r["simulation"] = {
    "why": "pipeline rehearsal; card and server were stubs",
    "nvidia_smi": "sim/stub_nvidia_smi.sh (no GPU queried)",
    "server": "sim/mock_llama_server.py (fixed strings, no model loaded)",
    "weights": "4 KB filler file, not a GGUF",
    "verdicts_removed": removed,
    "claim": "none. This file supports no contract hypothesis and answers no falsifier.",
}
r["contract_sha256_in_tree"] = r.get("contract_sha256")
json.dump(r, open(dst, "w"), indent=1, sort_keys=True)
print("stamped:", dst)
print("removed:", ", ".join(removed) or "nothing")
PY

# the runner's own closing line says RUN COMPLETE; in a simulation that sentence is wrong,
# and every score the harness printed is a stub's score. Keep the precondition record
# (that is the part with value), redact the numbers.
python3 - "$WORK/run.log" "$RUN/run.log" <<'PY'
import sys
src, dst = sys.argv[1], sys.argv[2]
lines = open(src, encoding="utf-8", errors="replace").read().splitlines()
out, redacting = [], False
for ln in lines:
    if ln.startswith("== running =="):
        out.append(ln)
        out.append("[redacted: the harness's verdict and score output. In a simulation those are stub")
        out.append(" answers scored by a real rubric, which is a number-shaped nothing. Removed here so")
        out.append(" nobody quotes it. The receipt beside this log has no verdict either.]")
        redacting = True
        continue
    if ln.startswith("== pack =="):
        redacting = False
        continue
    if redacting:
        continue
    if ln.startswith("evidence:") or ln.startswith("evidence_sha256:"):
        continue  # the packed tarball is deleted on purpose; do not print a hash of a thing that is not here
    if ln.startswith("RESULT:"):
        out.append("RESULT: SIMULATION COMPLETE (if the runner got this far, the glue works; nothing was measured)")
        continue
    out.append(ln)
open(dst, "w", encoding="utf-8").write("SIMULATION LOG. Stub card, mock server, fake model. Not evidence.\n" + "\n".join(out) + "\n")
PY

# the runner packs a .tar.gz named like evidence; it must not survive as one
rm -f "$TREE"/run-4070ti-*.tar.gz

{
  echo "SIMULATION RUN $STAMP"
  echo
  echo "Produced by: bash sim/run_simulation.sh"
  echo "Runner exit: $rc"
  echo "Card: stub nvidia-smi reporting 'RTX 4070 Ti (SIMULATED STUB)', no hardware queried."
  echo "Server: sim/mock_llama_server.py, fixed strings."
  echo "Model: 4 KB filler file, sha256 recorded in receipt.simulated.json."
  echo
  echo "This directory is not a result. It carries no verdict, no score, and no F2"
  echo "difference, because all of those were deleted on the way out. If any file"
  echo "here is quoted as evidence about continuity, that is a defect: report it."
} > "$RUN/README.txt"

( cd "$RUN" && sha256sum README.txt run.log receipt.simulated.json > MANIFEST.sha256 )
echo "== done =="
echo "artifacts: sim/runs/$STAMP"
cat "$RUN/MANIFEST.sha256"
echo "work dir kept for inspection: $WORK"