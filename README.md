# blood-panel

Like a blood panel at the doctor's: six tests that say what is wrong, and leave the treatment to you.

These are small command-line tools written in [Blood](https://github.com/anomalyco/blood), a new programming language. We
made them to find out how well Blood works for real jobs. Four check any git repo for clutter and gaps, and two are for
VFX image sequences.

| Tool | What it finds |
|---|---|
| `strays` | Files that shouldn't be in git: build outputs, backups, renders, names that suggest secrets, very large files |
| `docdrift` | Docs that no longer match the repo: broken links, unmentioned folders, flags that don't exist |
| `branchsweep` | Leftover branches, worktrees and stashes, most with a git command to deal with them |
| `mutant` | Code your tests don't really check, by breaking it on purpose in a copy |
| `exrpeek` | What is inside OpenEXR files, and which are broken or incomplete |
| `framegaps` | Missing frames in image sequences |

**New here?** Pick a guide, or see the same pages with a rack of clickable test tubes on the
[docs site](https://byvfx.github.io/blood-panel/):

- [Use the tools in earnest](docs/production.md): git hooks, CI, coding agents, and what each tool can't do.
- [Learn Blood from this repo](docs/learn-blood.md): what to read first, a first change to make, and the traps we hit.

> [!WARNING]
> Blood is early pre-alpha, and its Windows support is experimental. These tools have been tested only on Windows 11 with
> Blood 0.0.26. Read [How far to trust them](docs/production.md#how-far-to-trust-them) before you rely on them.

## Quick start

You need 64-bit Windows and [git](https://git-scm.com), and to build the tools:

1. **Blood 0.0.26.** Follow its [Windows guide](https://github.com/anomalyco/blood/blob/v0.0.26/docs/windows-bootstrap.md#install-it).
2. **LLVM** with Clang 16 or newer, on `PATH`.
3. **Visual Studio Build Tools** with the C++ desktop workload and a Windows SDK.

In a clone of this repo, build one tool and point it at a repo of yours:

```powershell
blood build strays.main -o strays.exe
.\strays.exe C:\path\to\your\repo
```

It prints one line of JSON. This is what it says about a repo with a password file in it:

```json
{"schema":"strays/1","repo":"C:/work/demo","clean":false,"checked":2,"size_unknown":0,"findings":[{"code":"secret_name","path":".env","message":"The name suggests a password, key or token. Check what is inside."}]}
```

For a table instead, let PowerShell read the JSON:

```powershell
(.\strays.exe C:\path\to\your\repo | ConvertFrom-Json).findings | Format-Table code, path, message
```

To build all six into `dist` and run every test, use `pwsh tools/check.ps1`. It also needs PowerShell 7 and Python 3, and
takes about a minute.

## What the tools have in common

- **They only report.** None of them edits or deletes anything in the repo or folder it checks.
- **They print JSON** on standard output, and problems with running them on standard error.
- **Exit codes:** 0 means nothing found, 1 means findings, and 2 means it could not check or was used wrongly. `exrpeek`
  also uses 1 for a file it can't read.
- **They use no network**, and don't let git download anything.
- `--help` explains every option.

## Examples

```powershell
strays --allow "tests/*.exr" --max-mb 20
docdrift --skip "docs/archive/*" --command mytool=.\mytool.exe
branchsweep --days 30
mutant --test "cargo test" --build "cargo check" --only "src/parse.rs"
exrpeek --summary renders\shot010
framegaps renders\shot010
```

The four repo checkers use the current folder's repo unless you name another one.

## What is in this repo

| Folder | What it is |
|---|---|
| `strays`, `docdrift`, `branchsweep`, `mutant` | The four repo checkers |
| `upkeep` | What those four share: running git, path patterns and the JSON report |
| `exrpeek` | The EXR command |
| `exr` | The OpenEXR header parser behind it: no file access, no dependencies |
| `exr_fixtures` | Builds small EXR files for tests |
| `framegaps` | The frame finder, and the easiest code to start reading |
| `docs` | The guides, and the test with AI models |
| `tools` | Scripts that check everything, and the [docs site](tools/site/README.md) |

Ideas for more, and what we learned, are in [IDEAS.md](IDEAS.md).

## Change something

Run `pwsh tools/check.ps1` before you commit. CI runs the same script. It checks, lints and tests the code, tries the repo
checkers on repos made for the purpose, and checks this repo with its own tools.

If you change the EXR parser, also compare it with the official library. That needs a Python with the `OpenEXR` module, such
as the `hython` of Houdini 22:

```powershell
hython tools\compare_with_openexr.py dist\exrpeek.exe D:\renders
```

## Licence

[MIT](LICENSE)
