"""Compile the engine. Uses the compiler on this machine; if there is none, it falls back to the
`ziglang` Python package, which contains a C++ compiler and needs no admin rights.
usage: python engine/build.py [--force] [--zig]"""
import hashlib, importlib.util, os, shutil, subprocess, sys, sysconfig
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / ("_ironwater" + (sysconfig.get_config_var("EXT_SUFFIX") or ".so"))
SRC = [HERE / "bindings.cpp", HERE / "ironwater.hpp", *sorted((ROOT / "bots").glob("*.hpp"))]

def stamp():
    h = hashlib.sha256(sys.version.encode())
    for f in [*SRC, HERE / "build.py"]: h.update(f.read_bytes())
    return h.hexdigest()

def compiler(force_zig):
    if not force_zig:
        for c in filter(None, (os.environ.get("CXX"), "g++", "clang++")):
            if shutil.which(c): return [c]
    if importlib.util.find_spec("ziglang") is None:
        print("No C++ compiler found, installing one into this Python (ziglang, about 80 MB)...", flush=True)
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "ziglang"])
    return [sys.executable, "-m", "ziglang", "c++"]

def build(force=False, zig=False, quiet=False):
    mark = HERE / ".build-stamp"; now = stamp()
    if not force and OUT.exists() and mark.exists() and mark.read_text() == now: return OUT
    import pybind11
    cc = compiler(zig); inc = [pybind11.get_include(), sysconfig.get_paths()["include"], sysconfig.get_paths()["platinclude"]]
    cmd = [*cc, "-std=c++20", "-O3", "-ffast-math", "-DNDEBUG", "-fvisibility=hidden", "-shared", *(f"-I{i}" for i in dict.fromkeys(inc)), str(HERE / "bindings.cpp"), "-o", str(OUT)]
    if os.name == "nt":
        libdir = Path(sys.base_prefix) / "libs"; cmd += ["-static-libgcc", "-static-libstdc++"] if "ziglang" not in cc else []
        cmd += [f"-L{libdir}", f"-lpython{sys.version_info.major}{sys.version_info.minor}"]
    else:
        cmd += ["-fPIC", "-pthread"] + (["-undefined", "dynamic_lookup"] if sys.platform == "darwin" else [])
    if not quiet: print("Compiling the game engine (takes a minute or so the first time)...", flush=True)
    subprocess.check_call(cmd); mark.write_text(now)
    return OUT

if __name__ == "__main__":
    print(build("--force" in sys.argv, "--zig" in sys.argv))
