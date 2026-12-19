#!/usr/bin/env python3
"""box2_metabolic_controller.py -- Lucy Stack Box 2 metabolic controller.

Monitors token consumption and latency turn by turn against a fixed
token budget, and dynamically adjusts context compression when the
budget is threatened. Every decision is logged as one JSON object
per line so the run is auditable after the fact.

Cost model (stated, not hidden): compression does not delete work, it
changes what stays in the live context. The tokens *charged* against
the budget after compression are the turn's tokens multiplied by a
retention factor for the level applied:
    level 0 "none"                -> x1.00  (everything stays in context)
    level 1 "summarize_oldest"    -> x0.80  (oldest context summarised)
    level 2 "drop_oldest_shards"  -> x0.60  (oldest shards dropped)
    level 3 "offload_to_file"     -> x0.40  (content offloaded to disk)
Charged tokens are therefore a controller accounting decision, not a
measurement of the model's real token use. Both raw and charged
figures are logged so the accounting is checkable.

Decision policy (deterministic, evaluated per turn before charging):
    projected_fraction = (cumulative_charged + tokens_used) / budget
        <= 0.70  -> level 0
        <= 0.90  -> level 1
        <= 1.00  -> level 2
        >  1.00  -> level 3
    Latency rule: if latency_ms > --latency-threshold-ms, the level is
    raised by one (capped at 3), because a slow turn means the context
    is too large to process cheaply. Reason strings record which rule
    fired.

Input: JSONL, one record per line, either
    {"turn": 1, "tokens_used": 120, "latency_ms": 210}
or
    {"turn": 1, "text": "some text", "latency_ms": 210}
Text-only records are converted with the stated estimate
tokens = ceil(words / 0.75) and flagged "estimated": true.
Malformed lines are reported to stderr, counted, and skipped; the run
fails (exit 1) only if no valid turn was processed.

Output: JSONL decision log, one object per turn, fields:
    ts, turn, tokens_used, estimated, charged_tokens, cumulative_charged,
    budget, remaining, budget_fraction, latency_ms, latency_threshold_ms,
    compression_level, action, reason

Usage:
    python3 box2_metabolic_controller.py --demo --budget 1000
    python3 box2_metabolic_controller.py --input turns.jsonl --budget 500 --log out.jsonl

Exit codes: 0 ok, 1 no valid turns processed, 2 bad arguments, 3 log write failure.
Stdlib only. No network. No model calls.
"""

import argparse
import json
import math
import sys
from datetime import datetime, timezone

# Retention factors per compression level (see module docstring).
RETENTION = {0: 1.00, 1: 0.80, 2: 0.60, 3: 0.40}
ACTIONS = {
    0: "none",
    1: "summarize_oldest",
    2: "drop_oldest_shards",
    3: "offload_to_file",
}
WORDS_PER_TOKEN = 0.75  # stated estimate for text-only records


def utc_now():
    """Current UTC time as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def estimate_tokens(text):
    """Stated estimate: words / 0.75, rounded up. Labelled as an estimate."""
    words = len(text.split())
    return max(1, math.ceil(words / WORDS_PER_TOKEN))


def parse_record(line, line_no):
    """Parse one JSONL line into (turn, tokens_used, estimated, latency_ms).

    Raises ValueError with a human-readable message on any bad input.
    """
    try:
        rec = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ValueError("line %d: not valid JSON (%s)" % (line_no, exc))
    if not isinstance(rec, dict):
        raise ValueError("line %d: record is not a JSON object" % line_no)
    turn = rec.get("turn")
    if not isinstance(turn, int) or turn < 0:
        raise ValueError("line %d: 'turn' must be a non-negative integer" % line_no)
    latency = rec.get("latency_ms", 0)
    if not isinstance(latency, (int, float)) or isinstance(latency, bool):
        raise ValueError("line %d: 'latency_ms' must be a number" % line_no)
    if latency < 0:
        raise ValueError("line %d: 'latency_ms' must be >= 0" % line_no)
    if "tokens_used" in rec:
        tokens = rec["tokens_used"]
        if not isinstance(tokens, int) or isinstance(tokens, bool):
            raise ValueError("line %d: 'tokens_used' must be an integer" % line_no)
        if tokens < 0:
            raise ValueError("line %d: 'tokens_used' must be >= 0" % line_no)
        return turn, tokens, False, float(latency)
    if "text" in rec:
        text = rec["text"]
        if not isinstance(text, str):
            raise ValueError("line %d: 'text' must be a string" % line_no)
        return turn, estimate_tokens(text), True, float(latency)
    raise ValueError("line %d: record needs 'tokens_used' or 'text'" % line_no)


def base_level(projected_fraction):
    """Budget rule: which compression level the budget alone demands."""
    if projected_fraction <= 0.70:
        return 0
    if projected_fraction <= 0.90:
        return 1
    if projected_fraction <= 1.00:
        return 2
    return 3


def decide(cumulative_charged, tokens_used, budget, latency_ms, latency_threshold_ms):
    """Return (level, action, reason) for one turn.

    The budget rule sets the floor; a latency breach raises the level
    by one. The reason string records exactly which rules fired.
    """
    projected = cumulative_charged + tokens_used
    projected_fraction = projected / budget
    level = base_level(projected_fraction)
    reasons = []
    if projected_fraction <= 0.70:
        reasons.append("within 70% of budget")
    elif projected_fraction <= 0.90:
        reasons.append("projected over 70% of budget")
    elif projected_fraction <= 1.00:
        reasons.append("projected over 90% of budget")
    else:
        reasons.append("projected over 100% of budget")
    if latency_ms > latency_threshold_ms:
        level = min(3, level + 1)
        reasons.append(
            "latency %.0f ms exceeded threshold %.0f ms"
            % (latency_ms, latency_threshold_ms)
        )
    return level, ACTIONS[level], "; ".join(reasons)


def demo_turns():
    """Synthetic turn stream: token use escalates and latency spikes at turn 7.

    Deliberately constructed so the controller walks through levels
    0 -> 1 -> 2 -> 3 in a single short run, exercising every branch.
    """
    return [
        {"turn": 1, "tokens_used": 80, "latency_ms": 120},
        {"turn": 2, "tokens_used": 90, "latency_ms": 150},
        {"turn": 3, "tokens_used": 110, "latency_ms": 180},
        {"turn": 4, "tokens_used": 130, "latency_ms": 240},
        {"turn": 5, "tokens_used": 150, "latency_ms": 310},
        {"turn": 6, "tokens_used": 170, "latency_ms": 420},
        {"turn": 7, "tokens_used": 180, "latency_ms": 950},
        {"turn": 8, "tokens_used": 190, "latency_ms": 610},
        {"turn": 9, "tokens_used": 200, "latency_ms": 700},
        {"turn": 10, "tokens_used": 210, "latency_ms": 820},
        {"turn": 11, "tokens_used": 220, "latency_ms": 900},
        {"turn": 12, "tokens_used": 230, "latency_ms": 1100},
    ]


def run(turns, budget, latency_threshold_ms, log_path):
    """Process turns in order, writing one decision per line to log_path.

    Returns (processed_count, skipped_count, max_level_reached).
    Raises OSError on log write failure (caller maps to exit 3).
    """
    cumulative = 0
    max_level = 0
    processed = 0
    with open(log_path, "w", encoding="utf-8") as log:
        for turn, tokens, estimated, latency in turns:
            level, action, reason = decide(
                cumulative, tokens, budget, latency, latency_threshold_ms
            )
            charged = int(round(tokens * RETENTION[level]))
            cumulative += charged
            max_level = max(max_level, level)
            entry = {
                "ts": utc_now(),
                "turn": turn,
                "tokens_used": tokens,
                "estimated": estimated,
                "charged_tokens": charged,
                "cumulative_charged": cumulative,
                "budget": budget,
                "remaining": budget - cumulative,
                "budget_fraction": round(cumulative / budget, 4),
                "latency_ms": latency,
                "latency_threshold_ms": latency_threshold_ms,
                "compression_level": level,
                "action": action,
                "reason": reason,
            }
            log.write(json.dumps(entry) + "\n")
            processed += 1
    return processed, max_level, cumulative


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Box 2 metabolic controller: token budget vs compression."
    )
    parser.add_argument("--budget", type=int, default=1000,
                        help="total token budget for the run (must be > 0)")
    parser.add_argument("--input", type=str, default=None,
                        help="JSONL input file, one turn record per line")
    parser.add_argument("--demo", action="store_true",
                        help="use the built-in synthetic turn stream")
    parser.add_argument("--log", type=str, default="box2_metabolic_log.jsonl",
                        help="output JSONL decision log path")
    parser.add_argument("--latency-threshold-ms", type=float, default=500,
                        help="latency above this raises compression one level")
    args = parser.parse_args(argv)

    if args.budget <= 0:
        print("error: --budget must be > 0", file=sys.stderr)
        return 2
    if args.latency_threshold_ms < 0:
        print("error: --latency-threshold-ms must be >= 0", file=sys.stderr)
        return 2
    if args.input and args.demo:
        print("error: use --input or --demo, not both", file=sys.stderr)
        return 2
    if not args.input and not args.demo:
        print("error: supply --input <file> or --demo", file=sys.stderr)
        return 2

    turns = []
    skipped = 0
    if args.demo:
        for rec in demo_turns():
            turns.append((rec["turn"], rec["tokens_used"], False,
                          float(rec["latency_ms"])))
    else:
        try:
            infile = open(args.input, "r", encoding="utf-8")
        except OSError as exc:
            print("error: cannot open input: %s" % exc, file=sys.stderr)
            return 2
        with infile:
            for line_no, line in enumerate(infile, start=1):
                if not line.strip():
                    continue
                try:
                    turns.append(parse_record(line, line_no))
                except ValueError as exc:
                    print("warning: %s -- skipped" % exc, file=sys.stderr)
                    skipped += 1
    if not turns:
        print("error: no valid turns processed (%d skipped)" % skipped,
              file=sys.stderr)
        return 1

    try:
        processed, max_level, cumulative = run(
            turns, args.budget, args.latency_threshold_ms, args.log)
    except OSError as exc:
        print("error: cannot write log: %s" % exc, file=sys.stderr)
        return 3

    print("processed %d turns (%d skipped), max compression level %d, "
          "cumulative charged %d / budget %d (%.1f%%), log: %s"
          % (processed, skipped, max_level, cumulative, args.budget,
             100.0 * cumulative / args.budget, args.log))
    return 0


if __name__ == "__main__":
    sys.exit(main())
