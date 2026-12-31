#!/usr/bin/env python3
"""Reads a DiPO.exe and compares it with the table BUILDS in core/dipo.c: python3 -I tools/read_dipo.py path/to/DiPO.exe

A known build: is each of our places used by its code, and is `ui` where its table of imports has it?
An unknown one: a row to begin with, if all nine places are there when they are moved by the same amount. That is a proposal and no proof: before it goes into the table, the code
around each place has to be read (docs/how-it-works.md, "Another DiPO.exe").
Nothing is written, and the file of the car stays where it is."""
import os
import re
import struct
import sys
from collections import Counter

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE, CODE_END, PLACES = 0x1E000, 0x38000, ("status", "client", "session", "ask_kind", "screen", "input", "ask", "ask_not", "stream")
MOST_MOVED = 0x20000


class Program:
    def __init__(self, data):
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[:2] != b"MZ" or data[pe:pe + 4] != b"PE\0\0": sys.exit("this is no program for Windows")
        opt, count, extra = pe + 24, struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
        self.base, self.imports = struct.unpack_from("<I", data, opt + 28)[0], struct.unpack_from("<I", data, opt + 104)[0]
        parts = [struct.unpack_from("<4I", data, opt + extra + 40 * i + 8) for i in range(count)]
        self.memory = bytearray(max(at + max(size, raw) for size, at, raw, _ in parts))
        for _, at, raw, file_at in parts: self.memory[at:at + raw] = data[file_at:file_at + raw]

    def word(self, at): return struct.unpack_from("<I", self.memory, at - self.base)[0]

    def text(self, at): return bytes(self.memory[at - self.base:self.memory.index(b"\0", at - self.base)]).decode("latin-1")

    def slot(self, name):
        """where the address of an imported function is put"""
        table = self.base + self.imports
        while self.word(table + 12):
            names, slots, k = self.base + (self.word(table) or self.word(table + 16)), self.base + self.word(table + 16), 0
            while entry := self.word(names + 4 * k):
                if not entry >> 31 and self.text(self.base + entry + 2) == name: return slots + 4 * k
                k += 1
            table += 20
        return 0


def table():
    with open(os.path.join(HERE, "core", "dipo.c"), encoding="utf-8") as f: rows = re.search(r"BUILDS\[\] = \{\n(.*?)\n\};", f.read(), re.S)[1]
    out = {}
    for row in re.findall(r"^\s*\{ (.*?) \}", rows, re.M):
        cells = row.split(", ")
        out[int(cells[0], 16)] = [int(c, 0) for c in cells[1:-1]], cells[-1]
    return out


def main():
    if len(sys.argv) != 2: sys.exit(__doc__)
    with open(sys.argv[1], "rb") as f: p = Program(f.read())
    words = [p.word(at) for at in range(CODE, CODE_END, 4)]
    used, total = Counter(words), 0x811C9DC5
    for w in words: total = (total ^ w) * 0x01000193 & 0xFFFFFFFF
    ui, known = p.slot("dipo_command_request_ui"), table()
    print("checksum %08X, loaded at %x, ui 0x%X" % (total, p.base, ui))
    if total in known:
        row, kind = known[total]
        print("in the table, as %s" % kind)
        for name, at in zip(PLACES, row): print("  %-8s 0x%X, used %d times" % (name, at, used[at]))
        wrong = [n for n, at in zip(PLACES, row) if not used[at]] + (["ui"] if row[9] and row[9] != ui else [])
        sys.exit("WRONG in the table: " + ", ".join(wrong) if wrong else 0)
    found = {}
    for row, kind in known.values():
        for moved in range(-MOST_MOVED, MOST_MOVED + 4, 4):
            places = tuple(at + moved for at in row[:9])
            if all(used[at] for at in places): found.setdefault(places, (kind, moved, row))
    print("not in the table; %d proposals" % len(found))
    for places, (kind, moved, row) in found.items():
        print("  like a build with %s, moved by %d; used %s times\n  { 0x%08X, %s, %s, %s }," % (kind, moved, " ".join(str(used[at]) for at in places), total,
              ", ".join("0x%X" % at for at in places), "0x%X" % ui if row[9] else "0", ", ".join(["0x%X" % v for v in row[10:12]] + [str(v) for v in row[12:]] + [kind])))
    sys.exit(1)


if __name__ == "__main__":
    main()
