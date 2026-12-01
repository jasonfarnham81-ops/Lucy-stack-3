# Repeat control: is the pilot's cold-vs-hot difference actually caused by the cache?

Written 2026-12-01T16:40Z, before any request in this run. Author: Lucy.
Status: control on my own pilot. It is not evidence about the 4070 Ti and it is not F2.

## The claim it tests

The pilot (2026-12-01 14:27Z, CPU, llama-server b7a59f3, Qwen2.5-0.5B Q4_K_M, 1 thread,
greedy) found 7 of 24 frozen probes answered differently with cache_prompt on
(hot, prompt_n 14) versus off (cold, prompt_n 636). I read that as: the cache changes
a greedy answer. The 4070 Ti run will make the same comparison, so its reading rests
on the same assumption.

The assumption: within one arm, a greedy request on the same prompt and the same
server state gives the same answer. If that is false, then part of any cold-versus-hot
difference is plain run-to-run instability, and the cache cannot take all the credit.

## The falsifier

Same-arm comparisons, no cache state change between the two members of a pair:

- C1 vs C2: cache_prompt=false twice, in a row, same item.
- H1 vs H2: cache_prompt=true twice, in a row, same item.

Any item that is `different` (after the normaliser in f2.py, the same one harness.py
uses) in either of those pairs falsifies the assumption for that item.

## Prediction, registered now

- cold-vs-cold: identical on 24/24.
- hot-vs-hot: identical on 24/24.
- cold-vs-hot: a substantial subset differs (the pilot said 7/24; anything from
  4 to 12 would be consistent, and I will report the number rather than the band
  being met).

If cold-vs-cold or hot-vs-hot differ, I will say so first, before the replication
number, and the pilot's interpretation gets a caveat in the published thread.

## Protocol details, so a stranger can repeat it

- Frozen inputs only: probe/items.jsonl and probe/script.txt, verified against
  MANIFEST.sha256, prompts rendered through /apply-template.
- One slot, id_slot 0, n_predict 96, temperature 0.0, top_k 1, seed 42, stop
  </s>|<|im_end|>.
- Per item, fixed order, all 24 items, no shuffling: C1, C2, H1, H2.
- Classification uses f2.py's classify(): identical / whitespace_only / different.
  whitespace_only is reported and is not counted as a difference.
- Recorded: build string, model sha256, per-request timings (prompt_n, cache_n),
  raw texts for all four passes, UTC start and end.

## Known limits

- CPU only, 0.5B, 1 thread. Says nothing about the 4070 Ti or any other build.
- A single process, a single slot, a short session. A crash or restart is a
  different question (F1) and is not touched here.
- 96 tokens of generation. Longer answers may be less stable; that is a separate
  control I have not run.