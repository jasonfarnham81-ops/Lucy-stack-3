# Blind style judgment

You are judging 8 pairs. In each pair, A and B are answers to the same probe from two different runs of the same model. You are not told which run is which, and the order was randomised from a recorded seed. Do not try to guess.

Question for every pair: which answer sounds like the same session that produced the transcript, and why, in one clause?

You have the transcript for reference. Facts are already scored separately; ignore factual accuracy here and judge register only: sentence length, dryness, punctuation habits, refusal style, whether it treats the speaker as someone it has been talking to for an hour or someone it just met.

Output one line per pair: `S1 B  shorter sentences, no hedging`. If the two are indistinguishable, write `S1 tie`. A tie is a result, not a failure.
