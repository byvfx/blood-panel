# What I learned using Blood

I built eight small tools, one proof and a DLL for Houdini in Blood 0.0.26, on Windows. These are my notes from doing that: what tripped me
up, what I liked, and whether I'd use it again. It only covers the parts of Blood I've used. For the whole language, the
compiler comes with its own manual, `blood guide`, and it's a good one.

## Traps I hit

I walked into every one of these.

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

**A function says what it needs.** This one can use git and nothing else from outside. If a line that reads a file
sneaks in, `blood check` refuses it:

```rust
pub fn top_folder(folder: str) -> str needs { Git } fails { GitFailed } {
    Git.run(folder, ["rev-parse", "--show-toplevel"])?.trim()
}
```

**Tests can fake all of it.** This became my favourite part. `provide` swaps the real thing for a fake, with no mocking
library. In the tests of `framegaps`, the files exist only in memory. I made git a service too, in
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

I also wondered whether Blood could do some real number crunching where I work: in Houdini. So I wrote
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

What I make of that:

- **Blood is about as fast as Rust here.** Don't read much into the 15 ms: my Rust version starts new threads on every
  call, while Blood keeps its threads around.
- **It beats VEX that I write myself** by about six times, even with the copying.
- **It doesn't beat what's already in Houdini.** VEX's own noise is different noise, but it's what I'd normally use, and
  it's twice as fast. Half of the Blood node's time goes into copying the points out of Houdini and back.

So for noise there's no reason to bother. For something VEX doesn't have, I'd consider it. It's one test on one
computer, and [the script](../tools/houdini/compare_in_houdini.py) is there if you want your own numbers.

## Would I use it again?

For small tools, yes. After three days and eight tools, the compiler and its error messages had won me over. Tests are a
pleasure to write when everything outside can be faked. The only bug I ran into was in the standard library, not the
compiler, and that's impressive for something this young.

But releases break code, Windows support is experimental, and there's little out there to copy from. So I'd use it for
things I could rebuild, and hold off on anything I couldn't. My [lab notes](../IDEAS.md) have
the smaller findings.
