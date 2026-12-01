#!/usr/bin/env bash
# Checks f2.py's three outcomes against a mock server. No GPU, no model.
set -uo pipefail
cd "$(dirname "$0")/.."

fail=0
run() { # $1 mode, $2 expected exit, $3 expected differing count
  MODE="$1" python3 tests/mock_server.py 8092 & pid=$!
  sleep 0.7
  python3 f2.py --base http://127.0.0.1:8092 --out "/tmp/f2-selftest-$1.json" --both-orders >/tmp/f2-selftest-$1.log
  rc=$?
  kill $pid 2>/dev/null; wait $pid 2>/dev/null
  n=$(python3 -c "import json;print(len(json.load(open('/tmp/f2-selftest-$1.json'))['differing_items']))" 2>/dev/null || echo ERR)
  if [ "$rc" = "$2" ] && [ "$n" = "$3" ]; then
    echo "ok   MODE=$1 exit=$rc differing=$n"
  else
    echo "FAIL MODE=$1 exit=$rc (want $2) differing=$n (want $3); see /tmp/f2-selftest-$1.log"
    fail=1
  fi
}

run diff 1 2
run ws 0 0
run same 0 0
exit $fail