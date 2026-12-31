"""Makes .blend files with Blender, asks Blender what is in them, and checks that blendpeek says the same.

    blender --background --factory-startup --python-exit-code 1 --python tools/blender/compare_in_blender.py -- blendpeek.exe

Works in a temporary folder. It also reads the .blend files that come with Blender, without changing them.
"""
import json, os, pathlib, subprocess, sys, tempfile, wave

import bpy

BLENDPEEK = str(pathlib.Path(sys.argv[sys.argv.index("--") + 1]).resolve())
TYPES = {"GPENCIL": "legacy_grease_pencil", "GREASEPENCIL": "grease_pencil"}
# What bpy.data calls it, and what blendpeek does.
CONTENTS = ["scenes", "collections", "objects", "meshes", "curves", "metaballs", "hair_curves", "pointclouds", "volumes", "lattices", "armatures", "lights",
            "lightprobes", "cameras", "speakers", "materials", "node_groups", "textures", "images", "worlds", "actions", "shape_keys", "particles",
            "movieclips", "masks", "sounds", "fonts", "texts", "cache_files", "linestyles", "brushes", "palettes", "paint_curves"]
checks = []


def check(name, got, want):
    checks.append(got == want)
    if got != want: print(f"FAIL {name}\n  blendpeek: {got}\n  Blender:   {want}")


def empty(): bpy.ops.wm.read_factory_settings(use_empty=True)
def save(path, **options): bpy.ops.wm.save_as_mainfile(filepath=str(path), relative_remap=False, **options)
def keep(block): block.use_fake_user = True; return block
def absolute(path, library=None): return os.path.normcase(os.path.normpath(bpy.path.abspath(path, library=library)))


def link(library, kind, **options):
    with bpy.data.libraries.load(str(library), link=True, relative=True, **options) as (there, here): setattr(here, kind, getattr(there, kind))


def make(folder):
    """A shot that uses found, missing and packed files, and a library that uses another library."""
    tex, libs = folder / "tex", folder / "libs"
    tex.mkdir(); libs.mkdir()
    empty()
    for name in ("here.png", "packed.png", "tile.1001.png", "tile.1002.png", "seq.0001.png"):
        image = bpy.data.images.new("tmp", 4, 4)
        image.filepath_raw, image.file_format = str(tex / name), "PNG"
        image.save()
        bpy.data.images.remove(image)
    with wave.open(str(tex / "beep.wav"), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(8000); f.writeframes(bytes(160))
    keep(bpy.data.materials.new("Deep")); save(libs / "deep.blend")
    empty()
    link(libs / "deep.blend", "materials")
    mesh = bpy.data.meshes.new("Chair")
    mesh.materials.append(bpy.data.materials[0])
    keep(bpy.data.objects.new("Chair", mesh)); save(libs / "chair.blend")
    empty()
    keep(bpy.data.worlds.new("Gone")); save(libs / "gone.blend")
    empty()
    save(folder / "packed library.blend")
    link(libs / "gone.blend", "worlds")
    bpy.context.scene.world = bpy.data.worlds["Gone"]
    bpy.ops.file.pack_libraries()
    save(folder / "packed library.blend")
    if bpy.app.version >= (5, 0):
        empty()
        save(folder / "packed links.blend")
        link(libs / "gone.blend", "worlds", pack=True)
        link(libs / "chair.blend", "objects", pack=True)
        bpy.context.scene.world = bpy.data.worlds[0]
        bpy.context.scene.collection.objects.link(bpy.data.objects[0])
        save(folder / "packed links.blend")

    empty()
    save(folder / "shot.blend")
    scene = bpy.context.scene
    scene.name = "Shot Ünö"
    scene.frame_start, scene.frame_end = 1001, 1096
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 2048, 858, 50
    scene.render.fps, scene.render.fps_base = 24, 1.001
    bpy.data.scenes.new("Second").render.engine = "CYCLES"
    link(libs / "chair.blend", "objects")
    link(libs / "gone.blend", "worlds")
    scene.collection.objects.link(bpy.data.objects["Chair"])
    scene.world = bpy.data.worlds["Gone"]
    data = bpy.data
    parts = {"Cube": data.meshes.new("Cube"), "Cam": data.cameras.new("Cam"), "Key": data.lights.new("Key", "AREA"), "Nul": None,
             "Title": data.curves.new("Title", "FONT"), "Path": data.curves.new("Path", "CURVE"), "Sheet": data.curves.new("Sheet", "SURFACE"),
             "Ball": data.metaballs.new("Ball"), "Cage": data.lattices.new("Cage"), "Rig": data.armatures.new("Rig"), "Mic": data.speakers.new("Mic"),
             "Fur": data.hair_curves.new("Fur"), "Fog": data.volumes.new("Fog"), "Dust": data.pointclouds.new("Dust")}
    for name, part in parts.items(): scene.collection.objects.link(data.objects.new(name, part))
    data.objects["Cube"].shape_key_add(name="Basis")
    for name, path, source in (("Here", "//tex/here.png", "FILE"), ("Lost", "//tex/lost.png", "FILE"), ("Up", "//../up/lost.png", "FILE"),
                               ("Elsewhere", "Z:\\nowhere\\lost.png", "FILE"), ("Tiles", "//tex/tile.<UDIM>.png", "TILED"),
                               ("Lost tiles", "//tex/none.<UDIM>.png", "TILED"), ("Frames", "//tex/seq.0001.png", "SEQUENCE")):
        image = keep(data.images.new(name, 4, 4))
        image.source, image.filepath = source, path
    keep(data.images.new("Painted", 8, 8))
    packed = keep(data.images.load(str(tex / "packed.png")))
    packed.name = "Packed"
    packed.pack()
    packed.filepath_raw = "//tex/not_there.png"
    keep(data.sounds.load(str(tex / "beep.wav")))
    keep(data.sounds.load(str(tex / "beep.wav"))).filepath = "//tex/lost.wav"
    data.volumes["Fog"].filepath = "//tex/lost.vdb"
    keep(data.texts.new("Notes"))
    save(folder / "shot.blend", compress=False)
    os.remove(libs / "gone.blend")
    save(folder / "packed shot.blend", compress=True, copy=True)


def truth(path):
    """The same facts as blendpeek's, from Blender."""
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    data = bpy.data
    inside = lambda library: getattr(library, "is_archive", False)  # Blender 5 can pack what it links.
    local = lambda kind: [x for x in getattr(data, kind, []) if not x.library or inside(x.library)]
    contents = {kind: len(local(kind)) for kind in CONTENTS if local(kind)}
    types = {}
    for x in local("objects"):
        name = TYPES.get(x.type, x.type.lower())
        types[name] = types.get(name, 0) + 1
    scenes = {s.name: [s.render.engine, s.frame_start, s.frame_end, round(s.render.fps / s.render.fps_base, 3), s.render.resolution_x,
                       s.render.resolution_y, s.render.resolution_percentage] for s in local("scenes")}
    files = set()

    def used(kind, x, path, packed, exists=None):
        there = os.path.exists(absolute(path)) if exists is None else exists
        files.add((kind, x.name, "packed" if packed else "found" if there else "missing", absolute(path)))

    for i in local("images"):
        if i.source not in ("FILE", "SEQUENCE", "MOVIE", "TILED") or not (i.filepath or i.packed_file): continue
        tiles = any(os.path.exists(absolute(i.filepath.replace("<UDIM>", str(n)))) for n in range(1001, 1101)) if i.source == "TILED" else None
        used("image", i, i.filepath, bool(i.packed_file or len(i.packed_files)), tiles)
    for x in local("sounds"): used("sound", x, x.filepath, bool(x.packed_file))
    for x in local("fonts"):
        if x.filepath != "<builtin>": used("font", x, x.filepath, bool(x.packed_file))
    for x in local("volumes"):
        if x.filepath: used("volume", x, x.filepath, bool(x.packed_file))
    for x in local("movieclips"): used("movie_clip", x, x.filepath, False)
    for x in local("cache_files"): used("cache", x, x.filepath, False)
    for x in data.libraries:
        # Leaves out the libraries of libraries, and the brushes Blender opens for itself.
        if (x.parent and not inside(x)) or not x.users_id or x.name.startswith("essentials_brushes"): continue
        used("library", x, x.filepath, bool(x.packed_file or inside(x)))
    return {"version": list(data.version), "contents": contents, "types": types, "scenes": scenes, "files": files}


def peek(path):
    done = subprocess.run([BLENDPEEK, "--files", str(path)], capture_output=True, text=True, encoding="utf-8")
    return done.returncode, json.loads(done.stdout)


def compare(path):
    code, got = peek(path)
    if not got["ok"]: return check(path, got, "a readable file")
    want = truth(path)
    name = path.name
    major, minor = got["version"].split(".")
    check(f"{name}: version", [int(major), int(minor), got["subversion"]], want["version"])
    check(f"{name}: contents", {k: v for k, v in got["contents"].items() if k in CONTENTS}, want["contents"])
    check(f"{name}: object types", got["object_types"], want["types"])
    if want["version"][:2] != list(bpy.app.version[:2]):  # Blender gives old files the newest engine name.
        for s in got["scenes"]: s["engine"] = want["scenes"][s["name"]][0]
    check(f"{name}: scenes", {s["name"]: [s["engine"], s["frame_start"], s["frame_end"], round(s["fps"], 3), s["width"], s["height"], s["percentage"]]
                              for s in got["scenes"]}, want["scenes"])
    files = {(f["kind"], f["name"], f["status"], os.path.normcase(os.path.normpath(f["resolved"]))) for f in got["all_files"]}
    check(f"{name}: files it uses", sorted(files), sorted(want["files"]))
    check(f"{name}: exit code", code, 1 if any(f[2] == "missing" for f in want["files"]) else 0)


with tempfile.TemporaryDirectory() as t:
    folder = pathlib.Path(t).resolve()
    make(folder)
    made = sorted(folder.rglob("*.blend"))
    for path in made: compare(path)
    bundled = sorted(pathlib.Path(bpy.utils.resource_path("LOCAL")).rglob("*.blend"))
    for path in bundled: compare(path)
    empty()
print(f"Blender {bpy.app.version_string}: {sum(checks)} of {len(checks)} checks passed, on {len(made)} files made here and {len(bundled)} that come with Blender")
if not all(checks): sys.exit(1)
