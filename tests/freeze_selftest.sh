#!/usr/bin/env bash
# freeze_selftest.sh — prove freeze.sh refuses the things it claims to refuse,
# and that the hash it records is the hash commit A actually contains.
#
# Uses a scratch clone and an empty bare repo in /tmp. Never touches the real repo.
# Exit 0 = every check held. Exit 1 = at least one did not.
set -uo pipefail
cd "$(dirname "$0")/.."   # repo root
ROOT="$PWD"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf 'PASS  %s\n' "$*"; }
bad() { FAIL=$((FAIL+1)); printf 'FAIL  %s\n' "$*"; }

fresh() {  # fresh() -> clean clone at $WORK/ft, empty bare at $WORK/bare.git
  rm -rf "$WORK/ft" "$WORK/bare.git"
  git clone -q "$ROOT" "$WORK/ft" || return 1
  git init -q --bare "$WORK/bare.git" || return 1
  git -C "$WORK/ft" config user.name "freeze-selftest"
  git -C "$WORK/ft" config user.email "freeze-selftest@localhost"
}

# T1 happy path
if fresh; then
  OUT="$(cd "$WORK/ft" && bash freeze.sh "$WORK/bare.git" --dry-run 2>&1)"; RC=$?
  if [ "$RC" = 0 ] && [ -f "$WORK/ft/FREEZE.md" ]; then
    ok "T1 dry-run completes and writes FREEZE.md"
  else
    bad "T1 dry-run failed (rc=$RC): $OUT"
  fi
  A="$(sed -n 's/.*Commit A: \([0-9a-f]\{40\}\).*/\1/p' "$WORK/ft/FREEZE.md" | head -1)"
  H="$(sed -n 's/.*SHA256 at commit A: `\([0-9a-f]\{64\}\)`.*/\1/p' "$WORK/ft/FREEZE.md" | head -1)"
  REAL="$(git -C "$WORK/ft" show "$A:CONTRACT.md" | sha256sum | cut -d' ' -f1)"
  if [ -n "$A" ] && [ "$H" = "$REAL" ]; then
    ok "T1 recorded hash equals CONTRACT.md at commit A (checked with git show, not trust)"
  else
    bad "T1 hash mismatch: recorded=$H actual=$REAL commit=$A"
  fi
  if git -C "$WORK/ft" ls-remote "$WORK/bare.git" | grep -q "$(git -C "$WORK/ft" rev-parse HEAD)"; then
    ok "T1 push landed on the remote (read back, not assumed)"
  else
    bad "T1 push did not land"
  fi

  # T2 write-once
  OUT="$(cd "$WORK/ft" && bash freeze.sh "$WORK/bare.git" --dry-run 2>&1)"; RC=$?
  case "$RC:$OUT" in
    1:*write-once*) ok "T2 second freeze is refused" ;;
    *) bad "T2 second freeze not refused (rc=$RC): $OUT" ;;
  esac
fi

# T3 dirty tree
if fresh; then
  echo junk >> "$WORK/ft/README.md"
  OUT="$(cd "$WORK/ft" && bash freeze.sh "$WORK/bare.git" --dry-run 2>&1)"; RC=$?
  case "$RC:$OUT" in
    1:*dirty*) ok "T3 dirty tree is refused" ;;
    *) bad "T3 dirty tree not refused (rc=$RC): $OUT" ;;
  esac
fi

# T4 committed change with a stale manifest
if fresh; then
  echo "# tweak" >> "$WORK/ft/harness.py"
  git -C "$WORK/ft" commit -q -am "stale manifest on purpose"
  OUT="$(cd "$WORK/ft" && bash freeze.sh "$WORK/bare.git" --dry-run 2>&1)"; RC=$?
  case "$RC:$OUT" in
    1:*MANIFEST*) ok "T4 committed change without manifest refresh is refused" ;;
    *) bad "T4 stale manifest not refused (rc=$RC): $OUT" ;;
  esac
fi

# T5 missing argument
OUT="$(cd "$ROOT" && bash freeze.sh 2>&1)"; RC=$?
case "$RC:$OUT" in
  1:*usage*) ok "T5 missing remote argument is refused" ;;
  *) bad "T5 missing argument not refused (rc=$RC): $OUT" ;;
esac

printf '\n%d passed, %d failed\n' "$PASS" "$FAIL"
[ "$FAIL" = 0 ]