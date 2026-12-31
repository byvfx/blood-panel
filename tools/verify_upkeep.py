"""Checks strays, docdrift, branchsweep and mutant on real repos, and framegaps and blendsweep on real folders, all made for the purpose.

    python tools/verify_upkeep.py FOLDER_WITH_THE_EXES

Every repo is made in a new temporary folder, which is deleted afterwards. Each tool must find exactly what was planted,
stay quiet once that is fixed, and leave every byte of the repo, .git included, as it was.
"""
import hashlib, json, os, pathlib, shutil, stat, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

from sample_blend import blend

EXES = pathlib.Path(sys.argv[1]).resolve()
# In a git hook, variables such as GIT_DIR would send every git command here to the real repo.
ENV = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_") and k.upper() != "PYTHONDONTWRITEBYTECODE"}
ENV.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
ENV.update({f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in (("NAME", "t"), ("EMAIL", "t@example.com"))})
checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"\n     {detail}"))


def git(repo, *args, days_ago=0):
    when = f"{int(time.time()) - days_ago * 86400} +0000"
    env = {**ENV, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    return subprocess.run(["git", "-C", str(repo), *args], env=env, check=True, capture_output=True, text=True, encoding="utf-8").stdout


def make_repo(base, name, files):
    repo = base / name
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    put(repo, files)
    git(repo, "add", "-A", "-f")
    git(repo, "commit", "-q", "-m", "first")
    return repo


def put(repo, files):
    for path, content in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_bytes(content if isinstance(content, bytes) else content.encode())


def fingerprint(repo):
    return {str(p.relative_to(repo)): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
            for p in repo.rglob("*") if p.is_file()}


def run(tool, repo, *args, env=ENV):
    before = fingerprint(repo)
    p = subprocess.run([str(EXES / f"{tool}.exe"), *args, str(repo)], cwd=repo, env=env, capture_output=True, text=True, encoding="utf-8")
    check(f"{tool} {' '.join(args)[:40]} left the repo untouched", fingerprint(repo) == before)
    return p.returncode, json.loads(p.stdout) if p.stdout else None, p.stderr


def found(report):
    return sorted((f["code"], f["path"]) for f in report["findings"])


def strays(base):
    stray = {"a b/.env": "x", "é/old.bak": "x", "Cargo.toml": "", "target/x.d": "", "r/b.1001.exr": "x", "big.bin": os.urandom(1_200_000), "logs/a.log": "x"}
    repo = make_repo(base, "strays", {"README.md": "x", ".env.example": "x", ".gitignore": "logs/\n", **stray})
    put(repo, {"untracked.bak": "x"})
    code, report, _ = run("strays", repo, "--max-mb", "1")
    want = sorted([("secret_name", "a b/.env"), ("backup_file", "é/old.bak"), ("build_output", "target/x.d"), ("render_data", "r/b.1001.exr"),
                   ("large_file", "big.bin"), ("ignored_but_tracked", "logs/a.log")])
    check("strays finds what was planted", code == 1 and found(report) == want, (code, report))
    code, report, _ = run("strays", repo, *sum((["--allow", p] for p in (".env", "*.bak", "target/", "*.exr", "*.log")), []))
    check("strays is quiet when everything is allowed", code == 0 and report["clean"], report)
    code, report, _ = run("strays", repo / "a b", "--max-mb", "1")
    check("strays checks the whole repo from a subfolder", code == 1 and found(report) == want, report)
    hooked = make_repo(base, "hooked", {"a.txt": "x"})
    put(hooked, {".git/hooks/pre-commit": f"#!/bin/sh\n'{(EXES / 'strays.exe').as_posix()}' --max-mb 1\n"})
    commit = lambda *args: subprocess.run(["git", "-C", str(hooked), "commit", "-q", "-m", "x", *args], env=ENV, capture_output=True, text=True, encoding="utf-8")
    put(hooked, {".env": "x"})
    git(hooked, "add", ".env")
    check("a pre-commit hook with strays stops a staged .env", commit().returncode == 1)
    git(hooked, "rm", "-q", "--cached", ".env")
    put(hooked, {"a.txt": b"x" * 2_000_000})
    for args in (["-a"], ["a.txt"]):
        p = commit(*args)
        check(f"the hook sees what commit {args[0]} is about to commit", p.returncode == 1 and "large_file" in p.stdout + p.stderr, p)
    put(hooked, {"a.txt": "small"})
    check("the hook lets a clean commit through", commit("-a").returncode == 0)
    other = make_repo(base, "other", {"a": "x"})
    code, report, _ = run("strays", repo, "--max-mb", "1", env={**ENV, "GIT_DIR": str(other / ".git"), "GIT_INDEX_FILE": str(other / ".git" / "index")})
    check("strays checks the repo it was given, whatever GIT_DIR says", code == 1 and found(report) == want, report)
    git(repo, "config", "uploadpack.allowFilter", "true")
    partial = base / "partial"
    subprocess.run(["git", "clone", "-q", "--no-checkout", "--filter=blob:none", repo.as_uri(), str(partial)], env=ENV, check=True, capture_output=True)
    git(partial, "read-tree", "HEAD")
    # `run` checks that nothing was downloaded into .git.
    code, report, err = run("strays", partial)
    check("strays names what it can in a partial clone", code == 1 and report["size_unknown"] == report["checked"] and ("secret_name", "a b/.env") in found(report), report or err)


def docdrift(base):
    repo = make_repo(base, "docdrift", {
        "README.md": "[a](docs/a%20b.md) [gone](docs/gone.md) [case](DOCS/a%20b.md)\n`src/`, `docs`\n```sh\nstrays --allow x --nope\n```\n",
        "docs/a b.md": "[up](../src/m.c)", "src/m.c": "", "extra/x": ""})
    known = ["--command", f"strays={EXES / 'strays.exe'}"]
    code, report, _ = run("docdrift", repo, *known)
    got = [(f["code"], f.get("line")) for f in report["findings"]]
    check("docdrift finds what was planted", code == 1 and sorted(got, key=str) == sorted([("broken_link", 1), ("broken_link", 1), ("unknown_flag", 4), ("unmentioned_folder", None)], key=str), report)
    put(repo, {"README.md": "[a](docs/a%20b.md)\n`src/`, `docs`, `extra`\n`strays --allow x`\n"})
    code, report, _ = run("docdrift", repo, *known)
    check("docdrift is quiet once it is fixed", code == 0, report)
    put(repo, {"README.md": "`src/`, `docs`, `extra`\n> ```\n> [a](gone)\n> ```\n\n    [b](gone)\n\ntext <!-- [c](gone) -->\n`git commit --quiet --no-edit`\n"})
    code, report, err = run("docdrift", repo, "--command", "git commit=git commit -h")
    check("docdrift skips examples and knows git's flags", code == 0, report or err)
    code, report, err = run("docdrift", repo, "--command", "git commit=git log --bogus")
    check("docdrift doesn't take an error for help", code == 2 and "--bogus" in err, (code, report, err))
    code, report, _ = run("docdrift", repo / "docs")
    check("docdrift checks the whole repo from a subfolder", code == 0 and report["checked"] == 2, report)


def branchsweep(base):
    remote = make_repo(base, "remote", {"a": "1"})
    repo = base / "clone's" / "my repo"
    repo.parent.mkdir()
    subprocess.run(["git", "clone", "-q", str(remote), str(repo)], env=ENV, check=True, capture_output=True)
    git(repo, "commit", "-q", "--allow-empty", "-m", "second")
    git(repo, "push", "-q", "origin", "HEAD:refs/heads/main2")
    def branch(name, start, days_ago=0, commit=True):
        git(repo, "switch", "-q", "-c", name, start)
        if commit:
            put(repo, {f"{name.replace('/', '_')}.txt": name})
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", name, days_ago=days_ago)
    branch("feat/merged$(x)", "main")
    branch("squashed", "main")
    git(repo, "push", "-q", "-u", "origin", "squashed")
    branch("ancient", "main", days_ago=200)
    branch("busy", "main")
    branch("in-tree", "main")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "m", "feat/merged$(x)", "in-tree")
    git(repo, "branch", "fresh")
    git(remote, "branch", "-D", "squashed")
    git(repo, "fetch", "-q", "--prune")
    git(repo, "worktree", "add", "-q", str(base / "tree one"), "in-tree")
    git(repo, "worktree", "add", "-q", "--detach", str(base / "lost"))
    shutil.rmtree(base / "lost", onerror=force)
    put(repo, {"a": "stashed"})
    git(repo, "stash", days_ago=100)
    code, report, err = run("branchsweep", repo, "--base", "main")
    want = [("gone_branch", "squashed"), ("merged_branch", "feat/merged$(x)"), ("merged_branch", "in-tree"), ("merged_worktree", (base / "tree one").as_posix()),
            ("missing_worktree", (base / "lost").as_posix()), ("old_branch", "ancient"), ("old_stash", "stash@{0}")]
    check("branchsweep finds what was planted", code == 1 and found(report) == want, report or err)
    check("branchsweep gives no command for a path with a quote", all("command" not in f for f in report["findings"]), report)
    plain = base / "plain repo"
    shutil.move(str(repo), str(plain))
    git(plain, "worktree", "repair", str(base / "tree one"))
    code, report, err = run("branchsweep", plain, "--base", "main")
    commands = [f["command"] for f in report["findings"] if "command" in f]
    check("branchsweep gives a command for each finding", len(commands) == 7, report)
    # The commands have to work when pasted into PowerShell, in the order given.
    results = [subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", c], env=ENV, capture_output=True, text=True) for c in commands]
    check("every printed command works in PowerShell", all(r.returncode == 0 for r in results), [(c, r.stderr) for c, r in zip(commands, results)])
    left = set(git(plain, "branch", "--format=%(refname:short)").split())
    check("the commands deleted only merged branches", left == {"main", "fresh", "squashed", "ancient", "busy"}, left)
    check("the stash is still there", "stash@{0}" in git(plain, "stash", "list"))
    flow = make_repo(base, "flow", {"a": "1", ".gitignore": ".env\nnode_modules/\n"})
    for name in ("caches", "secrets"):
        git(flow, "branch", name)
        git(flow, "worktree", "add", "-q", str(base / name), name)
        put(base / name, {"node_modules/x": "x"})
    put(base / "secrets", {".env": "the only copy"})
    git(flow, "switch", "-q", "-c", "develop")
    git(flow, "commit", "-q", "--allow-empty", "-m", "work")
    code, report, err = run("branchsweep", flow, "--base", "develop")
    check("branchsweep never suggests deleting main", code == 1 and "main" not in [f["path"] for f in report["findings"]], report or err)
    removes = {pathlib.Path(f["path"]).name: "command" in f for f in report["findings"] if f["code"] == "merged_worktree"}
    check("branchsweep doesn't offer to delete an ignored .env", removes == {"caches": True, "secrets": False}, report)


def force(remove, path, _):
    os.chmod(path, stat.S_IWRITE)
    remove(path)


CODE = """def grade(score, bonus):
    total = score + bonus
    if total >= 50:
        return "pass"
    return "fail"


def countdown(n):
    while n > 0 and n != -1:
        n -= 1
    return n
"""
WEAK = "import calc\nassert calc.grade(60, 5) == 'pass'\nassert calc.grade(60, -20) == 'fail'\nassert calc.countdown(3) == 0\n"


def mutant(base):
    repo = make_repo(base, "mutant", {"calc.py": CODE, "test_calc.py": WEAK, ".gitignore": "secret.txt\n"})
    put(repo, {"secret.txt": "ignored files stay out of the copies"})
    work = base / "work"
    work.mkdir()
    # Without -B, because Python's cached bytecode must not hide a change either.
    python = pathlib.Path(sys.executable).as_posix()
    test = ["--test", f"{python} test_calc.py", "--work", str(work)]
    if " " in sys.executable:
        sys.exit("run this with a Python whose path has no spaces")
    code, report, err = run("mutant", repo, *test, "--jobs", "3")
    check("mutant gives a report", report, err)
    if not report:
        return
    survivors = [(f["line"], f["message"]) for f in report["findings"]]
    code2, one_copy, _ = run("mutant", repo, *test, "--jobs", "1")
    check("mutant gives the same answer with one copy", one_copy and one_copy["findings"] == report["findings"], (report, one_copy))
    marker = "import os, sys\nsys.exit(any(k in os.environ for k in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE')))\n"
    hooked = make_repo(base, "hooked", {"a.py": "x = 1 == 1\n", "test_a.py": marker})
    outside = {"GIT_DIR": str(repo / ".git"), "GIT_WORK_TREE": str(repo), "GIT_INDEX_FILE": str(repo / ".git" / "index")}
    code2, hidden, err2 = run("mutant", hooked, "--test", f"{python} test_a.py", "--work", str(work), env={**ENV, **outside})
    check("mutant doesn't send tests to another repo", code2 == 1 and hidden["possible"] == 1, (hidden, err2))
    code2, _, err2 = run("mutant", repo, "--test", "cmd /c exit 0", "--build", f"{python} -c import(calc)", "--work", str(work))
    check("mutant stops when the build already fails", code2 == 2 and "before anything is broken" in err2, err2)
    # Worked out by hand: the test never uses a total of exactly 50, and `n != -1` can't matter from 3 down.
    check("mutant finds the weak spots", code == 1 and any(line == 3 for line, _ in survivors), (report, err))
    check("mutant sees a loop that never ends", report and report["timed_out"] >= 1, report)
    check("mutant's numbers add up", report["tried"] == report["caught"] + report["timed_out"] + report["invalid"] + len(report["findings"]), report)
    # Repeat every survivor by hand.
    changes = [m.split("`")[1::2] for _, m in survivors]
    honest = True
    for (line, _), (old, new) in zip(survivors, changes):
        lines = CODE.splitlines()
        lines[line - 1] = lines[line - 1].replace(old, new, 1)
        trial = base / "by hand"
        put(trial, {"calc.py": "\n".join(lines) + "\n", "test_calc.py": WEAK})
        honest &= subprocess.run([sys.executable, "-B", "test_calc.py"], cwd=trial, capture_output=True).returncode == 0
    check("each survivor also survives by hand", honest and changes, survivors)
    listing = subprocess.run(["pwsh", "-NoProfile", "-Command", "(Get-CimInstance Win32_Process -Filter \"Name like 'python%'\").CommandLine"], capture_output=True, text=True).stdout
    check("mutant leaves no hung test running", "test_calc.py" not in listing, listing)
    check("mutant deletes its copies", not any(work.iterdir()), list(work.iterdir()))
    code, _, err = run("mutant", repo, "--test", f"{python} -c exit(1)", "--work", str(work))
    check("mutant stops when tests already fail", code == 2 and "before anything is broken" in err and not any(work.iterdir()), err)
    inside = repo / "sub"
    inside.mkdir()
    link = base / "link"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(inside)], check=True, capture_output=True)
    for place in (repo, inside, link, str(inside).upper(), f"{work}\\..\\mutant"):
        code, _, err = run("mutant", repo, "--test", "cmd /c exit 0", "--work", str(place))
        check(f"mutant refuses copies in the repo ({pathlib.Path(place).name})", code == 2 and "inside the repo" in err and not any(inside.iterdir()), (code, err))
    os.rmdir(link)
    put(repo, {"sub/b.py": "x = 1 == 1\n"})
    code, _, err = run("mutant", inside, "--test", "cmd /c exit 0", "--work", str(repo))
    check("mutant refuses copies in the repo when it checks a subfolder", code == 2 and "inside the repo" in err, (code, err))


def framegaps(base):
    def frames(name, first, last, missing=()):
        put(base, {f"{name}.{i}.exr": "" for i in range(first, last + 1) if i not in missing})
        return base / name.split("/")[0]

    def ask(*args, stdin=None):
        p = subprocess.run([str(EXES / "framegaps.exe"), *map(str, args)], cwd=base, input=stdin, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout

    holes = [*range(1005, 1011), 1023, *range(1030, 1037)]
    shot = frames("shot é/beauty", 1001, 1040, holes)
    early = frames("early/beauty", 1005, 1035)
    before = fingerprint(base)
    code, out = ask(shot)
    want = [{"first": 1005, "last": 1010}, {"first": 1023, "last": 1023}, {"first": 1030, "last": 1036}]
    check("framegaps finds ranges and single frames", code == 1 and json.loads(out)["sequences"][0]["missing"] == want, (code, out))
    code, out = ask("--text", shot)
    check("framegaps --text is readable", code == 1 and out.endswith("beauty.#.exr  1001-1040  missing 14: 1005-1010, 1023, 1030-1036\n"), (code, out))
    code, out = ask("--text", "--each", shot)
    check("framegaps --each lists every frame", code == 1 and out.endswith("missing 14: " + ", ".join(map(str, holes)) + "\n"), (code, out))
    code, out = ask("--text", early)
    check("framegaps finds no gaps in a render that stopped early", code == 0 and out.endswith("1005-1035  no gaps\n"), (code, out))
    code, out = ask("--text", "--range", "1001-1040", early)
    check("framegaps --range finds what is missing at both ends", code == 1 and out.endswith("1005-1035  missing 9: 1001-1004, 1036-1040\n"), (code, out))
    code, out = ask("--text", stdin="a.1.exr\na.3.exr\n")
    check("framegaps reads names from a pipe", code == 1 and out == "a.#.exr  1-3  missing 1: 2\n", (code, out))
    for args in (["--each"], ["--range", "1040-1001"], ["--range", "1001"]):
        code, out = ask(*args, shot)
        check(f"framegaps refuses {' '.join(args)}", code == 2 and not out, (code, out))
    check("framegaps left the folders untouched", fingerprint(base) == before)


def blendsweep(base):
    def ask(*args, cwd=base):
        p = subprocess.run([str(EXES / "blendsweep.exe"), *map(str, args)], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
        return p.returncode, p.stdout, p.stderr

    def codes(out): return [(f["code"], f["path"]) for f in json.loads(out)["findings"]]

    project = base / "Projekt é"
    put(project, {"a.blend": blend(["//tex\\Wood é.png", str(project / "tex/full.png")]), "sub/b.blend": blend(["//../tex/up.png"]), "a.blend1": blend([]),
                  "load.py": 'x = "script.png"\n', **{f"tex/{n}.png": "x" for n in ("wood é", "full", "up", "script", "lost")}})
    want = [("unused_texture", "tex/lost.png"), ("maybe_unused", "tex/script.png"), ("old_backup", "a.blend1")]
    before = fingerprint(base)
    code, out, _ = ask(project)
    check("blendsweep finds the texture nobody uses", code == 1 and codes(out) == want and json.loads(out)["used"] == 3, (code, out))
    for name, args, cwd in (("the current folder", [], project), ("a relative path", ["Projekt é"], base), ("a path in capitals", [str(project).upper()], base)):
        code, out, _ = ask(*args, cwd=cwd)
        check(f"blendsweep says the same for {name}", codes(out) == want, (code, out))
    check("blendsweep left the project untouched", fingerprint(base) == before)
    loop = project / "loop"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(loop), str(project)], check=True, capture_output=True)
    code, out, err = ask(project)
    loop.rmdir()
    check("blendsweep doesn't follow a link in circles", codes(out) == want and json.loads(out)["links_not_followed"] == 1 and "loop" in err, (code, out, err))
    put(project, {"half.blend": blend(["//tex/lost.png"])[:-900]})
    code, out, _ = ask(project)
    check("blendsweep calls nothing unused while a file is cut short", codes(out) == [("unreadable_blend", "half.blend"), ("old_backup", "a.blend1")], (code, out))
    for name, target in (("without .blend files", project / "tex"), ("that is a file", project / "a.blend"), ("that isn't there", base / "none")):
        code, out, err = ask(target)
        check(f"blendsweep exits with 2 for a folder {name}", code == 2 and not out and err.startswith("blendsweep: "), (code, out, err))


def main():
    base = pathlib.Path(tempfile.mkdtemp(prefix="verify-upkeep-")).resolve()
    try:
        folders = []
        for part in (strays, docdrift, branchsweep, mutant, framegaps, blendsweep):
            folder = base / part.__name__
            folder.mkdir()
            folders.append((part, folder))
        with ThreadPoolExecutor(6) as pool:
            for job in [pool.submit(part, folder) for part, folder in folders]:
                job.result()
        outside = base / "nothing"
        outside.mkdir()
        for tool, args in (("strays", []), ("docdrift", []), ("branchsweep", []), ("mutant", ["--test", "x"])):
            p = subprocess.run([str(EXES / f"{tool}.exe"), *args, str(outside)], env=ENV, capture_output=True, text=True)
            check(f"{tool} exits with 2 outside a repo", p.returncode == 2 and not p.stdout and p.stderr, p)
    finally:
        shutil.rmtree(base, onerror=force)
    print(f"{sum(checks)} of {len(checks)} checks passed")
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
