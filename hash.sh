#!/usr/bin/env bash
# Prints one sha256 line per file in deterministic order. Feed the output into the repo as MANIFEST.sha256.
set -euo pipefail
cd "$(dirname "$0")"
find . -maxdepth 2 -type f \( -name '*.md' -o -name '*.py' -o -name '*.txt' -o -name '*.jsonl' -o -name '*.sh' \) \
  ! -name 'FREEZE.md' \
  | sed 's|^\./||' | LC_ALL=C sort | while read -r f; do
      printf '%s  %s\n' "$(sha256sum "$f" | cut -d' ' -f1)" "$f"
    done
