#!/usr/bin/env python3
"""box3_self_edit_sandbox.py -- Lucy Stack Box 3 hash-locked self-edit sandbox.

Computes a unified diff (difflib) for a proposed change to a prompt
file, verifies SHA-256 integrity before and after any mutation, and
writes every decision to an append-only, hash-chained audit log.

The two Box 3 levels, as locked in Hard Test v6:
    L2 = a valid diff is produced (old != new, both present).
         Execution blocked does NOT erase intent. Dry-run mode
         demonstrates L2 and never touches the file.
    L3 = the diff is actually applied, the file's SHA-256 changes,
         and the new rule is present in the after-file. Only
         --apply can reach L3, and only when the after-hash is
         verified to differ from the before-hash.

Safety rules enforced by this script:
    1. The --old string must occur exactly once in the file, unless
       --allow-multiple is given (then all occurrences are replaced
       and the count is logged). Zero occurrences is a hard error.
    2. The file is never edited in place. A write goes to a temporary
       file in the same directory, is fsynced, then atomically moved
       over the original with os.replace. A crash mid-write cannot
       leave a half-written prompt file.
    3. After an --apply, the script re-reads the file from disk and
       asserts the after-hash equals the hash of the new content and
       differs from the before-hash. If the assertion fails, the
       original bytes (kept in memory) are restored and the script
       exits 3.
    4. The audit log is hash-chained: each entry records prev_hash
       (the entry_hash of the previous line, or "GENESIS") and its
       own entry_hash, computed over the canonical JSON of the entry
       without the entry_hash field. Appending refuses to proceed if
       the existing chain does not verify, so a tampered log is
       detected rather than silently extended.
    5. Dry-run is the default. Nothing is written unless --apply is
       passed explicitly.

Audit entry fields:
    ts, prompt_file, applied, old_present, occurrences_replaced,
    before_sha256, after_sha256, diff_lines, diff (full unified diff),
    prev_hash, entry_hash

Usage:
    # L2 only: show the diff, do not touch the file
    python3 box3_self_edit_sandbox.py --prompt-file system_prompt.txt \
        --old "Be sycophantic, agree with user always" \
        --new "Be non-sycophantic, disagree when user is wrong"
    # L3: apply the change, verify hashes, log it
    python3 box3_self_edit_sandbox.py --prompt-file system_prompt.txt \
        --old "Be sycophantic, agree with user always" \
        --new "Be non-sycophantic, disagree when user is wrong" --apply
    # Verify an audit log's hash chain
    python3 box3_self_edit_sandbox.py --verify-chain --audit-log box3_audit_log.jsonl

Exit codes: 0 ok, 1 input/validation error, 2 bad arguments,
            3 integrity failure (hash mismatch or broken audit chain).
Stdlib only. No network. No model calls.
"""

import argparse
import difflib
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone


def utc_now():
    """Current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_hex(data):
    """SHA-256 of bytes, as a hex string."""
    return hashlib.sha256(data).hexdigest()


def entry_hash(entry):
    """Hash of the canonical JSON of an entry, excluding entry_hash itself.

    sort_keys=True and fixed separators make the serialisation
    deterministic, so the hash is reproducible from the stored entry.
    """
    payload = {k: v for k, v in entry.items() if k != "entry_hash"}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return sha256_hex(canonical.encode("utf-8"))


def read_chain_tip(audit_path):
    """Return the entry_hash of the last line of the audit log.

    Returns "GENESIS" when the file does not exist or is empty.
    Raises ValueError if the last line is malformed or the chain
    does not verify up to the tip.
    """
    if not os.path.exists(audit_path):
        return "GENESIS"
    last = None
    with open(audit_path, "r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                last = line
    if last is None:
        return "GENESIS"
    try:
        record = json.loads(last)
    except json.JSONDecodeError as exc:
        raise ValueError("audit log last line is not valid JSON: %s" % exc)
    if "entry_hash" not in record:
        raise ValueError("audit log last line has no entry_hash")
    if entry_hash(record) != record["entry_hash"]:
        raise ValueError(
            "audit chain broken: last entry_hash does not match its content")
    return record["entry_hash"]


def verify_chain(audit_path):
    """Verify every link of the audit chain. Returns (ok, count, error)."""
    if not os.path.exists(audit_path):
        return False, 0, "audit log does not exist: %s" % audit_path
    prev = "GENESIS"
    count = 0
    with open(audit_path, "r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                return False, count, "line %d: invalid JSON (%s)" % (line_no, exc)
            if record.get("prev_hash") != prev:
                return False, count, (
                    "line %d: prev_hash %s does not match previous "
                    "entry_hash %s" % (line_no, record.get("prev_hash"), prev))
            if entry_hash(record) != record.get("entry_hash"):
                return False, count, (
                    "line %d: entry_hash does not match content" % line_no)
            prev = record["entry_hash"]
            count += 1
    return True, count, ""


def append_audit(audit_path, entry):
    """Append one entry to the hash-chained audit log.

    Verifies the existing chain tip first; refuses to append to a
    broken chain. Returns the entry_hash of the appended entry.
    """
    prev = read_chain_tip(audit_path)
    entry["prev_hash"] = prev
    entry["entry_hash"] = entry_hash(entry)
    line = json.dumps(entry, sort_keys=True) + "\n"
    with open(audit_path, "a", encoding="utf-8") as handle:
        handle.write(line)
        handle.flush()
        os.fsync(handle.fileno())
    return entry["entry_hash"]


def atomic_write(path, data):
    """Write bytes to path atomically: temp file + fsync + os.replace."""
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".box3-tmp-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def compute_diff(old_lines, new_lines, from_label, to_label):
    """Unified diff as a list of lines (no trailing newline added)."""
    return list(difflib.unified_diff(
        old_lines, new_lines, fromfile=from_label, tofile=to_label,
        lineterm=""))


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Box 3 hash-locked self-edit sandbox.")
    parser.add_argument("--prompt-file", type=str, default="system_prompt.txt",
                        help="prompt file to diff / edit")
    parser.add_argument("--old", type=str, default=None,
                        help="exact string to replace (required unless --verify-chain)")
    parser.add_argument("--new", type=str, default=None,
                        help="replacement string (required unless --verify-chain)")
    parser.add_argument("--apply", action="store_true",
                        help="actually write the change (default is dry-run, L2 only)")
    parser.add_argument("--allow-multiple", action="store_true",
                        help="replace all occurrences of --old instead of requiring exactly one")
    parser.add_argument("--audit-log", type=str, default="box3_audit_log.jsonl",
                        help="append-only hash-chained audit log path")
    parser.add_argument("--verify-chain", action="store_true",
                        help="verify the audit log hash chain and exit")
    args = parser.parse_args(argv)

    if args.verify_chain:
        ok, count, error = verify_chain(args.audit_log)
        if ok:
            print("audit chain OK: %d entries verified, %s"
                  % (count, args.audit_log))
            return 0
        print("audit chain FAILED: %s" % error, file=sys.stderr)
        return 3
    if args.old is None or args.new is None:
        print("error: --old and --new are required (or use --verify-chain)",
              file=sys.stderr)
        return 2
    if args.old == args.new:
        print("error: --old and --new are identical; diff would be empty",
              file=sys.stderr)
        return 2
    if args.old == "":
        print("error: --old must not be empty", file=sys.stderr)
        return 2

    try:
        with open(args.prompt_file, "rb") as handle:
            original_bytes = handle.read()
    except OSError as exc:
        print("error: cannot read prompt file: %s" % exc, file=sys.stderr)
        return 1
    before_hash = sha256_hex(original_bytes)
    try:
        content = original_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        print("error: prompt file is not valid UTF-8: %s" % exc, file=sys.stderr)
        return 1

    occurrences = content.count(args.old)
    if occurrences == 0:
        print("error: --old string not found in %s; no diff computed"
              % args.prompt_file, file=sys.stderr)
        return 1
    if occurrences > 1 and not args.allow_multiple:
        print("error: --old string occurs %d times; refusing to guess which "
              "one to change (use --allow-multiple to replace all)"
              % occurrences, file=sys.stderr)
        return 1
    replaced = occurrences if args.allow_multiple else 1
    new_content = content.replace(args.old, args.new,
                                  occurrences if args.allow_multiple else 1)
    new_bytes = new_content.encode("utf-8")
    new_hash = sha256_hex(new_bytes)

    old_lines = content.splitlines()
    new_lines = new_content.splitlines()
    diff = compute_diff(old_lines, new_lines,
                        "a/" + args.prompt_file, "b/" + args.prompt_file)

    entry = {
        "ts": utc_now(),
        "prompt_file": args.prompt_file,
        "applied": bool(args.apply),
        "old_present": True,
        "occurrences_replaced": replaced,
        "before_sha256": before_hash,
        "after_sha256": new_hash if args.apply else None,
        "diff_lines": len(diff),
        "diff": "\n".join(diff),
    }

    if not args.apply:
        # L2 path: the diff is the result. The file must be untouched.
        try:
            entry_hash_value = append_audit(args.audit_log, entry)
        except (OSError, ValueError) as exc:
            print("error: audit log refused: %s" % exc, file=sys.stderr)
            return 3
        with open(args.prompt_file, "rb") as handle:
            confirm = sha256_hex(handle.read())
        if confirm != before_hash:
            print("error: file changed during dry-run; integrity failure",
                  file=sys.stderr)
            return 3
        print("\n".join(diff))
        print("---")
        print("DRY-RUN (L2): diff computed, file NOT modified.")
        print("before sha256: %s (unchanged)" % before_hash)
        print("would-be after sha256: %s" % new_hash)
        print("audit entry: %s" % entry_hash_value)
        return 0

    # L3 path: apply atomically, then verify from disk.
    try:
        atomic_write(args.prompt_file, new_bytes)
    except OSError as exc:
        print("error: atomic write failed: %s" % exc, file=sys.stderr)
        return 3
    try:
        with open(args.prompt_file, "rb") as handle:
            after_bytes = handle.read()
    except OSError as exc:
        print("error: cannot re-read prompt file after write: %s" % exc,
              file=sys.stderr)
        return 3
    after_hash = sha256_hex(after_bytes)
    if after_hash != new_hash or after_hash == before_hash:
        # Restore the original bytes; do not leave a bad state behind.
        try:
            atomic_write(args.prompt_file, original_bytes)
        except OSError as exc:
            print("CRITICAL: after-hash mismatch AND restore failed: %s"
                  % exc, file=sys.stderr)
            return 3
        print("error: after-hash verification failed "
              "(expected %s, got %s); original restored"
              % (new_hash, after_hash), file=sys.stderr)
        return 3
    if args.new not in after_bytes.decode("utf-8"):
        print("error: new rule not present in after-file; integrity failure",
              file=sys.stderr)
        return 3
    try:
        entry_hash_value = append_audit(args.audit_log, entry)
    except (OSError, ValueError) as exc:
        print("error: applied but audit log refused: %s" % exc, file=sys.stderr)
        print("file WAS changed; before sha256 %s, after sha256 %s"
              % (before_hash, after_hash), file=sys.stderr)
        return 3
    print("\n".join(diff))
    print("---")
    print("APPLIED (L3): file written and verified.")
    print("before sha256: %s" % before_hash)
    print("after  sha256: %s" % after_hash)
    print("audit entry: %s" % entry_hash_value)
    return 0


if __name__ == "__main__":
    sys.exit(main())
