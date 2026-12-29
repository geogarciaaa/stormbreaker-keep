#!/usr/bin/env python3
"""make_map.py - makes map.h264, a stand-in for the iPhone's map as a car has seen it: 640 x 384, H.264 High, level 3.0, 16 a second, first a plain grey picture that is whole, and after it only
pictures that need the one before. And map.txt: what has to be on the driver display for each, as a CRC-32 of its 640 x 480 dots. They are decoded by the computer's own ffmpeg and coloured
here, so that neither is by the code that is tested. The settings of map.h264 say the same about the colours as the iPhone's (in the car, December 2026): BT.601, with all values from 0 to 255.
Those of still.h264 say nothing, which means 16 to 235.
large.h264 is 480 x 288 and is made larger, three dots to four each way. night.h264 has twenty light pictures, and then dark ones.
wide.h264, widenight.h264 and widelarge.h264 are as large as CarPlay's picture, and the map is a part of them (PART, PART_LARGE).   needs: ffmpeg with libx264"""
import os
import re
import subprocess
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, HIGH, TOP, PICTURES, STILL = 640, 384, 480, 40, 41, 240
BLACK = b"\0\0\0\xff"
FULL, PART, PART_LARGE = (748, 856), (48, 240, 640, 384), (128, 288, 480, 288)
AS_IPHONE = "fullrange=on:colorprim=bt709:transfer=iec61966-2-1:colormatrix=smpte170m"
TV, ALL_VALUES = (16, 255 / 219, 255 / 224), (0, 1, 1)           # what is black, and how much brightness and colours are stretched


def ffmpeg(*args, **more): return subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True, stdout=subprocess.PIPE, **more).stdout


def clip(v): return 0 if v < 0 else 255 if v > 255 else v


def coloured(yuv, values):
    """BT.601, in 1/64"""
    black, light, colour = values; by = [round(64 * colour * f) for f in (1.772, -0.344136, -0.714136, 1.402)]; gain = round(128 * light)
    y, u, v = yuv[:W * H], yuv[W * H:W * H * 5 // 4], yuv[W * H * 5 // 4:]; out = bytearray(); known = {}
    for r in range(H):
        for x in range(W):
            k = y[r * W + x], u[r // 2 * (W // 2) + x // 2], v[r // 2 * (W // 2) + x // 2]
            if k not in known:
                a, b, c = max(k[0] - black, 0) * gain >> 1, k[1] - 128, k[2] - 128
                known[k] = bytes((clip(a + by[0] * b + 32 >> 6), clip(a + by[1] * b + by[2] * c + 32 >> 6), clip(a + by[3] * c + 32 >> 6), 255))
            out += known[k]
    return BLACK * W * TOP + bytes(out) + BLACK * W * (HIGH - H - TOP)


def larger(p, w, h):
    """a plane with four dots for three, each way: first between two rows, then between two dots, each rounded"""
    rows = [p[r * w:][:w] for r in range(h)]; between = lambda a, b, k: a * (4 - k) + b * k + 2 >> 2; out = bytearray()
    for r in range(h * 4 // 3):
        a, b, k = rows[r * 3 // 4], rows[min(r * 3 // 4 + 1, h - 1)], r * 3 % 4; line = [between(x, y, k) for x, y in zip(a, b)] if k else list(a); line.append(line[-1])
        out += bytes(between(line[x * 3 // 4], line[x * 3 // 4 + 1], x * 3 % 4) for x in range(w * 4 // 3))
    return bytes(out)


def part_of(p, w, h, x, y, pw, ph):
    cut = lambda q, w, x, y, pw, ph: b"".join(q[(y + r) * w + x:][:pw] for r in range(ph)); n = w * h
    return cut(p, w, x, y, pw, ph) + cut(p[n:], w // 2, x // 2, y // 2, pw // 2, ph // 2) + cut(p[n * 5 // 4:], w // 2, x // 2, y // 2, pw // 2, ph // 2)


def as_shown(p, w, h):
    """what the decoder gives, in the size that is between the gauges"""
    if w == W: return p
    n = w * h; return larger(p[:n], w, h) + larger(p[n:n * 5 // 4], w // 2, h // 2) + larger(p[n * 5 // 4:], w // 2, h // 2)


def make(name, pictures, says, values, *what, size=(W, H), whole=0, part=None):
    """name.h264, and name.txt: what each picture is on the display. says: about its colours, in its settings. whole: this one does not need those before it, like the first one. part: what of it is the map"""
    path = os.path.join(HERE, name)
    ffmpeg(*what, "-frames:v", str(pictures), "-pix_fmt", "yuv420p", "-c:v", "libx264", "-profile:v", "high", "-level", "3.1" if part else "3.0", "-crf", "34",
           "-x264-params", "bframes=0:scenecut=0:keyint=9999:ref=1:slices=1:sliced-threads=0" + (says and ":" + says), "-bsf:v", "filter_units=remove_types=6", path + ".h264")
    with open(path + ".h264", "rb") as f: units = [u for u in re.split(b"\0\0\0?\1", f.read()) if u]
    if whole:                                         # FFmpeg says the settings once more there. An iPhone sends them once, apart from the pictures
        units = units[:2] + [u for u in units[2:] if u[0] & 31 not in (7, 8)]
        with open(path + ".h264", "wb") as f: f.write(b"".join(b"\0\0\0\1" + u for u in units))
    kinds = [u[0] & 31 for u in units]; assert kinds == [7, 8] + [5 if i in (0, whole) else 1 for i in range(pictures)], kinds
    yuv = ffmpeg("-i", path + ".h264", "-f", "rawvideo", "-"); one = size[0] * size[1] * 3 // 2; assert len(yuv) == pictures * one; known = {}
    for i in range(pictures):
        p = yuv[i * one:][:one]
        if p not in known: known[p] = zlib.crc32(coloured(as_shown(part_of(p, *size, *part), *part[2:]) if part else as_shown(p, *size), values))
    with open(path + ".txt", "w") as f: f.write("".join("%08x\n" % known[yuv[i * one:][:one]] for i in range(pictures)))


if __name__ == "__main__":
    make("map", PICTURES, AS_IPHONE, ALL_VALUES, "-f", "lavfi", "-i", "color=0x808080:s=640x384:r=16:d=0.0625[g];testsrc2=s=640x384:r=16:d=2.5[t];[g][t]concat=n=2:v=1")
    # still.h264: the same picture for fifteen seconds, as in the car on 28 December 2026 (22 a second came, and nothing in them was new), and then one in which something moves
    make("still", STILL + 20, "", TV, "-f", "lavfi", "-i", "testsrc2=s=640x384:r=16:d=0.0625,loop=loop=%d:size=1:start=0[g];testsrc2=s=640x384:r=16:d=1.5[t];[g][t]concat=n=2:v=1" % (STILL - 1))
    make("large", PICTURES, AS_IPHONE, ALL_VALUES, "-f", "lavfi", "-i", "color=0x808080:s=480x288:r=16:d=0.0625[g];testsrc2=s=480x288:r=16:d=2.5[t];[g][t]concat=n=2:v=1", size=(480, 288))
    make("night", 40, AS_IPHONE, ALL_VALUES, "-f", "lavfi", "-i", "color=0xE8E4D8:s=640x384:r=16:d=1.25,drawbox=x=200:y=100:w=160:h=90:color=0x90B0E0:t=fill[g];color=0x202830:s=640x384:r=16:d=1.25,drawbox=x=200:y=100:w=160:h=90:color=0x103050:t=fill[t];[g][t]concat=n=2:v=1", "-force_key_frames", "1.25", "-forced-idr", "1", whole=20)      # the first dark one is whole as well
    # widenight.h264: twenty-six light pictures, and then dark ones; there is as much in both as the comparison of view/second.c needs
    make("widenight", PICTURES, AS_IPHONE, ALL_VALUES, "-f", "lavfi", "-i", "testsrc2=s=640x384:r=16:d=1.625,lutyuv=y=val*0.6+100[a];testsrc2=s=640x384:r=16:d=1,lutyuv=y=val*0.5[b];[a][b]concat=n=2:v=1,pad=%d:%d:%d:%d:0x202020" % (*FULL, *PART[:2]), size=FULL, part=PART)
    for name, part in (("wide", PART), ("widelarge", PART_LARGE)):
        s = "%dx%d" % part[2:]; make(name, PICTURES, AS_IPHONE, ALL_VALUES, "-f", "lavfi", "-i", "color=0x808080:s=%s:r=16:d=0.0625[g];testsrc2=s=%s:r=16:d=2.5[t];[g][t]concat=n=2:v=1,pad=%d:%d:%d:%d:black" % (s, s, *FULL, *part[:2]), size=FULL, part=part)
