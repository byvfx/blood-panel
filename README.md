# blood-panel

Think of the blood panel you get at the doctor's: eight tests that tell you what's wrong. What you do about it is up to
you.

[Blood](https://github.com/anomalyco/blood) is a brand-new programming language, and I was curious whether you could
get real work done in it. So I built eight small command-line tools that I wanted anyway. Four of them check a git repo
for the mess that piles up over time. The other four look after VFX files: image sequences and Blender scenes.

| Tool | What it finds |
|---|---|
| `strays` | Files that shouldn't be in git: build outputs, backups, renders, names that suggest secrets, very large files |
| `docdrift` | Docs that no longer match the repo: broken links, unmentioned folders, flags that don't exist |
| `branchsweep` | Leftover branches, worktrees and stashes, most with a git command to deal with them |
| `mutant` | Code your tests don't really check, by breaking it on purpose in a copy |
| `exrpeek` | What is inside OpenEXR files, and which are broken or incomplete. Also works as an MCP server for agents |
| `framegaps` | Missing frames in image sequences |
| `blendpeek` | What is inside Blender files, and which textures and linked files are missing. Doesn't need Blender |
| `blendsweep` | Textures in a project that no Blender file uses, and old `.blend1` backups |

**New here?** Start with one of these. The [docs site](https://byvfx.github.io/blood-panel/) has the same pages, plus a
rack of test tubes to click on.

- [Running Blood Panel on a project](docs/production.md): how to run them in git hooks, in CI and with coding agents, and
  where each one falls short.
- [What I learned using Blood](docs/using-blood.md): the traps I hit, what I liked, and whether I'd use it again.
- [Can AI models write Blood?](docs/model-test.md) I gave eleven of them the docs and a compiler to find out.

> [!WARNING]
> Blood is early pre-alpha, and its Windows support is experimental. I've only tested these tools on Windows 11 with
> Blood 0.0.26. Please read [How far to trust them](docs/production.md#how-far-to-trust-them) before you rely on them.

## Quick start

You need 64-bit Windows and [git](https://git-scm.com).

Download the zip from the [latest release](https://github.com/byvfx/blood-panel/releases/latest) and unpack it. The
programs aren't signed, so Windows may warn you about them. If you'd rather not run a stranger's programs, I get it:
[build them yourself](#build-them-yourself).

Then open PowerShell in that folder and point a tool at a repo of your own. `strays` is a good first pick:

```powershell
.\strays.exe C:\path\to\your\repo
```

You get one line of JSON back. Here's what it says about a repo where somebody committed a password file:

```json
{"schema":"strays/1","repo":"C:/work/demo","clean":false,"checked":2,"size_unknown":0,"findings":[{"code":"secret_name","path":".env","message":"The name suggests a password, key or token. Check what is inside."}]}
```

That's handy for scripts and hard on the eyes. For a table, let PowerShell read it:

```powershell
(.\strays.exe C:\path\to\your\repo | ConvertFrom-Json).findings | Format-Table code, path, message
```

If a program complains about a missing `VCRUNTIME140.dll`, install the [Microsoft Visual C++
Redistributable](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist) for x64.

## Build them yourself

You need three things:

1. **Blood 0.0.26.** Follow its [Windows
   guide](https://github.com/anomalyco/blood/blob/v0.0.26/docs/windows-bootstrap.md#install-it).
2. **LLVM** with Clang 16 or newer, on `PATH`.
3. **Visual Studio Build Tools** with the C++ desktop workload and a Windows SDK.

Then clone this repo and build a tool:

```powershell
blood build strays.main -o strays.exe
```

The first build downloads four packages from the Blood project: three for the MCP server in `exrpeek`, and one that only
the tests use.

Want all eight? `pwsh tools/check.ps1` runs every test and builds them into `dist`. It takes about a minute, and also
needs PowerShell 7 and Python 3.

## What the tools have in common

- **They only report.** None of them will edit or delete anything in the repo or folder you point it at.
- **They print JSON** on standard output, and problems with running them on standard error.
- **Exit codes:** 0 means nothing found, 1 means findings, and 2 means it could not check or was used wrongly. `exrpeek`
  and `blendpeek` also use 1 for a file they can't read.
- **They stay offline**, and don't let git download anything either.
- **They explain themselves.** Every option is in `--help`.

## Examples

```powershell
strays --allow "tests/*.exr" --max-mb 20
docdrift --skip "docs/archive/*" --command mytool=.\mytool.exe
branchsweep --days 30
mutant --test "cargo test" --build "cargo check" --only "src/parse.rs"
exrpeek --summary renders\shot010
framegaps --text --range 1001-1040 renders\shot010
blendpeek --pretty scenes\shot010.blend
blendsweep --skip "references/" D:\projects\robot
```

The four repo checkers use the current folder's repo unless you name another one.

## What is in this repo

| Folder | What it is |
|---|---|
| `strays`, `docdrift`, `branchsweep`, `mutant` | The four repo checkers |
| `upkeep` | What those four share: running git and the JSON report |
| `patterns` | Paths such as `*.exr` and `tests/`, for `--skip` and `--allow` |
| `exrpeek` | The EXR command |
| `exr` | The OpenEXR header parser behind it: no file access, no dependencies |
| `exr_fixtures` | Builds small EXR files for tests |
| `framegaps` | The frame finder |
| `blendpeek`, `blendsweep` | The two Blender commands |
| `blend` | The `.blend` parser behind it: no file access, no dependencies |
| `blend_files` | What those two share: opening `.blend` files, and finding the files they use |
| `blend_fixtures` | Builds small `.blend` files for tests |
| `publish_gate` | An approval rule for work done by AI agents, with a proof in its tests. An example, not a tool |
| `houdini_dll` | Noise that moves points, as a DLL for Houdini's Python. An example, not a tool |
| `docs` | The guides, and the test with AI models |
| `tools` | Scripts that check everything and pack a release, and the [docs site](tools/site/README.md) |

Ideas for more, and what I learned, are in [IDEAS.md](IDEAS.md).

## Change something

Go ahead! Just run `pwsh tools/check.ps1` before you commit, because CI runs the same script. It lints and tests the
code, lets the repo checkers loose on repos I broke on purpose, and then checks this repo with its own tools.

If you touch the EXR parser, compare it with the official library too. That needs a Python with the `OpenEXR` module,
such as the `hython` of Houdini 22:

```powershell
hython tools\compare_with_openexr.py dist\exrpeek.exe D:\renders
```

If you touch the `.blend` parser, compare it with Blender itself. The scripts make their own sample files:

```powershell
blender --background --factory-startup --python-exit-code 1 --python tools\blender\compare_in_blender.py -- dist\blendpeek.exe
blender --background --factory-startup --python-exit-code 1 --python tools\blender\compare_sweep_in_blender.py -- dist\blendsweep.exe
```

If you touch the noise in `houdini_dll`, compare it with Rust and VEX inside Houdini. The first lines of
[`noise.rs`](tools/houdini/noise.rs) say how to build the Rust one:

```powershell
hython tools\houdini\compare_in_houdini.py target\houdini_dll.dll rust_noise.dll
```

## Licence

[MIT](LICENSE)
