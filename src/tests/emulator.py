"""emulator.py - all stories of tests/test_unit.py, each once, and which of them could not run because they need the library of the car (tests/desk), which is not here.
Ends with 1 if any story that can run fails.  NEMFAKEGRAPH=1 python build.py && python tests/emulator.py"""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); UNIT = os.path.join(HERE, "test_unit.py")
text = open(UNIT).read(); own = {"re": re, "os": os, "__file__": UNIT}
exec(text[text.index("STORIES ="):text.index("if len(sys.argv)")], own)
NEEDS_CAR = re.compile(r"^the files of the car are not here")


def one(story):
    r = subprocess.run([sys.executable, UNIT, story], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    why = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "said nothing"
    if not r.returncode: return story, "ok", r.stdout
    return story, "car" if not re.search(r"^FAILED", r.stdout, re.M) and NEEDS_CAR.search(why) else "FAILED", r.stdout


with ThreadPoolExecutor(os.cpu_count() or 1) as pool: done = list(pool.map(one, own["STORIES"]))
for story, how, out in done:
    if how == "FAILED": print("==== %s\n%s" % (story, "\n".join(l[:1500] for l in out.splitlines() if not l.startswith("ok"))))
for how in ("car", "FAILED"): print("%s: %s" % ("need the car's own library, not run" if how == "car" else "failed", " ".join(s for s, h, _ in done if h == how) or "none"))
print("%d stories: %d ok, %d checks in them; %d need the car's own library; %d failed" % (len(done), sum(h == "ok" for _, h, _ in done), sum(len(re.findall("^ok", o, re.M)) for _, h, o in done if h == "ok"), sum(h == "car" for _, h, _ in done), sum(h == "FAILED" for _, h, _ in done)))
sys.exit(any(h == "FAILED" for _, h, _ in done))
