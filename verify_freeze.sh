#!/usr/bin/env bash
# Stranger's freeze check. No trust in Lucy required: fetches the frozen text
# from the commit that FREEZE.md names and compares hashes locally.
#
#   bash verify_freeze.sh
#
# Exit 0 = the frozen file at commit A hashes to the number FREEZE.md claims,
# and both commit URLs answer HTTP 200. Exit 1 = anything else.
set -uo pipefail

REPO_SLUG="jasonfarnham81-ops/Lucy-stack-3"
COMMIT_A="51c6189d3292be6c159139847e7bf2f483d0fa2e"
EXPECT="07ec4b2d6f3c07e6bfa74047a64426aaf3a3e6a2b92d11b9753e5d759361a94e"
CONTRACT_URL="https://raw.githubusercontent.com/${REPO_SLUG}/${COMMIT_A}/CONTRACT.md"
PAGE_URL="https://github.com/${REPO_SLUG}/commit/${COMMIT_A}"

fail=0
say() { printf '%s\n' "$*"; }

say "contract at commit A:"
say "  url: $CONTRACT_URL"

code=$(curl -s -o /dev/null -w '%{http_code}' "$PAGE_URL" || echo 000)
say "  commit page HTTP $code"
[ "$code" = "200" ] || fail=1

tmp=$(mktemp)
curl -fsSL "$CONTRACT_URL" -o "$tmp" || { say "  FAIL: could not download CONTRACT.md"; rm -f "$tmp"; exit 1; }
got=$(sha256sum "$tmp" | cut -d' ' -f1)
rm -f "$tmp"

say "  expected sha256: $EXPECT"
say "  actual   sha256: $got"
if [ "$got" = "$EXPECT" ]; then
  say "  FREEZE VERIFIED: the text at commit A is the text FREEZE.md froze."
else
  say "  FAIL: the text at commit A does not match the frozen hash."
  fail=1
fi

exit "$fail"