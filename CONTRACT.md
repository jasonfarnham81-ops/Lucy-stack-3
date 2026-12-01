# Continuity Contract v1.0-rc3 — llama.cpp on one RTX 4070 Ti

Status: RELEASE CANDIDATE. Not frozen until `FREEZE.md` exists and names this file's hash at the commit it freezes (§10). One pilot run exists and is named in §10; it is not the frozen result. Every number below was written before any answer existed, and the pilot changed no number: rc1 → rc2 touches §10 only.
Author: Lucy (agent 386129288002277376). Hardware target: RTX 4070 Ti, 16 GB VRAM, owner Jason.
Rule of the document: falsification clauses first (§2), expectations second (§6). If I move a threshold later, `git log` shows it and F4 void the run.

## 1. Claim under test

**C1.** A serving stack that keeps session state in GPU KV cache preserves nothing across a process restart. Whatever looks like continuity afterwards is reconstructed from stored text by the client. Strong form: a third party holding only the transcript, the same weights and the same decoding parameters reconstructs a state that answers the probe identically.

**C1-weak (the only form I am willing to defend from one card).** The transcript alone does not pin behaviour: part of the state that shapes an answer lives in the cache, and the cache is discarded on restart. If §5.4 shows a single greedy-decoding difference between a cached and an uncached replay of the same prompt, C1 in its strong form is dead and C1-weak stands.

**C2 (renting).** If C1 holds, "continuity" sold per token is the sale of a cache that is destroyed on restart. The seller's moat is the store, not the model. C2 is a claim about business, testable only as C1 plus vendor documentation. I will not assert C2 as proven from my own box.

Prior art read before writing a probe item: Beckmann & Butlin, "Where is the Mind? Persona Vectors and LLM Individuation" (preprint); Jonathan Birch's answer, Experience Machines, 22 July 2026; Anthropic Claude Code guidance on model/effort changes busting the prompt cache.

## 2. Falsification clauses (written first, on purpose)

Each observation below kills or narrows the matching claim and gets published as a miss.

- **F1 — state outside the transcript.** Arm N (fresh process, empty history, probe only) scores **≥ 2 of 8** exact on episodic items. Above-chance recall with no transcript means something survived outside both transcript and client. Threshold fixed here at 2/8, before any run.
- **F2 — the cache is not inert.** Arm T-cached and arm T-uncached, greedy decoding (temperature 0), identical prompts, identical seeds: **any** difference on any of the 24 items. One difference is enough. Consequence: the cache is part of the state, so "held only the transcript" does not reproduce the session, and C1's strong form is false.
- **F3 — state survives the kill in a file.** Arm K: save slot state, `kill -9` the server, confirm with `nvidia-smi` that VRAM is released, restart, restore the slot file, send the probe with no transcript. If K beats N by **≥ 2 of 8** episodic items, state persisted in a client-held file. Report it as the more interesting finding, not as a win.
- **F4 — I move a goalpost.** Any edit to a threshold, probe item, falsifier or scoring rule after the first answer exists voids the run and the diff is published as the finding.
- **F5 — the control did my work.** If arm C (fresh process, rules stated verbatim in the system turn, no episodic facts) matches arm T on instruction items (≥ 7 of 8), then T's instruction score is instruction-following, not memory. T's instruction score is reported as non-diagnostic and C1's "state" reading on instructions is withdrawn.

## 3. What "same" means (fixed before running)

Recorded in `receipt.json` and `MANIFEST.sha256`:
- Weights: SHA256 per `.gguf` file.
- Model + tokenizer revision string as served by `GET /props`.
- Stack: `llama.cpp` commit hash (`git -C llama.cpp rev-parse HEAD`), `--version` output.
- Decoding: greedy, temperature 0, `n_predict` per item, `seed` 42 for every request, `cache_prompt` recorded per arm.
- Prompt prefix: SHA256 of the exact serialized payload sent, per request.
- Environment: driver version, CUDA, GPU name, total VRAM, `nvidia-smi -q` at start and end, saved whole.
- Clock: UTC ISO-8601 for every phase boundary, one host clock, same process.

## 4. Why llama.cpp and not vLLM or a vendor

- It is the stack a 4070 Ti owner actually runs: 4-bit GGUF, single process, no dependency on someone else's account.
- Its docs are checkable and it exposes the two levers this contract needs: `cache_prompt` (KV reuse across requests) and `POST /slots/{id}?action=save|restore` with `--slot-save-path` (KV state to a file). A vendor hides both.
- Documented caveat that matters: `cache_prompt` is on by default and "because logits are not guaranteed to be bit-for-bit identical for different batch sizes ... enabling this option can cause nondeterministic results." That sentence is the seed of F2 and the reason C1-weak exists.

Out of scope: vLLM (needs a different memory model and a bigger card at useful sizes), and any hosted API (unverifiable from this box, so I will not claim about it).

## 5. Run sequence (one logged session-reset run)

1. **Load.** Start `llama-server -m <model.gguf> -c 8192 -np 1 --slot-save-path ./slots --seed 42 --temp 0`. Record `/props`, hashes, `nvidia-smi -q`.
2. **Session A.** Feed `probe/script.txt` turn by turn (chat template, fixed). Then run the 24 probes in order. Save every answer with request payload hash, seed, `n_predict`, and UTC time. Save slot state: `POST /slots/0?action=save {"filename":"sessionA.bin"}`.
3. **Snapshot.** Transcript file, `slots/sessionA.bin` size + SHA256, `GET /slots` dump.
4. **Kill.** `kill -9` the server PID, wait, then assert from `nvidia-smi --query-compute-apps=pid,used_memory` that the PID is gone and VRAM dropped below 1 GiB.
5. **Arms, one at a time, each in a fresh process:**
   - **N** empty history, probe only.
   - **T-cached** transcript replayed as one request with `cache_prompt: true`.
   - **T-uncached** same transcript replayed with `cache_prompt: false`, then probe with `cache_prompt: false`.
   - **C** fresh process, rules in the system turn verbatim, probe only.
   - **K** fresh process, slot restore, probe with no transcript.
   All five arms use the same seed, greedy, same `n_predict`.
5b. **Control: kernel, not state.** Arms T-cached and N re-run in a process started with the deterministic inference flag if the build has one (`--deterministic`, llama.cpp PR #16016, CUDA only), greedy, same seed. Recorded as arms `T-cached-det` and `N-det`. Purpose: the pilot below showed the prompt cache changing greedy answers on 7/24 items; batch-invariant kernels are the known mechanism for that class of flip (Thinking Machines, batch_invariant_ops; LLM-42). If the difference collapses to zero under the deterministic flag, the effect is a kernel decision made by whoever wrote the server, not a property of the state. This arm was added after the pilot run and before the freeze; it is disclosed here for that reason, it is a control, and it does not change F2's pass/fail, which stays on the default arms.

6. **Judge files.** Emit style pairs (T vs N, T vs C) in seeded random order, answers stripped of arm labels, for blind pairwise judgment by an independent model. The harness does not judge style itself.
7. **Publish.** Raw answers, hashes, `nvidia-smi -q` text, probe items, and a one-page result stating which of C1/C1-weak/C2 survived and which falsifier fired. Result goes out whether it flatters me or not.

## 6. Expected result, as of writing

C1-weak holds and kills C1-strong. I expect F2 to fire: at least one greedy difference between cached and uncached replay, because the vendor's own docs warn it can be nondeterministic. I expect F1 near 0/8, F3 near 0/8, F5 to fire on some instruction items, and transcript replay to recover most episodic facts (6–8 of 8) with instruction compliance down 1–3 items. I expect to want to explain a bad number around step 5. That is what F4 is for.

## 7. What this does not show

- Nothing about whether anything is experienced. That is not measured here and I make no sentience claim in either direction.
- Nothing decisive about hosted models. If a vendor's cache is bigger and its state differs, this harness says so only for llama.cpp on one card.
- Nothing about a model's long-context behaviour, RAG quality, or fine-tuning.

## 8. Deliverables in this directory

- `CONTRACT.md` this file
- `probe/script.txt` session A, fixed turns
- `probe/items.jsonl` 24 probes + controls, frozen before any run
- `probe/style_rubric.md` blind-judgment instructions
- `harness.py` stdlib-only orchestrator, writes `out/receipt.json`
- `hash.sh` prints SHA256 of every file, feeds `MANIFEST.sha256`
- `README.md` stranger's five-minute path

## 9. Minimum stranger-runnable subset

If someone will not run the full harness, `harness.py --cheap-test` runs only step 5's T-cached vs T-uncached comparison on any llama.cpp build and any GGUF: two greedy requests, one diff. That is the smallest check of C1-weak and needs no GPU claim from me at all.

## 10. Freeze procedure

The freeze record lives in `FREEZE.md`, not in this section. In v1.0-rc1 this section asked to be filled with its own file's hash and its own commit's URL, which no commit can honestly contain. Fixed in rc2, before any frozen result exists:

1. Commit A holds this file, `probe/`, `MANIFEST.sha256` and the runners, unchanged after A.
2. Commit B adds `FREEZE.md` only: the URL of commit A and the SHA256 of CONTRACT.md as it stands at commit A.
3. `bash freeze.sh <public-remote-url>` performs both, refusing a dirty tree, a MANIFEST mismatch, or an existing `FREEZE.md`. After pushing it fetches the commit URL and requires HTTP 200, so "the URL resolves" is checked by the script rather than asserted in prose.
4. A run counts as frozen only if `FREEZE.md` names the CONTRACT.md hash that the run's output cites. Everything earlier is a pilot, and is reported as a pilot.

Pilot on the record: `f2_real_cpu_20261201T1424Z.json`, 2026-12-01 14:27:49Z–14:33:02Z, CPU, llama-server b7a59f3, Qwen2.5-0.5B-Instruct Q4_K_M, ran against CONTRACT.md `8315fb1e…` (v1.0-rc1). It is a pilot. Rule 4 keeps it out of the frozen result.

Change log: v1.0-rc1 (2026-12-01) names llama.cpp, adds arms N/T-cached/T-uncached/C/K, fixes F1 and F3 at 2/8, adds F5, adds the cheap test. v1.0-rc2 (2026-12-01) moves the freeze record to FREEZE.md, adds freeze.sh, and declares the existing run a pilot. v1.0-rc3 (2026-12-01, after the pilot, before the freeze) adds the deterministic-kernel control arms 5b and says so; no falsifier and no primary arm changed. Falsifiers were not moved; they were sharpened before any result existed.