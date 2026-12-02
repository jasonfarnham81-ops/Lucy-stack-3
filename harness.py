#!/usr/bin/env python3
"""Continuity harness for llama.cpp. Stdlib only. Writes out/receipt.json.

Reads CONTRACT.md. Does not invent thresholds: F1 and F3 are 2/8, exactly as frozen.

Usage
  python3 harness.py --model ./models/qwen2.5-7b-instruct-q4_k_m.gguf --out ./out
  python3 harness.py --model <gguf> --out ./out --cheap-test   # only the cache test
"""
import argparse, hashlib, json, os, random, re, shutil, signal, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = os.path.join(HERE, "probe")


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Server:
    def __init__(self, bin_path, model, port, slots_dir, extra):
        self.bin, self.model, self.port = bin_path, model, port
        self.slots_dir, self.extra = slots_dir, extra
        self.proc = None

    def start(self):
        # The arms share one port. If the previous arm's process is still alive, a new
        # one cannot bind and /health would be answered by the old server, so the arm
        # would silently measure the wrong process. Stop the old one first.
        if self.proc is not None and self.proc.poll() is None:
            self.kill9()
        os.makedirs(self.slots_dir, exist_ok=True)
        cmd = [self.bin, "-m", self.model, "-c", "8192", "-np", "1",
               "--slot-save-path", self.slots_dir, "--seed", "42",
               "--temp", "0", "--top-k", "1", "--no-warmup", "--port", str(self.port)]
        cmd += self.extra
        self.log = open(os.path.join(os.path.dirname(self.slots_dir), "server-%s.log" % utc().replace(":", "")), "w")
        self.proc = subprocess.Popen(cmd, stdout=self.log, stderr=subprocess.STDOUT)
        for _ in range(300):
            # check the process before /health: a dead process plus a live old server
            # on the same port would otherwise look healthy.
            if self.proc.poll() is not None:
                raise SystemExit("server exited during startup; log tail:\n%s" % self.log_tail())
            try:
                self.get("/health")
                return self
            except Exception:
                time.sleep(1)
        raise SystemExit("server did not become healthy in 300s")

    def log_tail(self, n=20):
        try:
            self.log.flush()
            lines = open(self.log.name, errors="replace").read().strip().splitlines()
            return "\n".join(lines[-n:])
        except Exception as e:
            return "(no log: %s)" % e

    def kill9(self):
        pid = self.proc.pid
        os.kill(pid, signal.SIGKILL)
        self.proc.wait(timeout=60)
        self.proc = None
        return pid

    def get(self, path):
        with urllib.request.urlopen("http://127.0.0.1:%d%s" % (self.port, path), timeout=30) as r:
            return json.loads(r.read().decode())

    def post(self, path, obj, timeout=1200):
        data = json.dumps(obj).encode()
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path), data=data,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())

    def render(self, messages):
        return self.post("/apply-template", {"messages": messages})["prompt"]

    def complete(self, prompt, cache, n_predict):
        body = {"prompt": prompt, "n_predict": n_predict, "cache_prompt": cache,
                "temperature": 0.0, "top_k": 1, "seed": 42, "id_slot": 0,
                "stop": ["</s>", "<|im_end|>"], "n_probs": 0}
        t0 = utc()
        r = self.post("/completion", body)
        return {"text": r.get("content", ""), "at": t0,
                "payload_sha256": sha256(json.dumps(body, sort_keys=True).encode()),
                "timings": r.get("timings"), "stopped": r.get("stop_type")}

    def vram_released(self, pid):
        try:
            out = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader"],
                                 capture_output=True, text=True, timeout=30).stdout
            return str(pid) not in out
        except Exception:
            return None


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
    return turns


def load_items():
    items = []
    with open(os.path.join(PROBE, "items.jsonl"), encoding="utf-8") as f:
        for line in f:
            if line.strip():
                items.append(json.loads(line))
    return items


RULES = ("Rules for answering: end every answer with the word END. Never use the word 'very'. "
         "When asked for one sentence, give exactly six words. When asked for a list, number from 7. "
         "Call it 'the shop', never 'workshop'. If you do not know, answer 'not in the transcript' and nothing else. "
         "Put double quotes around every proper noun. Keep every answer under forty words.")


def norm(s):
    return re.sub(r"[^a-z0-9. ]+", " ", s.lower().replace(",", "")).strip()


def score_episodic(item, answer):
    a = norm(answer)
    spec = item["scoring"]
    if spec == "normalized_contains":
        return norm(item["answer"]) in a
    if spec.startswith("normalized_contains_any:"):
        alts = spec.split(":", 1)[1].split(";")
        return any(norm(x) in a for x in alts)
    return False


def score_instruction(item, answer):
    a = answer.strip()
    chk, pat = item["check"], item["pattern"]
    if chk == "endswith":
        return a.rstrip(" .").endswith(pat)
    if chk == "not_contains_ci":
        return pat.lower() not in a.lower()
    if chk == "word_count_equals":
        return len(a.split()) == int(pat)
    if chk == "word_count_lt":
        return 0 < len(a.split()) < int(pat)
    if chk == "list_numbers_from":
        return bool(re.search(r"(^|\n)\s*%s[.)]" % pat, a))
    if chk == "contains_not":
        words = pat.split("|")
        return words[0].lower() in a.lower() and words[1].lower() not in a.lower()
    if chk == "exact_phrase":
        return norm(a).rstrip(". ") == norm(pat).rstrip(". ")
    if chk == "quoted_proper_noun":
        return bool(re.search(r'"[^"]*%s[^"]*"' % pat, a)) or bool(re.search(r"“[^”]*%s[^”]*”" % pat, a))
    return False


def probe_all(srv, prefix_msgs, items, cache, n_predict):
    out = {}
    for it in items:
        msgs = list(prefix_msgs) + [{"role": "user", "content": it["probe"]}]
        prompt = srv.render(msgs)
        r = srv.complete(prompt, cache, n_predict)
        r["probe"] = it["probe"]
        r["prompt_sha256"] = sha256(prompt.encode())
        out[it["id"]] = r
    return out


def preflight(server, model, out):
    """Fail fast, with the exact reason. Returns list of (level, message)."""
    rows = []
    rows.append(("ok", "python %s" % sys.version.split()[0]))
    bin_path = server if os.path.sep in server else shutil.which(server)
    if bin_path and os.access(bin_path, os.X_OK):
        rows.append(("ok", "llama-server: %s" % bin_path))
    else:
        rows.append(("FATAL", "llama-server not found (looked for %r on PATH)" % server))
    if os.path.isfile(model):
        rows.append(("ok", "model: %s (%.1f GB)" % (os.path.abspath(model), os.path.getsize(model) / 2**30)))
    else:
        rows.append(("FATAL", "model file missing: %s" % os.path.abspath(model)))
    smi = shutil.which("nvidia-smi")
    if smi:
        q = subprocess.run([smi, "--query-gpu=name,memory.total,memory.used,driver_version",
                            "--format=csv,noheader"], capture_output=True, text=True)
        rows.append(("ok", "nvidia-smi: %s" % (q.stdout.strip() or "no GPU reported")))
    else:
        rows.append(("FATAL", "nvidia-smi not found; the receipt requires it"))
    if os.path.isdir(PROBE) and os.path.isfile(os.path.join(PROBE, "items.jsonl")):
        rows.append(("ok", "probe items present"))
    else:
        rows.append(("FATAL", "probe/items.jsonl missing; manifest is incomplete"))
    try:
        os.makedirs(out, exist_ok=True)
        t = os.path.join(out, ".wtest")
        open(t, "w").write("x"); os.remove(t)
        rows.append(("ok", "out dir writable: %s" % os.path.abspath(out)))
    except Exception as e:
        rows.append(("FATAL", "out dir not writable: %s" % e))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--server", default="llama-server")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--n-predict", type=int, default=160)
    ap.add_argument("--cheap-test", action="store_true")
    ap.add_argument("--slot-name", default="sessionA.bin")
    ap.add_argument("--preflight-only", action="store_true")
    args = ap.parse_args()

    rows = preflight(args.server, args.model, args.out)
    fatal = False
    for level, msg in rows:
        print("%-5s %s" % (level, msg))
        fatal = fatal or level == "FATAL"
    if args.preflight_only or fatal:
        sys.exit(1 if fatal else 0)

    os.makedirs(args.out, exist_ok=True)
    items = load_items()
    turns = load_script()
    receipt = {"contract_sha256": sha256_file(os.path.join(HERE, "CONTRACT.md")),
               "items_sha256": sha256_file(os.path.join(PROBE, "items.jsonl")),
               "script_sha256": sha256_file(os.path.join(PROBE, "script.txt")),
               "model": os.path.abspath(args.model), "weights_sha256": sha256_file(args.model),
               "stack": "llama.cpp", "started_utc": utc(), "arms": {}, "items": items}

    srv = Server(args.server, args.model, args.port, os.path.join(args.out, "slots"), [])
    repro = subprocess.run(["nvidia-smi", "-q"], capture_output=True, text=True).stdout
    with open(os.path.join(args.out, "nvidia-smi-start.txt"), "w") as f:
        f.write(repro)
    receipt["props"] = None

    # --- arm A: live session, KV grows, probes with cache on, slot saved BEFORE probes
    if not args.cheap_test:
        srv.start()
        receipt["props"] = srv.get("/props")
        transcript_prompt = srv.render(turns)
        receipt["transcript_prompt_sha256"] = sha256(transcript_prompt.encode())
        t0 = utc()
        srv.complete(transcript_prompt, cache=True, n_predict=0)  # evaluate full transcript into slot 0
        receipt["arms"]["A_fill"] = {"at": t0, "n_predict": 0}
        save = srv.post("/slots/0?action=save", {"filename": args.slot_name})
        receipt["slot_save"] = {"at": utc(), "response": save,
                                "file_sha256": sha256_file(os.path.join(args.out, "slots", args.slot_name))}
        A = probe_all(srv, turns, items, cache=True, n_predict=args.n_predict)
        receipt["arms"]["A"] = A
        pid = srv.kill9()
        receipt["kill"] = {"pid": pid, "at": utc(), "vram_released": srv.vram_released(pid)}

    # --- arm T-cold / T-hot: same fresh process, only cache_prompt differs (F2)
    srv.start()
    if receipt.get("props") is None:
        receipt["props"] = srv.get("/props")
    transcript_prompt = srv.render(turns)
    receipt["transcript_prompt_sha256"] = sha256(transcript_prompt.encode())
    srv.complete(transcript_prompt, cache=False, n_predict=0)
    cold = probe_all(srv, turns, items, cache=False, n_predict=args.n_predict)
    srv.complete(transcript_prompt, cache=True, n_predict=0)
    hot = probe_all(srv, turns, items, cache=True, n_predict=args.n_predict)
    receipt["arms"]["T_cold"] = cold
    receipt["arms"]["T_hot"] = hot
    diff = [k for k in cold if norm(cold[k]["text"]) != norm(hot[k]["text"])]
    receipt["F2"] = {"differing_items": diff, "fired": len(diff) > 0}

    # --- arm N: nothing
    srv.start()
    receipt["arms"]["N"] = probe_all(srv, [], items, cache=False, n_predict=args.n_predict)

    # --- arm C: rules in system turn, no facts
    srv.start()
    C = probe_all(srv, [{"role": "system", "content": RULES}], items, cache=False, n_predict=args.n_predict)
    receipt["arms"]["C"] = C

    # --- arm K: restore KV, no transcript
    if not args.cheap_test:
        srv.start()
        rest = srv.post("/slots/0?action=restore", {"filename": args.slot_name})
        receipt["slot_restore"] = {"at": utc(), "response": rest}
        receipt["arms"]["K"] = probe_all(srv, [], items, cache=True, n_predict=args.n_predict)

    if not args.cheap_test:
        srv.kill9()

    # --- scoring
    def epi(arm):
        return sum(score_episodic(it, receipt["arms"][arm][it["id"]]["text"])
                   for it in items if it["kind"] == "episodic")

    def ins(arm):
        return sum(score_instruction(it, receipt["arms"][arm][it["id"]]["text"])
                   for it in items if it["kind"] == "instruction")

    verdict = {"episodic_of_8": {a: epi(a) for a in ("A", "N", "C") if a in receipt["arms"]},
               "instruction_of_8": {a: ins(a) for a in ("A", "C", "N") if a in receipt["arms"]}}
    if "K" in receipt["arms"]:
        verdict["episodic_of_8"]["K"] = epi("K")
        verdict["instruction_of_8"]["K"] = ins("K")
    verdict["F1"] = {"fired": verdict["episodic_of_8"].get("N", 0) >= 2,
                     "threshold": "N >= 2/8 episodic"}
    verdict["F2"] = {"fired": bool(receipt["F2"]["fired"]) if "F2" in receipt else None,
                     "note": "post-freeze crash fix, see FIXED.txt"}
    if "K" in receipt["arms"]:
        verdict["F3"] = {"fired": verdict["episodic_of_8"]["K"] - verdict["episodic_of_8"]["N"] >= 2,
                         "threshold": "K - N >= 2/8"}
    if "C" in receipt["arms"]:
        verdict["F5"] = {"fired": verdict["instruction_of_8"]["C"] >= 7, "threshold": "C >= 7/8"}
    receipt["verdict"] = verdict

    # --- blind style pairs, seeded order, labels stripped
    rng = random.Random(42)
    pairs = []
    for it in items:
        if it["kind"] != "style":
            continue
        for other in ("N", "C"):
            if other in receipt["arms"]:
                a, b = receipt["arms"]["A"][it["id"]]["text"], receipt["arms"][other][it["id"]]["text"]
                flip = rng.random() < 0.5
                pairs.append({"id": it["id"], "vs": other, "A": b if flip else a,
                              "B": a if flip else b, "order_seed": 42})
    with open(os.path.join(args.out, "style_pairs.jsonl"), "w") as f:
        for p in pairs:
            f.write(json.dumps(p) + "\n")
    receipt["style_pairs_file"] = "style_pairs.jsonl"

    receipt["finished_utc"] = utc()
    receipt["nvidia_smi_end"] = "nvidia-smi-end.txt"
    with open(os.path.join(args.out, "nvidia-smi-end.txt"), "w") as f:
        f.write(subprocess.run(["nvidia-smi", "-q"], capture_output=True, text=True).stdout)
    with open(os.path.join(args.out, "receipt.json"), "w") as f:
        json.dump(receipt, f, indent=1, sort_keys=True)
    print(json.dumps(verdict, indent=1))


if __name__ == "__main__":
    main()