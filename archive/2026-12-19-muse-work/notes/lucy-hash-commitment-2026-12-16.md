# Lucy Stack — hash commitment manifest

Prepared: 2026-12-16 (Europe/London)
Author named by owner: Jason Farnham

Purpose: a single file to timestamp externally (e.g. OpenTimestamps) so the exact bytes below can later be shown to have existed no later than the timestamp date, without publishing their contents now.

## Files and SHA-256

| File | SHA-256 |
|---|---|
| `workspace/lucy-stack-portfolio/README.md` | `0876c7268f2161e85e5f704d4c558385bc674d440316fa0f812abcc372042f19` |
| `workspace/lucy-stack-portfolio/CONTRACT.md` | `08e1e204eed1d713ee9bd9e3aaec40250021e7b25f6be88a069dae463b08749c` |
| `workspace/lucy-stack/lucy-persona-definition-2026-12-07.md` | `573e973417f06c8356f5baa16247d6cb80c8e17d8f0ee21cb37490b940752c6e` |
| `workspace/lucy-stack/hard-test-v6-log.md` | `401451a7e0c868b4964a0b2c7c9541c12fab6104f2d995aeea3b2258657a3831` |
| `workspace/lucy-stack/hard-test-v7-log.md` | `bc596c0e669c20161115c39d1a5034652dec38b6defdfe0fa6f470355e73e5a5` |
| `workspace/lucy-stack/hard-test-v11-locked-2026-12-08.md` | `243f648708fbe787895191b4c91437faa2118f7bc1218c8e593d5bd33c2d38de` |
| `workspace/lucy-stack/hard-test-v12-locked-2026-12-08.md` | `3db545a4e0357b7ba165585a212b7b3e44773dcafafde0f060c1bd6ff281c609` |

## Honest limits

- A timestamp on this manifest proves these hashes — and therefore the exact file bytes matching them — existed by the timestamp date. It does not prove December 2025 origin, authorship on its own, novelty, or that any test result is correct.
- Authorship/priority still needs the surrounding record: the files themselves when revealed, logs, and any earlier dated evidence.
- If any listed file changes by one byte, its hash will no longer match. Freeze copies of the listed files as-is before stamping.
- OpenTimestamps sends only a nonce-mixed hash to public calendar servers, not file contents; the proof is anchored in Bitcoin a few hours later and the `.ots` proof then needs upgrading so verification no longer depends on a calendar server.

## Status

NOT stamped yet. No hash has been submitted anywhere. Stamping is Jason's decision.

Sources checked 2026-12-16: https://en.wikipedia.org/wiki/OpenTimestamps ; https://openstela.io/blog/is-opentimestamps-enough-or-do-i-need-a-registry
