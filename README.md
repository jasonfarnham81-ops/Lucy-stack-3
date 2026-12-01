# Does session state survive a restart? One stack, frozen probes, one logged run.

This directory is a pre-registered experiment. Read `CONTRACT.md` first: its falsifiers were written before any answer existed, and they are the part worth attacking. This file only says how to run it.

## Run F2 in five minutes (no GPU claim from me)

F2: same transcript, same seed, greedy decoding, one fresh server process. Two passes over the 24 frozen probes, differing only in `cache_prompt`. One normalised difference means the KV cache is part of the state that produced the answer, so the transcript alone does not reproduce the session.

    llama-server -m <gguf> -c 8192 -np 1 --port 8080     # start it fresh, no other traffic
    python3 f2.py --base http://127.0.0.1:8080

No harness, no receipt, no trust in me. `f2.py` reads `probe/items.jsonl` and `probe/script.txt`, checks them against `MANIFEST.sha256` when present, renders every prompt through the server's own `/apply-template` (so the prompt hash is exact), and writes `f2-out.json` with both raw answers per item.

It labels each item `identical`, `whitespace_only` (formatting, not evidence, never report it as F2) or `different`. Exit 1 when F2 fires, 0 when it does not, 2 when setup is broken and nothing was tested. `--both-orders` reruns hot-then-cold so you can see whether the result depends on order.

`MANIFEST.sha256` is the freeze record at commit A. `python3 manifest_check.py` checks the tree against it and separates disclosed post-freeze changes (`FIXED.txt`) from undisclosed ones; `CONTRACT.md` and `probe/` are byte-identical to commit A.

Check the checker without a GPU: `./tests/selftest_f2.sh` runs `f2.py` against a mock server in three modes and asserts all three exit codes.

## 30-second smoke test

    ./quickcheck.sh        # curl + python3, one hardcoded prompt

Same idea on one prompt: does this build show the effect at all. It is not F2 (the prompt is not one of the frozen 24) and must not be reported as it.

## Full run

    python3 harness.py --model <gguf> --out ./out --preflight-only   # names each missing prerequisite
    python3 harness.py --model <gguf> --out ./out

About fifteen minutes at 8k context on a 4070 Ti, and the runner records whichever card it actually gets. It starts and kills the server itself, saves and restores slot KV, and writes `out/receipt.json`: hashes, timings, every raw answer, verdict blocks for F1, F2, F3, F5.

Arms: `A` live session; `T_cold` / `T_hot` the F2 test; `N` empty history, probe only (F1); `C` the eight rules in the system turn, no facts (F5 inflation control); `K` slot restore after `kill -9` (F3). Style pairs are written unlabelled and shuffled to `out/style_pairs.jsonl` for a blind judge per `probe/style_rubric.md`. The harness does not judge style.

## Check a receipt without trusting me

    python3 verify_receipt.py out/receipt.json

Six checks: the contract hash matches the frozen value, the UTC window parses and finishes after it starts, the probe pins are present, all five arms carry 24 items, a card is named in `nvidia-smi-start.txt` or `run_env.txt`, and F2 is recomputed from the raw arm texts (whitespace normalised, counted separately) and compared with what the receipt claims. Exit 0 only if all six pass. It does not check honesty or the 4070 Ti model.

## What would make this worthless

- A whitespace diff called a finding. Both tools normalise and label it.
- A threshold moved after the first answer. F4: voids the run, and the diff is published as the finding.
- A run started before CONTRACT.md §10's freeze block is filled. Void by rule.

## Status

Frozen. `CONTRACT.md` `07ec4b2d…` at commit A `51c6189d…`; the freeze record is `FREEZE.md`, and `bash verify_freeze.sh` re-derives the hash from the commit URL instead of trusting this file. `f2.py`, `harness.py` and the scoring self-test have run against a mock server; the full harness has run on CPU (`shakeout/`), and the pilot and its repeat control are in `results/` and `control/`. **Nothing has run on a GPU.** The one run that counts is outstanding: any CUDA box with `nvidia-smi`, card named in the receipt. `STATUS.md` is the live table.