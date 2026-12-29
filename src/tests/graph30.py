#!/usr/bin/env python3
"""view/graph30.c, the picture of an IHU 3.0, built for the PC and run against stand-ins for the unit's filters and display
(tests/graph30_test.c); and view/box.c, what the app did last, against a disk that loses its power (tests/box_test.c).  python tests/graph30.py
On Windows it runs as it is. Elsewhere it is built for 32-bit Linux with tests/host30/posix/windows.h and run in an empty container without a network
(needs Docker): once for x86, once as Thumb code, which is what the unit runs and goes through the ARM steps (DOOR)."""
import io, os, subprocess, sys, tarfile, time
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(HERE, "tests")
OUT = os.path.join(HERE, "build", "host")
MOST_SECONDS = 45
DOCKER_FAILED, TRIES = 125, 4                          # Docker's own code: it could not be reached, or did not start the container. The test has said nothing then, so it is run again
ONLY = os.environ.get("GRAPH30_ONLY", "")                # a part of a name: only those
TESTS = [("graph30_test", 0), ("graph30_test", 1), ("graph30_test", 2), ("graph30_test", 3), ("graph30_test", 4), ("graph30_test", 5), ("graph30_test", 6), ("graph30_test", 7), ("graph30_test", 8), ("box_test", 0), ("trace_test", 0), ("ways_test", 0), ("direct_test", 0)]      # and which part of it, see main() there
TESTS = [t for t in TESTS if ONLY in "%s:%d" % t]
FLAGS = ["-O1", "-w", "-I", os.path.join(T, "host30"), '-DAPP_VERSION="test"']
CC = [sys.executable, "-m", "ziglang", "cc"]


def in_container(test, part, name, target):
    source, name = os.path.join(T, test + ".c"), "%s-%d-%s" % (test.replace("_", "-"), part, name)
    exe = os.path.join(OUT, name)
    made = subprocess.run(CC + ["-target"] + target + ["-static", "-I", os.path.join(T, "host30", "posix")] + FLAGS + [source] + ([os.path.join(HERE, "view", "turns.c")] if test == "graph30_test" else []) + ["-o", exe], capture_output=True, text=True)
    if made.returncode: return name, 1, made.stderr
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w") as t: t.add(exe, "test")
    image = "graph30test:%s-%d" % (name, os.getpid())      # its own for each run: two at once would take each other's
    for again in range(TRIES):
        put = subprocess.run(["docker", "import", "-", image], input=tar.getvalue(), capture_output=True)
        if not put.returncode: break
        time.sleep(1 + again)
    else: return name, DOCKER_FAILED, "docker: " + put.stderr.decode(errors="replace")
    container = "graph30test-%s-%d" % (name, os.getpid())
    try:
        for again in range(TRIES):
            ran = subprocess.Popen(["docker", "run", "--rm", "--name", container, "--network", "none", image, "/test", str(part)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            text = ran.communicate(timeout=MOST_SECONDS)[0]       # reads meanwhile: a test that prints much would wait for it for good
            if ran.returncode != DOCKER_FAILED: break
            subprocess.run(["docker", "rm", "--force", container], capture_output=True); time.sleep(1 + again)
        return name, ran.returncode, text
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "kill", container], capture_output=True)
        return name, 1, ran.communicate()[0] + "\nstopped: not done after %d s" % MOST_SECONDS
    finally:
        subprocess.run(["docker", "rmi", "--force", image], capture_output=True)


os.makedirs(OUT, exist_ok=True)
if os.name == "nt":
    bad = 0
    for test, part in TESTS:
        exe = os.path.join(OUT, test + ".exe")
        subprocess.check_call(CC + ["-target", "x86-windows-gnu"] + FLAGS + [os.path.join(T, test + ".c")] + ([os.path.join(HERE, "view", "turns.c")] if test == "graph30_test" else []) + ["-o", exe])
        bad |= subprocess.call([exe, str(part)])
    sys.exit(bad)
with ThreadPoolExecutor(6) as pool:                       # ten containers at once were too many for an older Docker
    done = list(pool.map(lambda a: in_container(*a), [(*test, *target) for test in TESTS for target in (("x86", ["x86-linux-musl"]), ("thumb", ["thumb-linux-musleabihf"]))]))
for name, bad, text in done: print("==== %s: %s\n%s" % (name, "FAILED (%d)" % bad if bad else "ok", text))
sys.exit(any(bad for _, bad, _ in done))
