# blood-tests

Small experiments in [Blood](https://github.com/anomalyco/blood), to find out how well it works for VFX and pipeline tools.
Project ideas are in [IDEAS.md](IDEAS.md).

| Folder | What it is |
|---|---|
| `exrpeek` | Command that reports what is inside EXR files as JSON, made for agents |
| `exr` | The OpenEXR header parser behind it: no file access, no dependencies |
| `exr_fixtures` | Builds small EXR files for tests |
| `framegaps` | Finds missing frames in a list of names like `beauty.1001.exr` |
| `tools` | Compares `exrpeek` with the official OpenEXR library |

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

## Build and test

You need Blood 0.0.26, LLVM with Clang 16 or newer, and Visual Studio's C++ tools with a Windows SDK. See Blood's
[Windows guide](https://github.com/anomalyco/blood/blob/v0.0.26/docs/windows-bootstrap.md).

```powershell
blood check
blood lint
blood test --engine native
blood build exrpeek.main -o exrpeek.exe
hython tools\compare_with_openexr.py exrpeek.exe D:\renders
```

The last command needs a Python with the `OpenEXR` module. Houdini 22's `hython` has one.
