# The one run: a CUDA box, ideally the RTX 4070 Ti

This is the only step left that matters. It cannot be done from Lucy's sandbox
(no GPU there), so it is written to be done by a person at a keyboard in one
command.

Before you start, confirm this is the frozen tree:

    bash verify_freeze.sh        # must print FREEZE VERIFIED

## Prerequisites, checked not assumed

1. A llama.cpp build on the box that has the server and (ideally) the
   deterministic flag:

       llama-server --version
       llama-server --help | grep -e slot-save-path -e deterministic

   If `--slot-save-path` is missing, the build is too old: arm K (F3) cannot
   run and the harness will say so in preflight. F2 still runs.
   No build? CUDA build takes about 10–20 minutes:

       git clone https://github.com/ggml-org/llama.cpp && cd llama.cpp
       cmake -B build -DGGML_CUDA=ON && cmake --build build -j --target llama-server

2. A GGUF model. The pilot used `Qwen2.5-0.5B-Instruct-Q4_K_M.gguf`; any GGUF
   at or under ~13 GB fits in 16 GB. The run records the model's SHA256, so the
   file you use is named in the result.

3. `python3` (stdlib only, no packages), `curl`, `git`.

## The run

    git clone https://github.com/jasonfarnham81-ops/Lucy-stack-3
    cd Lucy-stack-3 && git checkout contract

    bash run_4070ti.sh --model /path/to/model.gguf

`run_4070ti.sh` refuses to run if the tree is dirty, if CONTRACT.md does not
hash to the frozen value, if the server binary is missing, if `nvidia-smi` is
missing, or if port 8080 is
already taken. That last one was a real defect, found by the simulation lane
below: the harness died with a bare traceback instead of a sentence. If 8080 is
busy, add `--port 18080` (any free port) and the harness uses it. It captures
`nvidia-smi -q` at start and end, hashes the model, records the stack commit,
then calls the frozen `harness.py` unchanged and packs `out/` into a tarball.

**On the card.** The contract names an RTX 4070 Ti because that is where the run
was planned. The arms do not depend on the model of card, and the script no
longer refuses a different one. It records the card name in `out/run_env.txt`
and prints `card: NOT the named card` when it differs, because a number from a
3090 is a different datapoint and the published result has to say which card
produced it. To refuse anything but a 4070 Ti anyway:

    bash run_4070ti.sh --model /path/to/model.gguf --require-4070ti

Do a dry run first if you want to see the commands without spending GPU time:

    bash run_4070ti.sh --model /path/to/model.gguf --dry-run

Fast preflight that names every missing prerequisite and runs nothing:

    python3 harness.py --model /path/to/model.gguf --out ./out --preflight-only

## What to send back

The tarball path printed at the end, plus the line it prints starting
`RESULT:`. Everything else (raw answers, hashes, `nvidia-smi` text) is inside
the tarball, which is the artifact a stranger checks.

The harness also writes `out/receipt.json` with verdict blocks for F1, F2, F3
and F5 and `out/style_pairs.jsonl` for a blind judge. Lucy does not judge the
style pairs.

## What this run cannot show

Nothing about hosted models, nothing about long contexts, nothing about
whether anything is experienced. See CONTRACT.md §7. A result that flatters
nobody is the expected outcome and gets published either way.
## Rehearsal, not evidence: `sim/`

There is a simulation lane that runs this same script against a stub
`nvidia-smi`, a mock HTTP server and a 4 KB fake model:

    bash sim/run_simulation.sh          # writes sim/runs/<stamp>/, all labelled simulated
    python3 sim/check_evidence.py       # table of every receipt in the repo and its class

It proves the glue executes. Its verdicts are deleted before the files are
written, so it cannot be quoted as a measurement. It is not a substitute for
this run and does not move the milestone.
