"""Compares exrpeek with the official OpenEXR library, field by field.

Needs a Python with the OpenEXR module. Houdini's hython has one:

    hython tools/compare_with_openexr.py exrpeek.exe FOLDER_OR_FILE...

It also reads each file's chunk table itself. The first chunk must start exactly where the last
table ends, which only works if exrpeek's header size and chunk counts are both right.
"""
import enum, json, math, os, struct, subprocess, sys
from fractions import Fraction

import OpenEXR

STORAGE = {"scanlineimage": "scanline", "tiledimage": "tiled", "deepscanline": "deep_scanline", "deeptile": "deep_tiled"}


def plain(v):
    """A reference value in the shape exrpeek prints, or None if we don't compare its type."""
    if isinstance(v, enum.Enum) or type(v).__name__ in ("Compression", "LineOrder", "Storage", "Envmap"):
        name = v.name.lower().replace("_compression", "")
        return "none" if name == "no" else name
    if isinstance(v, Fraction):
        return [v.numerator, v.denominator]
    if isinstance(v, (bool, int, float, str)):
        return v
    if hasattr(v, "tolist"):
        return v.tolist()
    if isinstance(v, (tuple, list)):
        return [plain(x) for x in v]
    return None


def flat(v):
    if isinstance(v, (list, tuple)):
        return [y for x in v for y in flat(x)]
    return [v]


def same(ours, theirs):
    a, b = flat(ours), flat(theirs)
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if isinstance(x, str) and x in ("nan", "inf", "-inf"):
            x = float(x)
        if isinstance(x, float) or isinstance(y, float):
            if math.isnan(x) and math.isnan(y):
                continue
            # Ours is the shortest text for a 32-bit float, so compare as 32-bit first.
            if x != y and struct.pack("<f", x) != struct.pack("<f", y):
                return False
        elif x != y:
            return False
    return True


def compare(path, ours):
    wrong, checked = [], 0

    def expect(what, mine, theirs):
        nonlocal checked
        checked += 1
        if not same(mine, theirs):
            wrong.append(f"{what}: exrpeek {mine!r}, OpenEXR {theirs!r}")

    theirs = OpenEXR.File(path, header_only=True)
    expect("part count", len(ours["parts"]), len(theirs.parts))
    skipped = set()
    for mine, ref in zip(ours["parts"], theirs.parts):
        h = ref.header
        lo, hi = plain(h["dataWindow"])
        expect("data window", mine["data_window"], lo + hi)
        expect("size", [mine["width"], mine["height"]], [hi[0] - lo[0] + 1, hi[1] - lo[1] + 1])
        expect("display window", mine["display_window"], flat(plain(h["displayWindow"])))
        expect("compression", mine["compression"], plain(h["compression"]))
        expect("storage", mine["storage"], STORAGE[h["type"].name])
        expect("pixel aspect", mine["pixel_aspect_ratio"], h["pixelAspectRatio"])
        attrs = {a["name"]: a for a in mine["attributes"]}
        channels = [[c["name"], c["x_sampling"], c["y_sampling"]] for c in attrs["channels"]["value"]]
        expect("channels", channels, [[c.name, c.xSampling, c.ySampling] for c in h["channels"]])
        grouped = sorted((l["name"] + "." if l["name"] else "") + c for l in mine["layers"] for c in l["channels"])
        expect("layers", grouped, sorted(c.name for c in h["channels"]))
        if "tiles" in h:
            t = h["tiles"]
            expect("tiles", [mine["tiles"]["width"], mine["tiles"]["height"]], [t.xSize, t.ySize])
            expect("tile levels", mine["tiles"]["levels"], t.mode.name.lower().replace("_levels", ""))
        if "timeCode" in h:
            digits = [int(x) for x in mine["timecode"].replace(";", ":").split(":")]
            t = h["timeCode"]
            expect("timecode", digits, [t.hours, t.minutes, t.seconds, t.frame])
        done = {"channels", "tiles", "timeCode", "type", "compression", "preview"}
        for name, value in h.items():
            if name in done:
                continue
            if name not in attrs:
                # The library fills in some attributes that older files leave out.
                if name not in ("name", "type"):
                    wrong.append(f"attribute {name} is missing from exrpeek")
                continue
            ref_value, a = plain(value), attrs[name]
            if ref_value is None:
                skipped.add(a["type"])
            elif a["type"] == "rational":
                expect(name, Fraction(a["value"]["num"], a["value"]["denom"]) == value, True)
            elif a.get("truncated"):
                expect(name, ref_value.startswith(a["value"]) and len(ref_value) > len(a["value"]), True)
            else:
                expect(name, a["value"], ref_value)
    return wrong, checked, skipped


def table_ends_at_first_chunk(path, ours):
    total = sum(p["chunks"]["expected"] for p in ours["parts"])
    with open(path, "rb") as f:
        f.seek(ours["header_size"])
        offsets = struct.unpack(f"<{total}Q", f.read(8 * total))
    return min(o for o in offsets if o) == ours["header_size"] + 8 * total


def main():
    exe, files = sys.argv[1], []
    for root in sys.argv[2:]:
        if os.path.isfile(root):
            files.append(root)
        for folder, _, names in os.walk(root):
            files += [os.path.join(folder, n) for n in names if n.lower().endswith(".exr")]
    checks = failures = refused = 0
    skipped = set()
    for start in range(0, len(files), 50):
        batch = files[start:start + 50]
        out = subprocess.run([exe, "--attrs", *batch], capture_output=True).stdout.decode("utf-8")
        for path, line in zip(batch, out.splitlines(), strict=True):
            ours = json.loads(line)
            assert ours["path"] == path
            if not ours["ok"]:
                try:
                    OpenEXR.File(path, header_only=True)
                    print(f"FAIL {path}: OpenEXR reads it, exrpeek says {ours['error']}")
                    failures += 1
                except Exception:
                    refused += 1
                    print(f"both refuse {path}: {ours['error']['code']}")
                continue
            try:
                wrong, n, s = compare(path, ours)
            except RuntimeError as e:
                wrong, n, s = [f"OpenEXR can't read it: {e}"], 0, set()
            skipped |= s
            checks += n + 1
            if ours["complete"] and not table_ends_at_first_chunk(path, ours):
                wrong.append("the first chunk does not start where the chunk table ends")
            if not (ours["valid"] and ours["complete"]):
                print(f"note {path}: valid={ours['valid']} complete={ours['complete']} "
                      + ", ".join(p["code"] for p in ours["problems"]))
            for w in wrong:
                print(f"FAIL {path}: {w}")
            failures += bool(wrong)
    print(f"{len(files)} files, {checks} checks, {failures} files differ, {refused} refused by both; "
          f"types not compared: {sorted(skipped) or 'none'}")
    sys.exit(1 if failures or not files else 0)


main()
