"""Calls houdini_dll from Python. It needs nothing but Python itself, so it also works outside Houdini.

In a Python SOP, with the folder of this file on Houdini's Python path:

    import blood_noise
    blood_noise.displace_geometry(hou.pwd().geometry(), "C:/path/to/houdini_dll.dll", amplitude=0.2, frequency=1.5)
"""
import ctypes, functools

DONE = 1
REASONS = {2: "the buffer doesn't hold whole points", 3: "amplitude and frequency must be finite, and octaves from 1 to 16"}


@functools.lru_cache(maxsize=None)
def load(path):
    dll = ctypes.CDLL(str(path))
    dll.blood_noise_displace.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_float, ctypes.c_float,
                                         ctypes.c_uint32, ctypes.c_uint32, ctypes.c_bool]
    dll.blood_noise_displace.restype = ctypes.c_int32
    dll.blood_last_trap_code.restype = ctypes.c_int32
    dll.blood_last_trap_msg.restype = ctypes.c_char_p
    return dll


def displace(dll, points, amplitude=0.2, frequency=1.5, octaves=3, seed=0, all_cores=True):
    """Moves points in place. `points` is a bytearray of 32-bit floats: x, y, z for one point after another."""
    if len(points) % 4:
        raise ValueError("the buffer doesn't hold whole floats")
    count = len(points) // 4
    held = (ctypes.c_float * count).from_buffer(points)
    answer = dll.blood_noise_displace(held, count, amplitude, frequency, octaves, seed, all_cores)
    if answer == 0:
        raise RuntimeError(f"Blood stopped with error {dll.blood_last_trap_code()}: {dll.blood_last_trap_msg()}")
    if answer != DONE:
        raise ValueError(REASONS.get(answer, f"unknown answer {answer}"))


def displace_geometry(geometry, path, **settings):
    points = bytearray(geometry.pointFloatAttribValuesAsString("P"))
    displace(load(path), points, **settings)
    geometry.setPointFloatAttribValuesFromString("P", bytes(points))
