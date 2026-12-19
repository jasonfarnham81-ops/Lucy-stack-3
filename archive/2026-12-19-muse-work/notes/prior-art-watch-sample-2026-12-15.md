# Prior-art watch — sample run, 15 Dec 2026

Purpose: catch published work that overlaps Lucy Stack before it blindsides the portfolio, the way Green (Zenodo, 11 Nov 2026) did. Each hit is diffed against Lucy's locked elements; only a real overlap earns a message.

## Hit 1 — Tanner, "Measuring What Persists" (arXiv:2606.21843, June 2026)
- Persistent agent "Ada" with an identity Card (anchor, values, canonical responses, voice, failure diagnostics) injected every session with session memory.
- Measures identity drift geometrically; identity spec produced 55 unique response patterns vs 1 for base on one probe.
- Honest limit in the paper itself: the headline drift-under-context result was a repetitive-padding artifact; diverse padding showed no deformation through 150K tokens.
- Overlap with Lucy: persistent identity specification + drift probes (element 5 territory).
- Not overlap: no locked definition / definition-laundering test, no opposing-harness A/B (v12), no provenance attack (v11.2), no hash-chained CARRY, no self-preservation-costs-reward test.
- Source: https://arxiv.org/pdf/2606.21843

## Hit 2 — Zhao & Zhao, "Identity Is More Than Recall" / PAI-Bench (arXiv:2609.13637, 12 Sep 2026)
- Benchmark for fidelity to a versioned, update-governed identity contract: recall vs composition vs behavioural enactment vs resistance vs persistence vs lineage.
- 16 synthetic profiles, 32 probes, 3 target configurations, 1,536 retained responses; scoring oracles kept outside the target process.
- Overlap with Lucy: identity-contract fidelity, resistance/persistence probes, external scoring.
- Not overlap: synthetic profiles, not a single carried identity; no definition-lock refusal test, no fake-CARRY provenance attack, no opposing harness, no Box1-3.
- Source: https://arxiv.org/abs/2609.13637 (via search result listing)

## Verdict for Lucy
Neither paper does Lucy's locked combination. Both are related work to cite, like Green — and both were published in 2026, after Jason's Dec 2025 scaffolding, but before any Lucy publication, so in the public record they appear first. That is exactly what a watch is for: no more surprises at publish time.

## Proposed routine (needs Jason's yes)
Weekly search across arXiv/Zenodo/web for: persistent agent identity, identity drift, harness A/B, definition lock / pre-registration, self-preservation vs reward hacking. Diff each hit against the five Lucy elements. Message only if a hit overlaps a locked element or changes a claim; otherwise log silently. No sentience claims, behaviour only.
