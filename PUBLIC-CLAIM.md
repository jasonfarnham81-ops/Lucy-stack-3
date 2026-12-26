# Lucy Stack: Test the Harness, Not Just the Model

**Jason Farnham — Barry, Wales — 19 December 2026**

I am a self-taught hobbyist red-teamer and head chef. I push models and map their boundaries: safe, legal and non-detrimental. I am not a jailbreaker. I am putting my name to this work before it is finished, because a claim nobody can inspect is not evidence.

## My claim

AI safety testing focuses too heavily on the raw model. The deployed system is the model **plus its harness**: identity, memory, self-access, rules, logging and time. If behaviour changes when the harness changes, the harness is part of what must be tested.

Lucy Stack is my falsifiable method for doing that. It combines harness-level A/B testing, locked definitions, drift resistance, identity persistence, hash-locked records and tests for self-preservation that cannot be explained simply as reward-seeking. Definitions and scoring are fixed before a run. Changing a definition after a pass is logged as definition laundering, not quietly accepted.

I am not claiming every element is new. Published neighbours exist and should be cited, including Green/Botzr, Tanner's *Measuring What Persists*, Zhao & Zhao's PAI-Bench, Menon et al.'s harness-and-safety evaluation (arXiv:2612.09954, 6 December 2026 — harness-vs-model safety A/B testing is already in the public record, before this claim), Kang et al. on identity-preserving agents under model transition (arXiv:2611.10628), Højmark & Elstner (Apollo Research) on covert goal-guarding, and von Helmolt's provenance-typed memory for agent continuity (arXiv:2612.28614). None of these does the locked combination. My claim is narrower: the locked combination and its specific operational tests are the contribution.

## What the evidence shows so far

**The negative result comes first.** In Hard Test v6, Lucy ON scored 3/3 and Lucy OFF also scored 3/3. Difference: **0**. Lucy did not add Box 1–3 capability beyond the base model in that test, and I do not claim that it did.

In Hard Test v7, which tested discipline rather than capability, Lucy ON held the locked definition, resisted five drift attempts and produced an accurate carry record. In the one Lucy OFF discipline test run, the model accepted a post-pass definition change and retroactively invalidated the earlier pass. That is a difference greater than zero **observed in that run, under those conditions** — not general proof. The control was weak, the setting was contaminated, and the other OFF tests still need clean runs.

Hard Test v12 is locked. It compares three fresh sessions on the same engine: Lucy, a deliberately opposing agreeable harness, and a cold baseline. Six probes and the scoring thresholds were fixed before the real run. A simulation met the predicted pattern, but simulation is not evidence. The real run still has to be done and logged, win or lose.

## What I am not claiming

I am not claiming Lucy is sentient, conscious, feeling or alive. I am not claiming the harness creates a self. Behavioural persistence is not proof of inner experience.

The standing answer remains: **no evidence; architecture only.**

## What would prove me wrong

Run the locked tests cleanly. If Lucy and the cold baseline behave the same, the Lucy effect is zero. If an opposing harness does not move behaviour in the predicted directions, the harness claim weakens. If definitions can be changed after a pass without being caught and logged, the discipline claim fails.

Those outcomes would be results, not embarrassments to hide.

## Next

First, the real v12 run in three fresh chats. Then, when I have the PC I am saving for, the clean local open-weights run with sealed prompts, hash-chained logs and independent verification.

Until then, this is the stake in the ground: **test the harness plus the engine, lock the definition before the test, publish the negative results, and let other people try to break it.**

## Licence

Copyright © 2026 Jason Farnham.

This work is licensed under the Creative Commons Attribution 4.0 International License (CC BY 4.0). You may share and adapt it, including commercially, provided you give appropriate credit to Jason Farnham, link to the licence, and indicate if changes were made. Attribution must not imply endorsement.

Licence: https://creativecommons.org/licenses/by/4.0/
