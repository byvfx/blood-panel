# Project ideas

Written 2026-12-28 against Blood v0.0.26. Sizes are relative to each other: S, M, L.

## Start with these

### 1. `framegaps`: missing-frame finder (S, first version done)
Reads a file listing and prints missing frame ranges.
- **Tests Blood on:** basic syntax, error handling, property tests, and the edit-and-test loop.
- **Next:** several sequences in one folder, `name_1001.exr` names, zero-byte files.

### 2. `publish-gate`: prove Bjorn's rule (S)
Model "every mutation has a checkpoint, every publish has a person" as a small state machine. Blood's `verify` package
checks every reachable state and shows the steps to any state that breaks the rule.
- **Tests Blood on:** model checking, its most unusual feature for this kind of work.
- **Done when:** the rule is proved, and removing the approval step on purpose produces a counterexample.
- **Limit:** it proves the model, not Bjorn's real code.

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
- **Tests Blood on:** numeric speed and WebAssembly size. Properties to test: momentum is conserved, stacks come to rest,
  and the same seed gives the same result.
- **Compare with:** a simple RODEO scene.

### 6. `safe-ingest`: delivery renamer (M)
The copy step from BjornIO: a plan goes in, renamed copies come out.
- **Tests Blood on:** swapping the real file system for an in-memory one in tests.
- **Properties to test:** originals never change, nothing is overwritten, and a failure halfway can be resumed.

### 7. `contact-sheet`: thumbnails from a sequence (S)
Read PNG, JPEG or TIFF frames, resize them and write one labelled sheet.
- **Tests Blood on:** the `image` package and running work in parallel.

## Repo upkeep

Four checkers for any repo. They only report: none of them deletes or edits anything in the repo it checks. Like
`exrpeek`, they print JSON and exit with 0 for clean, 1 for findings and 2 for wrong usage, so an agent or a pre-commit
hook can run them.

### 9. `strays`: files that shouldn't be in git (S)
Reads `git ls-files` and reports build outputs, backups, stray EXRs, very large files and names that look like secrets.
- **Done when:** it finds planted examples of each kind and stays quiet on a clean repo.

### 10. `docdrift`: docs that no longer match the repo (S to M)
Reports links to missing files, folders the README doesn't mention, and commands that use flags that don't exist.
- **Risk:** false alarms, which would make people ignore it.

### 11. `mutant`: breakages the tests don't notice (M)
Breaks code on purpose in a safe copy, runs the tests and reports which breakages they miss.
- **Tests Blood on:** launching other programs and running work in parallel.
- **Must:** refuse to run outside a copy, and prove afterwards that the original didn't change.

### 12. `branchsweep`: leftover branches, worktrees and stashes (S)
Reads git's output and prints the cleanup commands for a person to run.

## Riskier

### 8. `flipbook`: native frame player (L)
Open a PNG sequence, scrub, play, and compare two versions.
- **Tests Blood on:** the GPU-drawn `ui` package and steady playback.
- **Risk:** Blood's Windows desktop UI tests have not been rerun since a major compiler rewrite.

## What we've learned so far

From `framegaps` and `exrpeek`, 2026-12-28, on Windows with Blood 0.0.26:

- `framegaps` compiled and passed its tests on the first try, written only from the docs.
- Compiler errors point at the exact spot and usually give the fix. Lint found two tests that could pass without checking anything.
- The full native test run takes about 7 seconds, and `exrpeek.exe` is under 1 MB.
- Tests that use in-memory files need native builds, so on Windows they need LLVM installed.
- We hit no compiler bugs.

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
