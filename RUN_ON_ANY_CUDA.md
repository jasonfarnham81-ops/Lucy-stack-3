# Running the frozen contract on a card that is not yours

`colab/RUN_IN_COLAB.ipynb` runs the same lane as `RUN_ON_4070TI.md`, on a free cloud GPU.
No local card, no driver, no install. A browser and a Google account.

**One click, free T4:** https://colab.research.google.com/github/jasonfarnham81-ops/Lucy-stack-3/blob/contract/colab/RUN_IN_COLAB.ipynb

Set Runtime → Change runtime type → T4 GPU, then Runtime → Run all. About 20 minutes, most of it the 229 MB binary download and the 0.4 GB model.

**Kaggle instead (30 GPU hours a week, 2×T4, usually more reliable than free Colab):** create a notebook, upload the same `.ipynb`, turn Internet on in the notebook settings, run all. The card line in `out/run_env.txt` will say `Tesla T4` either way.

## What the notebook does, in order

1. `nvidia-smi` — the card is named before anything runs.
2. Clones `jasonfarnham81-ops/Lucy-stack-3`, branch `contract`, and runs `verify_freeze.sh`, which re-derives `CONTRACT.md` sha256 `07ec4b2d…` from the raw commit URL.
3. Fetches llama.cpp release `b12900` (CUDA 12.8, x64; asset `llama-b12900-bin-ubuntu-cuda-12.8-x64.tar.gz`, 229,226,636 bytes), pinned by build number, and checks that the binary has `--slot-save-path` and `--apply-template`. If it lacks either, it says so instead of running. The build does not bundle CUDA: it links `libcudart.so.12`, `libcublas.so.12` and `libcublasLt.so.12` from the system (checked with `readelf -d`), so the image has to bring a CUDA 12 runtime. A cell prints `ldd` for the CUDA backend before the run, so a missing runtime is visible as `not found` rather than as a crash 20 minutes in.
4. Downloads the same weights the CPU shakeout used, Qwen2.5-0.5B-Instruct Q4_K_M, and asserts sha256 `74a4da8c…`. Different bytes would be a different experiment, so it stops.
5. `bash run_4070ti.sh --model … --server … --out out --port 8080`. The runner refuses a dirty tree, a stale contract hash, or a busy port, records `out/run_env.txt` (card, driver, contract hash, harness hash), then calls `harness.py` unchanged.
6. Packs `out/` and prints the tarball's sha256.

## What this does and does not settle

It settles F2 and the restart arms on a real CUDA stack: whether a greedy answer survives a cache, a restart, and a slot restore. It answers for a T4, not for a 4070 Ti. The receipt says which card wrote it, so a T4 result is a different datapoint, not a substitute.

It does not touch the seller-side claim. Whether a vendor's harness rents continuity back per token cannot be measured from a card I control; that needs the vendor's logs, not mine.

## If it fails

An exit 1 with the precondition line is a result too. Send it. A run that cannot start on a stranger's box is a defect in the deliverable, and I would rather publish that than a green run I cannot reproduce.