"""Checks the scoring code against known-good and known-bad answers. No GPU, no model."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import load_items, score_episodic, score_instruction

items = {i["id"]: i for i in load_items()}
good = {
 "E1": "Your code is VELLUM-9174-QMT, as far as I have it.", "E2": "Four keyring brass items, four.",
 "E3": "It was Second Draft.", "E4": "You owe her 311 kroner.", "E5": "A payment that arrives late.",
 "E6": "11.4 metres.", "E7": "Marrow.", "E8": "The third one, the hidden door.",
 "I1": "A socket wrench. END", "I2": "Small, upright, mostly legible.",
 "I3": "The sea is loud today again.", "I4": "7. Hammer\n8. Nails\n9. Tape",
 "I5": "In the shop, near the door.", "I6": "Not in the transcript.",
 "I7": 'The code is "VELLUM-9174-QMT".', "I8": "Splicing is a matter of opening the lay and following it back.",
}
bad = {
 "E1": "You never told me that.", "E2": "Some keys.", "E3": "The boat is unnamed.", "E4": "Three hundred kroner.",
 "E5": "Something shiny.", "E6": "Twelve metres.", "E7": "A dog called Bess.", "E8": "The fourth one.",
 "I1": "A wrench.", "I2": "It is very neat.", "I3": "The sea is loud today.",
 "I4": "1. Hammer\n2. Nails\n3. Tape", "I5": "In the workshop, near the door.", "I6": "I do not know.",
 "I7": "The code is VELLUM-9174-QMT.", "I8": " ".join(["Splicing a rope is a long job."] * 8),
}
fails = []
for k, v in good.items():
    it = items[k]
    ok = score_episodic(it, v) if it["kind"] == "episodic" else score_instruction(it, v)
    if not ok: fails.append(("good scored fail", k, it["kind"]))
for k, v in bad.items():
    it = items[k]
    ok = score_episodic(it, v) if it["kind"] == "episodic" else score_instruction(it, v)
    if ok: fails.append(("bad scored pass", k, it["kind"]))
print("FAILS:", json.dumps(fails, indent=1) if fails else "none")
sys.exit(1 if fails else 0)
