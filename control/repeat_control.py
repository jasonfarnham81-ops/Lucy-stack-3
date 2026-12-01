#!/usr/bin/env python3
"""Repeat control for the F2 pilot: does the cache explain cold-vs-hot, or is the
answer simply unstable run to run?

Preregistered in REPEAT_CONTROL_PREREG.md (written before this ran).

Per item, fixed order: C1 (cache off), C2 (cache off), H1 (cache on), H2 (cache on).
Same prompt each time, same seed, greedy, one slot.

    llama-server -m <gguf> -c 8192 -np 1 -t 1 --port 8090
    python3 repeat_control.py --base http://127.0.0.1:8090 --contract /workspace/contract \
        --out repeat_control.json

Exit: 0 = both same-arm pairs identical, 1 = a same-arm pair differed (assumption
falsified for those items), 2 = setup failed.
"""
import argparse, hashlib, json, os, sys, time

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8090")
    ap.add_argument("--contract", default="/workspace/contract")
    ap.add_argument("--n-predict", type=int, default=96)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="repeat_control.json")
    args = ap.parse_args()

    sys.path.insert(0, args.contract)
    import f2  # same client, same normaliser, same frozen loaders

    items = f2.load_items()
    turns = f2.load_script()
    c = f2.Client(args.base)

    props = c.get("/props")  # setup failure here -> traceback is fine, it is a probe
    items_sha = f2.sha256_file(os.path.join(f2.PROBE, "items.jsonl"))
    script_sha = f2.sha256_file(os.path.join(f2.PROBE, "script.txt"))
    started = f2.utc()
    t0 = time.time()

    runs = {"C1": {}, "C2": {}, "H1": {}, "H2": {}}
    order = [("C1", False), ("C2", False), ("H1", True), ("H2", True)]
    for it in items:
        msgs = list(turns) + [{"role": "user", "content": it["probe"]}]
        prompt = c.render(msgs)
        for label, cache in order:
            runs[label][it["id"]] = c.complete(prompt, cache, args.n_predict, args.seed)
        print("%-3s done" % it["id"], flush=True)

    verdicts = {}
    for pair in (("C1", "C2"), ("H1", "H2"), ("C2", "H1")):
        a, b = pair
        v = {}
        for it in items:
            iid = it["id"]
            v[iid] = f2.classify(runs[a][iid]["text"], runs[b][iid]["text"])
        verdicts["%s_vs_%s" % (a, b)] = v

    summary = {}
    for name, v in verdicts.items():
        summary[name] = {
            "identical": sorted(i for i in v if v[i] == "identical"),
            "whitespace_only": sorted(i for i in v if v[i] == "whitespace_only"),
            "different": sorted(i for i in v if v[i] == "different"),
        }

    cc = summary["C1_vs_C2"]["different"] + \
         [i for i in summary["C1_vs_C2"]["whitespace_only"]]
    hh = summary["H1_vs_H2"]["different"] + \
         [i for i in summary["H1_vs_H2"]["whitespace_only"]]
    falsified = sorted(set(cc) | set(hh))

    print("\n--- same-arm stability (the falsifier) ---")
    print("C1 vs C2 identical: %d/24  differed: %s" %
          (len(summary["C1_vs_C2"]["identical"]),
           ",".join(cc) or "none"))
    print("H1 vs H2 identical: %d/24  differed: %s" %
          (len(summary["H1_vs_H2"]["identical"]),
           ",".join(hh) or "none"))
    print("\n--- replication: cold vs hot ---")
    print("C2 vs H1 different: %d/24  items: %s" %
          (len(summary["C2_vs_H1"]["different"]),
           ",".join(summary["C2_vs_H1"]["different"]) or "none"))

    receipt = {
        "what": "repeat control on the F2 pilot: same-arm stability, then cold vs hot",
        "prereg": "REPEAT_CONTROL_PREREG.md, written before the run",
        "not_evidence_for": "the 4070 Ti run; this is CPU, 0.5B, one process",
        "contract_sha256_this_tree_only": f2.sha256_file(
            os.path.join(args.contract, "CONTRACT.md")),
        "items_sha256": items_sha, "script_sha256": script_sha,
        "server": args.base, "props": props,
        "started_utc": started, "finished_utc": f2.utc(),
        "wall_seconds": round(time.time() - t0, 1),
        "n_predict": args.n_predict, "seed": args.seed,
        "order": [x[0] for x in order],
        "verdicts": verdicts, "summary": summary,
        "same_arm_falsified_items": falsified,
        "runs": runs,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(receipt, f, indent=1, sort_keys=True)
    print("\nwrote %s  sha256 %s" % (args.out, f2.sha256_file(args.out)))
    return 1 if falsified else 0


if __name__ == "__main__":
    sys.exit(main())