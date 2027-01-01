# Running Blood Panel on a project

I'd start with a folder you know. Point `framegaps` at a shot where you already know the frame range, or run `strays` on a repo you've worked in for a while. It's a lot easier to tell if the results make sense that way.

If you want to automate a check, I've included examples for [Git hooks](#in-a-git-hook), [CI](#in-ci) and [coding agents](#with-a-coding-agent).

## How far to trust them

A clean result only covers what that tool could check. For instance, `framegaps` can tell you that frame 1012 is there. It can't tell you whether the render finished writing.

- **Blood is early pre-alpha.** Its authors warn that it accepts some unsafe programs and that its cryptography isn't
  audited. These tools use no cryptography and no network, but a compiler bug could still make one crash or miss
  something.
- **I've only tested them on Windows 11**, with Blood 0.0.26 and git 2.43. Nothing in them should need Windows, but I
  haven't tried Linux or macOS, and some of the tests run only on Windows.
- **A clean result means "found nothing", not "nothing is there".** [What each tool can't do](#what-each-tool-cant-do)
  says why.
- **They leave your files alone.** For the four repo checkers you don't have to take my word for it: the test suite
  compares every file before and after, `.git` included. `mutant` still deserves some thought, because it
  [runs your tests](#mutant).

## Get the programs

Download the zip from the [latest release](https://github.com/byvfx/blood-panel/releases/latest), or build locally from a commit you've reviewed.

```powershell
git checkout <a commit you have looked at>
pwsh tools/check.ps1
```

You'll find the eight programs in `dist`, along with a `SHA256SUMS.txt`. Either way, put the folder on your `PATH` and
you're set, with a few things to know:

- **On another computer** they need the [Microsoft Visual C++
  Redistributable](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist) for x64, which most Windows
  computers already have. The repo checkers also need git.
- **Older processors:** the ones in the zip run on any 64-bit Intel or AMD processor. Your own builds need AVX2, unless
  you set `$env:BLOOD_CPU = "x86-64"` before you build.
- **They aren't signed,** so Windows may warn about copies downloaded from the internet.

## In a git hook

`strays` is quick enough to run before every commit. Save this as `.githooks/pre-commit` in your repo:

```sh
#!/bin/sh
# Stops the commit when strays finds something, or can't check.
exec strays --allow "tests/*.exr" --max-mb 10
```

Then turn it on. Git won't share this setting for you, so everyone who clones the repo has to run it once:

```powershell
git config core.hooksPath .githooks
```

It checks what you're about to commit, and that includes `git commit -a`. It does look at the whole repo every time, so
clean up or `--allow` whatever is already there first. Otherwise it will stop every single commit, and you'll soon hate
it. Anyone can skip the hook with `git commit --no-verify`, so back it up with CI for anything that really matters.

## In CI

I run each check in a separate step. In PowerShell, a successful second command can hide the first command's failure.

```yaml
- run: strays --max-mb 10
- run: docdrift
```

- **`strays` and `docdrift`** are safe to let decide whether a build passes.
- **`branchsweep`** is happier in your own clone, because that's where worktrees and stashes live. In CI it needs the
  full history: `fetch-depth: 0` with `actions/checkout`.
- **`mutant`** shouldn't get a vote. Some changes make no difference to what the code does, so no test could ever catch
  them. Run it overnight, or just on the files a branch changed:

```powershell
$only = git diff --name-only --diff-filter=d origin/main... -- "*.py" | ForEach-Object { "--only"; $_ }
if ($only) { mutant --test "python -m pytest -q" @only }
```

This repo's own [workflow](../.github/workflows/check.yml) shows how to install Blood with a fixed version and checksum.

## With a coding agent

I went with JSON so an agent could read the same results I get in PowerShell. Here's an example for `AGENTS.md` or `CLAUDE.md`.

```text
Before you commit, run `strays` and `docdrift`. Exit code 0 is clean, 1 means findings, 2 means it could not check.
Fix what they report. If a finding is wrong, say so instead of hiding it with --allow or --skip.
Never run the commands that `branchsweep` suggests without asking me.
```

For EXR files, start with `exrpeek --summary` on a folder. Frames whose headers match count as one group, so an odd
frame shows up as a second group, and `unhealthy_files` lists broken ones. Then run `exrpeek` on the files that stand
out.

For Blender files, `blendpeek` saves the agent from starting Blender just to see what a file needs. Point it at a file or
a folder before a render: anything in `missing` would come out pink, or not at all.

`blendsweep` is for tidying up. Tell the agent to leave the deleting to you:

```text
To tidy a Blender project, run `blendsweep` on its top folder and show me what it finds. Never delete anything yourself.
For each `maybe_unused`, look into the file it names and tell me what it does with the texture.
```

### `exrpeek` as an MCP server

An agent that speaks [MCP](https://modelcontextprotocol.io) doesn't need the command line at all. `exrpeek --mcp` gives
it two tools: `summarize_exr` for folders and long lists, and `inspect_exr` for a single file. They return the same JSON
as the command.

In Claude Code, this adds it to all your projects:

```powershell
claude mcp add --scope user exrpeek -- C:\path\to\exrpeek.exe --mcp
```

Most other programs want something like this in their settings:

```json
{ "mcpServers": { "exrpeek": { "command": "C:\\path\\to\\exrpeek.exe", "args": ["--mcp"] } } }
```

Then ask it something like "which frames in `D:\renders\shot010` are broken, and why?" A few things to know:

- **It only reads,** and never sends anything anywhere itself. But the agent can point it at any file or network folder
  you can open, and sees the answer.
- **It wants full paths,** because the agent can't know which folder the server runs in.
- **Answers stop at 100,000 bytes.** Some files carry whole scripts in their attributes, and I'd rather not feed those to
  an agent by accident.

## Read the output

Every repo checker prints one object:

| Field | Meaning |
|---|---|
| `schema` | The tool and the version of this format, such as `strays/1`. New fields may appear without a new version |
| `repo` | The repo it checked. `strays` and `docdrift` give its top folder, the other two the path you gave |
| `clean` | `true` when `findings` is empty |
| `findings` | Each has a `code`, a `path` and a `message`. Some also have a `line` or a `command` |

If you're writing a script, go by `code`. That stays the same, while I may reword a `message` at any time.

| Tool | Codes |
|---|---|
| `strays` | `secret_name`, `build_output`, `backup_file`, `system_file`, `render_data`, `ignored_but_tracked`, `large_file` |
| `docdrift` | `broken_link`, `unmentioned_folder`, `unknown_flag` |
| `branchsweep` | `merged_branch`, `gone_branch`, `old_branch`, `merged_worktree`, `missing_worktree`, `old_stash` |
| `mutant` | `survived` |

`framegaps` prints one object with a list of `sequences`, or a readable line for each with `--text`. `exrpeek`
prints one object for each file, and `exrpeek --schema` prints a JSON Schema for it. These are the fields to look at
first:

| Field | Meaning |
|---|---|
| `ok` | The header could be read. If not, `error.code` says why, such as `empty_file` or `not_exr` |
| `valid` | The header follows the spec: `problems` has no entry with severity `error` |
| `complete` | All full-size pixel data is in the file. `false` for partial copies and unfinished renders |

`blendpeek` does the same for each Blender file, and has a `--schema` too:

| Field | Meaning |
|---|---|
| `ok` | The file could be read. If not, `error.code` says why, such as `not_blend` or `damaged` |
| `complete` | The whole file is there. `false` for partial copies, and then most other fields are `null` |
| `missing` | Textures, linked files, sounds and so on that aren't where the file expects them, with the full path it tried |
| `libraries` | The `.blend` files it links to, and what it takes from each |

`blendsweep` prints one object for the whole folder. Its `findings` have a `code`, a `path`, a `message`, and the number
of `files` and `bytes`. Numbered images share one finding, and `numbers` says which ones:

| Code | Meaning |
|---|---|
| `unused_texture` | No `.blend` file in the folder loads it, and no file in the folder mentions its name |
| `maybe_unused` | No `.blend` file loads it, but its name turns up somewhere. The message says where to look |
| `old_backup` | A `.blend1`, `.blend2` and so on, whose original is still there |
| `only_copy` | The same, but the original is gone. Think twice |
| `unreadable_blend`, `unreadable_folder` | Something couldn't be read, so it says nothing about textures at all |

## What each tool can't do

### strays

It goes by names and sizes and never looks inside a file, so a password sitting in ordinary code gets right past it. Use
a real secret scanner for that. And if a secret was ever committed, deleting the file won't save you: change the secret.

In a partial clone git may not know all sizes, and `size_unknown` counts those files.

### docdrift

It doesn't check web links or `#section` links. It checks a command's flags only if you name the command with
`--command`, because it has to run it to read its help.

### branchsweep

It only knows what your local git knows, so run `git fetch --prune` first. It never runs the commands it suggests. That
part is yours, so read each one before you do.

- Only fully merged branches get a delete command, and never `main`, `master`, `develop` or a remote's default branch. A
  branch that was squash-merged doesn't count as merged, because its own commits aren't in the base.
- Here's one that surprised me: `git worktree remove` deletes ignored files such as `.env` without asking. If a worktree
  holds any, apart from caches, you get a warning instead of a command.

### mutant

It works in temporary copies outside the repo and compares checksums to prove that the repo didn't change. But it runs
your tests many times, several at once, with your permissions:

- **Tests that touch something real will really touch it.** Don't use it with tests that reach a shared database, a paid
  service or fixed folders on your computer.
- The copies have no `.git` folder and none of the files git ignores, such as `.env` or `node_modules`. The tests must
  pass without them.
- Commands run without a shell. For a script, use `cmd /c`.
- It tries at most 40 changes unless you raise `--limit`, and takes about as long as that many test runs, divided by
  `--jobs`.

### exrpeek

It reads the header and chunk tables, never pixels, so large files are as quick as small ones. `complete` means the
pixel data is there, not that it can be decoded. Folders aren't searched recursively, and `--summary` ignores data
windows, timecodes and custom attributes when it groups files.

### framegaps

It goes by file names alone. If a render stopped early, it can't tell, because it doesn't know where the shot should
end. So give it the shot's range:

```text
> framegaps --text --range 1001-1040 renders
renders/beauty.#.exr  1005-1035  missing 10: 1001-1004, 1023, 1036-1040
```

Without `--range`, the same folder has just frame 1023 missing. Add `--each` to get every missing frame by number
instead of ranges.

- The range goes for every sequence in the folder. If some have another range, check those on their own.
- If you render every second frame on purpose, it calls the ones in between missing.
- An empty file counts as a frame, but `exrpeek` will catch those.

### blendpeek

It reads which files a scene uses and looks whether they're there. It doesn't open them, so a broken texture counts as
found. A 370 MB file took it about 10 ms, or 0.3 seconds for a compressed one of 320 MB.

I compared it with what Blender 4.2, 5.1 and 5.2 say about their own files, including the ones that come with
Blender. Files from older versions should work, but I've only tried those on samples I made myself. Some things it doesn't
do:

- **Sequences and tiles:** for an image sequence it checks the one frame that Blender stores, and for numbered tiles
  one is enough. `framegaps` can check the rest.
- **It doesn't follow links further.** If a linked file has missing textures of its own, run `blendpeek` on that one too.
- **It misses some files:** clips and sounds that only a video-editing strip uses, and anything an add-on or a script
  loads.
- **It checks paths on this computer.** `Z:\textures` may exist on the render farm and not on your laptop.
- Files from the old big-endian computers, such as PowerPC Macs, get `unsupported_version`.

### blendsweep

A wrong answer here could cost you a texture, so it would rather say "maybe". I tested it by making projects in Blender
4.2, 5.1 and 5.2, deleting everything it called unused, and opening them again. Nothing was missing. Still, move things
to another folder first, and delete them once you're sure.

- **Give it the top folder of the project.** A `.blend` file somewhere else can use textures in this folder, and
  `blendsweep` would never know. The same goes for links to other folders, which it doesn't follow. It counts them in
  `links_not_followed`.
- **It can't look inside packed formats** other than `.blend`, such as `.usdc` and `.zip`, or read text saved as UTF-16.
  It doesn't search files over
  256 MB either, and counts them in `not_searched`.
- **A script can put a name together from pieces.** Then the name itself isn't written anywhere, and the texture looks
  unused.
- **It only sweeps images and backups,** not videos, sounds or caches.
- Images where a scene saves its renders count as `renders`, and it leaves them alone. Folders whose name starts with a
  dot are ignored.
- `--skip` keeps files out of the report. A skipped `.blend` file still counts as using its textures, unless it can't be
  read.

## Move to a newer Blood

Check `workspace.blood` before changing compiler versions. Blood was moving pretty quickly when I wrote these, and a newer release can break a build that worked yesterday. Here's how I'd update it.

1. Read the `UPGRADE.md` of the new [release](https://github.com/anomalyco/blood/releases).
2. Change the version in `workspace.blood`, and the version and checksum in `.github/workflows/check.yml`.
3. Run `pwsh tools/check.ps1`, and hand out the new programs only if it passes.
