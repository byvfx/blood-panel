"""Talks to `exrpeek --mcp` the way an agent's program does, over standard input and output.

    python tools/verify_mcp.py FOLDER_WITH_THE_EXES

The EXR files are made here, in a temporary folder that is deleted afterwards.
"""
import json, pathlib, queue, struct, subprocess, sys, tempfile, threading

EXE = str((pathlib.Path(sys.argv[1]) / "exrpeek.exe").resolve())
checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"\n     {ascii(detail)}"))


def exr(width=8, rows=4, note=b"", keep=None):
    """An uncompressed half-float file with one channel. `keep` cuts it short."""
    def attribute(name, kind, value): return name + b"\0" + kind + b"\0" + struct.pack("<i", len(value)) + value
    window = struct.pack("<4i", 0, 0, width - 1, rows - 1)
    header = struct.pack("<2i", 20000630, 2) + b"".join([
        attribute(b"channels", b"chlist", b"Y\0" + struct.pack("<i4B2i", 1, 0, 0, 0, 0, 1, 1) + b"\0"),
        attribute(b"compression", b"compression", b"\0"), attribute(b"dataWindow", b"box2i", window),
        attribute(b"displayWindow", b"box2i", window), attribute(b"lineOrder", b"lineOrder", b"\0"),
        attribute(b"pixelAspectRatio", b"float", struct.pack("<f", 1)), attribute(b"screenWindowCenter", b"v2f", bytes(8)),
        attribute(b"screenWindowWidth", b"float", struct.pack("<f", 1))] + ([attribute(b"notes", b"string", note)] if note else [])) + b"\0"
    row = 8 + width * 2
    first = len(header) + rows * 8
    data = header + b"".join(struct.pack("<Q", first + i * row) for i in range(rows))
    data += b"".join(struct.pack("<2i", y, width * 2) + bytes(width * 2) for y in range(rows))
    return data[:keep]


class Server:
    def __init__(self, folder):
        self.p = subprocess.Popen([EXE, "--mcp"], cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.lines, self.number = queue.Queue(), 0
        threading.Thread(target=lambda: [self.lines.put(line) for line in self.p.stdout], daemon=True).start()

    def send(self, raw):
        self.p.stdin.write(raw + b"\n")
        self.p.stdin.flush()

    def ask(self, method, **params):
        self.number += 1
        self.send(json.dumps({"jsonrpc": "2.0", "id": self.number, "method": method, "params": params}, ensure_ascii=False).encode())
        answer = json.loads(self.lines.get(timeout=20))
        assert answer["id"] == self.number, answer
        return answer

    def hello(self, version):
        answer = self.ask("initialize", protocolVersion=version, capabilities={}, clientInfo={"name": "check", "version": "1"})
        self.send(b'{"jsonrpc":"2.0","method":"notifications/initialized"}')
        return answer["result"]

    def call(self, tool, **arguments):
        result = self.ask("tools/call", name=tool, arguments=arguments)["result"]
        return result.get("isError", False), result["content"][0]["text"]

    def stop(self):
        self.p.stdin.close()
        return self.p.wait(timeout=20), self.lines.qsize(), self.p.stderr.read()


def printed(*args):
    return subprocess.run([EXE, *map(str, args)], capture_output=True, text=True, encoding="utf-8").stdout.strip()


with tempfile.TemporaryDirectory() as folder:
    shot = pathlib.Path(folder) / "shot 010 日本"
    shot.mkdir()
    for number in range(1001, 1041): (shot / f"beauty.{number}.exr").write_bytes(exr())
    (shot / "beauty.1007.exr").write_bytes(exr(width=16))
    (shot / "beauty.1013.exr").write_bytes(exr(keep=-20))
    (shot / "notes.exr").write_bytes(exr(note=b"n" * 150_000))
    good, short, noted = str(shot / "beauty.1001.exr"), str(shot / "beauty.1013.exr"), str(shot / "notes.exr")
    before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in shot.iterdir()}

    s = Server(folder)
    hello = s.hello("2025-06-18")
    version = subprocess.run([EXE, "--version"], capture_output=True, text=True).stdout.split()[-1]
    check("says who it is, with the version --version gives", hello["serverInfo"] == {"name": "exrpeek", "version": version}, hello)
    check("tells the agent where to start", "summarize_exr" in hello["instructions"], hello)
    tools = s.ask("tools/list")["result"]["tools"]
    check("lists two read-only tools", [t["name"] for t in tools] == ["inspect_exr", "summarize_exr"] and all(t["annotations"]["readOnlyHint"] for t in tools), tools)

    error, text = s.call("inspect_exr", path=good)
    check("a file in a folder with spaces and Japanese: the same as the command", not error and text == printed(good) and json.loads(text)["complete"], text)
    error, text = s.call("inspect_exr", path=short)
    check("a cut-off file is reported as incomplete", not error and json.loads(text)["complete"] is False, text)
    error, text = s.call("summarize_exr", paths=[str(shot)])
    summary = json.loads(text)
    check("a folder: the same as the command", not error and text == printed("--summary", shot), text)
    check("the odd frame has its own group, and the cut-off one is named",
          summary["files"] == 41 and [g["count"] for g in summary["groups"]] == [40, 1] and [pathlib.Path(u["path"]) for u in summary["unhealthy_files"]] == [pathlib.Path(short)], text)

    error, text = s.call("inspect_exr", path=noted, attributes=["notes"])
    check("a very long attribute is refused with advice", error and "fewer attributes" in text and len(text) < 300, text[:300])
    error, text = s.call("inspect_exr", path=noted, all_attributes=True)
    check("but fits when cut", not error and len(text) < 10_000, text[:300])
    error, text = s.call("inspect_exr", path="beauty.1001.exr")
    check("a relative path is refused", error and "full path" in text, text)
    error, text = s.call("inspect_exr", path=str(shot))
    check("a folder in the wrong tool points to the right one", error and "summarize_exr" in text, text)
    error, text = s.call("inspect_exr", path=str(shot / "none.exr"))
    check("a missing file is a normal answer", not error and json.loads(text)["error"]["code"] == "not_found", text)

    s.send(b"this is not JSON")
    check("nonsense gets an error", json.loads(s.lines.get(timeout=20))["error"]["code"] == -32700)
    s.send(b'{"jsonrpc":"2.0","id":"big","method":"' + b"x" * 5_000_000 + b'"}')
    check("a message that is too big gets an error", "error" in json.loads(s.lines.get(timeout=20)))
    check("an unknown method gets an error", s.ask("no/such")["error"]["code"] == -32601)
    check("and it still works after all that", s.call("inspect_exr", path=good) == (False, printed(good)))
    for _ in range(200): s.number += 1; s.send(json.dumps({"jsonrpc": "2.0", "id": s.number, "method": "tools/call", "params": {"name": "inspect_exr", "arguments": {"path": good}}}).encode())
    ids = [json.loads(s.lines.get(timeout=20))["id"] for _ in range(200)]
    check("200 requests at once all get their own answer", sorted(ids) == list(range(s.number - 199, s.number + 1)))
    code, left, stderr = s.stop()
    check("it stops when the agent hangs up, and wrote nothing else", (code, left, stderr) == (0, 0, b""), (code, left, stderr))

    s = Server(folder)
    modern = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}
    answer = s.ask("tools/call", name="inspect_exr", arguments={"path": good}, _meta=modern)
    check("the 2026 version of MCP works without a handshake", answer.get("result", {}).get("content", [{}])[0].get("text") == printed(good), answer)
    s.stop()

    wrong = subprocess.run([EXE, "--mcp", good], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    check("--mcp with a path is wrong use", wrong.returncode == 2 and not wrong.stdout and "--mcp" in wrong.stderr, wrong)
    check("no file was changed", before == {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in shot.iterdir()})

print(f"{sum(checks)} of {len(checks)} checks passed")
sys.exit(not all(checks))
