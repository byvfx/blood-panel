"""Runs the seven tools on planted samples and saves what they print, for the docs site.

    python tools/site/capture.py dist           # writes specimens.json
    python tools/site/capture.py dist --check   # fails if the programs now print something else

Everything on the site that looks like output comes from here, so it can't drift from the programs.
"""
import json, os, pathlib, struct, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
DIST = pathlib.Path(sys.argv[1]).resolve()
ENV = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
ENV.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
ENV.update({f"GIT_{who}_{what}": v for who in ("AUTHOR", "COMMITTER") for what, v in (("NAME", "t"), ("EMAIL", "t@example.com"))})


def put(folder, files):
    for path, content in files.items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_bytes(content if isinstance(content, bytes) else content.encode())


def git(repo, *args, days_ago=0):
    when = f"{int(time.time()) - days_ago * 86400} +0000"
    env = {**ENV, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    subprocess.run(["git", "-C", str(repo), *args], env=env, check=True, capture_output=True)


def exr(width=16, height=8):
    """A small uncompressed OpenEXR file with one half-float channel."""
    def attr(name, kind, data):
        return name.encode() + b"\0" + kind.encode() + b"\0" + struct.pack("<i", len(data)) + data
    window = struct.pack("<4i", 0, 0, width - 1, height - 1)
    head = struct.pack("<II", 20000630, 2)
    head += attr("channels", "chlist", b"Y\0" + struct.pack("<iB3xii", 1, 0, 1, 1) + b"\0")
    head += attr("compression", "compression", b"\0") + attr("dataWindow", "box2i", window) + attr("displayWindow", "box2i", window)
    head += attr("lineOrder", "lineOrder", b"\0") + attr("pixelAspectRatio", "float", struct.pack("<f", 1))
    head += attr("screenWindowCenter", "v2f", struct.pack("<2f", 0, 0)) + attr("screenWindowWidth", "float", struct.pack("<f", 1)) + b"\0"
    line = 8 + width * 2
    table = b"".join(struct.pack("<Q", len(head) + 8 * height + y * line) for y in range(height))
    return head + table + b"".join(struct.pack("<ii", y, width * 2) + bytes(width * 2) for y in range(height))


def blend(images, library, linked):
    """A small Blender 5.2 file with one scene. Its map describes only the fields used here."""
    name = lambda code, text: struct.pack("<QQ72s", 0, library_at if code == "ID" else 0, (text if code == "ID" else code + text).encode())
    library_at = 9
    structs = {
        "ID": (88, [("void", "*next"), ("Library", "*lib"), ("char", "name[72]")]),
        "RenderData": (40, [("int", "sfra"), ("int", "efra"), ("int", "xsch"), ("int", "ysch"), ("short", "size"), ("short", "frs_sec"), ("float", "frs_sec_base"), ("char", "engine[16]")]),
        "Scene": (128, [("ID", "id"), ("RenderData", "r")]),
        "Image": (168, [("ID", "id"), ("char", "name[72]"), ("short", "source"), ("char", "_pad[6]")]),
        "Library": (160, [("ID", "id"), ("char", "name[72]")]),
        "FileGlobal": (16, [("char", "subvstr[4]"), ("short", "subversion"), ("short", "minversion"), ("Scene", "*curscene")]),
    }
    sizes = {"char": 1, "short": 2, "int": 4, "float": 4, "void": 0, **{s: n for s, (n, _) in structs.items()}}
    types, names, shapes = list(sizes), [], b""
    for s, (_, fields) in structs.items():
        shapes += struct.pack("<HH", types.index(s), len(fields))
        for kind, field in fields:
            shapes += struct.pack("<HH", types.index(kind), len(names))
            names.append(field)
    pad = lambda data: data + bytes(-len(data) % 4)
    texts = lambda list: pad(struct.pack("<I", len(list)) + b"".join(t.encode() + b"\0" for t in list))
    dna = b"SDNANAME" + texts(names) + b"TYPE" + texts(types) + b"TLEN" + pad(b"".join(struct.pack("<H", n) for n in sizes.values()))
    dna += b"STRC" + struct.pack("<I", len(structs)) + shapes
    block = lambda code, shape, at, data: struct.pack("<4sIQqq", code.encode(), list(structs).index(shape), at, len(data), 1) + data
    out = b"BLENDER17-01v0502" + block("GLOB", "FileGlobal", 0, struct.pack("<4shhQ", b"  44", 44, 405, 1))
    out += block("SC", "Scene", 1, name("SC", "Scene") + struct.pack("<iiiihhf16s", 1001, 1096, 1920, 1080, 100, 24, 1, b"CYCLES"))
    for path in images:
        out += block("IM", "Image", 2, name("IM", path.rpartition("/")[2]) + struct.pack("<72sh6x", path.encode(), 1))
    out += block("LI", "Library", library_at, name("LI", library.rpartition("/")[2]) + struct.pack("<72s", library.encode()))
    out += b"".join(block("ID", "ID", 3, name("ID", item)) for item in linked)
    return out + block("DNA1", "ID", 0, dna) + block("ENDB", "ID", 0, b"")


def capture(base):
    repo = base / "demo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    put(repo, {
        "README.md": "# demo\n\nThe code is in `src`, the tests are in `tests`.\nSee the [setup guide](docs/setup.md).\n\nTidy up with `strays --fix`.\n",
        ".gitignore": ".env.local\n*.log\n",
        ".env": "PASSWORD=hunter2\n", "debug.log": "x\n", "src/price.py": "def discount(total):\n    return total >= 100\n",
        "src/price.py.bak": "old\n", "assets/plate.1001.exr": exr(), "tests/test_price.py": "import sys\nsys.path.insert(0, 'src')\nimport price\nassert price.discount(150)\nassert not price.discount(50)\n",
    })
    git(repo, "add", "-A", "-f")
    git(repo, "commit", "-q", "-m", "first", days_ago=400)
    git(repo, "branch", "login-page")
    git(repo, "worktree", "add", "-q", "-b", "new-logo", str(base / "demo-logo"))
    put(base / "demo-logo", {".env.local": "KEY=only copy\n"})
    git(repo, "switch", "-q", "-c", "old-idea")
    git(repo, "commit", "-q", "--allow-empty", "-m", "try something", days_ago=300)
    git(repo, "switch", "-q", "main")
    git(repo, "commit", "-q", "--allow-empty", "-m", "carry on")
    shot = base / "shot010"
    put(shot, {f"beauty.{n}.exr": exr() for n in (1001, 1002, 1005, 1006)})
    put(shot, {"beauty.1006.exr": exr()[:-120]})
    scenes = base / "scenes"
    scene = blend(["//tex/wood.png", "//tex/rust.png"], "//../assets/crane.blend", ["OBCrane", "MAPaint"])
    put(scenes, {"shot010.blend": scene, "tex/wood.png": b"x", "shot020.blend": scene[:-900]})

    def run(tool, *args, target=repo):
        p = subprocess.run([str(DIST / f"{tool}.exe"), *args, target.as_posix()], cwd=base, env=ENV, capture_output=True, text=True, encoding="utf-8")
        text = p.stdout.replace(base.as_posix(), "C:/work").replace(str(base), "C:\\work").replace(json.dumps(str(base))[1:-1], "C:\\\\work")
        if p.returncode != 1:
            sys.exit(f"{tool}: expected findings, got exit code {p.returncode}\n{p.stdout}{p.stderr}")
        # Most tools print one object. blendpeek prints one for each file.
        lines = [json.loads(line) for line in text.splitlines()]
        return lines if len(lines) > 1 else lines[0]

    python = pathlib.Path(sys.executable).as_posix()
    out = {
        "strays": run("strays"),
        "docdrift": run("docdrift", "--command", f"strays={DIST / 'strays.exe'}"),
        "branchsweep": run("branchsweep"),
        "mutant": run("mutant", "--test", f"{python} tests/test_price.py", "--only", "src/"),
        "exrpeek": run("exrpeek", "--summary", target=shot),
        "framegaps": run("framegaps", target=shot),
        "blendpeek": run("blendpeek", target=scenes),
    }
    helps = {t: subprocess.run([str(DIST / f"{t}.exe"), "--help"], capture_output=True, text=True, encoding="utf-8", check=True).stdout for t in out}
    return {t: {"report": r, "help": helps[t]} for t, r in out.items()}


if __name__ == "__main__":
    # Git makes its files read-only, which stops Windows from deleting them.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        base = pathlib.Path(tmp).resolve()
        result = json.dumps(capture(base), indent=1, ensure_ascii=False) + "\n"
        for p in base.rglob("*"):
            if p.is_file(): p.chmod(0o666)
    saved = HERE / "specimens.json"
    if "--check" in sys.argv:
        if saved.read_text(encoding="utf-8") != result:
            sys.exit("specimens.json is out of date. Run: python tools/site/capture.py dist")
        print("ok: the output on the site is what the programs print")
    else:
        saved.write_text(result, encoding="utf-8", newline="\n")
        print("wrote", saved)
