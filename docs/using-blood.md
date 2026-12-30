# What I learned using Blood

I built six small tools and one proof in Blood 0.0.26, on Windows. These are my notes from doing that: what tripped me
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

## Would I use it again?

For small tools, yes. After two days and six tools, the compiler and its error messages had won me over. Tests are a
pleasure to write when everything outside can be faked. The only bug I ran into was in the standard library, not the
compiler, and that's impressive for something this young.

But releases break code, Windows support is experimental, and there's little out there to copy from. So I'd use it for
things I could rebuild, and hold off on anything I couldn't. My [lab notes](../IDEAS.md) have
the smaller findings.
