"""Asks models on OpenRouter to write `twins` in Blood, then scores what they built with the hidden tests.

    python tools/model_test/run.py                       every model in models.json
    python tools/model_test/run.py --only qwen4-35b-fp8  one of them (repeat --only for more)
    python tools/model_test/run.py --score-only --out D  score an earlier run again

A model whose provider is "ollama" runs on this computer instead, for free.

Needs Windows, Blood, LLVM and the key in the environment variable OPENROUTER_API_KEY or OPENROUTER. Runs cost money:
--max-usd stops a model that gets too expensive.

The models don't get a shell. They can only use the tools below, inside their own folder, and the programs they build run
with a time limit, a memory limit and an environment without the key. That is not a sandbox: such a program could still
do whatever you can do.
"""
import argparse, concurrent.futures, ctypes, ctypes.wintypes as wt, json, os, pathlib, posixpath, re, shutil, subprocess, sys
import tempfile, threading, time, urllib.error, urllib.request, winreg

HERE = pathlib.Path(__file__).resolve().parent
BLOOD = pathlib.Path(shutil.which("blood") or sys.exit("blood is not on PATH")).resolve().parent.parent
LLVM = pathlib.Path(shutil.which("clang") or r"C:\Program Files\LLVM\bin\clang.exe").parent
COMMANDS = {"guide", "new", "load", "check", "lint", "test", "bench", "show", "build", "run", "map", "rewrite"}
MAX_OUTPUT = 24_000  # characters of one tool result
KEEP = ("SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "TEMP", "TMP", "USERPROFILE", "USERNAME", "APPDATA",
        "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "NUMBER_OF_PROCESSORS",
        "PROCESSOR_ARCHITECTURE")
# Blood crashed when several copies started at the same moment, so the models take turns with the compiler.
COMPILER = threading.Lock()
PRINT = threading.Lock()
# Only for an entry with "help" in models.json. It makes the test easier, so its score belongs in another table.
HELP = """
Some advice, because others got stuck here. Blood looks a little like Rust, but it isn't: don't write Rust from memory, and
look up what you need with `blood guide` and `blood show`. Start with a tiny program that builds, add one small thing at a
time, and build after every change. When the compiler refuses something, read its message and fix that before you go on."""
SAME_FILE = "written, but this is exactly what the file held before. Build it now, and fix the first thing the compiler refuses."


def say(name, text):
    with PRINT: print(f"{time.strftime('%H:%M:%S')} {name:<22} {text}", flush=True)


# ---- running programs -------------------------------------------------------------------------------------------------

def child_env():
    env = {k: v for k, v in os.environ.items() if k.upper() in KEEP}
    root = os.environ["SYSTEMROOT"]
    env["PATH"] = os.pathsep.join([str(LLVM), str(BLOOD / "bin"), rf"{root}\System32", root])
    env["BLOOD_JOBS"] = "4"
    return env


class Limits(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", wt.DWORD),
                ("min_set", ctypes.c_size_t), ("max_set", ctypes.c_size_t), ("processes", wt.DWORD),
                ("affinity", ctypes.c_size_t), ("priority", wt.DWORD), ("scheduling", wt.DWORD),
                ("io", ctypes.c_uint64 * 6), ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]


kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.CreateJobObjectW.restype = wt.HANDLE
kernel.SetInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
kernel.AssignProcessToJobObject.argtypes = [wt.HANDLE, wt.HANDLE]
kernel.CloseHandle.argtypes = [wt.HANDLE]


def execute(command, cwd, timeout, memory_gb, env=None):
    """Runs a program and everything it starts under one limit. Returns (exit code or None, output, note)."""
    job = kernel.CreateJobObjectW(None, None)
    limits = Limits(flags=0x2000 | 0x100, process_memory=int(memory_gb * 2**30))  # kill on close, memory per process
    if not kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
        raise OSError("could not set the limits")
    note = ""
    with tempfile.TemporaryFile() as out:
        try:
            p = subprocess.Popen([str(c) for c in command], cwd=cwd, env=env or child_env(), stdin=subprocess.DEVNULL,
                                 stdout=out, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
            if not kernel.AssignProcessToJobObject(job, int(p._handle)) and p.poll() is None:
                p.kill(); raise OSError("could not apply the limits")
            end = time.time() + timeout
            while p.poll() is None:
                if time.time() > end: note = f"stopped after {timeout} s"; break
                if os.fstat(out.fileno()).st_size > 50_000_000: note = "stopped: it printed over 50 MB"; break
                time.sleep(0.02)
            code = p.poll()
        finally:
            kernel.CloseHandle(job)  # ends whatever still runs
        if code is None: p.wait()
        out.seek(0)
        return code, out.read(2_000_000).decode("utf-8", "replace"), note


# ---- the tools a model gets -------------------------------------------------------------------------------------------

class Refused(Exception): pass


def tool(name, description, **properties):
    required = [k for k, v in properties.items() if not v.pop("optional", False)]
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties, "required": required}}}


def text(d, **more): return {"type": "string", "description": d, **more}
def whole(d): return {"type": "integer", "description": d, "optional": True}
def texts(d): return {"type": "array", "items": {"type": "string"}, "description": d}


TOOLS = [
    tool("blood", f"Run the blood command in C:/work. Allowed: {', '.join(sorted(COMMANDS))}. Returns the exit code and output.",
         args=texts('The arguments, such as ["guide", "traps"] or ["build", "twins.main", "-o", "twins.exe"]')),
    tool("run_twins", "Run the twins.exe that you built in C:/work.", args=texts("The arguments for twins"),
         cwd=text("Folder to run it in, C:/work if not given", optional=True)),
    tool("read_file", "Read a text file in C:/work or BLOOD/.", path=text("The file"),
         offset=whole("First line, counted from 1"), limit=whole("How many lines")),
    tool("write_file", "Create or overwrite a file in C:/work. Makes its folders.", path=text("The file"), content=text("All of it")),
    tool("edit_file", "Replace text that occurs exactly once in a file in C:/work.", path=text("The file"),
         old=text("The text to replace"), new=text("The new text")),
    tool("delete", "Delete a file or folder in C:/work.", path=text("What to delete")),
    tool("list_files", "List a folder in C:/work or BLOOD/, subfolders included.", path=text("The folder")),
    tool("search", "Search files in C:/work or BLOOD/ with a regular expression.", pattern=text("The regular expression"),
         path=text("A file or folder")),
]


def is_link(p):
    """True for symbolic links and junctions, also ones that lead nowhere."""
    try: return bool(os.lstat(p).st_file_attributes & 0x400)
    except OSError: return False


def walk(top):
    """All files below a folder, without following links or looking into Blood's own folders."""
    for folder, folders, names in os.walk(top):
        folders[:] = sorted(f for f in folders if f not in (".blood", ".blood-db", "target") and not is_link(os.path.join(folder, f)))
        for n in sorted(names): yield pathlib.Path(folder, n)


class Bench:
    """One model's folder, and the only ways it can touch the computer."""

    def __init__(self, work, help=False):
        self.work, self.waited, self.compiles, self.help = work.resolve(), 0.0, [], help
        home = pathlib.Path(os.environ["USERPROFILE"])
        self.hide = [(self.work, "C:/work"), (BLOOD, "BLOOD"), (home, "~")]

    def path(self, typed, write=False, base=None):
        p = str(typed).replace("\\", "/")
        if re.match(r"(?i)c:/work(/|$)", p): p = str(self.work) + p[7:]
        elif re.match(r"BLOOD(/|$)", p): p = str(BLOOD) + p[5:]
        full = pathlib.Path(os.path.realpath(os.path.join(base or self.work, p)))
        if full.is_relative_to(self.work) or (not write and full.is_relative_to(BLOOD)): return full
        raise Refused(f"{typed} is outside C:/work" + ("" if write else " and BLOOD/"))

    def argument(self, a, base=None):
        """Changes C:/work and BLOOD to the real folders, and refuses a path that leads anywhere else."""
        a = str(a)
        flag, eq, value = a.partition("=") if a.startswith("-") else ("", "", a)
        v = value.replace("\\", "/")
        if re.match(r"(?i)[a-z]:|/", v) or re.match(r"BLOOD(/|$)", v) or ".." in v.split("/"):
            real = str(self.path(value, base=base))
            if ".." not in v.split("/"): value = real + ("/" if v.endswith("/") else "")
        return flag + eq + value

    def clean(self, s):
        """What a model reads must not tell it, or its host, whose computer this is."""
        for real, shown in self.hide:
            parts = [re.escape(x) for x in str(real).replace("\\", "/").split("/")]
            s = re.sub(r"(?:\\\\\?\\)?" + r"[\\/]+".join(parts), lambda _: shown, s, flags=re.I)
        return s

    def call(self, name, a):
        f = getattr(self, "do_" + name, None)
        if f is None: return f"error: there is no tool named {name}"
        try: s = f(**a)
        except Refused as x: s = f"refused: {x}"
        except TypeError as x: s = f"error: wrong arguments: {x}"
        except (OSError, ValueError, re.error) as x: s = f"error: {x}"
        s = self.clean(s)
        if len(s) > MAX_OUTPUT: s = s[:MAX_OUTPUT] + f"\n[cut: {len(s) - MAX_OUTPUT} more characters]"
        return s or "(nothing)"

    def do_blood(self, args):
        if not isinstance(args, list) or not args: raise Refused("args must be a list, such as [\"guide\"]")
        args = [str(x) for x in args]
        if args[0] == "blood": args = args[1:]
        if not args or args[0] not in COMMANDS: raise Refused("allowed commands: " + ", ".join(sorted(COMMANDS)))
        if any(x.split("=")[0] == "--db" for x in args): raise Refused("--db is not available")
        command = [BLOOD / "bin/blood.exe", args[0], *(self.argument(x) for x in args[1:])]
        t = time.time()
        with COMPILER:
            self.waited += time.time() - t
            code, out, note = execute(command, self.work, 180, 8)
        if args[0] in ("check", "build", "test", "run", "load"): self.compiles.append((args[0], code))
        return f"exit code {code}{', ' + note if note else ''}\n{out}"

    def do_run_twins(self, args, cwd=None):
        if not isinstance(args, list): raise Refused("args must be a list")
        exe = self.work / "twins.exe"
        if not exe.is_file(): raise Refused("there is no C:/work/twins.exe yet")
        base = self.path(cwd or ".", write=True)
        code, out, note = execute([exe, *(self.argument(x, base) for x in args)], base, 60, 2)
        return f"exit code {code}{', ' + note if note else ''}\n{out}"

    def do_read_file(self, path, offset=1, limit=2000):
        lines = self.path(path).read_text("utf-8", "replace").splitlines()
        start = max(int(offset or 1), 1) - 1
        return "\n".join(lines[start:start + int(limit or 2000)])

    def do_write_file(self, path, content):
        p = self.path(path, write=True); p.parent.mkdir(parents=True, exist_ok=True)
        new = str(content).encode("utf-8", "replace"); same = self.help and p.is_file() and p.read_bytes() == new
        p.write_bytes(new); return SAME_FILE if same else "written"

    def do_edit_file(self, path, old, new):
        p = self.path(path, write=True); s = p.read_text("utf-8"); n = s.count(old) if old else 0
        if n != 1: raise Refused(f"the old text occurs {n} times, not once")
        p.write_bytes(s.replace(old, new).encode("utf-8")); return "edited"

    def do_delete(self, path):
        # Of a link, delete the link itself and not what it leads to.
        name = str(path).replace("\\", "/").rstrip("/")
        link = self.path(os.path.dirname(name) or ".", write=True) / os.path.basename(name)
        if is_link(link):
            try: os.rmdir(link)
            except NotADirectoryError: os.unlink(link)
            return "deleted the link"
        p = self.path(path, write=True)
        if p == self.work: raise Refused("that is your whole folder")
        shutil.rmtree(p) if p.is_dir() else p.unlink(); return "deleted"

    def files(self, path):
        p = self.path(path)
        if p.is_file(): yield p; return
        if not p.is_dir(): raise Refused(f"{path} does not exist")
        yield from walk(p)

    def do_list_files(self, path="."):
        return "\n".join(f"{str(f).replace(chr(92), '/')}  {f.stat().st_size}" for f in self.files(path))

    def do_search(self, pattern, path="."):
        find, hits = re.compile(pattern), []
        for f in self.files(path):
            if f.stat().st_size > 2_000_000: continue
            for i, line in enumerate(f.read_text("utf-8", "replace").splitlines(), 1):
                if find.search(line): hits.append(f"{str(f).replace(chr(92), '/')}:{i}: {line[:300]}")
                if len(hits) >= 200: return "\n".join(hits) + "\n[only the first 200]"
        return "\n".join(hits)


# ---- talking to OpenRouter --------------------------------------------------------------------------------------------

def api_key():
    """Also looks where Windows keeps the variables, for a key that was set after this terminal was opened."""
    places = [(winreg.HKEY_CURRENT_USER, "Environment"),
              (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")]
    for name in ("OPENROUTER_API_KEY", "OPENROUTER"):
        if os.environ.get(name): return os.environ[name].strip()
        for root, path in places:
            try:
                with winreg.OpenKey(root, path) as k: return winreg.QueryValueEx(k, name)[0].strip()
            except OSError: pass
    sys.exit("Set the environment variable OPENROUTER_API_KEY first.")


def ask(url, key, body):
    """One request. Tries again when the host is busy, and never lets another host answer instead."""
    data = json.dumps(body).encode()
    for attempt in range(8):
        try:
            r = urllib.request.Request(url + "/chat/completions", data, {
                "Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "model-test/1"})
            with urllib.request.urlopen(r, timeout=600) as f: answer = json.load(f)
            error = answer.get("error") or (not answer.get("choices") and {"message": "no choices"}) \
                or answer["choices"][0].get("error")
            if not error: return answer
            code, why = error.get("code"), str(error.get("message"))
        except urllib.error.HTTPError as x: code, why = x.code, x.read(2000).decode("utf-8", "replace")
        except (OSError, ValueError) as x: code, why = None, f"{type(x).__name__}: {x}"
        if code in (400, 401, 402, 403, 404): break
        time.sleep(min(5 * 2**attempt, 90))
    raise RuntimeError(f"OpenRouter: {code} {why[:600]}")


def ask_ollama(entry, messages, url="http://127.0.0.1:11434"):
    """The same for a model in Ollama, on this computer or another one. Ollama's own API, because the other one can't set the context size."""
    def theirs(m):
        m = {k: v for k, v in m.items() if k != "tool_call_id"}
        if "tool_calls" in m:
            m["tool_calls"] = [{"function": {"name": c["function"]["name"], "arguments": json.loads(c["function"]["arguments"])}}
                               for c in m["tool_calls"]]
        return m
    body = {"model": entry["model"], "messages": [theirs(m) for m in messages], "tools": TOOLS, "stream": False,
            "options": {"num_ctx": entry["context"], "num_predict": 16_000}}
    r = urllib.request.Request(url + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=900) as f: a = json.load(f)
    m = {"role": "assistant", "content": a["message"].get("content") or "", "thinking": a["message"].get("thinking")}
    calls = a["message"].get("tool_calls") or []
    m["tool_calls"] = [{"id": f"call_{len(messages)}_{i}", "type": "function", "function": {
        "name": c["function"]["name"], "arguments": json.dumps(c["function"].get("arguments") or {})}} for i, c in enumerate(calls)]
    return {"provider": "Ollama", "choices": [{"message": m, "finish_reason": a.get("done_reason")}],
            "usage": {"prompt_tokens": a.get("prompt_eval_count", 0), "completion_tokens": a.get("eval_count", 0), "cost": 0}}


def shrink(messages, tokens, room):
    """Once the conversation fills most of the room, clears the oldest of what the model can do without: tool results, its
    own thinking, and copies of files it has written again since. Returns how many."""
    if tokens < room * 0.7: return 0
    spare, dropped, newest = (tokens - room * 0.4) * 3.5, 0, {}
    def written(m):
        for c in m.get("tool_calls") or []:
            if c["function"]["name"] == "write_file":
                a = json.loads(c["function"]["arguments"] or "{}")
                yield c, a, posixpath.normpath(str(a.get("path")).replace("\\", "/").removeprefix("C:/work/")).lower()
    for m in messages:
        for c, _, path in written(m): newest[path] = c
    for m in messages[2:-8]:
        if spare <= 0: break
        if m["role"] == "tool" and len(m["content"]) > 300:
            spare -= len(m["content"]); dropped += 1
            m["content"] = "[This old result was removed to save room. Run the tool again if you need it.]"
        if len(m.get("thinking") or "") > 300: spare -= len(m.pop("thinking")); dropped += 1
        for c, a, path in written(m):
            if newest[path] is not c and len(str(a.get("content"))) > 300:
                spare -= len(str(a["content"])); dropped += 1
                c["function"]["arguments"] = json.dumps({**a, "content": "[An old version, removed to save room. You wrote this file again later.]"})
    return dropped


def bake(entry, folder, options, key):
    """Lets one model work until it says it is done or hits a limit. Everything is kept in log.jsonl."""
    name, work = entry["name"], folder / "work"
    work.mkdir(parents=True); shutil.copy(HERE / "SPEC.md", work)
    bench, log = Bench(work, entry.get("help", False)), open(folder / "log.jsonl", "w", encoding="utf-8")
    messages = [{"role": "system", "content": "You are a careful programmer. Work with the tools until the task is done."},
                {"role": "user", "content": (HERE / "PROMPT.md").read_text("utf-8") + (HELP if entry.get("help") else "")}]
    for m in messages: log.write(json.dumps(m) + "\n")
    r = {**entry, "turns": 0, "calls": 0, "bad_calls": 0, "nudges": 0, "dropped": 0, "usd": 0.0, "tokens_in": 0,
         "tokens_out": 0, "served_by": [], "end": None}
    start, room = time.time(), min(entry["context"], 200_000)
    try:
        while r["end"] is None:
            # Some models only think before they answer when they are asked to.
            think = {"reasoning": {"enabled": True}} if entry.get("thinking") else {}
            answer = ask_ollama(entry, messages, options.ollama) if entry["provider"] == "ollama" else ask(options.url, key, {"model": entry["model"], "messages": messages, "tools": TOOLS, "max_tokens": 32_000, **think,
                "provider": {"only": [entry["provider"]], "allow_fallbacks": False, "require_parameters": True}})
            choice, usage = answer["choices"][0], answer.get("usage") or {}
            r["turns"] += 1; r["usd"] += usage.get("cost") or 0
            r["tokens_in"] += usage.get("prompt_tokens", 0); r["tokens_out"] += usage.get("completion_tokens", 0)
            if answer.get("provider") not in r["served_by"]: r["served_by"].append(answer.get("provider"))
            said = {k: v for k, v in choice["message"].items() if k in ("content", "tool_calls", "reasoning_details", "thinking") and v}
            message = {"role": "assistant", "content": "", **said}
            messages.append(message)
            log.write(json.dumps({**message, "finish": choice.get("finish_reason"), "usage": usage, "at": time.time() - start}) + "\n")
            for c in message.get("tool_calls") or []:
                r["calls"] += 1; fn = c["function"]
                try:
                    a = json.loads(fn["arguments"] or "{}")
                    if not isinstance(a, dict): raise ValueError("the arguments are not an object")
                    result = bench.call(fn["name"], a)
                except ValueError as x:
                    r["bad_calls"] += 1; at = getattr(x, "pos", 0)
                    result = (f"error: nothing was done, because the arguments are not valid JSON: {x}. It went wrong here: "
                              f"{fn['arguments'][max(at - 80, 0):at + 40]!r}. Inside a JSON string, write \" as \\\" and a new line as \\n.")
                    fn["arguments"] = "{}"  # some hosts refuse a conversation with broken JSON in it
                messages.append({"role": "tool", "tool_call_id": c["id"], "content": result})
                log.write(json.dumps(messages[-1]) + "\n")
            log.flush()
            if not message.get("tool_calls"):
                # Some models announce the next step and stop, or get cut off. They get two reminders.
                cut = choice.get("finish_reason") == "length"
                full = usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0) >= entry["context"] - 100
                if r["nudges"] == 2 or (not cut and (work / "twins.exe").is_file()): r["end"] = "done" if not cut else "cut off, out of room" if full else "cut off, answer too long"
                else:
                    r["nudges"] += 1
                    messages.append({"role": "user", "content": "Your answer was cut off. Please go on, in smaller steps." if cut else
                                     "There is no twins.exe in C:/work yet. Please go on, using the tools."})
                    log.write(json.dumps(messages[-1]) + "\n")
            if r["turns"] % 10 == 0: say(name, f"turn {r['turns']}, ${r['usd']:.2f}, {len(bench.compiles)} compiler runs")
            minutes = (time.time() - start - bench.waited) / 60
            if r["end"] is None and r["turns"] >= options.max_turns: r["end"] = f"stopped at {options.max_turns} turns"
            if r["end"] is None and r["usd"] >= options.max_usd: r["end"] = f"stopped at ${options.max_usd:g}"
            if r["end"] is None and minutes >= options.max_minutes: r["end"] = f"stopped at {options.max_minutes} minutes"
            r["dropped"] += shrink(messages, usage.get("prompt_tokens", 0), room)
    except Exception as x: r["end"] = f"broke off: {bench.clean(f'{type(x).__name__}: {x}')}"
    finally: log.close()
    r["seconds"] = round(time.time() - start - bench.waited); r["waited"] = round(bench.waited)
    r["compiler_runs"] = len(bench.compiles); r["compiler_failures"] = sum(code != 0 for _, code in bench.compiles)
    (folder / "run.json").write_text(json.dumps(r, indent=1), "utf-8")
    say(name, f"{r['end']}: {r['turns']} turns, ${r['usd']:.2f}")


# ---- scoring ----------------------------------------------------------------------------------------------------------

def score(folder):
    """Builds a copy of the sources, without leftovers of the model's own tests, and runs the hidden tests on it.
    One at a time, because two of the tests measure."""
    r = json.loads((folder / "run.json").read_text("utf-8")); work, exe = folder / "work", folder / "scored.exe"
    sources = pathlib.Path(tempfile.mkdtemp(prefix="sources-", dir=folder)); exe.unlink(missing_ok=True)
    if work.is_dir():
        for f in walk(work):
            if f.suffix in (".blood", ".lock"):
                to = sources / f.relative_to(work); to.parent.mkdir(parents=True, exist_ok=True); shutil.copy(f, to)
    code, out, note = execute([BLOOD / "bin/blood.exe", "build", "twins.main", "-o", exe], sources, 300, 8)
    (folder / "build.log").write_text(out, "utf-8")
    r.update(builds=code == 0 and exe.is_file(), passed=0, of=None, failed=[])
    if r["builds"]:
        _, out, note = execute([sys.executable, HERE / "hidden.py", exe, "--json", folder / "tests.json"], folder, 900, 2,
                               {**child_env(), "PYTHONUTF8": "1"})
        (folder / "tests.log").write_text(out + note, "utf-8")
        tests = json.loads((folder / "tests.json").read_text())
        r.update(passed=sum(t["ok"] for t in tests), of=len(tests), failed=[t["test"] for t in tests if not t["ok"]])
    (folder / "result.json").write_text(json.dumps(r, indent=1), "utf-8")
    say(folder.name, f"{r['passed']} of {r['of']} passed" if r["builds"] else "does not build")
    return r


def table(results):
    rows = ["| Model | Quantization | Hidden tests passed | Compiler runs that failed | Time | Cost | How it ended |", "|---|---|---|---|---|---|---|"]
    for r in results:
        cost = "free, local" if r["provider"] == "ollama" else f"${r['usd']:.2f}"
        passed = f"{r['passed']} of {r['of']}" if r["builds"] else "doesn't build" if r["turns"] else "never started"
        rows.append(f"| {r['title']} | {(r['quantization'] or '').upper() or 'not stated'} | {passed} | "
                    f"{r['compiler_failures']} of {r['compiler_runs']} | {r['seconds'] // 60} min {r['seconds'] % 60} s | {cost} | {r['end']} |")
    return "\n".join(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--only", action="append", metavar="NAME", help="a name from models.json")
    p.add_argument("--repeat", type=int, default=1, help="runs per model")
    p.add_argument("--out", type=pathlib.Path, help="folder for the results, a new one in C:/Temp if not given")
    p.add_argument("--score-only", action="store_true")
    p.add_argument("--max-usd", type=float, default=1.5, help="per run")
    p.add_argument("--max-minutes", type=float, default=45, help="per run")
    p.add_argument("--max-turns", type=int, default=200, help="per run")
    p.add_argument("--ollama", default="http://127.0.0.1:11434", metavar="URL", help="where Ollama runs")
    p.add_argument("--url", default="https://openrouter.ai/api/v1", help=argparse.SUPPRESS)
    o = p.parse_args()
    out = (o.out or pathlib.Path(r"C:\Temp\blood-model-test") / time.strftime("%Y%m%d-%H%M%S")).resolve()
    if not o.score_only:
        entries = json.loads((HERE / "models.json").read_text("utf-8"))
        unknown = set(o.only or []) - {e["name"] for e in entries}
        if unknown: sys.exit(f"Not in models.json: {', '.join(sorted(unknown))}")
        jobs = [(e, out / (e["name"] + (f"-{i + 1}" if o.repeat > 1 else ""))) for i in range(o.repeat)
                for e in entries if not o.only or e["name"] in o.only]
        for _, folder in jobs:
            if folder.exists(): sys.exit(f"{folder} exists already")
        online = any(e["provider"] != "ollama" for e, _ in jobs)
        key = api_key() if online and "openrouter.ai" in o.url else "none"
        print(f"Results go to {out}", flush=True)
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            for f in [pool.submit(bake, e, folder, o, key) for e, folder in jobs]: f.result()
    results = [score(f.parent) for f in sorted(out.glob("*/run.json"))]
    (out / "results.md").write_text(table(results) + "\n", "utf-8")
    print("\n" + table(results))


if __name__ == "__main__": main()
