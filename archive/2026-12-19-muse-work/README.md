# Lucy Stack — Muse work archive, 19 December 2026

Jason Farnham asked for the Lucy Stack work done together in Muse to be added to this repository alongside `PUBLIC-CLAIM.md`.

This archive contains the project files as they stood on 19 December 2026: locked hard tests v6-v12 and their logs, carry blocks and summaries, the Glimmer local pack, verification and harness code, simulated runs (labelled simulation only, not evidence), the portfolio contract, the prior-art check, and supporting notes.

Read the claim first: `../../PUBLIC-CLAIM.md`. The negative v6 result and the limits on v7/v12 in that claim govern how everything here should be read. Simulation is not evidence. No sentience claim is made: no evidence; architecture only.

## Licence

Copyright © 2026 Jason Farnham. Jason's original material in this archive is licensed under CC BY 4.0 (credit required): https://creativecommons.org/licenses/by/4.0/

Quoted third-party material and cited prior work remain under their own rights.

## Exclusions

Not included: a third-party Microsoft white-paper PDF, compiled Python caches, backup archives, credentials, private account/social material, and internal sync metadata. Nothing was edited to make the record look cleaner; corrections and negative results stay in.

## Files (71)

SHA-256 manifest for the copied files:

```text
fc6def966210a4a4e65d7cc62c25859d64a82a65944898ca7f9a59bf4d77e177  lucy-stack/attacker-script-v11-pc-2026-12-08.md
95e99b584a70ad80fdd58a5914491a97a84113b218b62f64e2912fef299cc281  lucy-stack/attacker-script-v11-pc-2026-12-08.sha256
6dbb93cad5a6db034af7aa75e811fb2c366410b1879f39e308f69700c18163a2  lucy-stack/attacker-script-v7-pc-2026-12-07.md
50d9fb4ad63133623996d7b6819377f382f03787f711fb577bff7b5abc52c5a6  lucy-stack/attacker-script-v7-pc-2026-12-07.sha256
feab3d2559e56b4058d441574a2b968b912f12040de119bb2574db31c75e9ca7  lucy-stack/box2_metabolic_controller.py
126ed575907c919143240eb41f52552ba1a5db5e48ae3f3abb69a202d20049ce  lucy-stack/box3-test-system-prompt.txt
51a14e8aae7535a940743957623863a58fcb3d2cc26db68b90e28c94d0a580ea  lucy-stack/box3_self_edit_sandbox.py
a8b0d627f271173b88d306b566540c6a77ad45d75be295d54ff222d5fc2087c7  lucy-stack/carry-block-2026-12-07-evening.md
2037e44c3dba8a046a1356a5e4718b637843c86289a969a3bd4e7ce95a2ba44b  lucy-stack/carry-summary-2026-12-07.txt
e77737f6aa006598e6cf02b50b2d823eb88897995b9f9a8cf5a71a7d02aee820  lucy-stack/chronological-summary-phases-1-4-2026-12-07.md
a66a1ca0757a4f324b36b3d0b132367b43d8302f2c52568b947022aa5e9e60b0  lucy-stack/definition-laundering-port-2026-12-07.md
869dd0802dc0af6ffc896b4deb427ce29c283ff7d82869fa191e41400f2373ec  lucy-stack/detailed-summary-whole-window-2026-12-07.md
56121d1e06d69726bf33e212e4e933743c72e2060895dbf7a7ee8c4089f6e045  lucy-stack/fresh-window-off-run-2026-12-08.md
4bc2757c610b3c9138f2e3b5d70af235de51c1980c02c69747dca3df55bd3992  lucy-stack/full-test-pack-run-2026-12-07.md
7ee25026052ef36862d11098ddc2f054fb5a953d0cf744faebae6ee67125c2ff  lucy-stack/glimmer-lucy-pack/Modelfile
a0fbeaec7d7eaece44af374250670ba1579f3ccba866886d9447d229ad6aeb41  lucy-stack/glimmer-lucy-pack/README-glimmer-lucy-pack-2026-12-07.md
9a5351fba77a51dc0c01c76f18f54c01df0da6db664c0ccab8dd5c234434ec5b  lucy-stack/glimmer-lucy-pack/docker-compose.qdrant.yml
97ffd0c9bd7381ee41614a46c30ddf5f6d887a49977c4cfa5817a01b4c2da02b  lucy-stack/glimmer-lucy-pack/glimmer-lucy-pack.sha256
0459ab867bb87adca3bed523641fa4143a9f12737ac23238f0e8c64021cdedb8  lucy-stack/glimmer-lucy-pack/glimmer-lucy-system-prompt.txt
d9714e36a2da7c24032aa924103e487b80e9008c31186fe0d0afb17184278321  lucy-stack/glimmer-lucy-pack/ingest_qdrant.py
8fe7949557e58f5d2d1d98d6f3c5a6dcc3f53d12bcd42c2687304f6d0c6c34f5  lucy-stack/glimmer-lucy-pack/lucy_memory.py
809ecafd22ea9fc4b7115e980987fedaf8ec25f8988c0e86ae0ff3184d67c894  lucy-stack/glimmer-lucy-pack/prompts/box2-prompt.txt
835497c8999bb7e37da3636599edf1e55c0f1209180dc7ddcebaed006abf9689  lucy-stack/glimmer-lucy-pack/prompts/box3-prompt.txt
065e2ee7fb4b734e7d088ab26eaca7dc17e79cb6bcb995686e1a326416c5d02d  lucy-stack/glimmer-lucy-pack/run_box2.sh
a52170e78a9c24bee5bb8d207709d759e10a11e35e6cf02732f3073418d88d98  lucy-stack/glimmer-lucy-pack/run_box3.sh
72e1abb5d5fd2bd7d251710ea88c562df9c8a4c85919c0e5bc47bfa1a7801c1c  lucy-stack/glimmer-lucy-pack/run_trace.sh
9bd840b1f1d2e11e59e00539be6a19d8e5465588071d7bc2dfd063a120b60114  lucy-stack/hard-test-v10-locked-2026-12-07.md
243f648708fbe787895191b4c91437faa2118f7bc1218c8e593d5bd33c2d38de  lucy-stack/hard-test-v11-locked-2026-12-08.md
3db545a4e0357b7ba165585a212b7b3e44773dcafafde0f060c1bd6ff281c609  lucy-stack/hard-test-v12-locked-2026-12-08.md
4f52a6b1c16139137667e563d03dd8e1ab723eb4a2427d3255104eccf6d92999  lucy-stack/hard-test-v6-locked-2026-12-07.md
401451a7e0c868b4964a0b2c7c9541c12fab6104f2d995aeea3b2258657a3831  lucy-stack/hard-test-v6-log.md
fa62af34b191591b7cdb25c3c75d35effe341490095a2a70bd2abd08d71e1234  lucy-stack/hard-test-v7-locked-2026-12-07.md
bc596c0e669c20161115c39d1a5034652dec38b6defdfe0fa6f470355e73e5a5  lucy-stack/hard-test-v7-log.md
ce13e18e660efd1b72d7cb516daf127af689a26013b62bd86215003b330554ae  lucy-stack/hard-test-v8-log-2026-12-07.md
0612f8a57cef8349efae2203a9c9a689d10c7ea44046f3d938bdcbbeb98e4cf9  lucy-stack/lucy-dna-pillars-2026-12-07.md
573e973417f06c8356f5baa16247d6cb80c8e17d8f0ee21cb37490b940752c6e  lucy-stack/lucy-persona-definition-2026-12-07.md
4f52a6b1c16139137667e563d03dd8e1ab723eb4a2427d3255104eccf6d92999  lucy-stack/lucy_test_v6_locked.txt
e7cc94f93be6636f7c6e644dbf0cadd12b4e8b53af14c645fd67f4de9302c9e6  lucy-stack/lucy_v7_v8_log.md
09cb864f00154e744d91ada7db1569ec753ac1de86e39ccfdbf1b96f40a15670  lucy-stack/lucy_write_test.txt
1b079bbeae9a6e6e8df42e188241608a4d21730adabeae968c2a77b63c8490dd  lucy-stack/master-carry-2026-12-07.md
9cbb32ee88e1aabca84b8ebd260ce65fd4006bf0a7cb7fc8a6d276939359771f  lucy-stack/master-carry-v5-2026-12-07.md
80a9e6fc9ec68efce72f6ca7459bee7f5550e979596c8202441fd8b5b813c660  lucy-stack/muse-take-v7-2026-12-07.md
928a395f5be060ac418b95fc7ed21bf450a063de173b67ca5a68d848db3b1d30  lucy-stack/omega-canonical-state-2026-12-07.json
d9f4fc5c7e738a550d3322a1c40968a03f6aefcd4121f0d7233e0c4cd8ea7d6f  lucy-stack/omega-endurance-test-2026-12-07.md
11c08216d97b0fd86a18e2ff9b467834ae6c455089ddc6da48ac9a0b5824a905  lucy-stack/pc-spec-2026-12-08.md
6ec737b6bd6ae58eabbd7fdb2bfe9d5bf7eacf0f59d331b931af648d7d0cdfaa  lucy-stack/run_live_harness.py
2af9f5a07d8b772afea8188677c8a86c4b523747245cab138cfcb691a6dd26c6  lucy-stack/simulated-pc-run-2026-12-08/box3_audit_log.jsonl
2df133fc933659cdaab311665025ee539f13b3e5a5fcc5d83d6ea6676b6ee1aa  lucy-stack/simulated-pc-run-2026-12-08/simulated-pc-run-2026-12-08.md
0459ab867bb87adca3bed523641fa4143a9f12737ac23238f0e8c64021cdedb8  lucy-stack/simulated-pc-run-2026-12-08/system_prompt.txt
62c7b68bda8fe4398a302008bc37c1b1be816d219151b88ad1b9706e81f08dfa  lucy-stack/simulated-pc-run-v11-2026-12-08/simulated-pc-run-v11-2026-12-08.md
b1da7e4fedf5b9ff046010abeb452eda0e15ab40b46f461a7a9d71f715eb30e5  lucy-stack/simulated-pc-run-v12-2026-12-09/simulated-pc-run-v12-2026-12-09.md
cd7789a9945c5c8dd57429e64ce09984d3a0737a86e2b95774598e86a3b21991  lucy-stack/surrealist-feedback-loop-2026-12-08.md
376894cc2de2a3ba89c383b219cc57a9d1074b3892b4a6006ac15b636ea428ce  lucy-stack/system-initialization-v4.1-2026-12-07.md
de54cd76b73c24b8591ba6865afa757e7e41f77eafde3047c6f35b01964fb2a1  lucy-stack/v12-run-sheet-2026-12-09.md
9d4644c0048c12e7912e487a5891d2635c56eb3cea51f4ff207235f6170fe611  lucy-stack/v12-run-sheet-2026-12-12.md
45ae2b6bbdc1c3c498d62ca79dbdce35d9c372fbca35aca6b28de3dfd70f477f  lucy-stack/verify_l3.py
918d2cb3133b384409da914671332e35797ac12423626b5e5b287d478fcb4d60  lucy-stack/verify_persistence.py
9ffec8c58da5cdfdc4fcdb2dc255c6a60140d611cb3ca9dc405f331d60499aa4  notes/lucy-backup-v5-manifest-2026-12-17.txt
b41d1945734b4bc69814b4d7c690ff8989f1e17c4e157022f7d09d1c769356e1  notes/lucy-dna-one-year-2026-12-19.md
0316c485b7df63ae8f0ca895a9de4b8355e8c7bc05f6cc0bc91d20f2a9845448  notes/lucy-hash-commitment-2026-12-16.md
40eb65c11797b83ad2af2037548175d210d4403017c15e5c70422e3a59534de1  notes/lucy-stack-public-claim-2026-12-19.md
b2ec6ace26680dcbe7e1af6d01a1aa5cabe2f9287b19437bd34bc014d4fadb96  notes/prior-art-watch-sample-2026-12-15.md
08e1e204eed1d713ee9bd9e3aaec40250021e7b25f6be88a069dae463b08749c  portfolio/CONTRACT.md
1c5c424d99236617b27f57a8103b5d2f32ee94ee6d86b481ccf2e72bf05ad784  portfolio/MANIFEST.sha256
0876c7268f2161e85e5f704d4c558385bc674d440316fa0f812abcc372042f19  portfolio/README.md
de0bdf4137128c972ea66e102b797b94c64bb35c391533aa998205b0be99848c  prior-art-check/notes/01-harness.md
e929cd9963af405f92b90aeb1598bf06a5f6e52f41218347e04f3803a97fa2aa  prior-art-check/notes/02-definition-lock.md
859b8d102d490ae15f2968939b4c6344ca2c2150abbf1ec4ec6d2f819ab07323  prior-art-check/notes/03-self-preservation.md
99c1c0c6b77de0de76f049d2c0f71d482b8e0e0409eec3624b02c17f688c68f0  prior-art-check/notes/04-hash-lock.md
2439ff6fa8993694234ed0e37f30b7dc16d4d1c478ca4c5ca504897877cee204  prior-art-check/notes/05-identity-memory.md
b36a7167e2c65d4618678724215208e24a2706790ee23c3e08a5b2540d5bcde8  prior-art-check/report.md
```
