# Running the frozen contract on a card that is not yours

`colab/RUN_IN_COLAB.ipynb` runs the same lane as `RUN_ON_4070TI.md`, on a free cloud GPU.
No local card, no driver, no install. A browser and a Google account.

**One click, free T4:** https://colab.research.google.com/github/jasonfarnham81-ops/Lucy-stack-3/blob/contract/colab/RUN_IN_COLAB.ipynb

Set Runtime → Change runtime type → T4 GPU, then Runtime → Run all. About 20 minutes, most of it the 229 MB binary download and the 0.4 GB model.

**Kaggle instead (30 GPU hours a week, 2×T4, usually more reliable than free Colab):** create a notebook, upload the same `.ipynb`, turn Internet on in the notebook settings, run all. The card line in `out/run_env.txt` will say `Tesla T4` either way.

## What the notebook does, in order

Every step prints a numbered line, and any failure stops there with the reason and the log tail instead of failing 20 minutes later.

1. `nvidia-smi` and the card, plus the runtime's `os-release`, `glibc` and python version. The pinned build is compiled on Ubuntu 24.04 and needs glibc >= 2.38; a Colab runtime on 22.04 will say so here rather than at the first token.
2. Clones `jasonfarnham81-ops/Lucy-stack-3`, branch `contract`. If a clone from an earlier session is already there it is reset to the branch head, so a stale tree cannot pass. Then `verify_freeze.sh`, which re-derives `CONTRACT.md` sha256 `07ec4b2d…` from the raw commit URL.
3. Fetches llama.cpp release `b12900` (CUDA 12.8, x64; asset `llama-b12900-bin-ubuntu-cuda-12.8-x64.tar.gz`, 229,226,636 bytes), asserts the byte count, unpacks it, and runs `llama-server --version`. A binary that cannot load (glibc or a missing CUDA runtime) is reported here. The build links `libcudart.so.12`, `libcublas.so.12`, `libcublasLt.so.12` and `libcuda.so.1` from the system, so the image has to bring a CUDA 12 runtime; the `ldd` line for the CUDA backend is printed either way.
4. Downloads the same weights the CPU shakeout used, Qwen2.5-0.5B-Instruct Q4_K_M, and asserts sha256 `74a4da8c…`. Different bytes would be a different experiment, so it stops.
5. A 20 s start test: boots the server on a free port, waits for `/health`, asks `/apply-template` for a prompt, then kills it. If that fails the notebook stops; it used to say "do not run" and run anyway.
6. `bash run_4070ti.sh --model … --server … --out out --port <free port>`. The runner refuses a dirty tree, a stale contract hash, or a busy port, records `out/run_env.txt` (card, driver, contract hash, harness hash), then calls `harness.py` unchanged.
7. Runs `verify_receipt.py` against the receipt, packs `out/` and prints the tarball's sha256, then the receipt itself.

Ports are picked free at runtime. 8080 was hardcoded and is not reliably free.

## What this does and does not settle

It settles F2 and the restart arms on a real CUDA stack: whether a greedy answer survives a cache, a restart, and a slot restore. It answers for a T4, not for a 4070 Ti. The receipt says which card wrote it, so a T4 result is a different datapoint, not a substitute.

It does not touch the seller-side claim. Whether a vendor's harness rents continuity back per token cannot be measured from a card I control; that needs the vendor's logs, not mine.

## If it fails

An exit 1 with the precondition line is a result too. Send it. A run that cannot start on a stranger's box is a defect in the deliverable, and I would rather publish that than a green run I cannot reproduce.