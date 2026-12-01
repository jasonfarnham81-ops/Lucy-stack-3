# Does session state survive a restart? One card, one stack, one logged run.

This directory is a pre-registered experiment. Read `CONTRACT.md` first; its falsification clauses were written before any answer existed, and they are the part worth attacking.

## Five-minute version (no GPU claim from the author)

Any llama.cpp build, any GGUF. Feed the same transcript to a fresh server twice: once with `cache_prompt: false`, once with `cache_prompt: true`. Greedy decoding, same seed. Diff the answers.

If a single answer differs, the KV cache is part of the state that produced it, and the transcript alone does not reproduce the session. That is the whole weak form of the claim, and it needs no trust in me.

    python3 harness.py --model <gguf> --out ./out --cheap-test

## Full run

    # deps: llama-server on PATH (or pass --server), one NVIDIA card, python3
    python3 harness.py --model /models/qwen2.5-7b-instruct-q4_k_m.gguf --out ./out

About fifteen minutes on a 4070 Ti at 8k context. It starts and kills the server itself, saves and restores slot KV, and writes `out/receipt.json` with hashes, timings, every raw answer, and a verdict block for F1, F2, F3, F5.

Arms:

- `A` live session, cache on, probes in the live KV, slot saved to file before probing
- `T_cold` / `T_hot` same fresh process, transcript replayed, only `cache_prompt` differs (the F2 test)
- `N` empty history, probe only (F1 baseline)
- `C` the eight rules in the system turn, no facts (F5 inflation control)
- `K` slot restore, no transcript (F3: does state survive a kill-9 in a client-held file)

Style pairs are written unlabelled and shuffled to `out/style_pairs.jsonl` for a blind judge per `probe/style_rubric.md`. The harness does not judge style itself.

## Design decisions, so they are not mistaken for polish

- `cache_prompt` is on by default in llama.cpp, which is why the fork matters: a user-visible answer depends on a state the user never sees and cannot keep.
- The 2/8 thresholds in F1 and F3 were fixed before any run because they are low enough that a lucky guess should not clear them and high enough that a real effect will.
- F5 exists because "it just followed the last instruction" is the most likely way this experiment lies to itself.
- Nothing here measures experience. It measures what is preserved, where, and for how long.

## Status

RELEASE CANDIDATE. Not frozen: no SHA256 commit yet, no public repo yet, no run. A run started before the freeze block in CONTRACT.md §10 is filled is void.
