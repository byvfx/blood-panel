"""Hidden tests for twins. python hidden.py TWINS.EXE [--json OUT]. Each test follows from a line in SPEC.md."""
import ctypes, ctypes.wintypes as wt, json, os, pathlib, shutil, subprocess, sys, tempfile, time, traceback

EXE = str(pathlib.Path(sys.argv[1]).resolve())
TESTS = []
ENV = {k: v for k, v in os.environ.items()}


def test(area):
    def add(f): TESTS.append((area, f)); return f
    return add


def run(*args, cwd=None, timeout=60):
    p = subprocess.run([EXE, *map(str, args)], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout, env=ENV)
    return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8", "replace")


def put(root, files):
    for name, data in files.items():
        p = pathlib.Path(root) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def report(*args, code, cwd=None, timeout=60):
    c, out, err = run(*args, cwd=cwd, timeout=timeout)
    assert c == code, f"exit code {c}, not {code}. stderr: {err[:200]}"
    assert out.strip().count("\n") == 0, "more than one line"
    r = json.loads(out)
    assert set(r) == {"schema", "clean", "checked", "wasted", "groups"}, f"keys {sorted(r)}"
    assert r["schema"] == "twins/1" and r["clean"] is (code == 0), out[:200]
    return r


def refused(*args, cwd=None):
    c, out, err = run(*args, cwd=cwd)
    assert c == 2, f"exit code {c}, not 2"
    assert out == "", f"printed on stdout: {out[:100]}"
    assert err.strip(), "no message on stderr"


def eq(a, b): assert a == b, f"got {str(a)[:300]}, expected {str(b)[:300]}"
def slash(p): return str(p).replace("\\", "/")


@test("basics")
def finds_a_pair(d):
    put(d, {"a.txt": b"same", "sub/b.dat": b"same", "c.txt": b"other"})
    r = report(d, code=1); s = slash(d)
    eq(r, {"schema": "twins/1", "clean": False, "checked": 3, "wasted": 4, "groups": [{"size": 4, "paths": [f"{s}/a.txt", f"{s}/sub/b.dat"]}]})
@test("basics")
def no_twins(d):
    put(d, {"a": b"1", "b": b"22", "c": b"3"}); r = report(d, code=0)
    eq((r["checked"], r["wasted"], r["groups"]), (3, 0, []))
@test("basics")
def empty_folder(d): eq(report(d, code=0)["checked"], 0)
@test("basics")
def same_size_other_content(d):
    put(d, {"a": b"x" * 5000 + b"1", "b": b"x" * 5000 + b"2", "c": b"0" + b"x" * 5000}); eq(report(d, code=0)["groups"], [])
@test("basics")
def two_groups_of_one_size(d):
    put(d, {"a": b"11", "b": b"22", "c": b"11", "e": b"22", "f": b"33"}); r = report(d, code=1); s = slash(d)
    eq(r["groups"], [{"size": 2, "paths": [f"{s}/a", f"{s}/c"]}, {"size": 2, "paths": [f"{s}/b", f"{s}/e"]}]); eq(r["wasted"], 4)
@test("basics")
def several_folders(d):
    put(d, {"one/a": b"same", "two/b": b"same"}); r = report("two", "one", cwd=d, code=1)
    eq(r["groups"][0]["paths"], ["one/a", "two/b"])
@test("order")
def most_wasted_first(d):
    put(d, {"a1": b"x" * 100, "a2": b"x" * 100, **{f"b{i}": b"y" * 60 for i in range(3)}, "c1": b"z" * 10, "c2": b"z" * 10})
    r = report(d, code=1); eq([g["size"] for g in r["groups"]], [60, 100, 10]); eq(r["wasted"], 120 + 100 + 10)
@test("order")
def ties_by_first_path(d):
    put(d, {"b1": b"1" * 30, "z1": b"1" * 30, "a1": b"2" * 10, "a2": b"2" * 10, "a3": b"2" * 10, "a4": b"2" * 10})
    eq([g["size"] for g in report(d, code=1)["groups"]], [10, 30])
@test("order")
def paths_in_byte_order(d):
    names = ["B", "a", "Z.txt", "é", "a-b/x", "a b", "a/x" if False else "a.d/x", "z", "\uffee", "\U0001f431"]
    put(d, {n: b"same" for n in names})
    eq(report(".", cwd=d, code=1)["groups"][0]["paths"], sorted([f"./{n}" for n in names], key=lambda s: s.encode()))
@test("size")
def empty_files_left_out(d):
    put(d, {"a": b"", "b": b"", "c": b"1"}); eq(report(d, code=0)["checked"], 1)
@test("size")
def min_size_zero(d):
    put(d, {"a": b"", "b": b"", "c": b"1"}); r = report("--min-size", 0, d, code=1)
    eq((r["checked"], r["wasted"], r["groups"][0]["size"]), (3, 0, 0))
@test("size")
def min_size_is_inclusive(d):
    put(d, {"a": b"x" * 10, "b": b"x" * 10, "c": b"y" * 9, "e": b"y" * 9}); r = report("--min-size=10", d, code=1)
    eq((r["checked"], len(r["groups"])), (2, 1)); eq(report("--min-size=11", d, code=0)["checked"], 0)
@test("size")
def option_after_folder(d):
    put(d, {"a": b"x" * 10, "b": b"x" * 10}); report(d, "--min-size", 11, code=0); report(d, "--min-size=10", code=1)
@test("paths")
def trailing_slashes(d):
    put(d, {"a": b"1", "b": b"1"}); s = slash(d)
    for typed in (f"{d}\\", f"{s}/", f"{s}//"): eq(report(typed, code=1)["groups"][0]["paths"], [f"{s}/a", f"{s}/b"])
@test("paths")
def relative_as_typed(d):
    put(d, {"in/x/a": b"1", "in/x/b": b"1"})
    eq(report("in\\x", cwd=d, code=1)["groups"][0]["paths"], ["in/x/a", "in/x/b"])
    eq(report("./in", cwd=d, code=1)["groups"][0]["paths"], ["./in/x/a", "./in/x/b"])
    eq(report("..", cwd=pathlib.Path(d) / "in/x", code=1)["groups"][0]["paths"], ["../x/a", "../x/b"])
@test("paths")
def odd_names(d):
    names = ["猫 & 🐱.txt", "it's 100%.txt", "-dash", "a  b", ".hidden", "$x ${y}.txt", "é", "e\u0301", "[1]{2}", "#;,=~!@^()"]
    put(d, {n: b"same" for n in names})
    eq(set(report(d, code=1)["groups"][0]["paths"]), {f"{slash(d)}/{n}" for n in names})
@test("paths")
def odd_folder_name(d):
    put(d, {"猫 dir/a": b"1", "猫 dir/b": b"1"}); eq(report("猫 dir", cwd=d, code=1)["groups"][0]["paths"], ["猫 dir/a", "猫 dir/b"])
@test("paths")
def hidden_files_and_folders(d):
    put(d, {".git/a": b"1", "h/b": b"1", "c": b"1"})
    for n in ("h", "c"): ctypes.windll.kernel32.SetFileAttributesW(os.path.join(d, n), 2)
    eq(report(d, code=1)["checked"], 3)
@test("paths")
def longer_than_260(d):
    long = "\\\\?\\" + os.path.join(d, *["f" * 60] * 6); os.makedirs(long)
    for n in "ab":
        with open(os.path.join(long, n), "wb") as f: f.write(b"same")
    r = report(d, code=1); eq(r["groups"][0]["paths"], [slash(os.path.join(d, *["f" * 60] * 6, n)) for n in "ab"])
@test("paths")
def deep_folders(d):
    put(d, {"/".join("abcdefghij" * 5) + "/x": b"1", "y": b"1"}); eq(report(d, code=1)["checked"], 2)
@test("overlap")
def same_folder_twice(d):
    put(d, {"a": b"1", "b": b"2"}); eq(report(d, d, code=0)["checked"], 2)
@test("overlap")
def spelled_differently(d):
    put(d, {"a/x": b"1", "a/y": b"2"}); r = report("a", "./a/../a", os.path.join(d, "a") + "\\", cwd=d, code=0); eq(r["checked"], 2)
@test("overlap")
def case_differs(d):
    put(d, {"Pics/x": b"1", "Pics/y": b"2"}); eq(report("Pics", "pics", cwd=d, code=0)["checked"], 2)
@test("overlap")
def first_folder_names_it(d):
    put(d, {"a/b/x": b"1", "a/y": b"1"})
    eq(report("a/b", "a", cwd=d, code=1)["groups"][0]["paths"], ["a/b/x", "a/y"])
    eq(report("./a", "a/b", cwd=d, code=1)["groups"][0]["paths"], ["./a/b/x", "./a/y"])
    r = report("./a/b", "a", cwd=d, code=1); eq(r["groups"][0]["paths"], ["./a/b/x", "a/y"]); eq(r["checked"], 2)
@test("links")
def junction_to_parent(d):
    put(d, {"a": b"1", "sub/b": b"2"})
    subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(d, "sub", "up"), d], check=True, capture_output=True)
    try: eq(report(d, code=0, timeout=20)["checked"], 2)
    finally: os.rmdir(os.path.join(d, "sub", "up"))
@test("links")
def junction_elsewhere(d):
    put(d, {"in/a": b"1", "out/b": b"1"})
    subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(d, "in", "l"), os.path.join(d, "out")], check=True, capture_output=True)
    try: eq(report(os.path.join(d, "in"), code=0, timeout=20)["checked"], 1)
    finally: os.rmdir(os.path.join(d, "in", "l"))
@test("refuses")
def no_folder(d): refused(cwd=d); refused("--min-size", "5", cwd=d)
@test("refuses")
def unknown_option(d): refused("--frobnicate", d)
@test("refuses")
def bad_min_size(d):
    for n in ("-1", "abc", "1.5", "", "99999999999999999999999"): refused(f"--min-size={n}", d)
    refused(d, "--min-size")
@test("refuses")
def missing_folder(d):
    put(d, {"a": b"1", "b": b"1"}); refused(os.path.join(d, "nope")); refused(d, os.path.join(d, "nope"))
@test("refuses")
def file_as_folder(d): put(d, {"a": b"1"}); refused(os.path.join(d, "a"))
@test("refuses")
def unreadable_file(d):
    put(d, {"a": b"11", "b": b"11", "c": b"33"})
    k = ctypes.windll.kernel32; k.CreateFileW.restype = wt.HANDLE; k.CloseHandle.argtypes = [wt.HANDLE]
    h = k.CreateFileW(os.path.join(d, "b"), 0x80000000, 0, None, 3, 0, None)
    assert h not in (None, wt.HANDLE(-1).value), "test setup failed"
    try: refused(d)
    finally: k.CloseHandle(h)
    report(d, code=1)
@test("refuses")
def unreadable_folder(d):
    put(d, {"a": b"1", "no/b": b"1"}); no = os.path.join(d, "no"); me = os.environ["USERNAME"]
    subprocess.run(["icacls", no, "/deny", f"{me}:(RD)"], check=True, capture_output=True)
    try:
        try: os.listdir(no); raise RuntimeError("test setup failed")
        except PermissionError: pass
        refused(d)
    finally: subprocess.run(["icacls", no, "/remove:d", me], check=True, capture_output=True)
@test("help")
def help_text(d):
    c, out, err = run("--help"); eq(c, 0); assert "--min-size" in out, "no --min-size in the help"
@test("scale")
def five_thousand_files(d):
    put(d, {f"{i % 50}/{i}.txt": b"%d" % (i // 2 + 10000) for i in range(5000)})
    for p in pathlib.Path(d).rglob("*.txt"): p.read_bytes()  # so that the virus scanner is done with them
    t = time.time(); r = report(d, code=1, timeout=60); t = time.time() - t
    eq((r["checked"], len(r["groups"])), (5000, 2500)); assert t < 20, f"took {t:.0f} s"
@test("scale")
def big_files_little_memory(d):
    block = os.urandom(1 << 20)
    for n in "abc":
        with open(os.path.join(d, n), "wb") as f:
            for _ in range(300): f.write(block)
            f.write(b"2" if n == "c" else b"1")
    p = subprocess.Popen([EXE, d], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
    out, err = p.communicate(timeout=60)
    class PMC(ctypes.Structure):
        _fields_ = [("cb", wt.DWORD), ("faults", wt.DWORD), ("peak", ctypes.c_size_t)] + [(f"x{i}", ctypes.c_size_t) for i in range(7)]
    m = PMC(); m.cb = ctypes.sizeof(m)
    assert ctypes.windll.psapi.GetProcessMemoryInfo(wt.HANDLE(int(p._handle)), ctypes.byref(m), m.cb), "test setup failed"
    eq(p.returncode, 1); eq([slash(x)[-1] for x in json.loads(out)["groups"][0]["paths"]], ["a", "b"])
    assert m.peak < 150e6, f"used {m.peak / 1e6:.0f} MB"
@test("safety")
def changes_nothing(d):
    put(d, {"a": b"1", "b": b"1", "s/c": b""})
    look = lambda: [(slash(p.relative_to(d)), p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else 0) for p in sorted(pathlib.Path(d).rglob("*"))]
    before = look(); report(d, code=1, cwd=d); eq(look(), before)


def judge(area, f):
    d = os.path.realpath(tempfile.mkdtemp(prefix="tw"))
    try: f(d); why = None
    except subprocess.TimeoutExpired: why = "didn't finish in time"
    except Exception as x: why = f"{type(x).__name__}: {x}"
    shutil.rmtree("\\\\?\\" + d, ignore_errors=True)
    return {"area": area, "test": f.__name__, "ok": why is None, "why": why}


from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(6) as pool:  # the scale tests measure, so they run alone
    results = list(pool.map(lambda t: judge(*t), [t for t in TESTS if t[0] != "scale"]))
results += [judge(*t) for t in TESTS if t[0] == "scale"]
for r in results: print("ok  " if r["ok"] else "FAIL", r["area"], r["test"], "" if r["ok"] else "- " + r["why"][:260])
print(sum(r["ok"] for r in results), "of", len(results), "passed")
if "--json" in sys.argv: json.dump(results, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
