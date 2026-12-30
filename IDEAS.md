# Project ideas

Written 2026-12-28 against Blood v0.0.26. Sizes are relative to each other: S, M, L.

## Start with these

### 1. `framegaps`: missing-frame finder (S, first version done)
Reads a folder or a list of names and reports the missing frames of each sequence.
- **Tests Blood on:** basic syntax, error handling, property tests, and the edit-and-test loop.
- **Next:** an expected range, such as `--range 1001-1100`, and empty files.

### 2. `publish-gate`: prove an approval rule (S, done)
An AI agent changes some work and a person releases it. The rule: every change has a checkpoint, and nothing is published
unless a person approved exactly that version. The code is in [`publish_gate`](publish_gate/gate.blood), and its
[tests](publish_gate/gate_tests.blood) try every order of events.
- **Tests Blood on:** model checking, its most unusual feature for this kind of work.
- **Result:** the rule holds in all 3,270 situations you can reach with up to five edits. Six planted bugs each gave the
  shortest way around it.
- **Limit:** it proves the gate, not the program around it. That program has to ask the gate every time.

### 3. `houdini-dll`: a Blood function inside Houdini (M)
Build a DLL with `--emit cdylib` and call it on point positions from a Python SOP through `ctypes`. Start with noise
displacement, then nearest-point search.
- **Tests Blood on:** speed and C interop. Compare the same operation in VEX and Rust.
- **Risk:** Blood's Windows C ABI checks last passed on an older compiler.

## Good follow-ups

### 4. `exrpeek`: EXR header reader (M, header part done)
Reports layers, windows, compression, attributes and missing pixel data as JSON for agents. See the [README](README.md).
- **Next:** an MCP server using Blood's `mcp` package, comparing two files, then decoding ZIP scanlines to a PNG.

### 5. `rbd-toy`: small rigid-body solver in the browser (M to L)
Boxes and spheres, compiled to WebAssembly and drawn on a canvas.
- **Tests Blood on:** numeric speed and WebAssembly size. Properties to test: momentum is conserved, stacks come to
  rest, and the same seed gives the same result.
- **Compare with:** the same scene in an established solver.

### 6. `safe-ingest`: delivery renamer (M)
Takes a list of files to deliver: a plan goes in, renamed copies come out.
- **Tests Blood on:** swapping the real file system for an in-memory one in tests.
- **Properties to test:** originals never change, nothing is overwritten, and a failure halfway can be resumed.

### 7. `contact-sheet`: thumbnails from a sequence (S)
Read PNG, JPEG or TIFF frames, resize them and write one labelled sheet.
- **Tests Blood on:** the `image` package and running work in parallel.

## Repo upkeep

Four checkers for any repo. They only report: none of them deletes or edits anything in the repo it checks. Like
`exrpeek`, they print JSON and exit with 0 for clean, 1 for findings and 2 for wrong usage, so an agent or a pre-commit
hook can run them.

### 9. `strays`: files that shouldn't be in git (S, first version done)
Reads `git ls-files` and reports build outputs, backups, stray EXRs, very large files and names that look like secrets.
- **Done when:** it finds planted examples of each kind and stays quiet on a clean repo.

### 10. `docdrift`: docs that no longer match the repo (S to M, first version done)
Reports links to missing files, folders the README doesn't mention, and commands that use flags that don't exist.
- **Risk:** false alarms, which would make people ignore it. The first run on two real repos gave 620, almost all from
  wiki pages that link to each other without `.md`. It allows for those now.
- **Next:** `#section` links.

### 11. `mutant`: breakages the tests don't notice (M, first version done)
Breaks code on purpose in a safe copy, runs the tests and reports which breakages they miss.
- **Tests Blood on:** launching other programs and running work in parallel.
- **Must:** refuse to run outside a copy, and prove afterwards that the original didn't change.
- **Next:** run only the tests that reach the changed code, which would make it much faster.

### 12. `branchsweep`: leftover branches, worktrees and stashes (S, first version done)
Reads git's output and prints the cleanup commands for a person to run.

## Riskier

### 8. `flipbook`: native frame player (L)
Open a PNG sequence, scrub, play, and compare two versions.
- **Tests Blood on:** the GPU-drawn `ui` package and steady playback.
- **Risk:** Blood's Windows desktop UI tests have not been rerun since a major compiler rewrite.

## What I've learned so far

From `framegaps` and `exrpeek`, 2026-12-28, on Windows with Blood 0.0.26:

- `framegaps` compiled and passed its tests on the first try, written only from the docs.
- Compiler errors point at the exact spot and usually give the fix. Lint found two tests that could pass without
  checking anything.
- The full native test run takes about 7 seconds, and `exrpeek.exe` is under 1 MB.
- Tests that use in-memory files need native builds, so on Windows they need LLVM installed.
- I hit no compiler bugs, which is impressive for something this young.

From the repo checkers, 2026-12-29:

- Swapping git, the file system and other programs for fakes in tests is easy, because each is a service. I'd miss this
  in other languages.
- `std.path.is_abs` knows only Unix paths, even on Windows. `std.path.is_abs_in` with
  `std.path.host_flavor()` gets it right.
- A command that times out on Windows raises an `IoError` of kind `.TimedOut` instead of setting `timed_out`.
- In-memory files use Unix paths, so my tests happily passed while both of these were broken. Tests on real folders
  found them.

From `publish_gate`, 2026-12-30:

- A proof can run the real code. Each step of the model calls the gate itself, so there's no second version of the rule
  that could drift away from it.
- A counterexample reads like a bug report. Checkpoint, read, edit, approve, publish: the person approved what they had
  read, but something newer went out.
- I had to prove that the answer is sometimes yes, too. A gate that refuses everything never breaks a safety rule.
- Trying all 3,270 situations takes under 3 seconds, compiling included.
- A package that only one test needs is still downloaded for the whole workspace, even to build something else.

From the review of the repo checkers, about git and Python:

- `git worktree remove` deletes ignored files without asking. There goes your `.env`.
- `GIT_DIR` overrides `git -C`, so a tool started from a git hook can end up in another repo.
- In a partial clone, asking for a file's size downloads it. `GIT_NO_LAZY_FETCH` did nothing in git 2.43, but
  `GIT_ALLOW_PROTOCOL=none` makes git fail instead.
- Python reuses its cached bytecode if a file changes within the same second and keeps its size.

## How to judge it

Write one of these in Rust as well (1 or 4 are good choices) and record:

| Measure | Blood | Rust |
|---|---|---|
| Clean build time | | |
| Rebuild after a one-line change | | |
| Run time on the same input | | |
| Program size | | |
| Compiler bugs hit | | |
| Breakage at the next release | | |
