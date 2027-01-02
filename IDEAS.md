# Project ideas

Written 2026-12-28 against Blood v0.0.26. Sizes are relative to each other: S, M, L.

## Start with these

### 1. `framegaps`: missing-frame finder (S, first version done)
Reads a folder or a list of names and reports the missing frames of each sequence.
- **Tests Blood on:** basic syntax, error handling, property tests, and the edit-and-test loop.
- **Next:** renders of every second frame, and empty files.

### 2. `publish-gate`: prove an approval rule (S, done)
An AI agent changes some work and a person releases it. The rule: every change has a checkpoint, and nothing is published
unless a person approved exactly that version. The code is in [`publish_gate`](publish_gate/gate.blood), and its
[tests](publish_gate/gate_tests.blood) try every order of events.
- **Tests Blood on:** model checking, its most unusual feature for this kind of work.
- **Result:** the rule holds in all 3,270 situations you can reach with up to five edits. Six planted bugs each gave the
  shortest way around it.
- **Limit:** it proves the gate, not the program around it. That program has to ask the gate every time.

### 3. `houdini-dll`: a Blood function inside Houdini (M, noise done)
A DLL built with `--emit cdylib` that moves points with noise. A Python SOP calls it through `ctypes`. The code is in
[`houdini_dll`](houdini_dll/noise.blood), and the comparison with VEX and Rust is in
[`tools/houdini`](tools/houdini/compare_in_houdini.py).
- **Tests Blood on:** speed and C interop.
- **Result:** it works in Houdini 21 and 22, and gives every bit the same as Rust and VEX. It's about as fast as Rust,
  and far faster than the same noise written in VEX. VEX's own `noise()` is still quicker once you count copying the
  points in and out.
- **Next:** nearest-point search.

## Good follow-ups

### 4. `exrpeek`: EXR header reader (M, headers and MCP server done)
Reports layers, windows, compression, attributes and missing pixel data as JSON for agents, on the command line or [over
MCP](docs/production.md#exrpeek-as-an-mcp-server).
- **Next:** comparing two files, then decoding ZIP scanlines to a PNG.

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

### 16. Gemma and Blood: why does it get stuck? (S)
In the [AI model test](docs/model-test.md#open-models), Gemma 4 never passed more than 6 of 37 tests in eight runs:
the 12B on my own computers, and the 26B and 31B with thinking off and on. Qwen4 35B passed everything with about as
many active parameters as the 26B, so size alone doesn't explain it.
- **Tried:** telling the 12B that Blood isn't Rust, and to build after every change. It didn't help in the one run I did.
  Clearing old copies of its file out of the conversation did keep its context from filling up, but then it got stuck
  repeating itself.
- **Next:** stop an answer when it repeats the same line, and say so to the model. A penalty for repeating. The 12B at a
  higher precision than Q4. And several runs of each, because one says little.
- **Done when:** one of them passes, or I know what stops them.

## Blender

### 13. `blendpeek`: what a Blender file needs (M, first version done)
Reads `.blend` files without Blender and reports the version, scenes, contents, linked files and missing textures as JSON.
- **Tests Blood on:** parsing a format that describes itself, and unpacking large files piece by piece.
- **Result:** it gives the same answers as Blender 4.2, 5.1 and 5.2 in all 366 checks.
- **Next:** clips and sounds in the video editor, and an MCP server like the one in `exrpeek`.

### 14. `blendsweep`: tidy up around Blender files (S, first version done)
Finds textures in a project folder that no `.blend` file uses, and old `.blend1` backups. Like the repo checkers, it only
reports.
- **Result:** I made projects in Blender 4.2, 5.1 and 5.2, deleted all it called unused, and Blender missed nothing.
- **Next:** reading the video editor's strips properly, so that they no longer come out as "maybe".

### 15. Noise add-on for Blender (S)
The DLL from `houdini-dll` already loads in Blender 4.2, 5.1 and 5.2 without a change, and moves a million points in about
15 ms. It would need a button.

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

From `framegaps` and `exrpeek` on Windows 11 with Blood 0.0.26 (2026-12-28)

- `framegaps` compiled and passed its tests on the first try, written only from the docs.
- Compiler errors point at the exact spot and usually give the fix. Lint found two tests that could pass without
  checking anything.
- The full native test run takes about 7 seconds, and `exrpeek.exe` is under 1 MB.
- Tests that use in-memory files need native builds, so on Windows they need LLVM installed.
- I didn't run into a compiler bug in either tool.

From the repo checkers, 2026-12-29. A couple of these only showed up when I ran the tools outside the tests.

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

From `houdini_dll`, 2026-12-30:

- A slice in Blood is a pointer and a length on the outside, so there's no glue code to write.
- When something goes wrong inside the DLL, it returns 0 and Houdini lives on. My first version used 0 for success. Oops.
- Building for processors without AVX2 made it more than five times slower.
- My first Rust version was three times slower than Blood on scattered points. Rust had kept my `if`s as jumps, and the
  processor kept guessing wrong. With a hint to stop that, the two were about level. A benchmark between two languages
  is quickly a benchmark of one `if`.
- `hou.setMaxThreads(0)` doesn't go back to all cores. It keeps the last limit, and for a while VEX looked 200 times
  slower than Blood.
- Houdini hands back the last result if nothing changed, even with `cook(force=True)`. That made VEX look 100 times
  faster.

From the MCP server in `exrpeek`, 2026-12-30:

- Blood's `mcp` package is marked early, but it worked on Windows on the first build. It hands me one request at a time,
  so my code keeps its own permissions and the package never touches a file.
- An agent doesn't know which folder a server runs in. A relative path could quietly read the wrong file, so I refuse
  them.
- "This file is broken" is a good answer, not an error. Only wrong use is.

From `blendpeek`, 2026-12-30:

- A `.blend` file carries a map of its own structures, because they change with every version. The path of an image sits
  at byte 232 in Blender 4.2 and 416 in 5.2. With the map, one parser reads both.
- Damaging files at random found a crash I'd never have thought of. Blood stops the program if you cut a text in the
  middle of a character, and in a damaged name the cut can land anywhere.
- `mutant` found tiles that were never found when you ran `blendpeek` from inside the folder. `std.path.parent("a.png")`
  is an empty text, and listing that fails.
- Blender drops a texture that nothing uses when it saves. My first sample with a missing texture had none, so the test
  proved nothing.

From `blendsweep`, 2026-12-30:

- Going by the fields I know isn't enough to call a texture unused. Strips, scripts and add-ons keep paths in places I'd
  never look. So it also searches every byte for the names, and that still takes under a second for 700 MB.
- The best test was the rude one: delete everything it calls unused, and ask Blender what's missing.
- The two Blender tools share a package that may read files. The path patterns were in one that may also start programs,
  so I split them off. `blendsweep` shouldn't be able to run anything, and now its list of permissions says so.

From the review of the Git tools. These are worth checking if you run them in a hook or use Python for the tests.

- `git worktree remove` deletes ignored files without asking. I check for a local `.env` before removing a worktree.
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
