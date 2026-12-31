"""Makes a project with Blender that uses images in every way I know of, and checks what blendsweep says about it.

    blender --background --factory-startup --python-exit-code 1 --python tools/blender/compare_sweep_in_blender.py -- blendsweep.exe

The real test comes last: it deletes everything that blendsweep calls unused, opens the project again, and asks Blender
whether anything is missing. All of this happens in a temporary folder.
"""
import hashlib, json, pathlib, subprocess, sys, tempfile

import bpy

BLENDSWEEP = str(pathlib.Path(sys.argv[sys.argv.index("--") + 1]).resolve())
NAMES = (["tex/used.png", "tex/Ünö wood.png", "tex/node.jpg", "tex/world.exr", "tex/packed.png", "tex/bg.png", "tex/brush.png", "sub/a/b/deep.png", "libs/lib_tex.png"]
         + [f"seq/fr_{i:04}.png" for i in range(1, 8)] + [f"udim/w.{i}.png" for i in (1001, 1002, 1011)] + [f"clip/c{i}.jpg" for i in range(1, 5)]
         + [f"renders/shot_{i:04}.png" for i in range(1, 5)])
# Blender uses the first three of these, but not as an image that a .blend file loads.
DOUBTFUL = {"vse/v_#.png": ("main.blend", 5), "tex/strip.png": ("main.blend", 1), "tex/property.png": ("main.blend", 1), "tex/moved.png": ("main.blend", 1), "other/used.png": ("main.blend", 1),
            "tex/backup only.png": ("main.blend1", 1), "tex/script.png": ("tools/load.py", 1), "tex/gltf file.png": ("model.gltf", 1), "tex/fbx.png": ("robot.fbx", 1)}
UNUSED = {"dead/d_#.png": 4, "renders/notes.png": 1, "tex/old_name.png": 1, "tex/unused.png": 1, "tex/used.jpg": 1}
checks = []


def check(name, got, want):
    checks.append(got == want)
    if got != want: print(f"FAIL {name}\n  got:  {got}\n  want: {want}")


def picture(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    image = bpy.data.images.new("x", 4, 4)
    image.filepath_raw, image.file_format = str(path), {".jpg": "JPEG", ".exr": "OPEN_EXR"}.get(path.suffix, "PNG")
    image.save()
    bpy.data.images.remove(image)


def empty():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 2


def load(path, source=None):
    image = bpy.data.images.load(str(path))
    image.use_fake_user = True
    if source: image.source = source
    return image


def make(root, compress):
    empty()
    doubtful = [n for n in DOUBTFUL if "#" not in n] + [f"vse/v_{i:03}.png" for i in range(1, 6)]
    unused = [n for n in UNUSED if "#" not in n] + [f"dead/d_{i:03}.png" for i in (1, 2, 3, 7)]
    for name in NAMES + doubtful + unused: picture(root / name)

    load(root / "libs/lib_tex.png")
    bpy.data.materials.new("Steel").use_fake_user = True
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "libs/lib.blend"), compress=compress)
    empty()
    bpy.ops.mesh.primitive_plane_add()
    material = bpy.data.materials.new("Paint")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    paint = nodes.new("ShaderNodeTexImage")
    paint.image = bpy.data.images.load(str(root / "tex/fbx.png"))
    shader = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None) or nodes.new("ShaderNodeBsdfPrincipled")
    material.node_tree.links.new(paint.outputs["Color"], shader.inputs["Base Color"])
    bpy.context.object.data.materials.append(material)
    bpy.ops.export_scene.fbx(filepath=str(root / "robot.fbx"), path_mode="RELATIVE")
    empty()
    load(root / "tex/backup only.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "main.blend"), compress=compress)

    empty()
    scene = bpy.context.scene
    scene.render.filepath = "//renders/shot_"
    for name in ("tex/used.png", "tex/Ünö wood.png", "tex/world.exr", "sub/a/b/deep.png"): load(root / name)
    load(root / "tex/packed.png").pack()
    load(root / "seq/fr_0001.png", "SEQUENCE")
    load(root / "udim/w.1001.png", "TILED")
    # Pointed at another file, but the image is still called old_name.png in Blender.
    load(root / "tex/old_name.png").filepath = str(root / "tex/used.png")
    load(root / "tex/moved.png").filepath = "//gone/moved.png"
    material = bpy.data.materials.new("Wood")
    material.use_fake_user = True
    material.use_nodes = True
    material.node_tree.nodes.new("ShaderNodeTexImage").image = bpy.data.images.load(str(root / "tex/node.jpg"))
    texture = bpy.data.textures.new("Brush", "IMAGE")
    texture.use_fake_user = True
    texture.image = bpy.data.images.load(str(root / "tex/brush.png"))
    camera = bpy.data.cameras.new("Camera")
    camera.use_fake_user = True
    camera.background_images.new().image = bpy.data.images.load(str(root / "tex/bg.png"))
    bpy.data.movieclips.load(str(root / "clip/c1.jpg")).use_fake_user = True
    editor = scene.sequence_editor_create()
    strips = editor.strips if hasattr(editor, "strips") else editor.sequences
    strip = strips.new_image("Plate", str(root / "vse/v_001.png"), 1, 1)
    for i in range(2, 6): strip.elements.append(f"v_{i:03}.png")
    strips.new_image("Still", str(root / "tex/strip.png"), 2, 1)
    scene["sheet"] = "//tex/property.png"
    with bpy.data.libraries.load(str(root / "libs/lib.blend"), link=True) as (there, here): here.materials = there.materials
    for m in bpy.data.materials:
        if m.library: m.use_fake_user = True
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "main.blend"), compress=compress)
    (root / "gone.blend1").write_bytes((root / "libs/lib.blend").read_bytes())
    (root / "tools").mkdir()
    (root / "tools/load.py").write_text('path = "//tex/script.png"\n')
    (root / "model.gltf").write_text('{"images":[{"uri":"tex/gltf%20file.png"}]}')


def fingerprint(root): return {str(p.relative_to(root)): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file()}


def needed(root):
    """Which files each .blend file uses according to Blender, and which are there."""
    out = {}
    for blend in ("main.blend", "libs/lib.blend"):
        bpy.ops.wm.open_mainfile(filepath=str(root / blend))
        for path in bpy.utils.blend_paths(absolute=True):
            path = pathlib.Path(path)
            stem = path.name.replace("<UDIM>", "1001")
            out[blend, str(path)] = (path.parent / stem).exists()
        for image in bpy.data.images:
            if image.source in {"FILE", "SEQUENCE", "TILED"}: out[blend, "size of", image.name] = tuple(image.size)
    return out


def sweep(root):
    p = subprocess.run([BLENDSWEEP, str(root)], capture_output=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def main(root, compress):
    make(root, compress)
    before = fingerprint(root)
    code, report = sweep(root)
    check("left the project untouched", fingerprint(root) == before, True)
    found = {c: {f["path"]: f for f in report["findings"] if f["code"] == c} for c in ("unused_texture", "maybe_unused", "old_backup", "only_copy")}
    check("exit code", code, 1)
    check("nothing else", len(report["findings"]), sum(map(len, found.values())))
    check("images in use", (report["blend_files"], report["used"], report["renders"]), (2, len(NAMES) - 4, 4))
    check("unused", {p: f["files"] for p, f in found["unused_texture"].items()}, UNUSED)
    check("doubtful", {p: f["files"] for p, f in found["maybe_unused"].items()}, {p: n for p, (_, n) in DOUBTFUL.items()})
    for path, (where, _) in DOUBTFUL.items(): check(f"where {path} is named", f"look at {where} first" in found["maybe_unused"].get(path, {}).get("message", ""), True)
    check("backups", (list(found["old_backup"]), list(found["only_copy"])), (["main.blend1"], ["gone.blend1"]))

    # Do what a person would do, without looking any further.
    here = needed(root)
    check("Blender finds its files", sum(v is True for v in here.values()) > 10, True)
    for path in list(found["unused_texture"]) + list(found["old_backup"]):
        for file in root.glob(path.replace("#", "*")): file.unlink()
    check("files deleted", len(before) - len(fingerprint(root)), sum(UNUSED.values()) + 1)
    check("Blender still finds all it found before", needed(root), here)
    check("the backup's texture can go now", [f["path"] for f in sweep(root)[1]["findings"] if f["code"] == "unused_texture"], ["tex/backup only.png"])


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    for compress in (False, True):
        folder = pathlib.Path(tmp).resolve() / f"project {compress}"
        folder.mkdir()
        main(folder, compress)
    empty()
print(f"Blender {bpy.app.version_string}: {sum(checks)} of {len(checks)} checks passed")
if not all(checks): sys.exit(1)
