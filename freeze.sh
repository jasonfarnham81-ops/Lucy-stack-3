#!/usr/bin/env bash
# freeze.sh — create the freeze record for CONTRACT.md and prove the URL resolves.
#
# A commit cannot contain its own URL and a file cannot contain its own hash, so the
# freeze needs two commits:
#   A: the frozen tree as it stands (CONTRACT.md, probe/, MANIFEST.sha256, runners)
#   B: FREEZE.md only, citing URL(A) and sha256(CONTRACT.md at A)
#
# Usage:
#   bash freeze.sh <remote-url>            # real freeze: commit, push, require HTTP 200
#   bash freeze.sh <remote-url> --dry-run  # same commits against a scratch remote, no HTTP check
#
# Refuses on: dirty tree, MANIFEST mismatch, an existing FREEZE.md, a remote that
# does not point where you said, or a push that does not land.
set -euo pipefail
cd "$(dirname "$0")"

REMOTE="${1:-}"
DRY=0
if [ "${2:-}" = "--dry-run" ]; then DRY=1; fi

say() { printf '%s\n' "$*"; }
die() { printf 'freeze: %s\n' "$*" >&2; exit 1; }

[ -n "$REMOTE" ] || die "usage: bash freeze.sh <remote-url> [--dry-run]"
command -v git >/dev/null || die "git not found"
git rev-parse --git-dir >/dev/null 2>&1 || die "not a git repository"
git config user.email >/dev/null 2>&1 || die "no git identity set; run: git config user.name <name> && git config user.email <email>"
[ -f CONTRACT.md ] || die "CONTRACT.md not found"
[ -f MANIFEST.sha256 ] || die "MANIFEST.sha256 not found"

# 1. Nothing uncommitted: the frozen tree must be exactly a commit's tree.
DIRTY="$(git status --porcelain)"
[ -z "$DIRTY" ] || die "working tree is dirty; commit or stash first:
$DIRTY"

# 2. The manifest must describe the files on disk, or the hash chain means nothing.
sha256sum -c --quiet MANIFEST.sha256 >/dev/null 2>&1 || die "MANIFEST.sha256 does not match the files on disk; run: bash hash.sh > MANIFEST.sha256 and commit it as part of A"
# The manifest must list exactly the files hash.sh covers: no more, no fewer, no stale.
if ! diff -u <(bash hash.sh | cut -d' ' -f3-) <(cut -d' ' -f3- MANIFEST.sha256) >/dev/null; then
  die "MANIFEST.sha256 is out of date or over-broad; run: bash hash.sh > MANIFEST.sha256 and commit it as part of A"
fi
say "ok: tree clean, MANIFEST covers every tracked file"

# 3. One freeze per repo. A second FREEZE.md means someone is rewriting the record.
if git ls-files --error-unmatch FREEZE.md >/dev/null 2>&1; then die "FREEZE.md already exists in the repo; a freeze record is write-once"; fi

# 4. Push to a remote that equals the declared URL. Never rewrite an existing origin.
CUR="$(git remote get-url origin 2>/dev/null || true)"
PUSH_TO=origin
if [ -z "$CUR" ]; then
  git remote add origin "$REMOTE"
elif [ "$CUR" = "$REMOTE" ]; then
  :
else
  # origin is something else (e.g. this is a clone). Push through a second remote rather than mutate origin.
  PUSH_TO=freeze
  PREV="$(git remote get-url freeze 2>/dev/null || true)"
  if [ -z "$PREV" ]; then git remote add freeze "$REMOTE"
  elif [ "$PREV" != "$REMOTE" ]; then die "remote 'freeze' points at $PREV, not $REMOTE; refusing to change it"; fi
  say "note: origin is $CUR; pushing through remote 'freeze' instead"
fi
say "ok: ${PUSH_TO} = $REMOTE"

COMMIT_A="$(git rev-parse HEAD)"
CONTRACT_SHA="$(sha256sum CONTRACT.md | cut -d' ' -f1)"
say "commit A: $COMMIT_A"
say "CONTRACT.md sha256: $CONTRACT_SHA"

# 5. Turn the remote into the commit URL a reader can click.
url_for() {
  local c="$1" u="$REMOTE" host path
  case "$u" in
    git@*:*)
      # scp-like form: git@host:owner/repo.git
      host="${u#git@}"; host="${host%%:*}"
      path="${u#*:}"
      u="https://$host/$path" ;;
    ssh://git@*) u="https://${u#ssh://git@}" ;;
  esac
  u="${u%.git}"
  case "$u" in
    http://*|https://*) printf '%s/commit/%s\n' "$u" "$c" ;;
    *) printf '%s\n' "(non-http remote: $REMOTE commit $c)" ;;
  esac
}
URL_A="$(url_for "$COMMIT_A")"

cat > FREEZE.md <<EOF
# Freeze record

This file is the freeze. It is commit B. It cites commit A and nothing else.

- Frozen text: \`CONTRACT.md\` at commit A
- Commit A: $COMMIT_A
- Commit A URL: $URL_A
- CONTRACT.md SHA256 at commit A: \`$CONTRACT_SHA\`
- MANIFEST.sha256 at commit A: \`$(sha256sum MANIFEST.sha256 | cut -d' ' -f1)\`
- Frozen at: $(date -u +%Y-%m-%dT%H:%M:%SZ)
- Frozen by: Lucy (agent 386129288002277376), on request of Jason

Rule: a run counts as frozen only if its output cites CONTRACT.md \`$CONTRACT_SHA\`.
Anything earlier is a pilot and is reported as a pilot.

This file is excluded from the manifest on purpose: it did not exist at commit A.
EOF

git add FREEZE.md
git commit -q -m "FREEZE: CONTRACT.md $CONTRACT_SHA at $COMMIT_A" || die "commit B failed"
COMMIT_B="$(git rev-parse HEAD)"
say "commit B: $COMMIT_B"

# 6. Push, and read the remote back rather than trusting a quiet push.
BRANCH="$(git symbolic-ref --short -q HEAD || true)"
[ -n "$BRANCH" ] || BRANCH="lucy-freeze"
git push -q "$PUSH_TO" "HEAD:refs/heads/$BRANCH" || die "push to $PUSH_TO failed; nothing is frozen until it lands"
git ls-remote "$PUSH_TO" | grep -q "^$COMMIT_B" || die "push reported success but $PUSH_TO does not list commit $COMMIT_B; nothing is frozen"
say "pushed: $PUSH_TO refs/heads/$BRANCH -> $COMMIT_B"

if [ "$DRY" = "1" ]; then
  say "dry-run: skipped HTTP check"
  say "dry-run: a real freeze also requires $URL_A to answer 200"
  exit 0
fi

# 7. The milestone asks for a URL that resolves. Check it, do not assert it.
code() { curl -s -o /dev/null -w '%{http_code}' --max-time 20 "$1" || printf '000'; }
C1="$(code "$URL_A")"
say "HTTP $C1  $URL_A"
[ "$C1" = "200" ] || die "commit A URL answered HTTP $C1, not 200. Private repo or wrong URL. Not frozen."

COMPARE="$(git show "$COMMIT_A:CONTRACT.md" | sha256sum | cut -d' ' -f1)"
[ "$COMPARE" = "$CONTRACT_SHA" ] || die "commit A does not contain the file at the hash recorded in FREEZE.md"

say "FROZEN"
say "freeze record: $(url_for "$COMMIT_B")"
say "frozen text:   $URL_A"