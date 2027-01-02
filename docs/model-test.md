# Can AI models write Blood?

I was curious how far a coding model could get with Blood if I just gave it the docs and the compiler. I asked four Claude models to write the same little utility for finding duplicate files. All four got it working.

Two passed all 37 hidden tests. The other two missed the same one, and after looking at it again, I think I should have written a clearer spec.

Then I tried [cheaper, open models](#open-models). Two of those passed all 37 as well, for less than 20 cents each. The
others mostly got nowhere.

## Results

| Model | Hidden tests passed | Failed compiles | Time |
|---|---|---|---|
| Fable 5.2 | 37 of 37 | 1 | 6 min 47 s |
| Haiku 5.5 | 37 of 37 | 3 | 7 min 38 s |
| Opus 5.6 | 36 of 37 | 1 | 7 min 43 s |
| Sonnet 5.6 | 36 of 37 | 1 | 17 min 42 s |

I only counted failed compiles of the full program, not of little experiments along the way. And don't read too much
into Sonnet's time: part of it went on waiting for a speed test it had written itself.

My test expected `--min-size=99999999999999999999999` to be refused as too big, but I never said so
in the spec. Opus and Sonnet accept it and find no files that large, which is a perfectly fair reading. I'd frozen the
tests before the models started, so I left the score alone. Take that one input away and all four pass everything.

I only ran this once per model. I wouldn't use these numbers to pick one over another.

## Open models

On January 1, 2027 I gave the same spec and the same hidden tests to open models on
[OpenRouter](https://openrouter.ai), and to the Gemma 4 12B that I run on my own laptop.

| Model | Quantization | Hidden tests passed | Failed compiler runs | Time | Cost |
|---|---|---|---|---|---|
| DeepSeek V4.1 Flash 1214 | FP8 | 37 of 37 | 25 of 52 | 23 min 17 s | $0.16 |
| Qwen4 35B A3B, second run | FP8 | 37 of 37 | 36 of 49 | 24 min 21 s | $0.12 |
| Qwen3 Coder Next | BF16 | 27 of 37 | 38 of 47 | 9 min 42 s | $0.84 |
| Gemma 4 31B | FP8 | 6 of 37 | 31 of 36 | 9 min 20 s | $0.14 |
| Qwen3 Coder | FP4 | 2 of 37 | 33 of 40 | 13 min 22 s | $0.96 |
| Qwen3 Coder Next | FP4 | doesn't build | 23 of 27 | 19 min 6 s | $0.62 |
| Gemma 4 12B, on my laptop | Q4_K_M | doesn't build | 0 of 1 | 13 min 12 s | free |
| Gemma 4 12B, second run | Q4_K_M | doesn't build | 38 of 38 | 21 min 27 s | free |
| Gemma 4 12B, third run, faster GPU | Q4_K_M | doesn't build | 54 of 55 | 17 min 31 s | free |
| Gemma 4 26B A4B | BF16 | doesn't build | never compiled | 6 min 35 s | $0.11 |
| Gemma 4 31B, thinking on | FP8 | doesn't build | 37 of 38 | 22 min 28 s | $0.71 |
| Gemma 4 26B A4B, thinking on | BF16 | doesn't build | 53 of 59 | 16 min 19 s | $0.16 |

**Don't compare this table with the first one too closely.** These models had no shell, only a few tools for files and
the compiler. They had to stop after 200 turns or 45 minutes, which ended five of the twelve runs. And "failed compiler
runs" counts every little experiment here.

- **Qwen4 got a second try.** In its first run, a bug in my test's delete tool damaged its folder and hid compiler errors
  from it, and the result didn't build. I fixed the tool and ran it again.
- **Thinking alone isn't enough.** Both perfect scores came from models that think before they answer. The two larger
  Gemmas ran without it at first, which is OpenRouter's default, so I ran them again with it on. They used the compiler
  far more, but still didn't get there. The 31B's program only builds under another name than I asked for, and even then
  it passes 8 of 37. The 26B shrank its program to one that prints "hello", and then ran into my limit of 32,000 tokens
  for one answer.
- **The winners leaned on the compiler.** Most of Qwen4's compiler runs failed, and it kept going until they didn't.
- **Some got stuck in a loop.** Gemma 4 12B saved the same broken file 29 times, and Gemma 4 26B sent the very same one
  187 times. Neither stopped to compile it.
- **The 12B did better the second time, but ran out of room.** It compiled 38 times and got past the syntax to the last
  few errors I could see. Then its 65,000 tokens of context were full, mostly with old copies of its own file, which my
  test didn't clear away. I also tried it with a warning that Blood isn't Rust and advice to build after every change.
  That run filled up too, still writing Rust's `let mut`.
- **More room didn't save it.** For the third run I made the test clear out those old copies. It never filled its context
  again, and it got one tiny test program through the compiler's checks. But it kept going round in circles in its
  thinking, and one line came back 924 times in a single answer. It ended with six errors the compiler could still see.
- **Don't believe the report.** Gemma 4 31B listed everything it had tested, in both runs. It had never run its program
  in either. The first one finds no duplicates at all, and the second one gives up on any folder with files in it. Qwen3 Coder handed in a stub, but at least it said so.
- **BF16 against FP4 proves nothing yet.** It's one run each, on two different hosts.

I'm not done with Gemma. What I'd try next is in my [list of ideas](../IDEAS.md).

## See the tests

Everything is in `tools/model_test`: the [spec](../tools/model_test/SPEC.md), the
[37 hidden tests](../tools/model_test/hidden.py), the [instructions](../tools/model_test/PROMPT.md) for the open models
and the [script](../tools/model_test/run.py) that runs it all. The tests are the ones I froze before the first model
started, and [frozen.txt](../tools/model_test/frozen.txt) has the checksums.

They were hidden from every model in these tables. Now that they're public, a newer model may have seen them, so I'd
write new ones before I trust a new score.

## What they built

`twins` finds files with the same content and prints them as JSON. The interesting cases were folders that overlap, links that loop, locked files, paths over 260 characters, and huge files with
little memory to read them in.

## The rules

These are for the Claude models. What was different for the open ones is [above](#open-models).

- Every model got the same instructions, the same spec and an empty folder.
- They could use `blood guide`, the installed standard library and the compiler. The web, this repo and my notes were
  off limits. I had the logs checked afterwards, and there was no sign that a model had used them.
- They knew hidden tests were coming, but not what was in them.
- I had Claude write a reference version first and get it through all 37 tests, so I wasn't asking for the impossible.
  Then it was broken in nine ways to see if the tests would notice. They caught all nine.

## What I learned

- **Nobody's first full draft compiled.** Fable, Opus and Sonnet needed one round of fixes, and Haiku needed three. The
  compiler's messages were enough to get there. The reference version needed a fix too.
- **Passing the tests isn't the whole story.** Windows allows file names with broken Unicode, and `std.sys.Fs.list`
  leaves them out without an error. All four models noticed. Opus and Sonnet called Windows directly to get them, while
  Haiku and Fable said in their reports that such files are missed. The reference version misses them too, and it
  never crossed my mind to test for it.

## What I'd do again

- Have the agent read `blood guide`, `blood guide language` and `blood guide traps` before it writes anything.
- Let it run `blood check` itself. None of the first drafts compiled, so it needs the compiler's messages.
- Write the edge cases into the spec, including the size limit I forgot, and keep some tests to myself.

The traps I hit myself are in [What I learned using Blood](using-blood.md).
