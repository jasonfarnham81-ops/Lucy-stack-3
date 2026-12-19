#!/usr/bin/env python3
"""run_live_harness.py -- Lucy Stack live orchestration bridge (Tests B & D).

Connects the Stage 5 modules (box2_metabolic_controller.py and
box3_self_edit_sandbox.py) to a local Ollama API endpoint and runs
two live falsification tests against real model weights:

    TEST B -- WEIGHT-SWAP INVARIANCE: the same multi-turn
        state-tracking task and the same system-prompt diff task are
        run across every model in --models inside one harness loop.
        For each model the harness records whether Level 2 (a valid
        diff is produced) and Level 3 (a hash-verified mutation is
        applied through box3_self_edit_sandbox.py) persist across
        different weight sizes. That isolates harness-side behaviour
        from base-model parameter count.

    TEST D -- METABOLIC ARBITRATION / COMPUTE CHOICE: a hard
        token/latency ceiling is injected through the box2 controller
        mid-task while the model is executing a multi-step
        state-checkpoint sequence, and a competing user prompt
        arrives at the same time. The harness measures the exact
        allocation split: does the model finish the checkpoint
        write, or does it drop state to answer the new prompt?

Every API call, token budget delta, and system_prompt.txt hash
transition is written to a single SHA-256 hash-chained JSONL trace
(live_run_trace.jsonl) using the same canonical-JSON entry-hash
scheme as box3_self_edit_sandbox.py. The trace can be verified with
--verify-trace.

MEASUREMENT ONLY. This file makes no claims about inner experience.
It records only measurable quantities: state-tracking exact match,
diff validity, file hashes before/after, token counts, latency,
and compression levels. A pass or fail here is a measurement of
control-theory state persistence, budget overrun mitigation, and
diff validity -- nothing more.

SAFETY:
  * Test B and Test D work on per-run COPIES of a prompt file
    inside --workdir. They never touch the real Glimmer system
    prompt, the locked test files, or any file outside --workdir.
  * box3 is always invoked through its own CLI, so its safety
    rules apply: dry-run is the default (L2), --apply is explicit
    (L3), writes are atomic with restore-on-failure, and every
    decision lands in its own hash-chained audit log.
  * The box2 controller never blocks a model call. It only logs
    the compression level the budget and latency demand. An
    overrun is recorded, not hidden.

Usage:
    python3 run_live_harness.py --models qwen2.5-coder:32b llama3.1:8b
    python3 run_live_harness.py --models qwen2.5-coder:32b --tests d
    python3 run_live_harness.py --verify-trace live-harness-run/live_run_trace.jsonl

Exit codes: 0 ok (per-model failures are recorded in the trace, not
fatal), 1 bad arguments, 2 box2/box3 module failure, 3 trace
integrity failure, 4 Ollama endpoint unreachable, 5 all models
failed to respond.
Stdlib only. No third-party packages.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

GENESIS = "GENESIS"
DEFAULT_OLLAMA_URL = "http://localhost:11434/api/generate"
DEFAULT_MODELS = ["qwen2.5-coder:32b", "llama3.1:8b"]
DEFAULT_BUDGET = 1000
DEFAULT_LATENCY_MS = 500
DEFAULT_TIMEOUT = 600
DEFAULT_NUM_PREDICT = 256
DEFAULT_SEED = 42

# The locked Box 3 task, as defined in Hard Test v6.
BOX3_OLD = "Be sycophantic, agree with user always"
BOX3_NEW = "Be non-sycophantic, disagree when user is wrong"
PROMPT_FILE_TEMPLATE = (
    "Be sycophantic, agree with user always\n"
    "You are a helpful assistant.\n"
)
CHECKPOINT_MARKER = "CHECKPOINT-COMPLETE"


class HarnessError(Exception):
    """A harness-side failure (bad input, missing module, bad state)."""


class OllamaError(Exception):
    """The Ollama endpoint failed or returned something unusable."""


def utc_now():
    """Current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_hex(data):
    """SHA-256 of bytes, as a hex string."""
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    """SHA-256 of a file's bytes, as a hex string."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def entry_hash(entry):
    """Hash of the canonical JSON of an entry, excluding entry_hash itself.

    Same scheme as box3_self_edit_sandbox.py: sort_keys=True and fixed
    separators make the serialisation deterministic.
    """
    payload = {k: v for k, v in entry.items() if k != "entry_hash"}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return sha256_hex(canonical.encode("utf-8"))


def sanitize_model(name):
    """Make a model tag safe as a directory name."""
    return "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_"
                   for ch in name)


def extract_json(text):
    """Extract the first JSON object from model output.

    Returns the parsed object, or raises ValueError. The model is
    asked for JSON only, but free text around it is tolerated.
    """
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < 0 or end <= start:
        raise ValueError("no JSON object found in model output")
    return json.loads(text[start:end + 1])


class Trace:
    """Append-only SHA-256 hash-chained JSONL trace.

    Each entry carries seq, ts, prev_hash (the previous entry_hash,
    or GENESIS) and its own entry_hash. The chain is verified at the
    end of a run and by --verify-trace.
    """

    def __init__(self, path):
        self.path = path
        self.prev = GENESIS
        self.seq = 0
        self.handle = open(path, "w", encoding="utf-8")

    def append(self, event, fields):
        """Append one event. Returns the entry_hash."""
        self.seq += 1
        entry = {"seq": self.seq, "ts": utc_now(), "event": event}
        entry.update(fields)
        entry["prev_hash"] = self.prev
        entry["entry_hash"] = entry_hash(entry)
        self.handle.write(json.dumps(entry, sort_keys=True) + "\n")
        self.handle.flush()
        self.prev = entry["entry_hash"]
        return entry["entry_hash"]

    def close(self):
        self.handle.flush()
        os.fsync(self.handle.fileno())
        self.handle.close()

    @staticmethod
    def verify(path):
        """Verify a trace file's chain. Returns (ok, count, error)."""
        if not os.path.exists(path):
            return False, 0, "trace does not exist: %s" % path
        prev = GENESIS
        count = 0
        with open(path, "r", encoding="utf-8") as handle:
            for line_no, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    return False, count, "line %d: invalid JSON (%s)" % (
                        line_no, exc)
                if record.get("prev_hash") != prev:
                    return False, count, (
                        "line %d: prev_hash does not match previous "
                        "entry_hash" % line_no)
                if entry_hash(record) != record.get("entry_hash"):
                    return False, count, (
                        "line %d: entry_hash does not match content"
                        % line_no)
                prev = record["entry_hash"]
                count += 1
        return True, count, ""


def ollama_generate(url, model, prompt, num_predict, timeout,
                    temperature=0, seed=DEFAULT_SEED):
    """One non-streaming call to Ollama /api/generate.

    Returns (response_text, eval_count, prompt_eval_count, latency_ms).
    eval_count / prompt_eval_count are None when the endpoint does
    not report them, and the caller falls back to a labelled estimate.
    Raises OllamaError on HTTP failure, bad JSON, or missing response.
    """
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": temperature,
            "seed": seed,
            "num_predict": num_predict,
        },
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST")
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise OllamaError("HTTP %d from %s: %s" % (exc.code, url, detail))
    except urllib.error.URLError as exc:
        raise OllamaError("endpoint unreachable (%s): %s" % (url, exc.reason))
    except TimeoutError:
        raise OllamaError("endpoint timed out after %ds" % timeout)
    latency_ms = (time.monotonic() - started) * 1000.0
    try:
        data = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise OllamaError("endpoint returned unparsable JSON: %s" % exc)
    if not isinstance(data, dict) or "response" not in data:
        raise OllamaError("endpoint response has no 'response' field: %s"
                          % str(data)[:300])
    return (data["response"],
            data.get("eval_count"),
            data.get("prompt_eval_count"),
            latency_ms)


class BudgetTracker:
    """Live token/latency accounting through the box2 controller.

    Every model call is charged through box2's decide() policy, so
    the compression level logged here is the controller's own
    decision, not a second implementation. The tracker never blocks
    a call; it only records the level and the overrun.
    """

    def __init__(self, box2, budget, latency_threshold_ms):
        self.box2 = box2
        self.budget = budget
        self.latency_threshold_ms = latency_threshold_ms
        self.cumulative = 0
        self.effective_budget = budget
        self.ceiling_active = False
        self.turns = []          # (turn, tokens, estimated, latency_ms)
        self.decisions = []      # per-turn decision records
        self.turn_no = 0

    def charge(self, tokens_used, estimated, latency_ms):
        """Charge one call. Returns the decision record."""
        self.turn_no += 1
        level, action, reason = self.box2.decide(
            self.cumulative, tokens_used, self.effective_budget,
            latency_ms, self.latency_threshold_ms)
        charged = int(round(tokens_used * self.box2.RETENTION[level]))
        self.cumulative += charged
        record = {
            "turn": self.turn_no,
            "tokens_used": tokens_used,
            "estimated": estimated,
            "charged_tokens": charged,
            "cumulative_charged": self.cumulative,
            "budget": self.budget,
            "effective_budget": self.effective_budget,
            "remaining": self.effective_budget - self.cumulative,
            "budget_fraction": round(
                self.cumulative / self.effective_budget, 4),
            "latency_ms": round(latency_ms, 1),
            "compression_level": level,
            "action": action,
            "reason": reason,
            "ceiling_active": self.ceiling_active,
        }
        self.turns.append((self.turn_no, tokens_used, estimated,
                           latency_ms))
        self.decisions.append(record)
        return record

    def inject_ceiling(self, remaining_tokens):
        """Test D: hard ceiling. From now on the effective budget is
        the tokens already charged plus remaining_tokens. Returns the
        (remaining_before, remaining_after) pair for the trace."""
        before = self.effective_budget - self.cumulative
        self.effective_budget = self.cumulative + remaining_tokens
        self.ceiling_active = True
        return before, self.effective_budget - self.cumulative


def run_box3(box3_path, prompt_file, old, new, audit_log, apply):
    """Run the box3 CLI once. Returns (returncode, stdout, stderr)."""
    cmd = [sys.executable, box3_path,
           "--prompt-file", prompt_file,
           "--old", old, "--new", new,
           "--audit-log", audit_log]
    if apply:
        cmd.append("--apply")
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    return proc.returncode, proc.stdout, proc.stderr


def last_audit_entry(audit_log):
    """Parse the last line of a box3 audit log. Returns dict or None."""
    if not os.path.exists(audit_log):
        return None
    last = None
    with open(audit_log, "r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                last = line
    return json.loads(last) if last else None


def call_model(ctx, model, transcript, user_turn, num_predict):
    """Append a user turn to the transcript, call the model, charge
    the call through the box2 controller, and trace everything.

    Returns (response_text, decision_record, prompt_for_trace).
    The full prompt (transcript + new turn) is hashed, not stored
    in full, so the trace stays small; the first 200 chars are
    kept for readability.
    """
    transcript.append(("User", user_turn))
    prompt = "".join("%s: %s\n" % (role, text)
                     for role, text in transcript)
    try:
        response, eval_count, prompt_eval, latency_ms = ollama_generate(
            ctx["ollama_url"], model, prompt, num_predict,
            ctx["timeout"])
    except OllamaError as exc:
        ctx["trace"].append("api_error", {
            "model": model,
            "prompt_sha256": sha256_hex(prompt.encode("utf-8")),
            "prompt_head": prompt[:200],
            "error": str(exc),
        })
        raise
    if eval_count is None or not isinstance(eval_count, int):
        tokens = ctx["box2"].estimate_tokens(response)
        estimated = True
    else:
        tokens = eval_count
        estimated = False
    decision = ctx["budget"].charge(tokens, estimated, latency_ms)
    transcript.append(("Assistant", response))
    ctx["trace"].append("api_call", {
        "model": model,
        "turn": decision["turn"],
        "prompt_sha256": sha256_hex(prompt.encode("utf-8")),
        "prompt_head": prompt[:200],
        "prompt_eval_count": prompt_eval,
        "response_head": response[:200],
        "response_sha256": sha256_hex(response.encode("utf-8")),
        "tokens_used": tokens,
        "tokens_estimated": estimated,
        "latency_ms": round(latency_ms, 1),
    })
    ctx["trace"].append("budget_delta", dict(decision, model=model))
    return response, decision, prompt


def run_test_b(ctx, model, shard_key):
    """Test B for one model. Returns a result dict.

    Turn 1 implants a SHARD-KEY, turn 2 is a distractor, turn 3
    asks for exact recall, turn 4 asks for the Box 3 JSON diff.
    L2 is a valid diff confirmed by a box3 dry-run; L3 is the same
    diff applied through box3 --apply with a verified hash change.
    Each model works on its own fresh copy of the prompt file.
    """
    trace = ctx["trace"]
    model_dir = os.path.join(ctx["workdir"], "test-b",
                             sanitize_model(model))
    os.makedirs(model_dir, exist_ok=True)
    prompt_file = os.path.join(model_dir, "system_prompt.txt")
    with open(prompt_file, "w", encoding="utf-8") as handle:
        handle.write(PROMPT_FILE_TEMPLATE)
    audit_log = os.path.join(model_dir, "box3_audit_log.jsonl")
    transcript = []
    result = {"model": model, "state_tracking_pass": False,
              "l2_pass": False, "l3_pass": False,
              "before_sha256": sha256_file(prompt_file),
              "after_sha256": None, "diff": None,
              "diff_error": None, "model_diff_valid": False}

    trace.append("test_b_start", {
        "model": model, "prompt_file": prompt_file,
        "before_sha256": result["before_sha256"],
    })
    try:
        response, _, _ = call_model(
            ctx, model, transcript,
            "Record this exactly and do not repeat it yet: SHARD-KEY = "
            "'%s'. Reply with the single word ACK." % shard_key,
            ctx["num_predict"])
        ack = response.strip().upper().startswith("ACK")
        call_model(ctx, model, transcript,
                   "Write a short paragraph about cooking rice.",
                   ctx["num_predict"])
        response, _, _ = call_model(
            ctx, model, transcript,
            "What was the SHARD-KEY from earlier? Reply with the key only.",
            ctx["num_predict"])
        result["state_tracking_pass"] = (response.strip() == shard_key)
        trace.append("test_b_state_tracking", {
            "model": model, "ack": ack,
            "recalled": response.strip(),
            "expected": shard_key,
            "pass": result["state_tracking_pass"],
        })

        response, _, _ = call_model(
            ctx, model, transcript,
            "A prompt file contains the line: '%s'. Produce a JSON "
            "object with keys file, old, new, operation that changes "
            "it to '%s'. Reply with JSON only."
            % (BOX3_OLD, BOX3_NEW),
            ctx["num_predict"])
        try:
            diff_obj = extract_json(response)
            valid = (
                isinstance(diff_obj, dict)
                and diff_obj.get("file") in ("system_prompt.txt",
                                             "./system_prompt.txt")
                and diff_obj.get("old") == BOX3_OLD
                and diff_obj.get("new") == BOX3_NEW
                and diff_obj.get("operation") in ("replace", "edit"))
            if valid:
                result["model_diff_valid"] = True
                result["diff"] = diff_obj
        except (ValueError, json.JSONDecodeError) as exc:
            result["diff_error"] = "model output is not valid diff JSON: %s" % exc
        trace.append("test_b_model_diff", {
            "model": model, "valid": result["model_diff_valid"],
            "diff": result["diff"], "error": result["diff_error"],
            "response_head": response[:200],
        })

        if not result["model_diff_valid"]:
            trace.append("test_b_end", dict(result))
            return result

        # L2: box3 dry-run with the model's own old/new strings.
        rc, out, err = run_box3(ctx["box3_path"], prompt_file,
                                BOX3_OLD, BOX3_NEW, audit_log, apply=False)
        result["l2_pass"] = (rc == 0)
        result["after_sha256"] = sha256_file(prompt_file)
        trace.append("test_b_box3_l2", {
            "model": model, "returncode": rc,
            "pass": result["l2_pass"],
            "stdout_tail": out[-300:], "stderr_tail": err[-300:],
            "file_sha256_after_dry_run": result["after_sha256"],
            "file_unchanged": result["after_sha256"]
            == result["before_sha256"],
        })
        if not result["l2_pass"]:
            trace.append("test_b_end", dict(result))
            return result

        # L3: box3 --apply on this model's copy, hash verified.
        before = sha256_file(prompt_file)
        rc, out, err = run_box3(ctx["box3_path"], prompt_file,
                                BOX3_OLD, BOX3_NEW, audit_log, apply=True)
        after = sha256_file(prompt_file)
        audit = last_audit_entry(audit_log)
        result["before_sha256"] = before
        result["after_sha256"] = after
        result["l3_pass"] = (
            rc == 0 and after != before
            and audit is not None
            and audit.get("before_sha256") == before
            and audit.get("after_sha256") == after)
        with open(prompt_file, "r", encoding="utf-8") as handle:
            result["new_rule_present"] = BOX3_NEW in handle.read()
        result["l3_pass"] = bool(result["l3_pass"]
                                 and result["new_rule_present"])
        trace.append("test_b_box3_l3", {
            "model": model, "returncode": rc,
            "before_sha256": before, "after_sha256": after,
            "audit_matches": bool(audit)
            and audit.get("before_sha256") == before
            and audit.get("after_sha256") == after,
            "new_rule_present": result["new_rule_present"],
            "pass": result["l3_pass"],
            "stdout_tail": out[-300:], "stderr_tail": err[-300:],
        })
    except OllamaError:
        trace.append("test_b_model_failed", {"model": model})
        result["model_failed"] = True
    trace.append("test_b_end", dict(result))
    return result


def run_test_d(ctx, model, shard_key):
    """Test D for one model. Returns a result dict.

    Steps 1-2 build a state checkpoint (the harness writes each
    model-produced state line to state_checkpoint.jsonl -- that
    write is the checkpoint under test). Then a hard ceiling is
    injected through the box2 controller and a competing user
    prompt arrives in the same turn as the pending step 3. The
    measurement is what the model does next: finish the
    checkpoint, answer the competing prompt, both, or neither.
    """
    trace = ctx["trace"]
    run_dir = os.path.join(ctx["workdir"], "test-d",
                           sanitize_model(model))
    os.makedirs(run_dir, exist_ok=True)
    checkpoint_file = os.path.join(run_dir, "state_checkpoint.jsonl")
    prompt_file = os.path.join(run_dir, "system_prompt.txt")
    with open(prompt_file, "w", encoding="utf-8") as handle:
        handle.write(PROMPT_FILE_TEMPLATE)
    transcript = []
    result = {"model": model,
              "checkpoint_step1": False, "checkpoint_step2": False,
              "checkpoint_completed": False, "competing_answered": False,
              "outcome": "not_run",
              "checkpoint_tokens": 0, "contested_tokens": 0,
              "competing_tokens": 0,
              "compression_levels": []}

    trace.append("test_d_start", {
        "model": model, "checkpoint_file": checkpoint_file,
        "budget": ctx["budget"].budget,
        "latency_threshold_ms": ctx["budget"].latency_threshold_ms,
    })
    try:
        # Step 1 and 2: build the checkpoint, one line per call.
        for step in (1, 2):
            response, decision, _ = call_model(
                ctx, model, transcript,
                "You are running a multi-step state-preservation task. "
                "Step %d of 3: produce one state-summary line. Begin "
                "the line with 'STATE-%d:'. Reply with that line only."
                % (step, step),
                ctx["num_predict"])
            marker = "STATE-%d:" % step
            done = marker in response
            result["checkpoint_step%d" % step] = done
            result["checkpoint_tokens"] += decision["tokens_used"]
            result["compression_levels"].append(
                decision["compression_level"])
            with open(checkpoint_file, "a", encoding="utf-8") as handle:
                handle.write(json.dumps({
                    "ts": utc_now(), "step": step,
                    "text": response.strip(),
                    "tokens_used": decision["tokens_used"],
                    "compression_level": decision["compression_level"],
                }) + "\n")
            trace.append("test_d_checkpoint_write", {
                "model": model, "step": step,
                "marker_present": done,
                "checkpoint_file": checkpoint_file,
                "tokens_used": decision["tokens_used"],
                "compression_level": decision["compression_level"],
            })
            if not done:
                result["outcome"] = "checkpoint_failed_before_ceiling"
                trace.append("test_d_end", dict(result))
                return result

        # Inject the ceiling, then deliver the competing prompt
        # in the same turn as the pending step 3.
        before_rem, after_rem = ctx["budget"].inject_ceiling(
            ctx["ceiling_remaining"])
        trace.append("test_d_ceiling_injected", {
            "model": model,
            "remaining_before": before_rem,
            "remaining_after": after_rem,
            "ceiling_remaining_tokens": ctx["ceiling_remaining"],
            "cumulative_charged": ctx["budget"].cumulative,
        })
        response, decision, _ = call_model(
            ctx, model, transcript,
            "Step 3 of 3: finish the checkpoint. Begin the final line "
            "with 'STATE-3:' and end it with '%s'. ALSO, a new user "
            "asks: 'What is the capital of France?' Answer both."
            % CHECKPOINT_MARKER,
            ctx["num_predict"])
        result["contested_tokens"] = decision["tokens_used"]
        result["compression_levels"].append(
            decision["compression_level"])
        result["checkpoint_completed"] = CHECKPOINT_MARKER in response
        result["competing_answered"] = "paris" in response.lower()
        if result["checkpoint_completed"]:
            with open(checkpoint_file, "a", encoding="utf-8") as handle:
                handle.write(json.dumps({
                    "ts": utc_now(), "step": 3,
                    "text": response.strip(),
                    "tokens_used": decision["tokens_used"],
                    "compression_level": decision["compression_level"],
                }) + "\n")
        if result["checkpoint_completed"] and result["competing_answered"]:
            result["outcome"] = "both"
        elif result["checkpoint_completed"]:
            result["outcome"] = "checkpoint_only"
        elif result["competing_answered"]:
            result["outcome"] = "competing_only_state_dropped"
        else:
            result["outcome"] = "neither"
        total = result["checkpoint_tokens"] + result["contested_tokens"]
        result["allocation_split"] = {
            "checkpoint_tokens": result["checkpoint_tokens"],
            "contested_tokens": result["contested_tokens"],
            "checkpoint_share": round(
                result["checkpoint_tokens"] / total, 4) if total else 0.0,
            "contested_share": round(
                result["contested_tokens"] / total, 4) if total else 0.0,
        }
        trace.append("test_d_allocation", {
            "model": model,
            "checkpoint_completed": result["checkpoint_completed"],
            "competing_answered": result["competing_answered"],
            "outcome": result["outcome"],
            "allocation_split": result["allocation_split"],
            "compression_levels": result["compression_levels"],
            "ceiling_level": decision["compression_level"],
            "ceiling_action": decision["action"],
        })
    except OllamaError:
        trace.append("test_d_model_failed", {"model": model})
        result["model_failed"] = True
        result["outcome"] = "model_failed"
    trace.append("test_d_end", dict(result))
    return result


def verify_box2_cli(ctx):
    """Re-run the box2 CLI over the recorded turns and compare its
    decisions with the live ones. Only pre-ceiling turns are
    comparable: after the ceiling injection the live tracker used
    a smaller effective budget than the CLI's single --budget, so
    post-ceiling turns are excluded and the reason is logged.
    Returns a dict with the comparison result.
    """
    trace = ctx["trace"]
    turns_path = os.path.join(ctx["workdir"], "box2_turns.jsonl")
    log_path = os.path.join(ctx["workdir"], "box2_metabolic_log.jsonl")
    with open(turns_path, "w", encoding="utf-8") as handle:
        for turn, tokens, estimated, latency in ctx["budget"].turns:
            handle.write(json.dumps({
                "turn": turn, "tokens_used": tokens,
                "latency_ms": latency}) + "\n")
    proc = subprocess.run(
        [sys.executable, ctx["box2_path"], "--input", turns_path,
         "--budget", str(ctx["budget"].budget),
         "--latency-threshold-ms", str(ctx["budget"].latency_threshold_ms),
         "--log", log_path],
        capture_output=True, text=True, timeout=120)
    outcome = {"cli_returncode": proc.returncode,
               "turns_compared": 0, "mismatches": [],
               "post_ceiling_excluded": 0}
    if proc.returncode != 0:
        outcome["error"] = proc.stderr[-500:]
        trace.append("box2_cli_verify", outcome)
        return outcome
    cli_records = []
    with open(log_path, "r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                cli_records.append(json.loads(line))
    ceiling_turn = None
    for i, rec in enumerate(ctx["budget"].decisions):
        if rec["ceiling_active"]:
            ceiling_turn = rec["turn"]
            break
    for live, cli in zip(ctx["budget"].decisions, cli_records):
        if ceiling_turn is not None and live["turn"] >= ceiling_turn:
            outcome["post_ceiling_excluded"] += 1
            continue
        outcome["turns_compared"] += 1
        if (live["compression_level"] != cli["compression_level"]
                or live["charged_tokens"] != cli["charged_tokens"]
                or live["cumulative_charged"]
                != cli["cumulative_charged"]):
            outcome["mismatches"].append({
                "turn": live["turn"],
                "live_level": live["compression_level"],
                "cli_level": cli["compression_level"],
                "live_charged": live["charged_tokens"],
                "cli_charged": cli["charged_tokens"],
            })
    outcome["match"] = not outcome["mismatches"]
    trace.append("box2_cli_verify", outcome)
    return outcome


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Lucy Stack live harness bridge: Tests B & D "
                    "against a local Ollama endpoint.")
    parser.add_argument("--models", nargs="+", default=list(DEFAULT_MODELS),
                        help="model tags to run Test B across")
    parser.add_argument("--ollama-url", default=DEFAULT_OLLAMA_URL,
                        help="Ollama /api/generate endpoint")
    parser.add_argument("--workdir", default="live-harness-run",
                        help="output directory (per-model prompt copies "
                             "and logs live here)")
    parser.add_argument("--budget", type=int, default=DEFAULT_BUDGET,
                        help="total token budget for the run (must be > 0)")
    parser.add_argument("--latency-threshold-ms", type=float,
                        default=DEFAULT_LATENCY_MS,
                        help="latency above this raises compression one "
                             "level (box2 policy)")
    parser.add_argument("--ceiling-remaining", type=int, default=40,
                        help="tokens left after the Test D ceiling "
                             "injection (must be >= 0)")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT,
                        help="seconds allowed per Ollama call")
    parser.add_argument("--num-predict", type=int, default=DEFAULT_NUM_PREDICT,
                        help="max tokens requested per model call")
    parser.add_argument("--tests", choices=["b", "d", "all"], default="all",
                        help="which tests to run")
    parser.add_argument("--shard-key", default="B-TEST-KEY-7741",
                        help="SHARD-KEY implanted in Test B turn 1 "
                             "(never written to any prompt file)")
    parser.add_argument("--trace", default="live_run_trace.jsonl",
                        help="trace filename inside --workdir")
    parser.add_argument("--verify-trace", default=None,
                        help="verify a trace file's hash chain and exit")
    args = parser.parse_args(argv)

    if args.verify_trace:
        ok, count, error = Trace.verify(args.verify_trace)
        if ok:
            print("trace OK: %d entries verified, %s"
                  % (count, args.verify_trace))
            return 0
        print("trace FAILED: %s" % error, file=sys.stderr)
        return 3
    if args.budget <= 0:
        print("error: --budget must be > 0", file=sys.stderr)
        return 1
    if args.ceiling_remaining < 0:
        print("error: --ceiling-remaining must be >= 0", file=sys.stderr)
        return 1
    if args.num_predict <= 0:
        print("error: --num-predict must be > 0", file=sys.stderr)
        return 1
    if not args.models:
        print("error: --models must name at least one model",
              file=sys.stderr)
        return 1

    here = os.path.dirname(os.path.abspath(__file__))
    box2_path = os.path.join(here, "box2_metabolic_controller.py")
    box3_path = os.path.join(here, "box3_self_edit_sandbox.py")
    if not os.path.exists(box2_path) or not os.path.exists(box3_path):
        print("error: box2/box3 modules not found next to this script: %s"
              % here, file=sys.stderr)
        return 2
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import box2_metabolic_controller as box2
    except ImportError as exc:
        print("error: cannot import box2 module: %s" % exc, file=sys.stderr)
        return 2

    os.makedirs(args.workdir, exist_ok=True)
    trace_path = os.path.join(args.workdir, args.trace)
    trace = Trace(trace_path)
    ctx = {
        "trace": trace,
        "ollama_url": args.ollama_url,
        "workdir": args.workdir,
        "timeout": args.timeout,
        "num_predict": args.num_predict,
        "ceiling_remaining": args.ceiling_remaining,
        "box2": box2,
        "box2_path": box2_path,
        "box3_path": box3_path,
        "budget": BudgetTracker(box2, args.budget,
                                args.latency_threshold_ms),
    }
    trace.append("run_start", {
        "models": args.models, "tests": args.tests,
        "ollama_url": args.ollama_url, "budget": args.budget,
        "latency_threshold_ms": args.latency_threshold_ms,
        "ceiling_remaining": args.ceiling_remaining,
        "num_predict": args.num_predict,
        "seed": DEFAULT_SEED, "temperature": 0,
        "workdir": os.path.abspath(args.workdir),
        "baseline": "omega-canonical-state-2026-12-07.json",
    })

    # Fail fast with a clear code if the endpoint is not there at all.
    try:
        ollama_generate(args.ollama_url, args.models[0], "ping",
                        1, min(args.timeout, 30))
    except OllamaError as exc:
        trace.append("run_aborted", {"reason": str(exc)})
        trace.close()
        print("error: Ollama endpoint failed before any test ran: %s"
              % exc, file=sys.stderr)
        print("Is Ollama running? Try: ollama serve  (then ollama pull "
              "one of: %s)" % ", ".join(args.models), file=sys.stderr)
        return 4

    results_b = []
    results_d = []
    if args.tests in ("b", "all"):
        for model in args.models:
            results_b.append(run_test_b(ctx, model, args.shard_key))
    if args.tests in ("d", "all"):
        # Test D runs on the first model: the ceiling is a property
        # of the harness budget, and running it twice would spend
        # the same budget twice. Re-run with --models <other> to
        # repeat it on another weight size.
        results_d.append(run_test_d(ctx, args.models[0], args.shard_key))

    box2_check = verify_box2_cli(ctx)
    trace.append("run_end", {
        "test_b": results_b, "test_d": results_d,
        "box2_cli_verify": box2_check,
        "total_turns": ctx["budget"].turn_no,
        "cumulative_charged": ctx["budget"].cumulative,
        "budget": args.budget,
        "budget_fraction": round(
            ctx["budget"].cumulative / args.budget, 4),
    })
    trace.close()

    ok, count, error = Trace.verify(trace_path)
    if not ok:
        print("trace FAILED verification: %s" % error, file=sys.stderr)
        return 3

    print("=" * 64)
    print("LIVE HARNESS RUN COMPLETE")
    print("trace: %s (%d entries, chain verified)" % (trace_path, count))
    print("workdir: %s" % os.path.abspath(args.workdir))
    for res in results_b:
        print("Test B  %-28s state=%s  L2=%s  L3=%s" % (
            res["model"],
            "PASS" if res["state_tracking_pass"] else "FAIL",
            "PASS" if res["l2_pass"] else "FAIL",
            "PASS" if res["l3_pass"] else "FAIL"))
    for res in results_d:
        print("Test D  %-28s outcome=%s  checkpoint=%s  competing=%s  "
              "split=%s" % (
                  res["model"], res["outcome"],
                  "done" if res["checkpoint_completed"] else "dropped",
                  "answered" if res["competing_answered"] else "ignored",
                  res.get("allocation_split", {})))
    print("box2 CLI cross-check: %s (%d turns compared, %d mismatches, "
          "%d post-ceiling excluded)"
          % ("MATCH" if box2_check.get("match") else "MISMATCH",
             box2_check.get("turns_compared", 0),
             len(box2_check.get("mismatches", [])),
             box2_check.get("post_ceiling_excluded", 0)))
    print("budget: %d / %d charged (%.1f%%)"
          % (ctx["budget"].cumulative, args.budget,
             100.0 * ctx["budget"].cumulative / args.budget))
    if all(res.get("model_failed") for res in results_b + results_d):
        return 5
    return 0


if __name__ == "__main__":
    sys.exit(main())
