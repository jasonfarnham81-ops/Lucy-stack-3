#!/usr/bin/env python3
"""ingest_qdrant.py — ingest Lucy shards from memory.jsonl into Qdrant.

Stdlib only. Closes the one gap the Glimmer pack shipped with on
7 Dec 2026: the Qdrant collection and embedder were documented in the
README, but no script embedded shards or upserted them, so Qdrant was
an empty index and memory.jsonl was the only memory.

What it does, in order:
  1. Verifies the memory.jsonl hash chain first (same formula as
     lucy_memory.py: sha256(prev_hash + time + input + output + drift)).
     A broken chain stops the run — a tampered shard must never be
     ingested as if it were clean.
  2. Embeds each shard with Ollama nomic-embed-text
     (POST /api/embeddings, expects 768 dims, per the README).
  3. Upserts one Qdrant point per shard into collection `lucy_shards`
     (PUT /collections/lucy_shards/points). Point id is a deterministic
     UUID from the first 128 bits of the shard hash, so re-running the
     ingest overwrites the same point instead of duplicating it.
     Payload is the full shard JSON (time, input, output, drift_check,
     hash, prev_hash) — Qdrant is the retrieval index, memory.jsonl
     stays the authoritative log.

Usage (run from the glimmer-lucy-pack directory, Qdrant + Ollama up):
  python3 ingest_qdrant.py                       # ingest all shards
  python3 ingest_qdrant.py --only-new            # skip hashes already ingested
  python3 ingest_qdrant.py --dry-run             # chain check + plan, no network
  python3 ingest_qdrant.py --check               # collection status only
  python3 ingest_qdrant.py --ensure-collection   # create lucy_shards first

State: ingest-state.json in --dir records ingested shard hashes (for
--only-new) and the last run summary. A report is also printed to
stdout as JSON: {"ingested": N, "skipped": N, "collection": ...,
"model": ..., "head_hash": ...}. Log that report with the run.

Defaults match the pack: Qdrant http://localhost:6333, Ollama
http://localhost:11434, collection lucy_shards, model nomic-embed-text,
768 dims, Cosine distance. Override with --qdrant-url / --ollama-url.

Exit 0 = ingested (or nothing new), 1 = chain broken / missing log /
server or embedding error, 2 = usage error.
"""

import argparse
import hashlib
import json
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64
COLLECTION = "lucy_shards"
EMBED_MODEL = "nomic-embed-text"
VECTOR_SIZE = 768


def _shard_hash(prev, time, inp, out, drift):
    h = hashlib.sha256()
    h.update((prev + time + inp + out + drift).encode("utf-8"))
    return h.hexdigest()


def _shard_text(s):
    return (f"[{s['time']}] IN: {s['input']}\n"
            f"OUT: {s['output']}\nDRIFT: {s['drift_check']}")


def _point_id(shard_hash):
    # Deterministic UUID from the first 128 bits of the shard hash.
    return str(uuid.UUID(int=int(shard_hash[:32], 16)))


def load_shards(directory):
    mem = Path(directory) / "memory.jsonl"
    if not mem.exists() or not mem.stat().st_size:
        return None, "no shards yet — memory.jsonl missing or empty"
    shards = []
    prev = GENESIS
    for i, raw in enumerate(mem.read_text(encoding="utf-8").strip().splitlines(), 1):
        s = json.loads(raw)
        expect = _shard_hash(prev, s["time"], s["input"], s["output"], s["drift_check"])
        if s["prev_hash"] != prev or s["hash"] != expect:
            return None, f"CHAIN BROKEN at shard {i}: {s['hash'][:16]}… — ingest refused"
        prev = s["hash"]
        shards.append(s)
    return shards, None


def _http(method, url, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        raise RuntimeError(f"{method} {url} -> HTTP {e.code}: {body[:300]}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"{method} {url} -> unreachable: {e.reason}")


def ensure_collection(qdrant_url):
    status, body = _http("PUT", f"{qdrant_url}/collections/{COLLECTION}",
                         {"vectors_config": {"size": VECTOR_SIZE, "distance": "Cosine"}})
    # Qdrant returns 200 on create; 409 if the collection already exists.
    return status, body


def collection_status(qdrant_url):
    status, body = _http("GET", f"{qdrant_url}/collections/{COLLECTION}")
    result = body.get("result", {})
    return {"status": status, "points_count": result.get("points_count"),
            "vectors_config": result.get("config", {}).get("params", {}).get("vectors")}


def embed(ollama_url, text):
    status, body = _http("POST", f"{ollama_url}/api/embeddings",
                         {"model": EMBED_MODEL, "prompt": text})
    vec = body.get("embedding")
    if not isinstance(vec, list) or len(vec) != VECTOR_SIZE:
        raise RuntimeError(f"embedding wrong size: expected {VECTOR_SIZE}, "
                           f"got {len(vec) if isinstance(vec, list) else type(vec)}")
    return vec


def upsert(qdrant_url, points):
    status, body = _http("PUT", f"{qdrant_url}/collections/{COLLECTION}/points",
                         {"points": points})
    result = body.get("result", {})
    if result.get("status") not in ("ok", "completed", None) and body.get("status") != "ok":
        raise RuntimeError(f"upsert unexpected result: {body}")
    return status, body


def load_state(directory):
    p = Path(directory) / "ingest-state.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"ingested_hashes": []}


def save_state(directory, state):
    p = Path(directory) / "ingest-state.json"
    p.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", default=".")
    ap.add_argument("--qdrant-url", default="http://localhost:6333")
    ap.add_argument("--ollama-url", default="http://localhost:11434")
    ap.add_argument("--dry-run", action="store_true",
                    help="verify the chain and print the plan; no network calls")
    ap.add_argument("--check", action="store_true",
                    help="print Qdrant collection status and exit")
    ap.add_argument("--ensure-collection", action="store_true",
                    help="create the lucy_shards collection first (no-op if it exists)")
    ap.add_argument("--only-new", action="store_true",
                    help="skip shard hashes recorded in ingest-state.json")
    args = ap.parse_args(argv)

    if args.check:
        try:
            print(json.dumps(collection_status(args.qdrant_url), indent=2))
            return 0
        except RuntimeError as e:
            print(f"check failed: {e}", file=sys.stderr)
            return 1

    shards, err = load_shards(args.dir)
    if err:
        print(err, file=sys.stderr)
        return 1
    print(f"chain intact: {len(shards)} shard(s), head {shards[-1]['hash'][:16]}…")

    state = load_state(args.dir)
    already = set(state.get("ingested_hashes", []))
    todo = [s for s in shards if s["hash"] not in already] if args.only_new else list(shards)
    skipped = len(shards) - len(todo)
    print(f"to ingest: {len(todo)} shard(s), skipped (already ingested): {skipped}")

    if args.dry_run:
        for s in todo:
            print(f"  would ingest {s['hash'][:16]}… id={_point_id(s['hash'])} "
                  f"text_len={len(_shard_text(s))}")
        return 0

    if args.ensure_collection:
        try:
            ensure_collection(args.qdrant_url)
            print(f"collection {COLLECTION} ready ({VECTOR_SIZE} dims, Cosine)")
        except RuntimeError as e:
            # 409 = already exists is fine; anything else is not.
            if "409" not in str(e):
                print(f"ensure-collection failed: {e}", file=sys.stderr)
                return 1
            print(f"collection {COLLECTION} already exists")

    points = []
    for s in todo:
        try:
            vec = embed(args.ollama_url, _shard_text(s))
        except RuntimeError as e:
            print(f"embedding failed for {s['hash'][:16]}…: {e}", file=sys.stderr)
            return 1
        points.append({"id": _point_id(s["hash"]), "vector": vec,
                       "payload": {"time": s["time"], "input": s["input"],
                                   "output": s["output"], "drift_check": s["drift_check"],
                                   "hash": s["hash"], "prev_hash": s["prev_hash"]}})
    if points:
        try:
            upsert(args.qdrant_url, points)
        except RuntimeError as e:
            print(f"upsert failed: {e}", file=sys.stderr)
            return 1

    state["ingested_hashes"] = sorted({*already, *(s["hash"] for s in todo)})
    state["last_run"] = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                         "ingested": len(points), "skipped": skipped,
                         "collection": COLLECTION, "model": EMBED_MODEL,
                         "head_hash": shards[-1]["hash"]}
    save_state(args.dir, state)
    report = {"ingested": len(points), "skipped": skipped, "collection": COLLECTION,
              "model": EMBED_MODEL, "vector_size": VECTOR_SIZE,
              "head_hash": shards[-1]["hash"]}
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
