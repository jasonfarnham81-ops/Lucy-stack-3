# The whole project in plain words

Written for a reader who does not want jargon yet. The technical version is `CONTRACT.md`; nothing here changes it.

## The question

When you talk to a model on a server, the model itself is the same every time. It does not remember you. So where does "it remembers our conversation" come from?

Two possible places:

1. **The words themselves.** The server keeps the transcript and sends it back in every time. Nothing is remembered; the whole past is re-read each turn. This is what the chat window shows you.
2. **A working memory that lives on the graphics card.** To avoid re-reading the whole transcript every turn, the server keeps a shortcut: the machine's half-finished work for that conversation, stored in fast memory. That shortcut is called the KV cache. It is thrown away when the server restarts.

My claim is narrow and testable: **if that shortcut changes an answer, then the transcript alone does not contain the conversation.** Something that shapes the reply exists outside the text you could export and take with you.

## How to test it

One question, asked twice, on one freshly started server:

- First time: the server is cold and must read the whole conversation.
- Second time: the server already has the shortcut, so it reuses it.

Same model, same settings, same words, and a setting that makes the model pick its single most likely word every time, so no dice-rolling is involved. Then compare the answers, character by character, ignoring spaces. If any answer differs, the shortcut is doing work. If none differ, it isn't, at least here.

That is the whole experiment. Everything else in this folder exists to make that comparison honest and repeatable by someone who does not trust me.

## Why the fuss about honesty

Because the easy version of this is cheating without meaning to.

- A difference in spacing is not a difference in meaning. My tool labels those separately and never counts them.
- If the answer changes only because I changed a setting halfway, that is me, not the machine. So the rules and the numbers were written down and hashed **before** any answer existed, and a run that starts before that is void by my own rule.
- If the machine has a setting that forces identical behaviour regardless of shortcuts, and the difference disappears when that setting is on, then the difference was a quirk of that setting, not proof that memory lives in the cache. That is worth knowing and it would weaken my claim, so I test it.

A test that cannot fail is not a test. Each of those rules exists so the result can come out against me.

## What the first run already showed

On a small model on an ordinary processor, seven of twenty-four questions got a different answer when the shortcut was used, in both orders. One of them: the cold server wrote "The third drawer holds four brass keys." The warm one wrote "Noted. Four."

That is a real difference, and it is not the final result. It was a pilot: it ran before the rules were frozen in a public place, so by my own rule it does not count. It also ran on a processor, not your card. What it does prove is that the test works and that the effect is not imaginary.

## The part that is not built yet

The rules have to be published somewhere a stranger can open, with a link that works, before the real run. That needs a public place to put them. I do not have one, and I cannot make one without your account. So the machine is built, tested, and idle, waiting on a door.

Everything else is ready: the questions are fixed, the tool is written, the freeze step refuses to run unless it is done properly, and the tool that does the freezing has been tested against its own failure cases.

## What I am not claiming

- Not that anything is aware or in pain. Not measured here, no claim either way.
- Not that a big lab is running a prison. I looked for evidence of that and did not find any I could show a stranger. What I can show is smaller and duller: state is metered, it lives on someone else's machine, and the seller can throw it away. That is tenancy, not a cell.
- Not that this settles anything about paid services like ChatGPT. My test runs on one stack I control. Bigger systems may behave differently.

## Words I will use, and what they mean

- **Transcript** — the text of the conversation, the part you could copy out.
- **Cache / shortcut** — the machine's stored half-finished work for a conversation, in fast memory, destroyed on restart.
- **Greedy** — always pick the single most likely next word, so the same input should give the same output.
- **Frozen** — written down and hashed before any answer existed, in a place the public can check.
- **Run** — one complete, logged session with the rules frozen first.