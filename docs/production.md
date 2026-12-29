# Use the tools in earnest

How to run these tools every day, in git hooks, CI and coding agents, and what they can't do.

## How far to trust them

Use them as an extra pair of eyes, not as the only guard on anything important.

- **Blood is early pre-alpha.** Its authors warn that it accepts some unsafe programs and that its cryptography isn't
  audited. These tools use no cryptography and no network, but a compiler bug could still make one crash or miss something.
- **They have been tested only on Windows 11** with Blood 0.0.26 and git 2.43. The tools aren't meant to need Windows,
  but nobody has tried Linux or macOS, and some of the tests run only on Windows.
- **A clean result means "found nothing", not "nothing is there".** [What each tool can't do](#what-each-tool-cant-do) says why.
- **They don't write to what they check.** The test suite proves this for the four repo checkers by comparing every file
  before and after, `.git` included. `mutant` is the one to think about, because it [runs your tests](#mutant).

## Build once, then copy

Don't compile the tools in every repo that uses them. Build them once, and hand out the programs:

```powershell
git checkout <a commit you have looked at>
pwsh tools/check.ps1
```

`dist` then holds the six programs and a `SHA256SUMS.txt`. Put the folder somewhere on `PATH`.

- **On another computer** they need the [Microsoft Visual C++ Redistributable](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist)
  for x64, which most Windows computers already have. The repo checkers also need git.
- **Older processors:** Blood builds for processors with AVX2, and the programs won't start without it. For others, set
  `$env:BLOOD_CPU = "x86-64"` before you build.
- **They aren't signed,** so Windows may warn about copies downloaded from the internet.

## In a git hook

`strays` is quick enough to run before every commit. Save this as `.githooks/pre-commit` in your repo:

```sh
#!/bin/sh
# Stops the commit when strays finds something, or can't check.
exec strays --allow "tests/*.exr" --max-mb 10
```

Then turn it on. Git doesn't share this setting, so everyone who clones the repo runs it once:

```powershell
git config core.hooksPath .githooks
```

It checks what is about to be committed, also with `git commit -a`, but it always looks at the whole repo. Clean up or
`--allow` what is there already, or every commit will stop. `git commit --no-verify` skips the hook, so use CI as well for
anything you want to be sure of.

## In CI

Give each tool its own step. PowerShell carries on after a program fails, and a step's result comes from its last program,
so two tools in one step can hide a failure.

```yaml
- run: strays --max-mb 10
- run: docdrift
```

- **`strays` and `docdrift`** can decide whether a build passes.
- **`branchsweep`** fits a person's own clone better, because worktrees and stashes exist only there. In CI it needs the full
  history: `fetch-depth: 0` with `actions/checkout`.
- **`mutant`** shouldn't decide. Some changes make no difference to what the code does, and those always survive. Run it
  every night, or on the files a branch changed:

```powershell
$only = git diff --name-only --diff-filter=d origin/main... -- "*.py" | ForEach-Object { "--only"; $_ }
if ($only) { mutant --test "python -m pytest -q" @only }
```

This repo's own [workflow](../.github/workflows/check.yml) shows how to install Blood with a fixed version and checksum.

## With a coding agent

The output is made for programs, so an agent can use it without help. Something like this in your `AGENTS.md` or
`CLAUDE.md` is enough:

```text
Before you commit, run `strays` and `docdrift`. Exit code 0 is clean, 1 means findings, 2 means it could not check.
Fix what they report. If a finding is wrong, say so instead of hiding it with --allow or --skip.
Never run the commands that `branchsweep` suggests without asking me.
```

For EXR files, start with `exrpeek --summary` on a folder. Frames whose headers match count as one group, so an odd frame
shows up as a second group, and `unhealthy_files` lists broken ones. Then run `exrpeek` on the files that stand out.

## Read the output

Every repo checker prints one object:

| Field | Meaning |
|---|---|
| `schema` | The tool and the version of this format, such as `strays/1`. New fields may appear without a new version |
| `repo` | The repo it checked. `strays` and `docdrift` give its top folder, the other two the path you gave |
| `clean` | `true` when `findings` is empty |
| `findings` | Each has a `code`, a `path` and a `message`. Some also have a `line` or a `command` |

Go by `code`, which stays the same, and not by `message`, which may be reworded.

| Tool | Codes |
|---|---|
| `strays` | `secret_name`, `build_output`, `backup_file`, `system_file`, `render_data`, `ignored_but_tracked`, `large_file` |
| `docdrift` | `broken_link`, `unmentioned_folder`, `unknown_flag` |
| `branchsweep` | `merged_branch`, `gone_branch`, `old_branch`, `merged_worktree`, `missing_worktree`, `old_stash` |
| `mutant` | `survived` |

`framegaps` prints one object with a list of `sequences`. `exrpeek` prints one object for each file, and
`exrpeek --schema` prints a JSON Schema for it:

| Field | Meaning |
|---|---|
| `ok` | The header could be read. If not, `error.code` says why, such as `empty_file` or `not_exr` |
| `valid` | The header follows the spec: `problems` has no entry with severity `error` |
| `complete` | All full-size pixel data is in the file. `false` for partial copies and unfinished renders |

## What each tool can't do

### strays

It goes by names and sizes and never looks inside a file, so it can't find a password in ordinary code. Use a secret scanner
for that. If a secret was ever committed, removing the file isn't enough: change the secret.

In a partial clone git may not know all sizes, and `size_unknown` counts those files.

### docdrift

It doesn't check web links or `#section` links. It checks a command's flags only if you name the command with `--command`,
because it has to run it to read its help.

### branchsweep

It goes by what git knows locally, so run `git fetch --prune` first. It never runs the commands it suggests. Read each one
before you do.

- Only fully merged branches get a delete command, and never `main`, `master`, `develop` or a remote's default branch. A
  branch that was squash-merged doesn't count as merged, because its own commits aren't in the base.
- `git worktree remove` deletes ignored files such as `.env` without asking. A worktree that holds any, apart from caches,
  gets a warning and no command.

### mutant

It works in temporary copies outside the repo and compares checksums to prove that the repo didn't change. But it runs your
tests many times, several at once, with your permissions:

- **Tests that touch something real will really touch it.** Don't use it with tests that reach a shared database, a paid
  service or fixed folders on your computer.
- The copies have no `.git` folder and none of the files git ignores, such as `.env` or `node_modules`. The tests must pass
  without them.
- Commands run without a shell. For a script, use `cmd /c`.
- It tries at most 40 changes unless you raise `--limit`, and takes about as long as that many test runs, divided by `--jobs`.

### exrpeek

It reads the header and chunk tables, never pixels, so large files are as quick as small ones. `complete` means the pixel
data is there, not that it can be decoded. Folders aren't searched recursively, and `--summary` ignores data windows,
timecodes and custom attributes when it groups files.

### framegaps

It goes by file names alone. It can't know about frames missing before the first or after the last one, so compare `first`
and `last` with the shot's range. An empty file counts as a frame. `exrpeek` finds those.

## Move to a newer Blood

Blood releases break code. `workspace.blood` names the version this repo is for, so stay on it until you have a reason to move:

1. Read the `UPGRADE.md` of the new [release](https://github.com/anomalyco/blood/releases).
2. Change the version in `workspace.blood`, and the version and checksum in `.github/workflows/check.yml`.
3. Run `pwsh tools/check.ps1`, and hand out the new programs only if it passes.
