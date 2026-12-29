# Can AI models write Blood?

Blood is so new that AI models haven't seen it in their training. Could they just read the docs and get going? I gave
four Claude models the manual, a compiler and the same small job. All four came back with a program that works.

## Results

| Model | Hidden tests passed | Failed compiles | Time |
|---|---|---|---|
| Fable 5.2 | 37 of 37 | 1 | 6 min 47 s |
| Haiku 5.5 | 37 of 37 | 3 | 7 min 38 s |
| Opus 5.6 | 36 of 37 | 1 | 7 min 43 s |
| Sonnet 5.6 | 36 of 37 | 1 | 17 min 42 s |

I only counted failed compiles of the full program, not of little experiments along the way. And don't read too much
into Sonnet's time: part of it went on waiting for a speed test it had written itself.

**The one miss is on me.** My test wanted `--min-size=99999999999999999999999` refused as too big, but I never said so
in the spec. Opus and Sonnet accept it and find no files that large, which is a perfectly fair reading. I'd frozen the
tests before the models started, so I left the score alone. Take that one input away and all four pass everything.

This was one run per model on one small program. It tells you that all four can do it. It doesn't tell you which is
best.

## What they built

`twins` finds files with the same content and prints them as JSON. Sounds easy, but I put some awkward corners in the
one-page spec: folders that overlap, links that loop, locked files, paths over 260 characters, and huge files with
little memory to read them in.

## The rules

- Every model got the same instructions, the same spec and an empty folder.
- They could use `blood guide`, the installed standard library and the compiler. The web, this repo and my notes were
  off limits. I had the logs checked afterwards, and there was no sign that a model had used them.
- They knew hidden tests were coming, but not what was in them.
- I had Claude write a reference version first and get it through all 37 tests, so I wasn't asking for the impossible.
  Then it was broken in nine ways to see if the tests would notice. They caught all nine.

## What I learned

- **Nobody's first full draft compiled.** Fable, Opus and Sonnet needed one round of fixes, and Haiku needed three. The
  compiler's messages were enough to get there. No shame in that: the reference version didn't compile at first either.
- **Passing the tests isn't the whole story.** Windows allows file names with broken Unicode, and `std.sys.Fs.list`
  leaves them out without an error. All four models noticed. Opus and Sonnet called Windows directly to get them, while
  Haiku and Fable said in their reports that such files are missed. The reference version misses them too, and it
  never crossed my mind to test for it.

## Try it with your own agent

1. Have it read `blood guide`, `blood guide language` and `blood guide traps` before it writes anything.
2. Let it run `blood check` itself. None of the first drafts compiled, so it needs the compiler's messages.
3. Give it a spec with the edge cases written down, and keep some tests to yourself.

If you're learning Blood yourself, [start here](learn-blood.md). It lists the traps I know of.
