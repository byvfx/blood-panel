# Learn Blood from this repo

For people who know another language and want to see Blood in small, real programs. It covers what we used, not the whole
language. Everything here is for Blood 0.0.26.

## Set up

Install Blood as the [quick start](../README.md#quick-start) says, then check that it works, from the top of this repo:

```powershell
blood check
blood test --engine native framegaps/main_tests.blood
```

`blood check` finds type and ownership errors without building anything. The second command runs one file of tests.

The compiler comes with its own manual, which always matches your version:

```powershell
blood guide            # the language
blood guide std        # the standard library
blood guide traps      # what trips people up
blood guide list       # all topics
```

Coding agents don't know Blood from their training yet. Have yours read `blood guide` first, and run `blood check` after
every edit. The compiler's messages usually say how to fix the problem. We [tried this with four models](model-test.md), and
all four wrote a working program.

## Read in this order

1. [`framegaps/sequences.blood`](../framegaps/sequences.blood): plain functions, structs, loops and `Option`.
2. [`framegaps/main.blood`](../framegaps/main.blood): a command line, files, errors and JSON.
3. [`strays`](../strays/main.blood) and [`upkeep/git.blood`](../upkeep/git.blood): running another program, and faking it in tests.
4. [`exr/parse.blood`](../exr/parse.blood): reading a binary format from files that may be damaged.
5. [`mutant/runner.blood`](../mutant/runner.blood): work in parallel.

## Five ideas that make Blood different

**1. A function says what it needs.** This one can use git and nothing else from outside:

```rust
pub fn top_folder(folder: str) -> str needs { Git } fails { GitFailed } {
    Git.run(folder, ["rev-parse", "--show-toplevel"])?.trim()
}
```

If it tried to read a file, `blood check` would refuse it.

**2. Tests can replace anything a function needs.** `provide` swaps the real thing for a fake, with no mocking library. This
is from the tests of `framegaps`, where the files exist only in memory:

```rust
provide { std.sys.MemFs, std.sys.Stdio.Capture } {
    std.sys.Fs.create_dir("/full")?
    // ...
    assert run(Args { folders: ["/full"] })? == 0
}
```

`Git` is a service of our own. [`upkeep/git.blood`](../upkeep/git.blood) declares it, and `CannedGit` in
[`mutant/mutant_tests.blood`](../mutant/mutant_tests.blood) is a fake one.

**3. Failures are in the signature.** `fails { GitFailed }` lists what can go wrong. `?` passes a failure on, `??` gives a
fallback, and `catch` handles it. A failure you forget doesn't compile.

**4. A package has a list of permissions.** `caps` in [`strays/package.blood`](../strays/package.blood) allows running
programs, reading environment variables and printing. `strays` can't open a file or a network connection by itself.

**5. Tests can make up their own input.** A test with a `random` parameter runs many times and shrinks a failure to a small
example. See "dropping any inner frame leaves exactly one gap" in
[`framegaps/main_tests.blood`](../framegaps/main_tests.blood).

## Make your first change

Teach `strays` to report the `.blend1` backups that Blender leaves behind. Start with the test. Add this at the end of
`strays/strays_tests.blood`:

```rust
test "reports Blender backups" {
    let files: Vec<File> = [File { path: "scenes/car.blend1", size: .Some(10) }]
    assert find_strays(files, [], [], 1000)[0].code == "backup_file"
}
```

Run it, and see it fail:

```powershell
blood test --engine native strays/strays_tests.blood
```

Then add `"*.blend1"` to the `BACKUPS` list in `strays/rules.blood`, and run it again. Before you commit, run
`pwsh tools/check.ps1`.

## Traps we hit

| What happens | What to do |
|---|---|
| Tests with in-memory files don't run | Use `blood test --engine native`, which needs LLVM |
| `let x = [1, 2]` isn't the `Vec` a function wants | Write the type: `let x: Vec<u64> = [1, 2]` |
| `"a" + "b"` doesn't compile | Use `"${a}${b}"`. A literal dollar sign is `$$` |
| A value from a loop can't be stored | It is only borrowed: store `x.clone()` |
| `test` can't be used as a name | It is a keyword: write `r#test` |
| `std.path.is_abs` says no to `C:\work` | It knows only Unix paths. Use `std.path.is_abs_in(std.path.host_flavor(), p)` |
| A program that times out raises an error | On Windows you get an `IoError` of kind `.TimedOut`. `timed_out` isn't set |
| Tests pass in memory but the program fails on Windows | In-memory files use Unix paths. Test paths on a real temporary folder too |
| `std.sys.Fs.list` leaves out a file on Windows | It skips names with broken Unicode (half a surrogate pair) without an error. `list_lossless` should report them, but doesn't on Windows. Only calling Windows directly does. Such names are rare, but `exrpeek` and `framegaps` miss them too |
| A `.cmd` or `.bat` file won't start | Run it through `cmd /c` |
| A tool waits forever when started without input | It is reading standard input. Check `std.sys.Stdio.is_tty(0)` first |

## Is it worth using?

After two days and six tools: the compiler and its error messages are better than its age suggests, tests are easy to write
because everything outside can be faked, and we hit no compiler bugs. Against that, releases break code, Windows support is
experimental, and there are few examples to copy from. It is a good choice for small tools you can rebuild, and too early
for anything you can't. [IDEAS.md](../IDEAS.md) has more notes.
