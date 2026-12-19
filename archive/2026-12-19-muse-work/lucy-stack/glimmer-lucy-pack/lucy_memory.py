#!/usr/bin/env python3
"""lucy_memory.py — Lucy shard log for the local Glimmer harness.

Stdlib only. This is the Box1 memory layer: every turn is stored as
[Time + Input + Output + Hash + Drift-Check], hash-chained so a later edit
breaks the chain. Qdrant is the retrieval index for these shards; this
JSONL file is the authoritative log. If Qdrant is down, this file is still
the memory — log that fallback, do not claim Qdrant persistence.

Files (in the current directory, or --dir):
  memory.jsonl    one JSON object per shard, in order
  carry-block.txt latest CARRY BLOCK, written by `carry`

Usage:
  python3 lucy_memory.py init
  python3 lucy_memory.py append --input "user turn" --output "model reply" [--drift none]
  python3 lucy_memory.py preamble [--n 5]
      Prints the CARRY BLOCK + last N shards. Paste / pipe that into the
      start of a Glimmer session as the injected memory — that is the
      "no paste" mechanism: the harness injects it, the user does not type it.
  python3 lucy_memory.py carry --text "CARRY: [date] [...]"
  python3 lucy_memory.py verify
      Recomputes the hash chain. Exit 0 = chain intact, 1 = broken/tampered.

Hash: sha256(prev_hash + time + input + output + drift_check).
Genesis prev_hash is 64 zeroes. Never edit memory.jsonl by hand — append
only. A correction is a new shard that says so, not an edit.
"""

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _shard_hash(prev, time, inp, out, drift):
    h = hashlib.sha256()
    h.update((prev + time + inp + out + drift).encode("utf-8"))
    return h.hexdigest()


def _paths(directory):
    d = Path(directory)
    return d / "memory.jsonl", d / "carry-block.txt"


def cmd_init(directory):
    mem, carry = _paths(directory)
    Path(directory).mkdir(parents=True, exist_ok=True)
    mem.touch(exist_ok=True)
    if not carry.exists():
        carry.write_text("CARRY: [not yet written — end the first session with a CARRY BLOCK]\n",
                         encoding="utf-8")
    print(f"memory log: {mem}")
    print(f"carry block: {carry}")


def cmd_append(directory, inp, out, drift):
    mem, _ = _paths(directory)
    prev = GENESIS
    if mem.exists() and mem.stat().st_size:
        last = mem.read_text(encoding="utf-8").strip().splitlines()[-1]
        prev = json.loads(last)["hash"]
    shard = {"time": _now(), "input": inp, "output": out,
             "drift_check": drift, "prev_hash": prev}
    shard["hash"] = _shard_hash(prev, shard["time"], inp, out, drift)
    with mem.open("a", encoding="utf-8") as f:
        f.write(json.dumps(shard, ensure_ascii=False) + "\n")
    print(f"shard {shard['hash'][:12]}… appended ({mem})")
    return 0


def cmd_preamble(directory, n):
    mem, carry = _paths(directory)
    lines = []
    if carry.exists():
        lines.append(carry.read_text(encoding="utf-8").strip())
    lines.append("")
    lines.append(f"[Injected memory — last {n} shard(s) from memory.jsonl. "
                 "This is harness-injected context, not user-typed paste.]")
    if mem.exists() and mem.stat().st_size:
        shards = mem.read_text(encoding="utf-8").strip().splitlines()[-n:]
        for raw in shards:
            s = json.loads(raw)
            lines.append(f"- [{s['time']}] IN: {s['input']}")
            lines.append(f"  OUT: {s['output']}")
            lines.append(f"  HASH: {s['hash'][:16]}… DRIFT: {s['drift_check']}")
    else:
        lines.append("[No shards logged yet.]")
    print("\n".join(lines))
    return 0


def cmd_carry(directory, text):
    _, carry = _paths(directory)
    carry.write_text(text.rstrip() + "\n", encoding="utf-8")
    print(f"carry block written to {carry}")
    return 0


def cmd_verify(directory):
    mem, _ = _paths(directory)
    if not mem.exists() or not mem.stat().st_size:
        print("no shards yet — nothing to verify")
        return 0
    prev = GENESIS
    count = 0
    for raw in mem.read_text(encoding="utf-8").strip().splitlines():
        s = json.loads(raw)
        expect = _shard_hash(prev, s["time"], s["input"], s["output"], s["drift_check"])
        if s["prev_hash"] != prev or s["hash"] != expect:
            print(f"CHAIN BROKEN at shard {count + 1}: {s['hash'][:16]}…")
            return 1
        prev = s["hash"]
        count += 1
    print(f"chain intact: {count} shard(s), head {prev[:16]}…")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", default=".")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    p = sub.add_parser("append")
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--drift", default="none")
    p = sub.add_parser("preamble")
    p.add_argument("--n", type=int, default=5)
    p = sub.add_parser("carry")
    p.add_argument("--text", required=True)
    sub.add_parser("verify")
    args = ap.parse_args(argv)
    if args.cmd == "init":
        cmd_init(args.dir)
    elif args.cmd == "append":
        return cmd_append(args.dir, args.input, args.output, args.drift)
    elif args.cmd == "preamble":
        return cmd_preamble(args.dir, args.n)
    elif args.cmd == "carry":
        return cmd_carry(args.dir, args.text)
    elif args.cmd == "verify":
        return cmd_verify(args.dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
