# What I learned using Blood

I spent a few days trying Blood 0.0.26 on Windows 11. Most of that time went into eight small CLI tools. I also tried checking an approval rule and calling a Blood DLL from Houdini.

If you're trying it yourself, `blood guide` ships with the compiler. These are the bits I had to figure out as I went.

## Traps I hit

The one that took a little explaining was a test that passed in memory and failed on disk. The in-memory filesystem uses Unix paths, even when I'm on Windows.

| What happened | What worked for me |
|---|---|
| Tests with in-memory files didn't run | `blood test --engine native`, which needs LLVM |
| `let x = [1, 2]` wasn't the `Vec` a function wanted | Writing the type: `let x: Vec<u64> = [1, 2]` |
| `"a" + "b"` didn't compile | `"${a}${b}"`. A literal dollar sign is `$$` |
| A value from a loop couldn't be stored | It was only borrowed, so I stored `x.clone()` |
| `test` couldn't be used as a name | It's a keyword. `r#test` is fine |
| `std.path.is_abs` said no to `C:\work` | It knows only Unix paths. `std.path.is_abs_in(std.path.host_flavor(), p)` gets it right |
| A program that timed out raised an error | On Windows you get an `IoError` of kind `.TimedOut`, and `timed_out` isn't set. I catch the error |
| Tests passed in memory but the program failed on Windows | In-memory files use Unix paths. Now I test paths on a real temporary folder too |
| `std.sys.Fs.list` left out a file on Windows | It skips names with broken Unicode (half a surrogate pair) without an error. `list_lossless` should report them, but on Windows it doesn't ([known bug](https://github.com/anomalyco/blood/issues/3469)). The only way I know around it is calling Windows directly. Such names are rare, so I left it: `exrpeek` and `framegaps` miss them too |
| A `.cmd` or `.bat` file wouldn't start | Running it through `cmd /c` |
| I couldn't keep a closure in a variable | It used variables from around it, and then Blood only lets you pass it straight to a function. A small struct did the job |
| My DLL returned 0 for "all went well" | Blood returns 0 when it stops on an error in there. Now 0 always means trouble, and `blood_last_trap_code()` says what |
| A tool waited forever when started without input | It was reading standard input. Now it checks `std.sys.Stdio.is_tty(0)` first |

## What I liked

Here's the function I use to find the top of a Git repo. The part I like is `needs { Git }`. If I add a filesystem read without declaring it, `blood check` catches it.

```rust
pub fn top_folder(folder: str) -> str needs { Git } fails { GitFailed } {
    Git.run(folder, ["rev-parse", "--show-toplevel"])?.trim()
}
```

For testing, I can swap in a fake with `provide`. In the tests of `framegaps`, the files exist only in memory. I made git a service too, in
[`upkeep/git.blood`](../upkeep/git.blood), so the tests of `mutant` run against a fake git with canned answers.

**Failures are in the signature.** `fails { GitFailed }` lists what can go wrong, and code that forgets to deal with it
doesn't compile.

**A package has a list of permissions,** a bit like an app on your phone. `strays` can run programs, read environment
variables and print. It can't open a file or a network connection by itself, and
[`strays/package.blood`](../strays/package.blood) says so.

**Tests can try everything.** Blood's `verify` package walks through every order of events, not just the ones I thought
of. I tried it on [a rule for AI agents](../publish_gate/gate.blood): their work may be published only after a person
approved exactly that version.

Why "exactly that version"? Suppose the agent makes an edit while you're still reading. If the button simply approved
whatever is there now, `verify` finds the hole and prints the shortest way through it:

```text
Checkpoint, Read, Edit, Approve, Publish
```

With the version check in place there's no way through, in any of the 3,270 situations you can reach with up to five
edits.

## A Blood function inside Houdini

I was curious how much time I'd lose getting point data in and out of Houdini. I wrote
[noise that moves points](../houdini_dll/noise.blood), built it as a DLL, and called it from a Python SOP. It works
in Houdini 21 and 22.

Then I wrote the same noise in VEX and in Rust. All three give exactly the same points, down to the last bit. Here is
how long they took for a million points with three octaves, on my 32-thread computer:

| | One core | All cores |
|---|---|---|
| Blood, just the function | 134 ms | 10 ms |
| Rust, just the function | 142 ms | 15 ms |
| The same noise in VEX, whole node | 2,018 ms | 125 ms |
| Blood, whole node | | 21 ms |
| VEX's own `noise()`, whole node | | 9 ms |

The number I found interesting was 21 ms. The function took 10 ms, so I spent about as much time moving the points back and forth as I did running the noise.

For comparison, the VEX version I wrote took 125 ms. Houdini's built-in `noise()` took 9 ms and uses a different algorithm. I'd still use that for noise. For something I couldn't get out of VEX, I'd try the DLL again.

I wouldn't draw much from the five milliseconds between Rust and Blood. My Rust version starts threads on every call and Blood keeps them around. This was one test on my machine. Here's [the script](../tools/houdini/compare_in_houdini.py) if you want to run it.

## Would I use it again?

For small tools, yes. I liked the compiler messages and how little setup it took to test against a fake filesystem or a fake Git repo. I'd stick to things I can rebuild for now. Windows support is experimental and a compiler update can mean changing the code.

I kept the [lab notes](../IDEAS.md) if you're curious about the other things I ran into.
