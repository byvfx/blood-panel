"""Checks houdini_dll from the outside, the way Houdini's Python calls it. Houdini isn't needed.

    python tools/verify_dll.py dist/houdini_dll.dll

The expected points come from a second version of the noise, written here in plain Python.
"""
import array, ctypes, math, pathlib, random, struct, sys, threading

sys.path.insert(0, str(pathlib.Path(__file__).parent / "houdini"))
import blood_noise

checks = []


def check(name, ok, detail=""):
    checks.append(bool(ok))
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"\n     {detail}"))


def f32(x):
    """Rounds to a 32-bit float. For one +, - or * on 32-bit floats, that gives exactly what a processor gives."""
    return struct.unpack("f", struct.pack("f", x))[0]


def mul(a, b): return f32(a * b)
def add(a, b): return f32(a + b)
def fade(t): return mul(mul(mul(t, t), t), add(mul(t, add(mul(t, 6.0), -15.0)), 10.0))
def mix(a, b, t): return add(a, mul(t, add(b, -a)))


DIRECTIONS = [(1, 1, 0), (-1, 1, 0), (1, -1, 0), (-1, -1, 0), (1, 0, 1), (-1, 0, 1), (1, 0, -1), (-1, 0, -1),
              (0, 1, 1), (0, -1, 1), (0, 1, -1), (0, -1, -1), (1, 1, 0), (0, -1, 1), (-1, 1, 0), (0, -1, -1)]


def hashed(cell, seed):
    h = seed
    for number, factor in zip(cell, (0x8da6b343, 0xd8163841, 0xcb1ab31f)):
        h ^= number * factor % 2**32
    h = (h ^ h >> 15) * 0x2c1b3c6d % 2**32
    h = (h ^ h >> 12) * 0x297a2d39 % 2**32
    return h ^ h >> 15


def noise(p, seed):
    cell = [math.floor(c) for c in p]
    inside = [f32(c - n) for c, n in zip(p, cell)]
    values = []
    for shift in (0, 4, 8):
        level = {}
        for corner in [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]:
            h = hashed([n + s for n, s in zip(cell, corner)], seed)
            away = [f32(c - s) for c, s in zip(inside, corner)]
            level[corner] = f32(sum(d * a for d, a in zip(DIRECTIONS[h >> shift & 15], away)))
        for axis in range(3):
            level = {rest: mix(level[(0, *rest)], level[(1, *rest)], fade(inside[axis])) for rest in {c[1:] for c in level}}
        values.append(level[()])
    return values


def expected(points, amplitude, frequency, octaves, seed):
    out = []
    for i in range(0, len(points), 3):
        p, moved, f, strength = points[i:i + 3], [0.0] * 3, f32(frequency), f32(amplitude)
        for octave in range(octaves):
            n = noise([mul(c, f) for c in p], (seed + octave) % 2**32)
            moved = [add(m, mul(v, strength)) for m, v in zip(moved, n)]
            f, strength = mul(f, 2.0), mul(strength, 0.5)
        out += [add(c, m) for c, m in zip(p, moved)]
    return array.array("f", out)


def refused(run, kind):
    try:
        run()
    except kind:
        return True
    return False


def memory_in_use():
    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32)] + [(n, ctypes.c_size_t) for n in
                    ("peak", "working", "a", "b", "c", "d", "pagefile", "peak_pagefile")]
    c = Counters(cb=ctypes.sizeof(Counters))
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.K32GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]
    if not k.K32GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(c), c.cb):
        raise ctypes.WinError()
    return c.pagefile


dll = blood_noise.load(pathlib.Path(sys.argv[1]).resolve())
rng = random.Random(494)
for size, settings in [(1, dict(amplitude=0.2, frequency=1.5, octaves=1, seed=0)),
                       (30, dict(amplitude=0.7, frequency=0.31, octaves=4, seed=2**32 - 2)),
                       (3000, dict(amplitude=-1.3, frequency=11.0, octaves=2, seed=12345))]:
    points = array.array("f", (rng.uniform(-size, size) for _ in range(1500 * 3)))
    want = expected(points, **settings)
    for all_cores in (False, True):
        got = bytearray(points.tobytes())
        blood_noise.displace(dll, got, **settings, all_cores=all_cores)
        wrong = sum(a != b for a, b in zip(array.array("f", bytes(got)), want))
        check(f"points up to {size} from the origin, {'all cores' if all_cores else 'one core'}: every bit as expected", wrong == 0, f"{wrong} of {len(want)} numbers differ")

big = array.array("f", (rng.uniform(-9, 9) for _ in range(300_000)))
one, every = bytearray(big.tobytes()), bytearray(big.tobytes())
blood_noise.displace(dll, one, all_cores=False)
blood_noise.displace(dll, every, all_cores=True)
check("100,000 points: all cores give the same as one core", one == every and one != big.tobytes())

odd = bytearray(struct.pack("6f", math.nan, 1, 2, math.inf, 3.25, 1e30))
blood_noise.displace(dll, odd)
check("points with infinite or broken coordinates stay as they are", odd == struct.pack("6f", math.nan, 1, 2, math.inf, 3.25, 1e30))
empty = bytearray()
check("an empty buffer is fine", blood_noise.displace(dll, empty) is None)

same = bytearray(struct.pack("4f", 1, 2, 3, 4))
check("refuses a buffer that isn't whole points", refused(lambda: blood_noise.displace(dll, same), ValueError))
three = bytearray(struct.pack("3f", 0.1, 0.2, 0.3))
for name, bad in [("amplitude", math.nan), ("frequency", math.inf), ("octaves", 0), ("octaves", 17)]:
    check(f"refuses {name} {bad} and moves nothing",
          refused(lambda: blood_noise.displace(dll, three, **{name: bad}), ValueError) and three == struct.pack("3f", 0.1, 0.2, 0.3))

answer = dll.blood_noise_displace(None, 3, 0.1, 1.0, 1, 0, False)
code = dll.blood_last_trap_code()
check("a missing buffer gives 0 and an error code, and this program lives on", answer == 0 and code != 0, f"answer {answer}, code {code}")
again = bytearray(one)
blood_noise.displace(dll, again)
check("the DLL still works after that", again != one)

# Houdini may cook in any thread, and threads come and go.
start = bytes(big[:3000].tobytes())
right = bytearray(start)
blood_noise.displace(dll, right)
results = []


def cook():
    mine = bytearray(start)
    blood_noise.displace(dll, mine)
    results.append(mine == right)


def rounds(count):
    for _ in range(count):
        threads = [threading.Thread(target=cook) for _ in range(8)]
        for t in threads: t.start()
        for t in threads: t.join()


rounds(100)
before = memory_in_use()
rounds(400)
grown = memory_in_use() - before
check("4,000 short threads, eight at a time, all get the right answer", len(results) == 4000 and all(results))
check("and they leave no memory behind", grown < 2_000_000, f"{grown:,} bytes more after 3,200 of them")

print(f"{sum(checks)} of {len(checks)} checks passed")
sys.exit(not all(checks))
