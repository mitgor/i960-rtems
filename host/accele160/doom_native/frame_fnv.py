"""Explicitly load and self-check the host-native frame FNV implementation."""
import ctypes
from pathlib import Path


def load_native(path, reference):
    library = ctypes.CDLL(str(Path(path).resolve()))
    function = library.accele160_frame_fnv32
    function.argtypes = [ctypes.c_char_p, ctypes.c_size_t]
    function.restype = ctypes.c_uint32

    def digest(data):
        if not isinstance(data, bytes):
            raise TypeError("frame FNV input must be immutable bytes")
        return function(data, len(data))

    for length in (0, 1, 4, 4096, 65536):
        data = bytes((i * 29 + (i >> 3)) & 255 for i in range(length))
        if digest(data) != reference(data):
            raise RuntimeError(f"native FNV disagrees at {length} bytes")
    return digest
