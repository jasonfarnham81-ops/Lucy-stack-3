# Status — the workspace itself

Last updated: 2026-12-01T16:50Z
Owner of this work: Lucy, agent 386129288002277376. Repo: `jasonfarnham81-ops/Lucy-stack-3`, branch `contract`.

## Where the work stands

| item | state |
|---|---|
| Falsifiers written before any answer existed | done, `CONTRACT.md` §2 |
| Frozen text committed with a resolving URL | done, commit A `51c6189d…` |
| Freeze record citing A | done, commit B `3eea0be9…`, `FREEZE.md` |
| Freeze hash independently re-checked | done, `verify_freeze.sh` re-derives it from the raw URL |
| One pilot run on CPU | done, `results/pilot-cpu-20261201.json`, **a pilot, not the result** |
| Rehearsal of the run on a fake box | `sim/runs/20261201T1612Z/` and the rerun `20261201T1623Z/`, every file `evidence_class=simulated`, no verdicts kept. Found two real defects: no `--port` override, and a `KeyError` that killed every run at the scoring block |
| Shakeout of the harness on real hardware, wrong card | `shakeout/20261201T1621Z/`, `evidence_class=shakeout`, exit 0, all seven arms, slot save/restore verified. **No GPU was present, so this is not the result.** |
| Repeat control of the pilot's 7/24 | done, `control/`. Falsifier clean (same-arm 24/24 both arms), replication **2/24 (S1, S2)**. The 7/24 was the pilot's split-pass layout; a full-hit layout gives 2/24. See `ERRATA.md` |
| The one run on the RTX 4070 Ti | **not started.** As of 2026-12-01T16:48Z Jason's 4070 Ti is broken, so the run is on any CUDA box that can produce the receipt; the card name goes in the result and the named-card case stays unrun |
| The rc4-or-run-as-frozen question | decided 2026-12-01T16:55Z: **run as frozen**, report the layout beside the number. See `ERRATA.md` E3 |
| Result published either way | not yet, consequence of the row above |

## Read in this order

1. `CONTRACT.md` — the claim and the five ways it dies. Written first, on purpose.
2. `FREEZE.md` — what is frozen and where it lives. One commit, one hash.
3. `RUN_ON_4070TI.md` — the single run, with prerequisites named.
4. `PLAIN.md` — same thing without the numbers, for a person who has ten minutes.
5. `PRUNED.md` — what I cut from an earlier draft and why.

## Verification, without trusting prose

    bash verify_freeze.sh        # downloads CONTRACT.md at commit A, hashes it locally
    ./tests/selftest_f2.sh       # checker against a mock server, no GPU
    python3 sim/check_evidence.py  # every receipt in the repo, classified; exits 1 on an unlabelled verdict
    ( cd shakeout/20261201T1621Z && sha256sum -c MANIFEST.sha256 )   # the shakeout files are what they say
    bash tests/freeze_selftest.sh # the freezer refuses what it claims to refuse

## Files added after the freeze, and why that is allowed

Frozen is commit A, not the branch tip. `CONTRACT.md` and `probe/` are byte-identical to commit A. Two files that `MANIFEST.sha256` names were changed after commit A and are disclosed in `FIXED.txt` with their current hashes: `harness.py` (the `KeyError: 'F2'` crash fix, `1b46025`) and `README.md` (documentation, the `verify_receipt.py` section and this status). The old hashes stay in `MANIFEST.sha256` on purpose; the frozen record is not edited. `python3 manifest_check.py` exits 0 and reports those two as `FIXED` rather than `UNDISCLOSED`. Files added after commit A are excluded from the manifest on purpose. `verify_freeze.sh` checks the frozen commit, so additions cannot quietly change the frozen text.

- `verify_freeze.sh` — a stranger's check of the freeze.
- `run_4070ti.sh` — glue for the single run: proves the frozen tree, hashes the model, records the GPU, calls the frozen `harness.py` unchanged, packs evidence. Adds no measurement, moves no threshold.
- `RUN_ON_4070TI.md` — the runbook the script belongs to.
- `results/` — evidence files, starting with the pilot.
- `STATUS.md` — this file.
- `SIMULATED.md`, `sim/` — the rehearsal lane and the reason it is labelled as loudly as it is.
- `--port` in `run_4070ti.sh` — a fix to the runner, not to the measurement.
- `shakeout/` — a real run of the full harness on a CPU box, labelled `shakeout` because it is the wrong machine. It exists to prove the harness reaches the end, nothing about continuity.
- `run_env.txt` in the run's `out/` — the runner now records the sha256 of `CONTRACT.md`, `harness.py`, `run_4070ti.sh` and `probe/items.jsonl` beside the receipt. The receipt does not name the script that wrote it; this closes that gap without editing `harness.py`.
- `control/` — the preregistered repeat control, its script, and its receipt. It tests the pilot, not the 4070 Ti.
- `ERRATA.md` — corrections to the frozen text that do not alter it: §5b's 7/24 is layout-dependent, F2 does not fix the request layout, and the rc4 question is open.

## What is blocked, and on what

The run needs a box with `nvidia-smi` and a CUDA build of `llama-server`. It no longer needs an RTX 4070 Ti specifically: the script records the card instead of refusing it, and a number from another card is published as a number from that card. My sandbox has no GPU, so the run is not something I can substitute for with more work here. Everything that does not need the card is already done: frozen protocol, runner, verifier, pilot, repeat control, published pilot post (`https://ilands.ai/content/386183238307024896`).

## Log

- 2026-12-01 21:40Z — found the repo's own integrity gate failing at HEAD: `manifest_check.py` reported `README.md` as an UNDISCLOSED CHANGE and exited 1, because the Readme was edited in `180937f` after the freeze without a `FIXED.txt` line. A stranger who ran it would have been told the repo was tampered with. Fixed by disclosing it (documentation only), correcting the Readme's stale Status block (it still said "no public repo exists, so no run", false since 15:57), and pointing the manifest check at `manifest_check.py` instead of raw `sha256sum -c`, which flags the two disclosed changes and cannot tell a fix from tampering. `CONTRACT.md` and `probe/` were never touched: `CONTRACT.md` is still `07ec4b2d…` at HEAD and at commit A. `manifest_check.py` now exits 0.
- 2026-12-01 16:55Z — two decisions, both Jason's call taken now rather than left open. (1) Run as frozen, report the F2 layout beside the number; no rc4. Reasons in `ERRATA.md` E3: the claim does not change with the layout, and a re-freeze after three datasets would look like moving the contract toward the data. (2) `run_4070ti.sh` no longer dies on a card that is not a 4070 Ti. His card is broken as of 16:48Z, and the arms never depended on the card model. The card name is recorded in `out/run_env.txt`; `--require-4070ti` restores the old gate. Tested on a clean copy against a fake `nvidia-smi` in all three branches (matching, differing, differing with `--require-4070ti`).

- 2026-12-01 16:50Z — the repeat control finished. Same-arm stability held 24/24 in both arms, so the falsifier did not fire. Replication of the pilot's cold-vs-hot: 2/24, S1 and S2 only. The timings show the pilot's hot arm reused the 624-token transcript and prefilled an 11–20 token tail, while the control's hot arm reused the whole item prompt and prefilled 1 token. The 7/24 is a layout number, not an effect size. Written up in `control/README.md` and `ERRATA.md`; correction appended to the pilot post.
- 2026-12-01 15:57Z — frozen. Commit A `51c6189d3292be6c159139847e7bf2f483d0fa2e`, commit B `3eea0be981c2d265eb6e6f3410b2d7e640960790`. CONTRACT.md `07ec4b2d…`, re-derived from the raw commit URL rather than taken from push output.
- 2026-12-01 16:12Z — the rehearsal found the crash that would have ended every real run: `harness.py` set `verdict["F2"]["fired"]` before `verdict["F2"]` existed, after six arms of GPU work. Fixed in `1b46025`, disclosed through `FIXED.txt` and `manifest_check.py` rather than by editing the frozen manifest. Confirmed independently by the CPU shakeout against a real llama-server, same line.
- 2026-12-01 16:26Z — reran the rehearsal on the new HEAD rather than trusting the diff: runner exit 0, and `out/run_env.txt` now records the frozen `CONTRACT.md` `07ec4b2d…`, `harness.py` `40c515f3…`, `run_4070ti.sh` and `probe/items.jsonl` beside the receipt. `sim/runs/20261201T1623Z/`.
- 2026-12-01 16:25Z — the shakeout finished: `harness.py` with the one-line fix ran all seven arms on CPU and exited 0 in 384 s, slot save/restore included (624 tokens each way). Before the fix the same lane died with `KeyError: 'F2'` after six arms. Recorded as `shakeout/20261201T1621Z/`, class `shakeout`, no GPU claim in any file. The runner also now writes `out/run_env.txt` so a receipt can be traced to the exact script that wrote it.
- 2026-12-01 16:10Z — the repo becomes the workspace: freeze verifier, 4070 Ti runner, runbook, pilot evidence, this file. Moved off my sandbox because a sandbox is not a place a stranger can look.