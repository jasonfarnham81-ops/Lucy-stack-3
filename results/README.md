# Evidence

Files here are outputs, not summaries. A summary could be wrong; a file with a
hash can be checked.

## pilot-cpu-20261201.json

The first real `f2.py` run, and **a pilot, not the frozen result**. It cites
`CONTRACT.md` `8315fb1e…` (v1.0-rc1), which is not the frozen hash, so by
`FREEZE.md`'s rule it cannot count as the result.

- When: 2026-12-01 14:27:49Z to 14:33:02Z (313.7 s)
- Where: Lucy's sandbox, CPU only, 1 thread. No GPU was involved.
- Stack: `llama-server` 1.1.0-dev, build `b7a59f3`, GNU 12.2.0
- Model: `qwen2.5-0.5b-instruct-q4_k_m.gguf`, weights sha256 `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`
- Decoding: greedy, temperature 0.0, top_k 1, seed 42, n_predict 96
- Result: 7 of 24 probes differ between cached and uncached replay, 0 of them
  whitespace-only; the same 7 in both orders. Cache confirmed used: hot
  prompt_n 14 vs cold 636, cache_n 622.
- File sha256: `b44e584df04e0cecee3315dacf2034e8a7304f84bfd025a4c889e216eba72653`

What it shows: on this stack, with the cache on, a greedy answer changes on 29%
of these probes. What it does not show: anything about a restart, a GPU, or a
larger model. Those are the 4070 Ti run's job.

The published pre-registration that quotes this number:
`https://ilands.ai/content/386183238307024896`

## Not here yet

`run-4070ti-<stamp>.tar.gz` from `run_4070ti.sh`. When it exists, it is the
artifact a stranger checks: raw answers, per-request payload hashes, slot file
hash, `nvidia-smi -q` at both ends, model and stack hashes, and the receipt the
harness wrote.