#!/usr/bin/env python3
"""test_package.py - looks at the finished package, after `python build.py` and tests/desk/build.sh: is it Stormbreaker, is all of it there, and is what its program puts into DiPO.exe
byte for byte what tests/desk has tested?"""
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "build", "pkg")
sys.path.insert(0, os.path.join(ROOT, "tests", "desk"))
import car as desk  # noqa: E402

FILES = ["ManifestFile.ini", "Nordlys.exe", "app_pane.png", "carplay-120.png", "carplay-180.png", "carplay-256.png", "chip-both.bin", "chip-main.bin", "chip-map.bin", "driver.bin", "icon.png", "licenses/AndroidAuto-GPL-3.0.txt", "licenses/AndroidAuto-THIRD-PARTY.md", "licenses/FFmpeg-LGPL-2.1.txt", "licenses/GPL-2.0.txt", "licenses/NOTICE.txt",
         "licenses/openihu.txt", "mini.png", "qml/Key.qml", "qml/Option.qml", "qml/Theme.js", "qml/Words.qml", "qml/axe.png", "qml/day.png", "qml/glow0.png", "qml/glow1.png", "qml/glow2.png", "qml/glow3.png", "qml/main.qml", "qml/night.png", "tile_icon.png"]
THUMB, ALIGN, LEAST_CODE = 0x1C2, 16, 5000
MAY_SAY_NEMOPLAY = {"nemoplay.exe", "\\Temp\\Nemoplay-decoder.open"}      # that Mjolnir runs already; and the mark the two share, see view/graph30.c
REAL_PICTURES = b"[graph] scan %d"                                 # only view/graph30.c says that
failed = []


def check(what, ok, seen=""):
    print(("ok    " if ok else "FAILED") + " " + what + ("" if ok else "   " + str(seen)))
    if not ok: failed.append(what)


def read(name):
    with open(os.path.join(PKG, name), "rb") as f: return f.read()


def tested_code():
    c = desk.Car(); a = desk.App(c, os.path.join(ROOT, "tests", "desk", "app.dll")); a.wish(small=(0, 0, 748, 480)); assert a.install() == 1
    front = a.at["size"] + ALIGN - 1 & ~(ALIGN - 1)
    return c.read(a.there + front, c.flushed[0][1] - front).rstrip(b"\0")


class Program:
    def __init__(s, d):
        s.d = d; pe = s.pe = struct.unpack_from("<I", d, 0x3C)[0]; s.machine, n = struct.unpack_from("<2H", d, pe + 4); o = struct.unpack_from("<H", d, pe + 20)[0]
        s.parts = [struct.unpack_from("<4I", d, pe + 24 + o + 40 * i + 8) for i in range(n)]      # size in memory, where there, size in the file, where there
    def rva(s, at): return next(at - r + v for _, v, z, r in s.parts if r <= at < r + z)
    def at(s, rva): return next(rva - v + r for z, v, _, r in s.parts if v <= rva < v + z)
    def corrected(s):
        """the places that Windows corrects when it loads the program somewhere else"""
        rva, size = struct.unpack_from("<2I", s.d, s.pe + 24 + 96 + 40); out = []
        if not size: return out
        q = s.at(rva); stop = q + size
        while q < stop:
            page, m = struct.unpack_from("<2I", s.d, q); out += [page + (e & 0xFFF) for e in struct.unpack_from("<%dH" % ((m - 8) // 2), s.d, q + 8) if e >> 12]; q += m
        return out


files = sorted(os.path.relpath(os.path.join(d, f), PKG) for d, _, names in os.walk(PKG) for f in names)
check("all files are there, and no others", files == sorted(FILES), set(files) ^ set(FILES))
said = dict(re.findall(r'(?m)^\s*(\w+)\s*=\s*"?(.*?)"?\s*$', read("ManifestFile.ini").decode("utf-16")))
check("in the car's list of apps its name is two words, so that it is not cut", said.get("ApplicationName") == "Storm Breaker", said.get("ApplicationName"))
check("it says that it is Stormbreaker", {"0x000000EC", "Nordlys"} <= set(said.values()) and not {"0x000000CB", "0x000000CC"} & set(said.values()), said)
p = Program(read("Nordlys.exe")); code = tested_code()
check("a program for the unit's processor", p.machine == THUMB, hex(p.machine))
check("the code for DiPO.exe is in it once, as tested at the desk", len(code) > LEAST_CODE and p.d.count(code) == 1, (len(code), p.d.count(code)))
if p.d.count(code) == 1:
    begins = p.rva(p.d.index(code)); inside = [hex(x) for x in p.corrected() if begins <= x < begins + len(code)]
    check("it begins at a multiple of 16, as it does in DiPO.exe", begins % ALIGN == 0, hex(begins)); check("nothing in it has to be corrected for its place", not inside, inside)
check("the real picture code, not the tests' stand-in", REAL_PICTURES in p.d)
text = p.d.decode("latin-1") + "\n" + p.d.decode("utf-16-le", "replace") + "\n" + p.d[1:].decode("utf-16-le", "replace")
with open(os.path.join(ROOT, "qml", "main.qml"), encoding="utf-8") as f: page = re.sub(r"\s//.*", "", f.read())
said = [t.strip() for t in re.findall(r'"([^"\n]*)"', page) if " " in t.strip()]
LONGEST = 20                                                      # words in a sentence, as Simplified Technical English (ASD-STE100) has it for instructions
unlike = [t for t in said if any(len(x.split()) > LONGEST for x in re.split(r"(?<=[.?]) ", t)) or re.search(r"(?i)\b(the|an) iphone|\b(the|this) (car|head unit)\b|\bunplug|\b(is|was|were|been) \w+ed\b(?<!is connected)|'s\b|\bstill\b|\bonce more\b|by itself", t)]
check("the page speaks Simplified Technical English, as far as a program can tell", len(said) > 40 and not unlike, unlike or len(said))
asks = {}                                                         # which of the display driver's calls the source has, who calls it at all, and from how many places it writes
for d in ("view", "resize"):
    for f in sorted(os.listdir(os.path.join(ROOT, d))):
        with open(os.path.join(ROOT, d, f), encoding="utf-8") as g: source = g.read()
        if "DeviceIoControl" in source or "DTD1:" in source: asks[f] = sorted(set(re.findall(r"#define CALL_\w+ (0x[0-9a-fA-F]+)u", source))), source.count("control("), source.count("call_driver(CALL_WRITE")
check("the display driver is asked for its version, for registers, and in one place for two new addresses", asks == {"dim.c": (["0x12090003", "0x80000008", "0x8000000C"], 1, 1), "chip.c": ([], 1, 0)}, asks)
sources = {f: open(os.path.join(ROOT, "view", f), encoding="utf-8").read() for f in sorted(os.listdir(os.path.join(ROOT, "view")))}
check("the decoder's two drivers are opened in one file, and asked only what the unit's own filter asks", [f for f, x in sources.items() if re.search(r'L"(CPM1|VDP1):"', x)] == ["chip.c"]
      and set(re.findall(r"\b0x(?:13D|41)\w*", sources["chip.c"])) == {"0x13D7", "0x13D8", "0x13DC", "0x13DE", "0x41", "0x4104", "0x4105", "0x4107", "0x4108"}, set(re.findall(r"\b0x(?:13D|41)\w*", sources["chip.c"])))
check("the test picture is as large as the picture between the gauges, and nothing in it can be seen through", len(read("driver.bin")) == 640 * 480 * 4 and set(read("driver.bin")[3::4]) == {255})
check("in the program, too, there is one way to it", text.count("DeviceIoControl") == text.count("DTD1:") == 1, (text.count("DeviceIoControl"), text.count("DTD1:")))
icons = {side: read("carplay-%d.png" % side) for side in (120, 180, 256)}
check("the pictures for the icon in CarPlay have the sizes that the iPhone is told of", all(x[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">2I", x[16:24]) == (side, side) for side, x in icons.items()) and [int(n) for n in re.findall(r"carplay-(\d+)\.png\", (\d+)", sources["resize.c"]) for n in n] == [120, 120, 180, 180, 256, 256])
check("and there is room for all three in the car's program", sum(len(x) + 15 & ~15 for x in icons.values()) <= 64 << 10, {k: len(v) for k, v in icons.items()})
names = {m for m in re.findall(r"[\x20-\x7e]*nemoplay[\x20-\x7e]*", text, re.I)}
check("the name of the other app is only where it has to be", names <= MAY_SAY_NEMOPLAY, names - MAY_SAY_NEMOPLAY)
sys.exit(1 if failed else 0)
