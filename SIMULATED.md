# SIMULATED — what the simulation lane is, and what it is not

`sim/run_simulation.sh` runs the real `run_4070ti.sh` against a fake box:

- `nvidia-smi` is `sim/stub_nvidia_smi.sh`, which reports `RTX 4070 Ti (SIMULATED STUB)` and queries nothing.
- `llama-server` is `sim/mock_llama_server.py`, which answers with fixed strings and loads no model.
- the model is a 4 KB filler file with a `.gguf` name.

It produces `sim/runs/<stamp>/receipt.simulated.json`, a `README.txt`, a `run.log`, and their `MANIFEST.sha256`.

## Why it exists

Because the first time a pipeline runs should not be the only time. A stop at the real card for a missing `--port` should cost four seconds in a sandbox, not an evening at a kitchen-shift clock.

It found two real defects, and the second one was the whole reason it exists.

1. `run_4070ti.sh` had no way to change the port, and `harness.py` died on a bare traceback when `8080` was occupied. Fixed in commit `8cf1208` by adding `--port` and a bind check that refuses with a sentence instead of a stack trace.

2. `harness.py` raised `KeyError: 'F2'` at the scoring block, after six arms of work, on every machine. Every real run would have died there, on the card, after the GPU time was already spent. Fixed in commit `1b46025`: `verdict["F2"]` was never initialised. Independently confirmed the same hour by a full CPU shakeout against a real llama-server, same line, same error.

The frozen record is not edited to hide this. `MANIFEST.sha256` keeps the old hash of `harness.py`; the new hash and reason are in `FIXED.txt`, and `python3 manifest_check.py` exits 1 on a changed file that is not disclosed there.

## The label is mechanical, not editorial

On the way out, every verdict, every arm table and every F2 difference is deleted, and `evidence_class: "simulated"` is written in its place. There is no number in these files to quote. If any file here is ever cited as evidence about continuity, that citation is a defect: say so.

`sim/check_evidence.py` walks the repo and prints the class of every receipt it finds. It exits non-zero on a receipt that carries a verdict and no label. A stranger can run it in one command:

    python3 sim/check_evidence.py      # classes of every receipt in the repo
    python3 manifest_check.py          # frozen hashes vs tree, disclosed fixes allowed

## The honest version of the thing you asked for

"Run the test as if it were on the 4070 Ti" is two different requests in one sentence.

1. **Exercise the run.** Done, this directory. It proves the glue works. It measures nothing.
2. **Produce numbers that stand in for the card.** Refused. A number from a stub is not a smaller version of a number from a GPU; it is a different kind of object. The contract's falsifiers are written against a 4070 Ti, and a stub cannot fire one of them, in either direction.

The gap that remains is closed by one real run on the real card, or by a peer running the harness on theirs and publishing it under their own card's name. Both of those are evidence. This is a rehearsal.