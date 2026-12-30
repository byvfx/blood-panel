# Learn Blood from this repo

The best way I know to pick up a language is to read small programs that do something useful, then break them. If you
already know another language, this page will get you there. It covers the parts of Blood I've used, not all of it, and
it's all about Blood 0.0.26.

## Set up

Install Blood as the [README](../README.md#build-them-yourself) says, then check that it works, from the top of this
repo:

```powershell
blood check
blood test --engine native framegaps/main_tests.blood
```

`blood check` finds type and ownership errors without building anything, and you'll be running it a lot. The second
command runs one file of tests.

The compiler comes with its own manual, and it's a good one. It always matches the version you have:

```powershell
blood guide            # the language
blood guide std        # the standard library
blood guide traps      # what trips people up
blood guide list       # all topics
```

Working with a coding agent? It hasn't seen Blood in its training yet, so have it read `blood guide` first and run
`blood check` after every edit. The compiler's messages usually say how to fix the problem. I
[tried this with four models](model-test.md), and all four wrote a working program.

## Read in this order

1. [`framegaps/sequences.blood`](../framegaps/sequences.blood): plain functions, structs, loops and `Option`.
2. [`framegaps/main.blood`](../framegaps/main.blood): a command line, files, errors and JSON.
3. [`strays`](../strays/main.blood) and [`upkeep/git.blood`](../upkeep/git.blood): running another program, and faking
   it in tests.
4. [`exr/parse.blood`](../exr/parse.blood): reading a binary format from files that may be damaged.
5. [`publish_gate/gate.blood`](../publish_gate/gate.blood) and its [tests](../publish_gate/gate_tests.blood): a small rule
   and a proof that it holds.
6. [`mutant/runner.blood`](../mutant/runner.blood): work in parallel. Save this one for last.

## Six ideas that make Blood different

**1. A function says what it needs.** This one can use git and nothing else from outside:

```rust
pub fn top_folder(folder: str) -> str needs { Git } fails { GitFailed } {
    Git.run(folder, ["rev-parse", "--show-toplevel"])?.trim()
}
```

If somebody sneaks in a line that reads a file, `blood check` refuses it.

**2. Tests can replace anything a function needs.** `provide` swaps the real thing for a fake, with no mocking library.
This is from the tests of `framegaps`, where the files exist only in memory:

```rust
provide { std.sys.MemFs, std.sys.Stdio.Capture } {
    std.sys.Fs.create_dir("/full")?
    // ...
    assert run(Args { folders: ["/full"] })? == 0
}
```

This became my favourite part. I made git a service too: [`upkeep/git.blood`](../upkeep/git.blood) declares it, and
`CannedGit` in [`mutant/mutant_tests.blood`](../mutant/mutant_tests.blood) is a fake one with canned answers.

**3. Failures are in the signature.** `fails { GitFailed }` lists what can go wrong. `?` passes a failure on, `??` gives
a fallback, and `catch` handles it. Forget one and your code doesn't compile.

**4. A package has a list of permissions,** a bit like an app on your phone. `caps` in
[`strays/package.blood`](../strays/package.blood) allows running programs, reading environment variables and printing.
`strays` can't open a file or a network connection by itself.

**5. Tests can make up their own input.** A test with a `random` parameter runs many times and shrinks a failure to a
small example. See "dropping any inner frame leaves exactly one gap" in
[`framegaps/main_tests.blood`](../framegaps/main_tests.blood).

**6. Tests can try everything.** Blood's `verify` package walks through every order of events, not just the ones you
thought of. [`publish_gate`](../publish_gate/gate.blood) decides when an AI agent's work may be published: only after a
person approved exactly that version. Here's the core of it:

```rust
pub fn Gate.approve(mut g: Gate, by: Who, version: u32) fails { Refused } {
    if by != .Person { fail Refused.NotAPerson }
    if version != g.version { fail Refused.Outdated }
    g.approved = .Some(version)
}
```

Why does it ask for the version? Suppose the agent makes an edit while you're still reading. If the button simply
approved whatever is there now, `verify` finds the hole and prints the shortest way through it:

```text
Checkpoint, Read, Edit, Approve, Publish
```

With the check in place there's no way through, in any of the 3,270 situations you can reach with up to five edits.

## Make your first change

Blender leaves `.blend1` backups all over the place, and `strays` doesn't know about them yet. Time to teach it. Start
with the test, at the end of `strays/strays_tests.blood`:

```rust
test "reports Blender backups" {
    let files: Vec<File> = [File { path: "scenes/car.blend1", size: .Some(10) }]
    assert find_strays(files, [], [], 1000)[0].code == "backup_file"
}
```

Run it and watch it fail:

```powershell
blood test --engine native strays/strays_tests.blood
```

Now add `"*.blend1"` to the `BACKUPS` list in `strays/rules.blood` and run it again. It passes, and you've changed a
Blood program. Before you commit, run `pwsh tools/check.ps1`.

## Traps I hit

I walked into every one of these.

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
| `std.sys.Fs.list` leaves out a file on Windows | It skips names with broken Unicode (half a surrogate pair) without an error. `list_lossless` should report them, but on Windows it doesn't ([known bug](https://github.com/anomalyco/blood/issues/3469)). For now, only calling Windows directly does. Such names are rare, but `exrpeek` and `framegaps` miss them too |
| A `.cmd` or `.bat` file won't start | Run it through `cmd /c` |
| A tool waits forever when started without input | It is reading standard input. Check `std.sys.Stdio.is_tty(0)` first |

## Is it worth using?

For small tools, yes. After two days and six tools, the compiler and its error messages had won me over. Tests are a
pleasure to write when everything outside can be faked. The only bug I ran into was in the standard library, not the
compiler, and that's impressive for something this young.

But releases break code, Windows support is experimental, and there's little out there to copy from. So use it for
things you could rebuild, and hold off on anything you couldn't. [IDEAS.md](../IDEAS.md) has more notes.
