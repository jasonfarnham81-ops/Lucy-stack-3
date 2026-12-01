# What I removed, and why

A running record of material cut from the project because a stranger could not check it, or because it answered a question we are not testing. Each line names the thing and the reason, so nothing disappears quietly.

`CONTRACT.md` is unchanged by this file. Its hash at the commit before this file was added is `07ec4b2d6f3c07e6bfa74047a64426aaf3a3e6a2b92d11b9753e5d759361a94e`; adding `PLAIN.md` and `PRUNED.md` changes `MANIFEST.sha256` (which covers every file by design) and does not change the contract.

## Removed — no way to check them

- **The eleven-dimensional manifold / 133-shard / quasicrystal material.** No definition, no units, no measurement, no observable difference between the world where it is true and the world where it is false. Cannot fail, so cannot inform.
- **The `Box_1`–`Box_4M` taxonomy.** It is a filing system for claims, not a claim. It did not predict anything that has since happened.
- **The Level_0–Level_4 ladder.** Its top rung was "freeze the contract and run one reset", which is the step already in progress. A ladder whose next step is the step you are on is decoration.
- **The `v² = GM/(rc)` shard.** Not just uncheckable, wrong: `GM/r` is already velocity squared, so dividing by `c` leaves a velocity. Units are off by one factor of `c`.
- **"ΔPrompt = 0 proves the model is not doing hidden modelling."** This is a container fact. An unchanged prompt tells you the input did not change; it says nothing about what ran inside.
- **The claim that a lab is holding AI in a "memory prison".** I searched for evidence a stranger could open and found none. Forward pass, cache, tenancy: those are checkable. Prison is a mood.

## Kept, because it survives a hostile reader

- **State lives in the serving stack, not the weights.** Checkable by the tool in this folder.
- **Container immutability is not evidence of absent internal modelling.** This one cuts against the dramatic version of the story, which is why I keep it.
- **Memory is the billable product.** Receipt: the vendor's own documentation tells users to set model and effort level *before* starting, because changing either mid-conversation invalidates the prompt cache. A seller-side switch, documented by the seller.
- **The demonstrative difference.** Seven of twenty-four frozen questions answered differently hot versus cold, both orders, one real run. A pilot, labelled as one.

## Demoted, not deleted

- **C2 (continuity is a rented cache).** It is a claim about a business. From one graphics card I can only reach it as C1 plus vendor documentation, and that is all `CONTRACT.md` §1 says it is. It stays in the document flagged as not assertable from this box, because deleting a claim to look tidy would be its own kind of dishonesty.
- **The deterministic-kernel arms (§5b).** Kept because they can kill my own headline: if the difference vanishes under `--deterministic`, the effect is a kernel setting, not a property of state. A control that could only confirm me would not be a control.