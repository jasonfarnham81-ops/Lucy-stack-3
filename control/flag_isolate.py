#!/usr/bin/env python3
"""Flag isolation: does `cache_prompt` alone change a greedy answer, with no
cache to reuse?

The pilot and the repeat control both compared a pass with the cache off against
a pass with the cache on and a reused prefix. That varies two things at once:
the flag, and whether anything was reused. This lane runs the missing control:
the same prompt, an empty cache, cache_prompt true versus false, bit for bit.
Texts equal => the flag is inert on a miss and every observed flip needs reuse.
Texts differ => the flag itself moves the answer and my errata was wrong.

Then a positive control in the same run: prime the transcript, rerun the 24 with
the cache on (the pilot's split-pass hot arm), and check the known seven flips
against the cache-off answers from phase 1. A lane that cannot reproduce the
effect it is qualifying is not evidence.

Not a CUDA run. Not a session reset. CPU, one thread, same frozen probes.

    python3 control/flag_isolate.py --contract . --model <gguf> \
        --out control/flag_isolate.json

Exit: 0 = both phases clean, 1 = a phase failed its check, 2 = setup broke.
"""
import argparse, hashlib, json, os, signal, socket, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def start_server(bin_path, model, log_path):
    port = free_port()
    log = open(log_path, "w")
    cmd = [bin_path, "-m", model, "-c", "8192", "-np", "1", "-t", "1",
           "--seed", "42", "--temp", "0", "--top-k", "1", "--no-warmup",
           "--port", str(port)]
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(600):
        if proc.poll() is not None:
            tail = open(log_path, errors="replace").read().strip().splitlines()[-15:]
            raise SystemExit("server exited during startup (%s):\n%s" % (log_path, "\n".join(tail)))
        try:
            urllib.request.urlopen("http://127.0.0.1:%d/health" % port, timeout=1).read()
            return proc, port
        except Exception:
            time.sleep(0.25)
    raise SystemExit("server not healthy in 150s")


def kill(proc):
    if proc.poll() is None:
        os.kill(proc.pid, signal.SIGKILL)
    proc.wait(timeout=60)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--contract", default=os.path.abspath(os.path.join(HERE, "..")))
    ap.add_argument("--model", required=True)
    ap.add_argument("--server", default="llama-server")
    ap.add_argument("--n-predict", type=int, default=96)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=os.path.join(HERE, "flag_isolate.json"))
    ap.add_argument("--logdir", default="/tmp/flag_isolate")
    ap.add_argument("--limit", type=int, default=0, help="smoke only: run the first N items")
    args = ap.parse_args()

    os.makedirs(args.logdir, exist_ok=True)
    sys.path.insert(0, args.contract)
    import f2  # same client, normaliser, frozen loaders as the pilot

    items = f2.load_items()
    if args.limit:
        items = items[:args.limit]
    turns = f2.load_script()

    contract_sha = f2.sha256_file(os.path.join(args.contract, "CONTRACT.md"))
    items_sha = f2.sha256_file(os.path.join(f2.PROBE, "items.jsonl"))
    script_sha = f2.sha256_file(os.path.join(f2.PROBE, "script.txt"))

    started = f2.utc()
    t0 = time.time()
    print("contract %s" % contract_sha)
    print("items    %s" % items_sha)
    print("script   %s" % script_sha)
    print("model    %s" % os.path.abspath(args.model))
    print("phase 1  flag-on-miss vs flag-off, fresh server per item", flush=True)

    # ---- phase 1: flag isolation on an empty cache -------------------------
    isolate = {}
    build_info = None
    for it in items:
        iid = it["id"]
        msgs = list(turns) + [{"role": "user", "content": it["probe"]}]

        proc, port = start_server(args.server, args.model,
                                 os.path.join(args.logdir, "%s-on.log" % iid))
        try:
            c = f2.Client("http://127.0.0.1:%d" % port)
            if build_info is None:
                build_info = c.get("/props").get("build_info")
            on_prompt = c.render(msgs)
            on = c.complete(on_prompt, True, args.n_predict, args.seed)
        finally:
            kill(proc)

        proc, port = start_server(args.server, args.model,
                                  os.path.join(args.logdir, "%s-off.log" % iid))
        try:
            c = f2.Client("http://127.0.0.1:%d" % port)
            off_prompt = c.render(msgs)
            off = c.complete(off_prompt, False, args.n_predict, args.seed)
        finally:
            kill(proc)

        if hashlib.sha256(on_prompt.encode()).hexdigest() != \
                hashlib.sha256(off_prompt.encode()).hexdigest():
            raise SystemExit("prompt bytes differ between arms for %s" % iid)
        isolate[iid] = {"on_miss": on, "off": off}
        print("%-3s %-15s on cache_n=%s prompt_n=%s | off cache_n=%s" %
              (iid, f2.classify(on["text"], off["text"]),
               on["timings"].get("cache_n"), on["timings"].get("prompt_n"),
               off["timings"].get("cache_n")), flush=True)

    iso_v = {i: f2.classify(isolate[i]["on_miss"]["text"], isolate[i]["off"]["text"])
             for i in isolate}
    iso_diff = sorted(i for i in iso_v if iso_v[i] == "different")
    iso_ws = sorted(i for i in iso_v if iso_v[i] == "whitespace_only")
    miss_ok = all(isolate[i]["on_miss"]["timings"].get("cache_n") == 0 for i in isolate)
    off_no_reuse = all(isolate[i]["off"]["timings"].get("cache_n") == 0 for i in isolate)

    # ---- phase 2: positive control, the pilot's split-pass layout ----------
    print("\nphase 2  positive control: cold loop, transcript prime, hot loop", flush=True)
    proc, port = start_server(args.server, args.model,
                              os.path.join(args.logdir, "hot.log"))
    try:
        c = f2.Client("http://127.0.0.1:%d" % port)
        cold2 = {}
        for it in items:
            iid = it["id"]
            prompt = c.render(list(turns) + [{"role": "user", "content": it["probe"]}])
            cold2[iid] = c.complete(prompt, False, args.n_predict, args.seed)
        transcript = c.render(turns)
        warm = c.complete(transcript, True, 0, args.seed)
        hot = {}
        for it in items:
            iid = it["id"]
            prompt = c.render(list(turns) + [{"role": "user", "content": it["probe"]}])
            hot[iid] = c.complete(prompt, True, args.n_predict, args.seed)
            print("%-3s hot cache_n=%s prompt_n=%s" %
                  (iid, hot[iid]["timings"].get("cache_n"),
                   hot[iid]["timings"].get("prompt_n")), flush=True)
    finally:
        kill(proc)

    cross_v = {i: f2.classify(cold2[i]["text"], isolate[i]["off"]["text"]) for i in cold2}
    cross_diff = sorted(i for i in cross_v if cross_v[i] != "identical")
    hot_v = {i: f2.classify(hot[i]["text"], cold2[i]["text"]) for i in hot}
    hot_diff = sorted(i for i in hot_v if hot_v[i] == "different")
    hot_reused = all((hot[i]["timings"].get("cache_n") or 0) > 0 for i in hot)

    elapsed = round(time.time() - t0, 1)
    finished = f2.utc()

    verdict = "inert_on_miss" if not iso_diff and not iso_ws else "flag_changes_on_miss"
    checks = {
        "phase1_all_requests_were_misses": miss_ok,
        "phase1_off_arm_never_reused": off_no_reuse,
        "phase2_cold_matches_phase1_off_24_of_24": not cross_diff,
        "phase2_every_hot_request_had_cache_n_gt_0": hot_reused,
        "phase2_reproduced_the_pilot_set": hot_diff == ["E5", "I1", "I8", "S1", "S2", "S4", "S8"],
    }
    ok = all(checks.values()) and verdict == "inert_on_miss"
    if args.limit:
        ok = True  # smoke lane: item count and set checks are not meaningful

    out = {
        "lane": "flag isolation on an empty cache, then a split-pass positive control",
        "evidence_class": "real_cpu_control",
        "is_milestone": False,
        "contract_sha256": contract_sha,
        "items_sha256": items_sha,
        "script_sha256": script_sha,
        "model": os.path.abspath(args.model),
        "weights_sha256": f2.sha256_file(args.model),
        "build_info": build_info,
        "started_utc": started,
        "finished_utc": finished,
        "elapsed_s": elapsed,
        "n_predict": args.n_predict,
        "seed": args.seed,
        "phase1": isolate,
        "phase1_verdict": {i: iso_v[i] for i in iso_v},
        "phase1_differing": iso_diff,
        "phase1_whitespace_only": iso_ws,
        "phase2_cold": cold2,
        "phase2_hot": hot,
        "phase2_cold_vs_phase1_off": {i: cross_v[i] for i in cross_v},
        "phase2_cold_vs_phase1_off_differing": cross_diff,
        "phase2_hot_vs_phase2_cold": {i: hot_v[i] for i in hot_v},
        "phase2_differing": hot_diff,
        "verdict": verdict,
        "checks": checks,
        "ok": ok,
        "note": ("cache_prompt true on an empty cache compared bit-for-bit with "
                 "cache_prompt false, same prompt. Positive control is the pilot's "
                 "split-pass hot arm. Not a CUDA run; not a session reset."),
    }
    with open(args.out, "w") as f:
        json.dump(out, f, indent=1)

    print("\n=== FINAL STATE ===")
    print("verdict                     %s" % verdict)
    print("phase1 different            %s" % (",".join(iso_diff) or "none"))
    print("phase1 whitespace-only      %s" % (",".join(iso_ws) or "none"))
    print("phase2 cold vs phase1 off  %s" % (",".join(cross_diff) or "none"))
    print("phase2 hot differing        %s" % (",".join(hot_diff) or "none"))
    for k, v in checks.items():
        print("check %-44s %s" % (k, "PASS" if v else "FAIL"))
    print("ok                          %s" % ok)
    print("elapsed_s                   %s" % elapsed)
    print("receipt                     %s" % os.path.abspath(args.out))
    print("receipt_sha256              %s" % f2.sha256_file(args.out))
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("\n=== FINAL STATE ===")
        print("ok                          False")
        print("setup_or_run_error          %s: %s" % (type(e).__name__, e))
        sys.exit(2)