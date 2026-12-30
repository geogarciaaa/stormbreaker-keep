#!/usr/bin/env python3
"""The stories of tests/test_unit.py with Nordlys's own program instead of the example:  python build.py --app nordlys && python nordlys/emulator.py
Ends with 1 if one fails that is not in OTHER_PAGE: there the story is about something that this page does in another way on purpose, or about an IHU 3.0."""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); UNIT = os.path.join(os.path.dirname(HERE), "tests", "test_unit.py")
text = open(UNIT, encoding="utf-8").read(); own = {"os": os, "sys": sys, "re": re}
exec(text[text.index("STORIES = "):text.index("\nif ", text.index("STORIES = "))], own)
OTHER_PAGE = set()                                # filled from the first run, each one looked at
env = dict(os.environ, APP_PKG=os.path.join(HERE, "build", "pkg"))


def one(story):
    r = subprocess.run([sys.executable, UNIT, story], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env); return story, r.returncode, r.stdout


with ThreadPoolExecutor(os.cpu_count() or 2) as pool: done = list(pool.map(one, [s for s in own["STORIES"] if not s.endswith("_30")]))
bad = [d for d in done if d[1] and d[0] not in OTHER_PAGE]
for story, _, out in bad: print("==== %s\n%s" % (story, "\n".join(l[:700] for l in out.splitlines() if not l.startswith("ok"))))
print("%d stories, %d ok, %d about another page, %d failed: %s" % (len(done), sum(not d[1] for d in done), sum(bool(d[1]) and d[0] in OTHER_PAGE for d in done), len(bad), " ".join(d[0] for d in bad)))
sys.exit(bool(bad))
