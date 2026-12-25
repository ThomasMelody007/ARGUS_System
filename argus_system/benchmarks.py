"""Bounded CPU, memory-copy and temporary-file benchmarks."""
import hashlib
import os
import tempfile
import time

def measure(fn, duration=1.0):
    if not 0.05 <= duration <= 5:
        raise ValueError("Duration must be between 0.05 and 5 seconds.")
    start = time.perf_counter()
    count = 0
    while time.perf_counter() - start < duration:
        fn()
        count += 1
    return count / max(time.perf_counter() - start, 1e-9)

def run_suite(directory=None, duration=1.0, size_mib=32):
    if not 1 <= size_mib <= 64:
        raise ValueError("Temporary file size must be 1–64 MiB.")
    payload = b"ARGUS benchmark v1" * 4096
    cpu = measure(lambda: hashlib.sha256(payload).digest(), duration) * len(payload) / 2**20
    source = bytearray(2**20 * 8)
    destination = bytearray(len(source))
    ram = measure(lambda: destination.__setitem__(slice(None), source), duration) * len(source) / 2**20
    block = b"\xa5" * 2**20
    try:
        with tempfile.TemporaryDirectory(prefix="argus-bench-", dir=directory) as tmp:
            file = os.path.join(tmp, "test.bin")
            start = time.perf_counter()
            with open(file, "wb", buffering=0) as f:
                for _ in range(size_mib):
                    f.write(block)
                f.flush()
                os.fsync(f.fileno())
            write = size_mib / max(time.perf_counter()-start, 1e-9)
            start = time.perf_counter()
            with open(file, "rb", buffering=0) as f:
                while f.read(2**20):
                    pass
            read = size_mib / max(time.perf_counter()-start, 1e-9)
    except OSError as exc:
        raise RuntimeError(f"Storage benchmark could not complete: {exc}") from exc
    return {"CPU SHA-256 (MiB/s)": round(cpu, 1), "RAM copy (MiB/s)": round(ram, 1),
            "Storage write + flush (MiB/s)": round(write, 1), "Storage read, possibly cached (MiB/s)": round(read, 1)}
