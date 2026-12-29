#!/usr/bin/env python3
"""make_chip.py - makes chip-main.bin, chip-map.bin and chip-both.bin, the clips of the test with the unit's own video decoder (view/chip_test.c). Each has its pictures, and for each picture what has to come out.

chip-main: as CarPlay's picture in this car: 748 x 856, and the decoder is told 960 x 856, which is what view/graph30.c has the unit's filter tell it. chip-map: the first pictures of map.h264,
the stand-in for the iPhone's map (make_map.py), 640 x 384. The first picture of each is whole, and each one after it needs the one before.
chip-both: two videos in one, a picture of each in turns (turns.py), so that one decoder takes both: a moving picture of CarPlay's size, and the map in the corner of a picture of that same size. Its
settings are those of an iPhone's stream.
What has to come out is from the computer's own ffmpeg. H.264 decoders give the same bytes, every one of them, so one wrong dot is a wrong picture.
A file, in words of four bytes, the lowest byte first:   MARK, width, height, the width and the height that the decoder is told, how many pictures, how many words follow
then for each picture:   how many units, the sum over its brightness, the sum over its colours (rows of pairs), and for each unit its bytes and then the unit, filled up to a whole word
  needs: ffmpeg with libx264"""
import os
import re
import struct
import subprocess
import turns

HERE = os.path.dirname(os.path.abspath(__file__))
MARK, FIRST_SUM, TIMES, WORD = 0x31504843, 0x811C9DC5, 0x01000193, 4      # "CHP1"; the sum is FNV-1a over words of four bytes
MAIN, TOLD, MAP = (748, 856), (960, 856), (640, 384)
MAIN_PICTURES, MAP_PICTURES, BOTH_EACH = 44, 30, 30                       # as many as one step of the test needs in a row
SETTINGS, SLICES, MOST_BYTES = (7, 8), (1, 5), 400_000


def ffmpeg(*args): return subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True, stdout=subprocess.PIPE).stdout


START = b"\0\0\0\1"


def encode(name, source, pictures, keeps, *more):
    """CarPlay's profile and its level; only the first picture is whole"""
    ffmpeg(*source, "-frames:v", str(pictures), *more, "-pix_fmt", "yuv420p", "-c:v", "libx264", "-profile:v", "high", "-level", "3.1", "-crf", "36",
           "-x264-params", "bframes=0:scenecut=0:keyint=9999:ref=%d:weightp=0:slices=1:sliced-threads=0" % keeps if keeps > 1 else "bframes=0:scenecut=0:keyint=9999:ref=1:slices=1:sliced-threads=0", "-bsf:v", "filter_units=remove_types=6", name)


def make_both(name):
    """what each decodes to alone is what has to come out of the common one: that is compared here, too"""
    parts, keeps = [os.path.join(HERE, "part-%d.h264" % i) for i in range(2)], 4
    encode(parts[0], ("-f", "lavfi", "-i", "testsrc2=s=%dx%d:r=30:d=2" % MAIN), BOTH_EACH, keeps)
    encode(parts[1], ("-i", os.path.join(HERE, "map.h264")), BOTH_EACH, keeps, "-vf", "pad=%d:%d:0:0" % MAIN)
    with open(name, "wb") as f: f.write(b"".join(START + u for p in turns.in_turns(*map(pictures_of, parts)) for u in p))
    size, raw = MAIN[0] * MAIN[1] * 3 // 2, [ffmpeg("-i", x, "-f", "rawvideo", "-pix_fmt", "nv12", "-") for x in [*parts, name]]
    for i in range(2 * BOTH_EACH): assert raw[2][i * size:][:size] == raw[i % 2][i // 2 * size:][:size], "picture %d is another one than before" % i
    for x in parts: os.remove(x)


def sum_of(data):
    s = FIRST_SUM
    for w in struct.unpack("<%dI" % (len(data) // WORD), data): s = (s ^ w) * TIMES & 0xFFFFFFFF
    return s


def pictures_of(name):
    """each picture as its units; the settings go with the first one"""
    with open(name, "rb") as f: units = [u for u in re.split(b"\0\0\0?\1", f.read()) if u]
    out, before = [], []
    for u in units:
        kind = u[0] & 31
        assert kind in SETTINGS + SLICES, "a unit that the test does not want: %d" % kind
        if kind in SETTINGS: before.append(u)
        else: out.append(before + [u]); before = []
    return out


def packed(name, size, told, most):
    (w, h), one = size, size[0] * size[1]
    units, raw = pictures_of(name)[:most], ffmpeg("-i", name, "-frames:v", str(most), "-f", "rawvideo", "-pix_fmt", "nv12", "-")
    assert len(units) == most and len(raw) == most * one * 3 // 2, (len(units), len(raw))
    sums = [(sum_of(raw[i * one * 3 // 2:][:one]), sum_of(raw[i * one * 3 // 2 + one:][:one // 2])) for i in range(most)]
    assert len({s[0] for s in sums}) == most, "two pictures look the same"
    body = b"".join(struct.pack("<3I", len(p), *s) + b"".join(struct.pack("<I", len(u)) + u + bytes(-len(u) % WORD) for u in p) for p, s in zip(units, sums))
    return struct.pack("<7I", MARK, w, h, *told, most, len(body) // WORD) + body


if __name__ == "__main__":
    first, both = (os.path.join(HERE, x) for x in ("chip-main.h264", "chip-both.h264"))
    encode(first, ("-f", "lavfi", "-i", "testsrc2=s=%dx%d:r=30:d=2" % MAIN), MAIN_PICTURES, 1); make_both(both)
    for name, *what in (("chip-main.bin", first, MAIN, TOLD, MAIN_PICTURES), ("chip-map.bin", os.path.join(HERE, "map.h264"), MAP, MAP, MAP_PICTURES), ("chip-both.bin", both, MAIN, TOLD, 2 * BOTH_EACH)):
        data = packed(*what)
        assert len(data) < MOST_BYTES, (name, len(data))
        with open(os.path.join(HERE, name), "wb") as f: f.write(data)
        print(name, len(data), "bytes")
    for x in (first, both): os.remove(x)
