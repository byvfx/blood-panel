"""Builds the docs site from docs/, IDEAS.md and the captured output in specimens.json.

    python tools/site/build_site.py [OUT]     # writes _site/, and fails on a broken link between its pages

Needs the `markdown` package. The result is plain HTML, CSS and JS for any static host.
"""
import html, json, pathlib, re, shutil, sys

import markdown

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
GITHUB = "https://github.com/byvfx/blood-panel"
e = html.escape

NAV = [("index.html", "Home"), ("tools.html", "The panel"), ("production.html", "Use the tools"), ("using-blood.html", "Using Blood"), ("model-test.html", "AI test"), ("notes.html", "Lab notes")]
# Name, cap colour, how full the tube is, what it tests, one line about it, how to run it.
TOOLS = [
    ("strays", "#8e6bbf", 62, "What did I accidentally commit?", "Checks tracked filenames and sizes for things like .env files, renders and backups. It doesn't read the contents.", "strays"),
    ("docdrift", "#e0a526", 74, "Do the docs still match the repo?", "Checks links, folders and documented command flags against the repo and each command's own help.", "docdrift --command mytool=.\\mytool.exe"),
    ("branchsweep", "#3f9a5f", 50, "What did I leave behind?", "Lists old branches, worktrees and stashes. Review the suggested commands before running them.", "branchsweep --days 30"),
    ("mutant", "#d8483e", 82, "Would the tests catch a change?", "Makes one small change in a copy of the repo and runs your tests. If they still pass, you can see exactly what changed.", 'mutant --test "python -m pytest -q"'),
    ("exrpeek", "#4b86c9", 58, "Is the EXR complete?", "Reads EXR headers and checks for incomplete files without decoding the pixels. You can also run it as an MCP server.", "exrpeek --summary renders\\shot010"),
    ("framegaps", "#8b9096", 69, "Which frames are missing?", "Checks the numbers in the filenames. Give it the shot range if you want to catch frames missing at either end.", "framegaps renders\\shot010"),
    ("blendpeek", "#d9782d", 54, "Which files does this scene need?", "Lists missing textures and linked files in a .blend without opening Blender.", "blendpeek scenes\\shot010.blend"),
    ("blendsweep", "#2f9c95", 66, "Which textures might be unused?", "Lists old Blender backups and textures I couldn't match to a scene. Check the paths before deleting anything.", "blendsweep D:\\projects\\robot"),
]


# Where a long name may break on a narrow screen.
LABELS = {"docdrift": "doc<wbr>drift", "exrpeek": "exr<wbr>peek", "branchsweep": "branch<wbr>sweep", "framegaps": "frame<wbr>gaps", "blendpeek": "blend<wbr>peek", "blendsweep": "blend<wbr>sweep"}


def rows(tool, report):
    """What a report says, as (code, where, message, command)."""
    if tool == "exrpeek":
        texts = {"missing_chunks": "Pixel data is missing.", "truncated": "The file ends too early."}
        return [(c, f["path"], texts[c], None) for f in report["unhealthy_files"] for c in f["codes"]]
    if tool == "blendpeek":
        out = []
        for f in report:
            if not f["complete"]: out.append(("cut_short", f["path"], "The file ends too early.", None))
            out += [("missing", m["resolved"], f"This {m['kind'].replace('_', ' ')} isn't there.", None) for m in f["missing"] or []]
        return out
    if tool == "framegaps":
        return [("missing", s["name"], f"Frames {g['first']} to {g['last']} are missing.", None) for s in report["sequences"] for g in s["missing"]]
    return [(f["code"], f["path"] + (f":{f['line']}" if "line" in f else ""), f["message"], f.get("command")) for f in report["findings"]]


def tube(cap, fill):
    """A blood tube with a coloured cap. The level goes from 0 to 100."""
    top = 196 - fill * 1.25
    return f'''<svg viewBox="0 0 64 214" aria-hidden="true">
<rect x="13" y="38" width="38" height="168" rx="19" class="glass"/><rect x="13" y="38" width="38" height="30" class="glass"/>
<path d="M16 {top:.0f}q16 5 32 0V187a16 16 0 0 1-32 0Z" class="blood"/><ellipse cx="32" cy="{top:.0f}" rx="16" ry="3" class="surface"/>
<path d="M20 46v138" class="shine"/>
<rect x="8" y="6" width="48" height="38" rx="5" fill="{cap}"/><path d="M16 10v30M24 10v30M32 10v30M40 10v30M48 10v30" class="ridge"/><rect x="8" y="6" width="48" height="8" rx="4" class="captop"/></svg>'''


def report_html(tool, about, specimen, level="h2"):
    report = specimen["report"]
    body = "".join(
        f'<tr><td data-l="Result"><code>{e(c).replace("_", "_<wbr>")}</code></td><td data-l="Where">{e(w)}</td><td data-l="Remark">{e(m)}'
        + (f"<pre><code>{e(cmd)}</code></pre>" if cmd else "") + '</td><td data-l="Flag"><b class="high">High</b></td></tr>' for c, w, m, cmd in rows(tool, report))
    return f'''<{level}>{e(tool)}</{level}><p>{e(about)}</p>
<table class="stack"><thead><tr><th>Result</th><th>Where</th><th>Remark</th><th>Flag</th></tr></thead><tbody>{body}</tbody></table>
<details><summary>See the JSON</summary><pre><code>{e(chr(10).join(json.dumps(r, ensure_ascii=False) for r in (report if isinstance(report, list) else [report])))}</code></pre></details>'''


def page(name, title, about, body, script=False):
    nav = "".join(f'<a href="{h}"{" aria-current=page" if h == name else ""}>{t}</a>' for h, t in NAV)
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(about, quote=True)}">
<link rel="icon" href="favicon.svg"><link rel="stylesheet" href="style.css"></head><body>
<header class="band"><a class="brand" href="index.html">{DROP}blood-panel</a><nav aria-label="Pages">{nav}<a href="{GITHUB}">GitHub</a></nav></header>
{body}
<footer class="band"><p>Written in <a href="https://github.com/anomalyco/blood">Blood</a>, an early pre-alpha language, and tested only on Windows 11. <a href="production.html#how-far-to-trust-them">How far to trust it</a>. MIT licence. <a href="https://byvfx.github.io/notes/blood-panel/">Blood in the Pipeline</a></p></footer>
{'<script src="site.js"></script>' if script else ""}</body></html>
'''


DROP = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2c4 6 7 9 7 13a7 7 0 0 1-14 0c0-4 3-7 7-13Z"/></svg>'


def prose(source, text):
    """Markdown from the repo. Links to other files lead to this site's pages if they have one, and otherwise to GitHub."""
    pages = {"docs/production.md": "production.html", "docs/using-blood.md": "using-blood.html", "docs/model-test.md": "model-test.html", "IDEAS.md": "notes.html", "README.md": "index.html"}
    folder = pathlib.PurePosixPath(source).parent

    def link(m):
        target, _, part = m[1].partition("#")
        if not target or "://" in target: return m[0]
        parts = []
        for p in (folder / target).parts:
            if p == "..": parts.pop()
            else: parts.append(p)
        path = "/".join(parts)
        if not (REPO / path).exists(): sys.exit(f"{source}: the link {m[1]} leads nowhere")
        if path == "README.md" and part: return f'href="{GITHUB}#{part}"'
        to = pages.get(path) or f"{GITHUB}/{'tree' if (REPO / path).is_dir() else 'blob'}/main/{path}"
        return f'href="{to}{"#" + part if part else ""}"'

    md = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists", "toc"], extension_configs={"toc": {"toc_depth": "2-2"}})
    out = re.sub(r'href="([^"]+)"', link, md.convert(text))
    out = out.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    toc = "".join(f'<a href="#{t["id"]}">{t["name"]}</a>' for t in md.toc_tokens)
    return out, toc


def doc_page(name, source, text, about):
    title = text.split("\n", 1)[0].lstrip("# ")
    body, toc = prose(source, text)
    return page(name, f"{title} · blood-panel", about, f'<div class="band doc"><nav class="toc" aria-label="On this page">{toc}</nav><main>{body}</main></div>')


def home(specimens):
    tubes = "".join(f'<li><button type="button" aria-pressed="{str(i == 0).lower()}" data-tool="{n}">{tube(cap, fill)}<span>{LABELS.get(n, n)}</span></button></li>' for i, (n, cap, fill, *_) in enumerate(TOOLS))
    reports = "".join(f'<section id="r-{n}">{report_html(n, about, specimens[n])}</section>' for n, _, _, _, about, _ in TOOLS)
    order = "".join(f'<tr><td><a href="tools.html#{n}">{n}</a></td><td>{test}</td></tr>' for n, _, _, test, *_ in TOOLS)
    return page("index.html", "Blood Panel · Git and VFX tools", "Eight small command-line tools written in Blood. Four check any git repo for clutter and gaps, four look after VFX files.", f'''
<main><section class="band hero"><div><h1>Blood Panel</h1>
<p>Over the break I spent a few days playing around with <a href="https://github.com/anomalyco/blood">Blood</a>. I put together a few tools for checking renders and Blender files, and a few for Git. If you're curious, pick a tube to see what each one found.</p></div>
<ul class="rack">{tubes}</ul></section>
<section class="band lab"><div class="sheet"><dl><div><dt>Patient</dt><dd>A sample repo, a shot and a few Blender scenes</dd></div><div><dt>Normal range</dt><dd>0 findings</dd></div><div><dt>Lab</dt><dd>Actual output from the examples below</dd></div></dl>
<div id="reports" aria-live="polite">{reports}</div></div></section>
<section class="band split" id="mutant-toy"><div><h2>Would this test catch a bug?</h2>
<p>I wanted to see what I could change without a single test failing. That's the idea behind <code>mutant</code>. It works on a temporary copy of the repo.</p>
<p>Click a highlighted part of the function. If the tests still pass, add the missing test and try the same change again.</p><p id="verdict" aria-live="polite"></p></div>
<div class="toy"><pre id="toy-code"></pre><ul id="toy-tests"></ul><button type="button" class="btn" id="toy-add">Add the missing test</button></div></section>
<section class="band red split"><div><h2>Try it on a repo</h2><p>You need 64-bit Windows and git. <a href="{GITHUB}/releases/latest">Download the zip</a>, unpack it and open PowerShell there. Prefer to build the tools yourself? The <a href="{GITHUB}#build-them-yourself">README</a> walks you through it.</p></div>
<pre><code>.\\strays.exe C:\\path\\to\\your\\repo</code></pre></section>
<section class="band split"><div><h2>Before you run anything</h2><ul class="plain"><li><b>Read only.</b> Nothing you check gets edited or deleted. For the four repo checkers, my tests compare every file before and after.</li>
<li><b>JSON output.</b> One line of JSON, and an exit code: 0 clean, 1 findings, 2 could not check.</li>
<li><b>Works offline.</b> No tool touches the network or lets git download anything.</li>
<li><b>A quick heads-up.</b> I've only tested these on Windows 11 with Blood 0.0.26. <a href="production.html#how-far-to-trust-them">Check the limitations</a> first.</li></ul></div>
<div class="scroll"><table><caption>The full panel</caption><tbody>{order}</tbody></table></div></section></main>''', script=True)


def tools_page(specimens):
    def found(tool):
        count = len(rows(tool, specimens[tool]["report"]))
        return f"{count} finding{'' if count == 1 else 's'}"

    cards = "".join(f'''<li><a class="card" href="#{n}">{tube(cap, fill)}<span><strong>{n}</strong><span>{e(about)}</span><b class="high">{found(n)}</b></span></a></li>'''
                    for n, cap, fill, _, about, _ in TOOLS)
    # Only the report in the address is shown, so the cards work without a script.
    reports = "".join(f'''<section class="report" id="{n}">{report_html(n, about, specimens[n])}
<h3>Run it yourself</h3><pre><code>{e(run)}</code></pre><details><summary>All options</summary><pre><code>{e(specimens[n]["help"])}</code></pre></details><p><a href="#panel">Back to all eight</a></p></section>''' for n, _, _, _, about, run in TOOLS)
    return page("tools.html", "The panel · blood-panel", "What each of the eight tools finds, with real output and every option.", f'''<main class="band"><h1 id="panel">The eight tools</h1>
<p>I left a few files out of a render, broke some links and put together a few Blender scenes with missing dependencies. Pick a tool below for the command I used, its options and the output from that run.</p><ul class="cards">{cards}</ul>{reports}</main>''')


def notes_text():
    ideas = (REPO / "IDEAS.md").read_text(encoding="utf-8")
    learned = re.search(r"^## What I've learned so far\n(.*?)(?=^## )", ideas, re.S | re.M)[1]
    return f"# Lab notes\n\nThese are the things I kept looking up while I was working on the tools. If your tests are passing and the same code fails on Windows, start with [Testing](#testing). For the Houdini DLL, skip to [Inside Houdini](#inside-houdini).\n\n{learned.strip()}\n\n## What could come next\n\nI keep the rest of my [project ideas](https://github.com/byvfx/blood-panel/blob/main/IDEAS.md) in the repo.\n".replace("From `framegaps`", "## The language\n\nFrom `framegaps`").replace("From the repo checkers,", "## Testing\n\nFrom the repo checkers,").replace("From `publish_gate`", "## Proving a rule\n\nFrom `publish_gate`").replace("From `houdini_dll`", "## Inside Houdini\n\nFrom `houdini_dll`").replace("From the MCP server", "## Talking to agents\n\nFrom the MCP server").replace("From `blendpeek`", "## Reading Blender files\n\nFrom `blendpeek`").replace("From the review of", "## Git and Python surprises\n\nFrom the review of")


def check_links(out):
    pages = {p.name: p.read_text(encoding="utf-8") for p in out.glob("*.html")}
    for name, text in pages.items():
        for target in re.findall(r'(?:href|src)="([^"]+)"', text):
            if "://" in target: continue
            file, _, part = target.partition("#")
            if file and not (out / file).exists(): sys.exit(f"{name}: {target} doesn't exist")
            if part and f'id="{part}"' not in pages[file or name]: sys.exit(f"{name}: {target} has no such section")
    print(f"ok: {len(pages)} pages in {out}, no broken links between them")


def main():
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else REPO / "_site").resolve()
    if out.exists() and any(out.iterdir()) and not (out / "style.css").exists(): sys.exit(f"{out} holds something else")
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(HERE / "static", out)
    (out / ".nojekyll").touch()
    specimens = json.loads((HERE / "specimens.json").read_text(encoding="utf-8"))
    read = lambda p: (REPO / p).read_text(encoding="utf-8")
    pages = {
        "index.html": home(specimens), "tools.html": tools_page(specimens),
        "production.html": doc_page("production.html", "docs/production.md", read("docs/production.md"), "The tools in git hooks, CI and coding agents, and what each one can't do."),
        "using-blood.html": doc_page("using-blood.html", "docs/using-blood.md", read("docs/using-blood.md"), "The traps I hit building eight small tools in Blood, what I liked, and whether I'd use it again."),
        "model-test.html": doc_page("model-test.html", "docs/model-test.md", read("docs/model-test.md"), "Claude models and open ones each wrote the same program in Blood from the docs alone. How they did, and what I learned."),
        "notes.html": doc_page("notes.html", "NOTES.md", notes_text(), "What I learned about Blood, git and Python while making the tools."),
    }
    for name, text in pages.items(): (out / name).write_text(text, encoding="utf-8", newline="\n")
    check_links(out)


main()
