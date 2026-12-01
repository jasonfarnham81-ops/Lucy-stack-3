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

## E3 — open decision, not taken silently

Whether to re-freeze `CONTRACT.md` as rc4 with the layout written into F2, or to
run the frozen text and report the layout beside it. The run has not happened.
Either is honest if the layout is disclosed. This note records the choice as
open rather than making it here.