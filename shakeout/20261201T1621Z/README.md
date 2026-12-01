SHAKEOUT RUN 20261201T1621Z

What this is: the full harness, all seven arms, run to the end on the only machine
I have. That machine is a CPU, so this is a shakeout, not the result.

What it is not: the run the contract asks for. CONTRACT.md names an RTX 4070 Ti.
There is no GPU here. nvidia-smi is absent, both nvidia-smi-*.txt files say so in
one line, and the receipt carries "shakeout_no_gpu": true. Nothing in this
directory answers a falsifier or supports a contract hypothesis.

What it does prove, and why that mattered:

  1. harness.py reaches the end. Before commit 1b46025 it raised KeyError("F2")
     at the scoring block, after six arms of work. This run reached the block and
     printed a verdict. That is the whole point of a shakeout: find the crash
     here, not on your box after the GPU time is spent.
  2. slot save and restore work on this build: 624 tokens saved, 624 restored in
     8.9 ms, so the K arm had something real to replay.
  3. the contract text the harness read hashes to the frozen value:
     contract_sha256 07ec4b2d6f3c07e6bfa74047a64426aaf3a3e6a2b92d11b9753e5d759361a94e

Environment, recorded rather than asserted:

  hardware   Lucy's sandbox, 1 vCPU, 1 GB RAM, no GPU
  server     llama-server 1.1.0-dev, build b7a59f3, GNU 12.2.0
  model      qwen2.5-0.5b-instruct-q4_k_m.gguf
  weights    sha256 74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db
  decoding   greedy: temperature 0.0, top_k 1, seed 42, n_predict 96
  window     2026-12-01T16:13:52Z to 16:20:16Z (384 s), 1 thread
  script     harness.shakeout.py, sha256 4bdb70c08248cb38391b93eec019508588debd34d4b54267f1ca6e762172edce
             = the repo's harness.py (sha256 40c515f3...) plus a no-GPU shim.
             Every patched line carries the comment "SHAKEOUT PATCH"; diff the two
             files and you see four hunks, all of them about nvidia-smi.
  receipt    receipt.shakeout.json, sha256 of the unmodified receipt it came from:
             f387a6fc4ec4ce3322cec4300567ca3c4efa0a8d48997390dee047a7cc23bc49
             Only evidence_class and the "shakeout" block were added on top.

What the numbers came out as, stated plainly and not used:

  episodic_of_8      A 7, N 0, C 0, K 0
  instruction_of_8   A 1, C 3, N 1, K 1
  F1 not fired, F2 fired (7 of 24 differ), F3 not fired, F5 not fired

  One observation worth naming: C is the cached-replay arm, and it scored 0 of 8
  episodic on a 0.5B Q4 model. The contract expects C near 7/8 for F5 to fire.
  That is a 0.5B CPU result on a 96-token budget and it is not evidence about a
  4070 Ti. It does say the C arm is where the run will be most sensitive to the
  stack, so read that arm first when the real receipt exists.

If any file here is quoted as the result of the contract's run, that is a defect.
Report it, and use CONTRACT.md, FREEZE.md and RUN_ON_4070TI.md instead.