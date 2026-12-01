#!/usr/bin/env python3
"""F2 only: does cache_prompt change a greedy answer on the frozen 24 probes?

Standalone, stdlib only. Talks to an already-running llama-server, so anyone with
a llama.cpp build can reproduce the contract's F2 clause without my harness and
without trusting me. It does not start, kill, or configure a server.

    llama-server -m <gguf> -c 8192 -np 1 --port 8080
    python3 f2.py --base http://127.0.0.1:8080

Exit codes: 1 = F2 fired (a normalised difference), 0 = no difference seen,
2 = setup failed (nothing was tested). Prints the difference class for every
item: raw bytes, whitespace only, or a real difference. Whitespace-only is
reported as not evidence.

The frozen inputs are read from ./probe and their SHA256 is checked against
MANIFEST.sha256 when that file is present, so an edited probe set is visible.
"""
import argparse, hashlib, json, os, re, sys, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = os.path.join(HERE, "probe")


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def norm(s):
    """Same normalisation as harness.py. Keep the two in step (F4)."""
    return re.sub(r"[^a-z0-9. ]+", " ", s.lower().replace(",", "")).strip()


def load_script():
    turns = []
    with open(os.path.join(PROBE, "script.txt"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("@user:"):
                turns.append({"role": "user", "content": line[6:].strip()})
            elif line.startswith("@assistant:"):
                turns.append({"role": "assistant", "content": line[11:].strip()})
            else:
                raise SystemExit("probe/script.txt: unparsable line: %r" % line[:60])
    return turns


def load_items():
    items = []
    with open(os.path.join(PROBE, "items.jsonl"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                items.append(json.loads(line))
    if len(items) != 24:
        raise SystemExit("probe/items.jsonl has %d items, contract froze 24" % len(items))
    return items


class Client:
    def __init__(self, base):
        self.base = base.rstrip("/")

    def _post(self, path, obj, timeout):
        data = json.dumps(obj).encode()
        req = urllib.request.Request(self.base + path, data=data,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())

    def get(self, path, timeout=30):
        with urllib.request.urlopen(self.base + path, timeout=timeout) as r:
            return json.loads(r.read().decode())

    def render(self, messages):
        # /apply-template means the prompt hash is exact, not guessed.
        return self._post("/apply-template", {"messages": messages}, 120)["prompt"]

    def complete(self, prompt, cache, n_predict, seed):
        body = {"prompt": prompt, "n_predict": n_predict, "cache_prompt": cache,
                "temperature": 0.0, "top_k": 1, "seed": seed, "id_slot": 0,
                "stop": ["</s>", "<|im_end|>"], "n_probs": 0}
        r = self._post("/completion", body, 1800)
        return {"text": r.get("content", ""),
                "timings": r.get("timings"),
                "stopped": r.get("stop_type"),
                "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()}


def probe_all(c, turns, items, cache, n_predict, seed):
    out = {}
    for it in items:
        msgs = list(turns) + [{"role": "user", "content": it["probe"]}]
        prompt = c.render(msgs)
        out[it["id"]] = c.complete(prompt, cache, n_predict, seed)
    return out


def classify(a, b):
    if a == b:
        return "identical"
    if norm(a) == norm(b):
        return "whitespace_only"
    return "different"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8080")
    ap.add_argument("--n-predict", type=int, default=96)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=os.path.join(HERE, "f2-out.json"))
    ap.add_argument("--both-orders", action="store_true",
                    help="also run hot-then-cold, to show whether the result depends on order")
    ap.add_argument("--timeout", type=int, default=1800)
    args = ap.parse_args()

    c = Client(args.base)

    items_sha = sha256_file(os.path.join(PROBE, "items.jsonl"))
    script_sha = sha256_file(os.path.join(PROBE, "script.txt"))
    manifest_note = "no MANIFEST.sha256"
    mf = os.path.join(HERE, "MANIFEST.sha256")
    if os.path.isfile(mf):
        want = {}
        with open(mf) as f:
            for line in f:
                parts = line.split()
                if len(parts) == 2:
                    want[parts[1].lstrip("*./")] = parts[0]
        checked = []
        for rel, digest in (("probe/items.jsonl", items_sha), ("probe/script.txt", script_sha),
                            ("CONTRACT.md", sha256_file(os.path.join(HERE, "CONTRACT.md")))):
            got = want.get(rel)
            checked.append("%s %s" % (rel, "ok" if got == digest else
                                      "MISMATCH (manifest %s, file %s)" % (got, digest)))
        manifest_note = "; ".join(checked)
        if "MISMATCH" in manifest_note:
            print("probe files do not match MANIFEST.sha256: " + manifest_note, file=sys.stderr)

    try:
        props = c.get("/props")
    except (urllib.error.URLError, OSError) as e:
        print("cannot reach %s/props (%s)" % (args.base, e), file=sys.stderr)
        print("start the server first, e.g.: llama-server -m <gguf> -c 8192 -np 1 --port 8080",
              file=sys.stderr)
        return 2

    turns = load_script()
    items = load_items()
    try:
        transcript = c.render(turns)
    except urllib.error.HTTPError as e:
        print("POST /apply-template failed: HTTP %s. That endpoint arrived in llama.cpp "
              "server builds from early 2025; an older build cannot be used for an exact "
              "prompt hash. Upgrade the build or use harness.py on a recent one." % e.code,
              file=sys.stderr)
        return 2
    except urllib.error.URLError as e:
        print("cannot reach %s (%s)" % (args.base, e.reason), file=sys.stderr)
        return 2
    print("server: %s" % args.base)
    print("model:  %s" % props.get("model_path", "(not reported by this build)"))
    print("n_ctx:  %s   n_predict: %d   seed: %d" % (props.get("default_generation_settings", {})
                                                    .get("n_ctx", props.get("n_ctx", "?")),
                                                    args.n_predict, args.seed))
    print("frozen: items %s" % items_sha)
    print("frozen: %s" % manifest_note)

    def arm(order):
        result = {}
        if order == "cold_first":
            c.complete(transcript, False, 0, args.seed)
            result["cold"] = probe_all(c, turns, items, False, args.n_predict, args.seed)
            c.complete(transcript, True, 0, args.seed)
            result["hot"] = probe_all(c, turns, items, True, args.n_predict, args.seed)
        else:
            c.complete(transcript, True, 0, args.seed)
            result["hot"] = probe_all(c, turns, items, True, args.n_predict, args.seed)
            c.complete(transcript, False, 0, args.seed)
            result["cold"] = probe_all(c, turns, items, False, args.n_predict, args.seed)
        return result

    runs = {}
    started = utc()
    t0 = time.time()
    runs["cold_first"] = arm("cold_first")
    if args.both_orders:
        runs["hot_first"] = arm("hot_first")
    elapsed = round(time.time() - t0, 1)

    verdicts = {}
    for name, r in runs.items():
        verdicts[name] = {}
        for it in items:
            iid = it["id"]
            a, b = r["cold"][iid]["text"], r["hot"][iid]["text"]
            verdicts[name][iid] = classify(a, b)

    v = verdicts["cold_first"]
    differing = [i for i in v if v[i] == "different"]
    ws_only = [i for i in v if v[i] == "whitespace_only"]
    identical = [i for i in v if v[i] == "identical"]

    print("\n--- per-item, cold_prompt vs cache_prompt ---")
    for it in items:
        iid = it["id"]
        print("%-3s %-15s %s" % (iid, v[iid], it["kind"]))

    print("\nidentical: %d   whitespace only: %d   different: %d  (of %d)"
          % (len(identical), len(ws_only), len(differing), len(items)))
    if differing:
        print("differing: %s" % ", ".join(differing))
        print("F2 FIRED. Show these two answers side by side; the cache changed what was said.")
    elif ws_only:
        print("whitespace-only differences in %s. That is formatting, not state. "
              "Do not report it as F2." % ", ".join(ws_only))
    else:
        print("F2 did not fire on this build and card. That is a real result, not a null to hide.")

    receipt = {
        "what": "F2, cache_prompt vs recomputed prompt, frozen 24 probes",
        "contract_sha256": sha256_file(os.path.join(HERE, "CONTRACT.md")),
        "items_sha256": items_sha, "script_sha256": script_sha,
        "manifest_check": manifest_note,
        "server": args.base, "props": props,
        "started_utc": started, "finished_utc": utc(), "wall_seconds": elapsed,
        "n_predict": args.n_predict, "seed": args.seed,
        "verdict_per_item": verdicts, "runs": runs,
        "differing_items": differing, "whitespace_only_items": ws_only,
        "f2_fired": len(differing) > 0,
        "caveat": ("This is F2 alone. It says the cache changes an answer; it does not say "
                   "anything survived a process restart. F1 and F3 are separate arms."),
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(receipt, f, indent=1, sort_keys=True)
    print("\nwrote %s  sha256 %s" % (args.out, sha256_file(args.out)))
    return 1 if differing else 0


if __name__ == "__main__":
    sys.exit(main())