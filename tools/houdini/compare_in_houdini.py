"""Moves the same points with Blood, Rust and VEX inside Houdini, and compares the answers and the speed.

    hython tools/houdini/compare_in_houdini.py houdini_dll.dll rust_noise.dll

It makes its own scene, saves nothing, and needs a Houdini licence. Close other heavy programs first.
"""
import array, ctypes, pathlib, statistics, sys, time

here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import blood_noise
import hou

blood_path, rust_path = (str(pathlib.Path(a).resolve()).replace("\\", "/") for a in sys.argv[1:3])
SETTINGS = dict(amplitude=0.2, frequency=1.5, octaves=3, seed=7)
SIDE = 1000  # points along each side of the grid
ROUNDS = 7


def floats(geometry): return array.array("f", geometry.pointFloatAttribValuesAsString("P"))
def largest_difference(a, b): return max(map(abs, map(float.__sub__, a, b)))


box = hou.node("/obj").createNode("geo", "compare")
grid = box.createNode("grid")
for name, value in dict(sizex=20, sizey=20, rows=SIDE, cols=SIDE).items(): grid.parm(name).set(value)
bumpy = box.createNode("attribwrangle")  # so that y isn't 0 everywhere
bumpy.setInput(0, grid)
bumpy.parm("snippet").set("@P.y = 3 * sin(@P.x * 2.1) * cos(@P.z * 1.3);")
source = box.createNode("null", "SOURCE")
source.setInput(0, bumpy)

blood = box.createNode("python", "blood")
blood.setInput(0, source)
blood.parm("python").set(f"""import blood_noise
node = hou.pwd()
settings = {{name: node.evalParm(name) for name in {list(SETTINGS)}}}
blood_noise.displace_geometry(node.geometry(), {blood_path!r}, **settings)""")
vex = box.createNode("attribwrangle", "vex")
vex.setInput(0, source)
vex.parm("snippet").set((here / "noise.vfl").read_text(encoding="utf-8"))
# Not the same noise, but what people would use: VEX's own, with as many octaves.
built_in = box.createNode("attribwrangle", "built_in")
built_in.setInput(0, source)
built_in.parm("snippet").set("""vector sum = 0; float frequency = chf("frequency"), strength = chf("amplitude");
for (int octave = 0; octave < chi("octaves"); octave++) {
    sum += (vector(noise(@P * frequency + chi("seed") + octave)) - 0.5) * 2 * strength;
    frequency *= 2.0; strength *= 0.5;
}
@P += sum;""")
for node in (blood, vex, built_in):
    group = node.parmTemplateGroup()
    for name, value in SETTINGS.items():
        kind = hou.IntParmTemplate if isinstance(value, int) else hou.FloatParmTemplate
        group.append(kind(name, name, 1))
    node.setParmTemplateGroup(group)
    for name, value in SETTINGS.items(): node.parm(name).set(value)

points = floats(source.geometry())
moved = {node.name(): floats(node.geometry()) for node in (blood, vex)}
for node in (blood, vex):
    if node.errors(): sys.exit(f"{node.name()}: {node.errors()}")

rust_dll = ctypes.CDLL(rust_path)
rust_dll.rust_noise_displace.argtypes = blood_noise.load(blood_path).blood_noise_displace.argtypes


def call(function, all_cores):
    """Seconds inside the DLL, and the points that come out."""
    out = array.array("f", points)
    address, count = out.buffer_info()
    start = time.perf_counter()
    answer = function(address, count, *SETTINGS.values(), all_cores)
    seconds = time.perf_counter() - start
    if answer != 1: sys.exit(f"the DLL answered {answer}")
    return seconds, out


ALL_CORES = hou.maxThreads()


def cook(node, threads):
    """Seconds for the whole node, copying the points in and out included."""
    hou.setMaxThreads(threads)
    # Without a change, Houdini hands back the last result, even with `force`.
    node.parm("seed").set(node.evalParm("seed") + 1)
    before = node.cookCount()
    start = time.perf_counter()
    node.cook(force=True)
    seconds = time.perf_counter() - start
    hou.setMaxThreads(ALL_CORES)
    if node.cookCount() == before or node.errors(): sys.exit(f"{node.name()} did not cook: {node.errors()}")
    return seconds


blood_function, rust_function = blood_noise.load(blood_path).blood_noise_displace, rust_dll.rust_noise_displace
moved["rust"] = call(rust_function, True)[1]
runs = {
    "Blood function, one core": lambda: call(blood_function, False)[0],
    "Rust function, one core": lambda: call(rust_function, False)[0],
    "VEX node, one core": lambda: cook(vex, 1),
    "Blood function, all cores": lambda: call(blood_function, True)[0],
    "Rust function, all cores": lambda: call(rust_function, True)[0],
    "VEX node, all cores": lambda: cook(vex, ALL_CORES),
    "VEX's own noise, all cores": lambda: cook(built_in, ALL_CORES),
    "Blood node, all cores": lambda: cook(blood, ALL_CORES),
}
times = {name: [] for name in runs}
for round_number in range(ROUNDS + 1):
    for name, run in runs.items():
        seconds = run()
        if round_number: times[name].append(seconds * 1000)  # the first round only warms up

print(f"Houdini {hou.applicationVersionString()}, {len(points) // 3:,} points, {ALL_CORES} threads, {SETTINGS}")
print(f"moved by up to {largest_difference(points, moved['blood']):.3f}")
print(f"Blood and Rust: {'every bit the same' if moved['blood'] == moved['rust'] else 'DIFFERENT'}")
print(f"Blood and VEX: largest difference {largest_difference(moved['blood'], moved['vex']):.2g}")
for name, ms in times.items():
    print(f"{name:27} {statistics.median(ms):8.2f} ms   ({min(ms):.2f} to {max(ms):.2f})")
ok = moved["blood"] == moved["rust"] and largest_difference(moved["blood"], moved["vex"]) < 1e-5 and moved["blood"] != points
sys.exit(not ok)
