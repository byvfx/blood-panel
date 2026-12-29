# blood-tests

Small experiments in [Blood](https://github.com/anomalyco/blood), to find out how well it works for VFX and pipeline tools.
Project ideas are in [IDEAS.md](IDEAS.md).

| Folder | What it is |
|---|---|
| `exrpeek` | Command that reports what is inside EXR files as JSON, made for agents |
| `exr` | The OpenEXR header parser behind it: no file access, no dependencies |
| `exr_fixtures` | Builds small EXR files for tests |
| `framegaps` | Finds missing frames in a list of names like `beauty.1001.exr` |
| `strays` | Finds files that shouldn't be in git |
| `docdrift` | Finds docs that no longer match the repo |
| `branchsweep` | Finds leftover branches, worktrees and stashes |
| `mutant` | Breaks code on purpose, in copies, to find what the tests don't notice |
| `upkeep` | What those four share: running git, path patterns and the JSON report |
| `tools` | Checks `exrpeek` against the official OpenEXR library, and the four repo checkers on repos made for the purpose |

Blood is early pre-alpha. Releases break code, its Windows support is experimental, and its crypto and TLS are unaudited.

## exrpeek

```powershell
exrpeek beauty.1001.exr              # one line of JSON for each file
exrpeek --summary renders\shot010    # one object for a whole folder
exrpeek --attr owner beauty.1001.exr # one attribute, in full
exrpeek --attrs beauty.1001.exr      # every attribute, with text over 2000 bytes cut
exrpeek --schema                     # JSON Schema of the output
```

It reads only the header and chunk tables, never pixels, so large files are as quick as small ones.

**For agents:** start with `--summary` on a folder. Frames whose headers match are counted as one group, so an odd frame
shows up as a second group, and `unhealthy_files` lists broken ones. Its lists stop at 20 entries, but its counts don't.
Then run `exrpeek` on the files that stand out.

| Field | Meaning |
|---|---|
| `ok` | The header could be read. If not, `error.code` says why, such as `empty_file` or `not_exr` |
| `valid` | The header follows the spec: `problems` has no entry with severity `error` |
| `complete` | All full-size pixel data is in the file. `false` for partial copies and unfinished renders |

Exit codes: 0 every file is `ok`, `valid` and not incomplete; 1 at least one is not; 2 wrong usage.

**Limits**

- `complete` checks that the chunks are present, not that their pixels decompress.
- `--summary` ignores data windows, timecodes and custom attributes when it groups files.
- Folders are not searched recursively.
- ID manifests and unknown attribute types are listed with a `null` value.

## Repo checkers

`strays`, `docdrift`, `branchsweep` and `mutant` work on any git repo. They only report: none of them edits or deletes
anything in the repo. Each prints one JSON object with a `findings` list, and exits with 0 for clean, 1 for findings and
2 if it could not check. `--help` lists every option. They ignore `GIT_DIR` and similar variables, which git sets in
hooks, and they never let git download anything.

```powershell
strays --allow "tests/*.exr" C:\floki
docdrift --skip "docs/archive/*" --command exrpeek=.\exrpeek.exe
branchsweep --days 30 C:\floki
mutant --test "blood test --engine native" --build "blood check" --only "exr/"
```

- **`strays`** reports build outputs, backups, system files, renders, names that suggest secrets, tracked files that
  `.gitignore` leaves out, and files over 5 MB. It goes by names and sizes and never looks inside a file, so it can't find
  a password in ordinary code. In a partial clone it may not know the sizes. `size_unknown` counts those files.
- **`docdrift`** reports links to files git doesn't track, and folders missing from a README that lists most of them. It
  checks a command's flags only if you name it with `--command`, because it has to run the command to read its help. It
  doesn't check web links or `#section` links. Like `strays`, it checks the whole repo even from a subfolder.
- **`branchsweep`** gives a git command with most findings, for you to run. Only fully merged branches get a delete
  command, and never `main`, `master`, `develop` or a remote's default branch. `git worktree remove` deletes ignored
  files such as `.env` without asking, so a worktree that holds any, apart from caches, gets a warning and no command. Run
  `git fetch --prune` first, because `branchsweep` goes by what git knows locally.
- **`mutant`** makes changes such as `==` to `!=`, one at a time, and runs the tests after each. A change that no test
  notices means a missing test, or a change that makes no difference, so look at each one. It works in temporary copies
  outside the repo, refuses any other place, and compares checksums to prove that the repo didn't change. It can't stop
  your own tests from writing elsewhere. The copies have no `.git` folder and none of the files that git ignores.

## Build and test

You need Blood 0.0.26, LLVM with Clang 16 or newer, and Visual Studio's C++ tools with a Windows SDK. See Blood's
[Windows guide](https://github.com/anomalyco/blood/blob/v0.0.26/docs/windows-bootstrap.md).

```powershell
blood check
blood lint
blood test --engine native
foreach ($t in "exrpeek", "framegaps", "strays", "docdrift", "branchsweep", "mutant") { blood build "$t.main" -o "$t.exe" }
hython tools\compare_with_openexr.py exrpeek.exe D:\renders
python tools\verify_upkeep.py .
```

`compare_with_openexr.py` needs a Python with the `OpenEXR` module. Houdini 22's `hython` has one.
`verify_upkeep.py` needs PowerShell 7, and a Python whose path has no spaces.
