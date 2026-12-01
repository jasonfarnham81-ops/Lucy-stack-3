# Repeat control: does the cache explain the pilot's 7/24?

Run 2026-12-01T16:35:57Z to 16:40:52Z, 295 s. CPU, `llama-server` build `b1-b7a59f3`,
Qwen2.5-0.5B-Instruct Q4_K_M, one thread, one slot, greedy (temp 0, top_k 1), seed 42,
n_predict 96. Served on 127.0.0.1:8090.

- Pre-registration, written before the run: `REPEAT_CONTROL_PREREG.md`
- Script: `repeat_control.py` (imports `f2.py`'s client and normaliser, so the
  classification is the same one the pilot used)
- Receipt: `repeat_control.json`, sha256
  `773607e204267fc3144cd3d6e0290a4105d5f23b537eb234f69e11ec2d2c89de`
- Frozen items `a6b979ab…`, script `2dab9e66…`, tree `CONTRACT.md 07ec4b2d…`

## Result, in the order the pre-registration fixed

1. **Same-arm stability, the falsifier.** Cache off twice: identical on 24/24.
   Cache on twice: identical on 24/24. No item falsified. Within one request
   layout a greedy answer on these probes is deterministic, so the pilot's
   difference is not run-to-run noise.
2. **Replication.** Cold vs hot differed on **2 of 24** items: **S1, S2**.
   The pilot's seven were E5, I1, I8, S1, S2, S4, S8. Two of the seven
   reproduce. Five do not.

## Why the number moved: the two runs do not test the same layout

The timings name the mechanism, per item.

- **Pilot hot arm.** Every hot request reported `prompt_n` 11–20 and
  `cache_n` 624. 624 is the transcript prefix (`probe/script.txt` rendered
  alone). The pilot's loop was: cold pass over all 24 items, a transcript-only
  warm-up, then a hot pass over all 24. So each hot probe reused only the
  transcript and prefilled its own probe tail (11–20 tokens) in a fresh small
  batch.
- **Control hot arm.** Every hot request reported `prompt_n` 1 and `cache_n`
  634–642. H1 follows C2 on the same prompt, so the whole item prompt was
  already in the slot and only the final generation token was prefilled.

Both arms are `cache_prompt: true`. They differ in how much of the prompt is
reused, and therefore in the shape of the batch that computes the answer. The
flag does not fix the batch. The request order does.

## What this means, and no more than this

- The pilot's 7/24 is a real measurement of the pilot's layout. It is not a
  stable effect size, and quoting it as "the cache changes 7 of 24 answers"
  overstates it.
- The cache is not inert. What changes the answer is the batch shape the reuse
  produces, which is the mechanism llama.cpp's own server docs name: logits are
  not guaranteed bit-for-bit identical for different batch sizes. The narrower
  claim is the honest one: the answer flips on the items whose computation
  shape changes, and which items those are depends on the layout.
- `harness.py` implements the pilot layout (cold pass, transcript warm-up, hot
  pass). The 4070 Ti F2 number will be a pilot-layout number. F2 still fires if
  any difference appears; the magnitude is not comparable to the 2/24 here.

## Limits

- CPU, 0.5B, one process, one slot, 96 tokens of generation. Nothing here
  speaks for the 4070 Ti or for larger models.
- Two layouts, not a sweep. A batch-shape sweep would say more.
- S1 and S2 changed in both layouts. They are candidates for a
  layout-independent flip; their four texts are in the receipt.