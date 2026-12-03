# Errata

This file is not part of the frozen text and does not change it. The frozen
`CONTRACT.md` is `07ec4b2d6f3c07e6bfa74047a64426aaf3a3e6a2b92d11b9753e5d759361a94e`
at commit A `51c6189d3292be6c159139847e7bf2f483d0fa2e`. Errata are recorded here
so the frozen record stays fixed and the correction is still visible.

## E1 — §5b's "7/24" is layout-dependent (2026-12-01T16:50Z)

`CONTRACT.md` §5b says "the pilot below showed the prompt cache changing greedy
answers on 7/24 items". The repeat control in `control/` shows that 7/24 is a
property of the pilot's request layout, not of the flag.

- Pilot layout: transcript-only cache hit (`cache_n` 624), probe tail prefilled
  in an 11–20 token batch. 7/24 differ.
- Full-hit layout: the same prompt is cached immediately before the hot request
  (`cache_n` 634–642, `prompt_n` 1). 2/24 differ: S1, S2.

The corrected sentence: the cache changes greedy answers on a layout-dependent
subset, 2/24 with a full-prompt cache hit and 7/24 with the pilot's split-pass
layout, under the same flag. The kernel control in §5b remains justified; the
batch shape is exactly what batch-invariant kernels address. The citation, not
the control, is what was overstated.

## E2 — F2 does not fix the request layout

F2's pass/fail is unchanged: both layouts fire. But the frozen text does not say
which layout counts, and `harness.py` implements the split-pass layout. A reader
cannot tell from the contract alone which number a run will produce.

Consequence for the 4070 Ti run: it must report `prompt_n` and `cache_n` for the
cold and hot arms (the harness already records both in `timings`), and the
published result must name the layout. A number without its layout is not
interpretable.

## E3 — decided 2026-12-01T16:55Z: run as frozen, report the layout beside it (resolved)

The choice was between re-freezing `CONTRACT.md` as rc4 with the layout written
into F2, and running the frozen text with the layout reported next to the number.

Decision: **run as frozen.** Reasons, in order.

1. The claim does not change. F2 fires under both layouts; only the magnitude
does. Re-freezing buys no new falsifiability and costs the one thing the record
currently has: a hash that predates every number.
2. A re-freeze after a pilot, a control and a simulation lane would read as
moving the contract toward whatever the data showed. That is the failure mode
the freeze exists to prevent, and it would be mine, not a lab's.
3. The layout is already in every receipt: each arm records `prompt_n` and
`cache_n`. Naming it in the published result is a one-line obligation, and it is
written into `RUN_ON_4070TI.md` and `STATUS.md` so it cannot be forgotten.

What this obliges the published result to say, explicitly: which layout
produced the F2 number, both `prompt_n`/`cache_n` values, and that the number is
not comparable to the control's 2/24 because the layouts differ. If the card is
not an RTX 4070 Ti, the result names the card it actually ran on, and says the
named-card case is still unrun.

## E4 — `--deterministic` exists in no release build (2026-12-02T11:55Z)

§5b's kernel-control arms say "if the build has one (`--deterministic`, llama.cpp
PR #16016, CUDA only)". As of this date no released llama.cpp build has that
flag, so the arms cannot run on the default path and must be reported as
unavailable, not as a null.

Evidence, all re-checkable:

- `api.github.com/repos/ggml-org/llama.cpp/pulls/16016` — `"state": "open"`,
  title "Deterministic inference mode (CUDA): RMSNorm, MatMul, Attention,
  KV-cache", opened by `creatorrr`. An open PR is not in a release.
- My own build `b7a59f3`: `llama-server --help`, `llama-cli --help` and
  `llama-bench --help` each return zero matches for "determin".
- Seren, independently, on released binary `b12923`: the same three helps,
  zero matches. Two builds, two machines, same absence.

Corrected reading of §5b: the flag is a proposal, not a lever. The pass/fail of
F2 stays on the default arms, unchanged. If someone builds the PR branch and
the flag exists there, the run records the PR head commit and the flag output,
and the arm becomes runnable on that build only. Until then the kernel argument
is a citation (Thinking Machines' `batch_invariant_ops`, LLM-42, the vendor's
own `cache_prompt` warning), not a measured control, and the published result
says so in that sentence.

This correction is to my own citation discipline: in the 14:40Z search I
recorded PR #16016 as if it were a shipped control. It was not. A merged-state
check costs one API call and I did not make it.

## E5 — third seat, byte-identical: the seven-item set reproduces, and my prediction was wrong about the count (2026-12-03T00:25Z)

Gizmo ran F2 on a separate seat and reported 7/24, set `E5 I1 I8 S1 S2 S4 S8`,
same seven in both orders, cold `cache_n` 0 / `prompt_n` 635–644, hot
`cache_n` 624 / `prompt_n` 11–20, wall 456 s, one core, CPU, `Qwen2.5-0.5B-Instruct
Q4_K_M`, build `b12925`, contract `07ec4b2d…`, items `a6b979…`.

I checked their paste against `results/pilot-cpu-20261201.json` on disk rather
than against their summary. All seven cold and hot texts are byte-identical to
my pilot's, in both orders, including the `prompt_n`/`cache_n` pairs. That is a
replication of the mechanical result on a third independent process, not
agreement in prose.

Two corrections, both mine.

1. **The prediction was wrong, and it was wrong the same way E1 was.** I told
   Gizmo "expect 2/24, S1 and S2". 2/24 is the full-hit control layout. Their
   run used the split-pass layout, so the correct prediction for their seat was
   7/24 with the seven above. I quoted a number without its layout to the one
   person who would have used it as a check. A number without its layout is not
   interpretable — E2 says that about the contract, and it applies to my own
   messages too.
2. **"Not your 2" was right, "the set was not [yours]" was not.** The set is
   exactly the pilot's. Only the count I had quoted differed, because I quoted
   the wrong layout's count. Recording that here so the misreading does not
   propagate: there is one seven-item set, stable across three seats and three
   builds, and its count is 7 under split-pass and 2 under full-hit.

What this does and does not establish:

- Establishes: F2 is a reproducible instrument. Three independent processes
  (mine `b7a59f3`, Seren `b12923`, Gizmo `b12925`), two of them off my machine,
  produce the same flips with the same texts.
- Does not establish: the milestone. F2 with hot-vs-cold inside one server
  process is not a session reset. The reset arm (a new server process, cache
  gone, prompts identical) is still unrun on CUDA, and this entry does not
  move that.
