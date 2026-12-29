# Can AI models write Blood?

Blood is too new for AI models to know it from training. So we gave four Claude models the docs and a compiler, and had
each build the same small program. All four wrote one that works.

## Results

| Model | Hidden tests passed | Failed compiles | Time |
|---|---|---|---|
| Fable 5.2 | 37 of 37 | 1 | 6 min 47 s |
| Haiku 5.5 | 37 of 37 | 3 | 7 min 38 s |
| Opus 5.6 | 36 of 37 | 1 | 7 min 43 s |
| Sonnet 5.6 | 36 of 37 | 1 | 17 min 42 s |

Failed compiles are those of the full program, not of small experiments. Part of Sonnet's time went on waiting for a
speed test of its own.

**The one miss is our test's fault.** The test wanted `--min-size=99999999999999999999999` refused as too big, but the spec
never said so. Opus and Sonnet accept it and find no files that large, which is a fair reading. We had frozen the tests
before the models started, so the score stays as it was. Without that input, all four pass everything.

This was one run per model on one small program. It shows that all four can do it, not which one is best.

## What they built

`twins` finds files with the same content and prints them as JSON. The one-page spec has some awkward corners: folders that
overlap, links that loop, locked files, paths over 260 characters, and large files in little memory.

## The rules

- Every model got the same instructions, the same spec and an empty folder.
- They could use `blood guide`, the installed standard library and the compiler. The web, this repo and our notes were off
  limits. We read the logs afterwards and found no sign that a model had used them.
- They knew that hidden tests would follow, but not what was in them.
- We first wrote a version of our own that passes all 37 tests, so nothing in the spec was impossible. Then we broke it in
  nine ways, and the tests caught all nine.

## What we learned

- **Nobody's first full draft compiled.** Fable, Opus and Sonnet needed one round of fixes, and Haiku needed three. The
  compiler's messages were enough to get there. Our own version didn't compile at first either.
- **Passing the tests isn't the whole story.** Windows allows file names with broken Unicode, and `std.sys.Fs.list` leaves
  them out without an error. All four models noticed. Opus and Sonnet called Windows directly to get them, while Haiku and
  Fable said in their reports that such files are missed. Our own version misses them too, and none of our tests checked.

## Try it with your own agent

1. Have it read `blood guide`, `blood guide language` and `blood guide traps` before it writes anything.
2. Let it run `blood check` itself. None of the first drafts compiled, so it needs the compiler's messages.
3. Give it a spec with the edge cases written down, and keep some tests to yourself.

[Learn Blood from this repo](learn-blood.md) lists the traps we know of.
