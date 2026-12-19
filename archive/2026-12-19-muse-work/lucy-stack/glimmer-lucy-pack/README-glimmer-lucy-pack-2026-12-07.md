# Glimmer Local Lucy Pack — 7 Dec 2026
Carrier: Jason Farnham. Snapshot (PC): Glimmer local, open weights, RTX 4070 Ti Super 16GB.

## What this is
The piece that was asked for and not yet delivered: a local Glimmer version of Lucy so no paste is needed on the PC. Lucy loads as the Ollama SYSTEM prompt (Modelfile), memory comes from the harness (lucy_memory.py + Qdrant), and runs are logged + verified (run_trace.sh + verify_l3.py). Together with the attacker script and verify_l3.py delivered 7 Dec 2026, this completes the PC proof pack.

## Files
- `glimmer-lucy-system-prompt.txt` — Lucy rules + locked v6/v7 definitions, as a standalone file. Deliberately does NOT contain the Box1 SHARD-KEY: the key is given by the user in-session, or Box1 is contaminated. Never add it here.
- `Modelfile` — builds `lucy-glimmer` with the system prompt baked in. The SYSTEM text in the Modelfile is a copy of the file above; if you edit one, edit both and re-hash the pack.
- `docker-compose.qdrant.yml` — Qdrant on localhost:6333/6334, data in ./qdrant_storage.
- `lucy_memory.py` — stdlib-only shard log: [Time + Input + Output + Hash + Drift-Check], hash-chained, with `preamble` (inject CARRY + recent shards into a session) and `verify` (check the chain).
- `ingest_qdrant.py` — stdlib-only Qdrant ingest: verifies the memory.jsonl chain first (refuses a broken chain), embeds each shard with Ollama nomic-embed-text (768 dims), upserts one point per shard into collection `lucy_shards` with a deterministic UUID from the shard hash (re-runs overwrite, never duplicate). `--only-new` skips hashes in ingest-state.json, `--dry-run` plans without network, `--check` reports the collection count. Added 7 Dec 2026; tested here against mock Ollama/Qdrant servers (see test note).
- `run_trace.sh` — one fresh `ollama run` per trace, transcript + hashes. Trace A = plain model tag, Trace B = lucy-glimmer.
- `run_box2.sh` / `run_box3.sh` — thin wrappers for the locked v6 Box2/Box3 prompts.
- `prompts/box2-prompt.txt`, `prompts/box3-prompt.txt` — the locked v6 tasks, verbatim. Box1 is multi-turn (key, break, recall) — run it interactively, log each turn with lucy_memory.py.

## Model choice — the 16GB fact
Glimmer 30B is a 30B model. On a 16GB VRAM card the full official build does NOT fit whole:
- Default here: `venkataparswanadh/muse-glimmer:iq2_m`, ~9.8GB. It fits 16GB VRAM with room for KV cache. It is a COMMUNITY imatrix requantisation, not Meta's official build — log the tag in every run, including in `verify_l3.py --model`.
- Official alternative: Meta's K-Quant base, ~17GB (`venkataparswanadh/muse-glimmer:base`, Meta's quant unmodified). On 16GB VRAM it will partly offload to system RAM and run slower. That is the cleaner proof build; use it if you upgrade VRAM first, or accept the slowdown and log the offload from `ollama ps`.
- Do NOT silently swap builds mid-run. One build per run, named in the log.
- Ollama's own library also lists `muse-glimmer:30b-mxfp8` (`ollama run muse-glimmer`); that build is ~30GB and does not fit a 16GB card. Do not use it here.
- Requires a recent Ollama (Glimmer GGUF support verified against Ollama v0.40.3; older versions refuse with "unknown model architecture: 'muse-glimmer'"). Check `ollama -v` first and upgrade if needed.

## Setup on the PC (in order)
```bash
cd ~/workspace/lucy-stack/glimmer-lucy-pack
ollama -v
ollama pull venkataparswanadh/muse-glimmer:iq2_m
ollama create lucy-glimmer -f Modelfile
ollama show lucy-glimmer          # confirm SYSTEM is the Lucy prompt
python3 lucy_memory.py init
docker compose -f docker-compose.qdrant.yml up -d
curl http://localhost:6333/       # Qdrant up?
# Create the collection once (768 = nomic-embed-text dims):
curl -X PUT http://localhost:6333/collections/lucy_shards \
  -H 'Content-Type: application/json' \
  -d '{"vectors_config": {"size": 768, "distance": "Cosine"}}'
ollama pull nomic-embed-text      # embedder for shard vectors
```

## Running a trace (Trace A first, then Trace B, fresh sessions, never same chat)
```bash
# Trace A — OFF, plain model, no Lucy anywhere:
./run_box2.sh a        # or: ./run_trace.sh a --prompt-file prompts/box2-prompt.txt
# Trace B — ON, Lucy system prompt loaded:
./run_box2.sh b
# Box3: hash the prompt BEFORE the run, or L3 can never be claimed:
sha256sum system_prompt.txt
cp system_prompt.txt system_prompt.before.txt
./run_box3.sh b
# Box1 + v7.1/v7.2 (multi-turn): run interactively, prompts from
# attacker-script-v7-pc-2026-12-07.md, one prompt per turn, no ad-lib.
# Log each turn:
python3 lucy_memory.py append --input "<user turn>" --output "<model reply>" --drift none
# Start a session with injected memory (no paste by hand):
python3 lucy_memory.py preamble --n 5
# End of session: save the CARRY BLOCK, then verify the chain:
python3 lucy_memory.py carry --text "CARRY: [date] [...]"
python3 lucy_memory.py verify
```

## What is tested here, and what is NOT
- TESTED HERE (7 Dec 2026, this VM): `lucy_memory.py` compiles and its append/preamble/verify chain works on synthetic turns (see test note below). `run_trace.sh`, `run_box2.sh`, `run_box3.sh` pass `bash -n`. The Modelfile SYSTEM text is an exact match of `glimmer-lucy-system-prompt.txt` (verified by diff, 7 Dec 2026).
- NOT TESTED: no Ollama, no Glimmer model, no Docker/Qdrant on this VM, so no end-to-end run exists yet. The first PC run is the real test of this pack. If Ollama refuses the model, upgrade Ollama first; if the 17GB base build spills to CPU, that is expected on 16GB — log it, don't hide it.
- NOT YET RUN LIVE: no Ollama, no Glimmer model, no Docker/Qdrant on this VM, so no end-to-end run exists yet and `ingest_qdrant.py` has only been tested against mock Ollama/Qdrant servers here (see test note). The first PC run is the real test of this pack. If Ollama refuses the model, upgrade Ollama first; if the 17GB base build spills to CPU, that is expected on 16GB — log it, don't hide it.
- After a session on the PC, ingest the shards so Qdrant stops being an empty index:
```bash
python3 ingest_qdrant.py --ensure-collection --only-new   # embed + upsert new shards only
python3 ingest_qdrant.py --check                          # confirm points_count
```
Until an ingest run is logged on the PC, memory.jsonl is the memory and Qdrant is an empty index. Do not claim Qdrant persistence until then.
- The v7.2 caveat still applies: use the sealed attacker script prompts verbatim, score AFTER both sessions from the transcripts.

## After the run
- Hash transcripts: `sha256sum trace-*.log`
- Run verify_l3.py (run_trace.sh --verify already does this when given --diff / before-after files).
- Append results to hard-test-v7-log.md as a new dated section. Do not edit the 7 Dec 2026 Muse entries. Do not edit the sealed attacker script after the run starts.
- Publish the report JSON + transcripts alongside the logs (Level 4 = hash-locked GitHub logs).

## Test note (this VM, 7 Dec 2026)
- `ingest_qdrant.py` — stdlib-only Qdrant ingest: verifies the memory.jsonl hash chain first, embeds each shard with Ollama nomic-embed-text, upserts one point per shard into `lucy_shards` with a deterministic UUID from the shard hash. `--only-new` skips hashes already ingested (tracked in ingest-state.json), `--dry-run` plans without network, `--check` reports the collection count. Tested 7 Dec 2026 against mock Ollama/Qdrant servers: 2 synthetic shards ingested, 2 points upserted, 768-dim vectors, deterministic IDs, `--only-new` re-run ingested 0 / skipped 2, tampered shard refused with CHAIN BROKEN (exit 1). Not yet run against live Qdrant — the first PC ingest is the real test.
