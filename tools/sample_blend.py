"""Builds small .blend files without Blender, for the docs site and the checks on real folders."""
import struct


def blend(images, library=None, linked=()):
    """A small Blender 5.2 file with one scene. Its map describes only the fields used here."""
    name = lambda code, text: struct.pack("<QQ72s", 0, library_at if code == "ID" else 0, (text if code == "ID" else code + text).encode())
    library_at = 9
    for path in (*images, library or ""): assert len(path.encode()) < 1024, "too long for a .blend file"
    structs = {
        "ID": (88, [("void", "*next"), ("Library", "*lib"), ("char", "name[72]")]),
        "RenderData": (40, [("int", "sfra"), ("int", "efra"), ("int", "xsch"), ("int", "ysch"), ("short", "size"), ("short", "frs_sec"), ("float", "frs_sec_base"), ("char", "engine[16]")]),
        "Scene": (128, [("ID", "id"), ("RenderData", "r")]),
        "Image": (1120, [("ID", "id"), ("char", "name[1024]"), ("short", "source"), ("char", "_pad[6]")]),
        "Library": (1112, [("ID", "id"), ("char", "name[1024]")]),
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
        out += block("IM", "Image", 2, name("IM", path.rpartition("/")[2]) + struct.pack("<1024sh6x", path.encode(), 1))
    if library: out += block("LI", "Library", library_at, name("LI", library.rpartition("/")[2]) + struct.pack("<1024s", library.encode()))
    out += b"".join(block("ID", "ID", 3, name("ID", item)) for item in linked)
    return out + block("DNA1", "ID", 0, dna) + block("ENDB", "ID", 0, b"")
