"""tests/keep.py - builds tests/keep_test.c for the PC with zig and runs it: "Keep the map on"."""
import os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
exe = os.path.join(ROOT, "build", "keep_test.exe" if os.name == "nt" else "keep_test")
os.makedirs(os.path.dirname(exe), exist_ok=True)
inc = ["-I" + os.path.join(ROOT, *p) for p in (("tests", "host30", "posix"), ("tests", "host30"), ("resize",), ("view",))]
subprocess.check_call([sys.executable, "-m", "ziglang", "cc", "-std=gnu11", "-w", *inc, "-o", exe, os.path.join(ROOT, "tests", "keep_test.c")])
sys.exit(subprocess.call([exe]))
