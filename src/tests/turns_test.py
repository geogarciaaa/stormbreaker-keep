#!/usr/bin/env python3
"""turns_test.py - view/turns.c, which puts two H.264 videos into one stream, on the computer: each decoded picture has to be, dot by dot, what its own video gives alone.

  python3 tests/turns_test.py        needs ffmpeg with libx264, and ziglang
The videos are made here in the shape of an iPhone's (tests/data/make_chip.py), and in shapes that it may have as well: other kept pictures named by hand, several slices, whole pictures in the middle,
other second settings. tests/data/long*.h264 are from Apple's own encoder (make_long.swift), whose heads are as in the car's logs: pictures that are kept for long. turns.py in tests/data, with which the clip for the car was made, has to give the same bytes. Not shown: what the unit's own decoder makes of it."""
import ctypes
import os
import random
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "data"))
import turns  # noqa: E402

SIZE, W, H = 748 * 856 * 3 // 2, 748, 856
MAIN, SECOND, MORE, PICTURES = 0, 1, 512, 48
START, SETS, SLICES = b"\0\0\0\1", (7, 8), (1, 5)
SEEN = [0, 0]


def check(what, ok, more=""):
    SEEN[0] += 1; SEEN[1] += not ok; print("ok    " if ok else "FAILED", what, "" if ok else str(more)[:600])


def library(folder):
    to = os.path.join(folder, "turns.so"); view = os.path.join(HERE, "..", "view")
    subprocess.run([sys.executable, "-m", "ziglang", "cc", "-shared", "-O1", "-D_FORTIFY_SOURCE=0", "-Wall", "-Wextra", "-Werror", "-Wno-pointer-to-int-cast", "-I", os.path.join(HERE, "host30"), "-I", os.path.join(HERE, "host30", "posix"), "-I", view, os.path.join(view, "turns.c"), "-o", to], check=True)
    lib = ctypes.CDLL(to); lib.turns_picture.restype = ctypes.c_uint32; return lib


class Turns:
    """turns.c; its own structure is opaque here but for the words that it says"""
    BYTES = 1 << 16
    def __init__(s): s.room = ctypes.create_string_buffer(s.BYTES); LIB.turns_begin(s.room)
    def picture(s, whose, units, room=None):
        data = with_lengths(units); n = len(data) + MORE if room is None else room; out = ctypes.create_string_buffer(b"\xA5" * (n + 16), n + 16)
        got = LIB.turns_picture(s.room, whose, data, len(data), out, n); assert out.raw[n:] == b"\xA5" * 16, "written behind its room"
        return units_of(out.raw[:got]) if got else None
    def leave(s): LIB.turns_leave(s.room)


def with_lengths(units): return b"".join(len(u).to_bytes(4, "big") + u for u in units)
def units_of(data):
    out, at = [], 0
    while at < len(data): n = int.from_bytes(data[at:at + 4], "big"); out.append(data[at + 4:at + 4 + n]); at += 4 + n
    assert at == len(data), "the lengths are wrong"; return out


def ffmpeg(*args): return subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True, stdout=subprocess.PIPE).stdout
def clip(name): return pictures_of(open(os.path.join(HERE, "data", name + ".h264"), "rb").read())
LONG = "longcar", "longmap", "longcarkey", "longmapkey"
def raw(folder, name, pictures):
    """decoded by ffmpeg, which must not complain"""
    path = os.path.join(folder, name + ".h264"); open(path, "wb").write(b"".join(START + u for p in pictures for u in p))
    ran = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "warning", "-y", "-i", path, "-fps_mode", "passthrough", "-f", "rawvideo", "-"], capture_output=True, check=True)
    return [ran.stdout[i:i + SIZE] for i in range(0, len(ran.stdout), SIZE)], [x for x in ran.stderr.decode().splitlines() if "[h264" in x]


def pictures_of(data):
    """each picture as its units; settings go with the picture after them"""
    out, before = [], []
    for u in (u for u in re.split(b"\0\0\0?\1", data) if u):
        kind = u[0] & 31
        if kind in SETS or kind not in SLICES: before.append(u); continue
        if u[1] & 0x80: out.append(before + [u]); before = []
        else: out[-1].append(u)
    return out


def encode(folder, name, source, size=(W, H), keeps=4, more="", chroma=0):
    path = os.path.join(folder, name + "-in.h264")
    ffmpeg("-f", "lavfi", "-i", source, "-frames:v", str(PICTURES), "-vf", "scale=400:240,pad=%d:%d:0:0" % size if name.startswith("map") else "scale=%d:%d" % size, "-pix_fmt", "yuv420p", "-c:v", "libx264", "-profile:v", "high", "-level", "3.1", "-crf", "34",
           "-x264-params", "bframes=0:scenecut=0:keyint=9999:ref=%d:weightp=0:slices=1:sliced-threads=0:chroma-qp-offset=%d%s" % (keeps, chroma, more), "-bsf:v", "filter_units=remove_types=6", path)
    return pictures_of(open(path, "rb").read())


def by_name(video, mix=None, ends_none=False):
    """the same video, but each picture names the ones that it needs, and the ones that go: what an iPhone may do as well. mix: in another order, which gives other pictures, but each decoder has to give the same ones"""
    sets = {u[0] & 31: u for u in video[0]}; one = turns.Video(sets[7], sets[8]); both = turns.Both([one, one]); both.mix = mix or both.mix; both.ends_none = ends_none; out = [both.picture(0, p) for p in video]
    out[0] = [turns.sps_for_both(one.sps, one.sps["keeps"]), sets[8]] + out[0]; return out


ARGS = {1: 1, 2: 1, 3: 2, 4: 1, 5: 0, 6: 1}                     # so many numbers behind each order about the kept pictures
class Head:
    """the head of a slice, to be changed and written again"""
    def __init__(s, unit, sps, pps):
        r = s.r = turns.Bits(unit); s.q = sps; s.head = r.u(8); s.whole = s.head & 31 == 5; s.first, s.kind, s.sets, s.frame = r.ue(), r.ue(), r.ue(), r.u(sps["frame"]); pps = s.p = pps[s.sets] if s.sets in pps else pps
        s.idr = r.ue() if s.whole else None; s.count = r.u(sps["count"]) if sps["order"] == 0 else None; s.inter = s.kind % 5 == 0; s.refs, s.names, s.marks = pps["refs"], None, None
        if s.inter:
            if r.u(1): s.refs = r.ue() + 1
            if r.u(1):
                s.names = []
                while (how := r.ue()) != 3: s.names.append((how, r.ue()))
        if s.whole: s.flags = r.u(1), r.u(1)
        elif r.u(1):
            s.marks = []
            while how := r.ue(): s.marks.append((how, *(r.ue() for _ in range(ARGS[how]))))
        s.cabac = r.ue() if s.inter else None; s.quality = r.se(); s.edges = r.ue() if pps["edges"] else None; s.edge = (r.se(), r.se()) if s.edges not in (None, 1) else ()
        while r.at & 7: assert r.u(1) == 1
    def unit(s):
        o = turns.Out(); o.ue(s.first); o.ue(s.kind); o.ue(s.sets); o.u(s.frame, s.q["frame"])
        if s.whole: o.ue(s.idr)
        if s.count is not None: o.u(s.count, s.q["count"])
        if s.inter:
            o.u(s.refs != s.p["refs"], 1)
            if s.refs != s.p["refs"]: o.ue(s.refs - 1)
            o.u(s.names is not None, 1); [o.ue(x) for n in s.names or () for x in n]
            if s.names is not None: o.ue(3)
        if s.whole: [o.u(f, 1) for f in s.flags]
        else:
            o.u(s.marks is not None, 1); [o.ue(x) for m in s.marks or () for x in m]
            if s.marks is not None: o.ue(0)
        if s.inter: o.ue(s.cabac)
        o.se(s.quality)
        if s.edges is not None: o.ue(s.edges); [o.se(e) for e in s.edge]
        o.b += "1" * (-len(o.b) % 8); return o.unit(s.head, s.r.d[s.r.at >> 3:])


def settings_of(video): sets = {u[0] & 31: u for u in video[0]}; return turns.read_sps(sets[7]), turns.read_pps(sets[8])
def by_name_long(video, later=False):
    """the same video, but each picture names what it needs, and says by its place that a picture which is kept for long goes. later: a picture is kept for long only with the one after it"""
    sets, kept, out = settings_of(video), [], []         # kept: the number, its place in the old stream, and in the new one; None: it has none
    for p in video:
        h = Head(p[-1], *sets); mine, gone, marks = None, [], []; at = lambda place: [k for k in kept if k[1] == place and place is not None]; number = lambda d: [k for k in kept if k[1] is None and k[0] == h.frame - d - 1]
        if h.inter:
            order, last = sorted((k for k in kept if k[1] is None), key=lambda k: -k[0]) + sorted((k for k in kept if k[1] is not None), key=lambda k: k[1]), h.frame
            for i, (how, d) in enumerate(h.names or ()):
                if how != 2: last += -d - 1 if how == 0 else d + 1
                one = (at(d) if how == 2 else [k for k in kept if k[1] is None and k[0] == last])[0]; order = order[:i] + [one] + [k for k in order[i:] if k is not one]
            h.names, last = [], h.frame
            for k in order[:h.refs]:
                if k[2] is not None: h.names.append((2, k[2]))
                else: h.names.append((int(k[0] > last), abs(k[0] - last) - 1)); last = k[0]
        if h.whole: gone, mine = kept, 0 if h.flags[1] else None; h.flags = (0, int(h.flags[1] and not later))
        else:
            for how, *n in h.marks or ():
                if how == 1: gone += number(n[0])
                if how == 2: gone += at(n[0])
                if how == 4: gone += [k for k in kept if k[1] is not None and k[1] >= n[0]]
                if how == 6: gone += at(n[0]); mine = n[0]
                assert how != 3
            if h.marks is None and len(kept) >= sets[0]["keeps"]: gone += [min((k for k in kept if k[1] is None), key=lambda k: k[0])]
            for k in kept:
                if any(k is g for g in gone): marks.append((1, h.frame - k[0] - 1) if k[2] is None else (2, k[2]))
                elif k[2] != k[1]: marks += [(4, 4), (3, h.frame - k[0] - 1, k[1])]; k[2] = k[1]
            if mine is not None and not later: marks += [(4, 4), (6, mine)]
            marks.sort(key=lambda m: m[0] != 2); h.marks = marks or None      # first the places are made free
        kept = [k for k in kept if not any(k is g for g in gone)] + [[h.frame, mine, None if later else mine]]; out.append(p[:-1] + [h.unit()])
    return out


def join(order, main, second, leaves=()):
    """whose picture comes next; leaves: before these the second video ends. Gives the stream, and what each of its pictures is"""
    t, at, out, what = Turns(), [0, 0], [], []
    for i, whose in enumerate(order):
        if i in leaves: t.leave(); assert second[at[1]][0][0] & 31 in SETS or second[at[1]][0][0] & 31 == 5, "it can only come back with a whole one"
        video = (main, second)[whose]; got = t.picture(whose, video[at[whose]]); assert got, (i, whose, at)
        out.append(got); what.append((whose, at[whose])); at[whose] += 1
    return out, what


def obeys(pictures):
    """the common stream by the standard's rules for kept pictures, which ffmpeg does not insist on, and the unit's decoder may. Gives the first thing that is wrong"""
    sps, pps, last = turns.read_sps(pictures[0][0]), {}, None; kept, places = {}, 0      # kept: the number, or the place with a P before it
    for n, units in enumerate(pictures):
        for u in units:
            if u[0] & 31 == 8: r = turns.Bits(u); r.u(8); number = r.ue(); o = turns.Out(); o.ue(0); o.b += "".join(str(r.u(1)) for _ in range(len(r.d) * 8 - r.at)); o.b += "0" * (-len(o.b) % 8); pps[number] = turns.read_pps(o.unit(u[0]))
        heads = [Head(u, sps, pps) for u in units if u[0] & 31 in SLICES]; h = heads[0]
        if any((x.frame, x.marks, x.count) != (h.frame, h.marks, h.count) for x in heads): return n, "the slices do not say the same"
        if h.frame != (0 if h.whole else (last + 1) % (1 << sps["frame"])): return n, "a number is left out"
        last = h.frame
        for x in heads:
            at = h.frame
            for how, d in x.names or ():
                if how == 2: ok = "P%d" % d in kept
                else: at += -d - 1 if how == 0 else d + 1; ok = at in kept
                if not ok: return n, "it needs a picture that is not kept: %s" % ((how, d),)
            if x.inter and x.names is not None and len(x.names) < x.refs: return n, "not each one is named"
        if h.whole: kept, places, mine = {}, h.flags[1], "P0" if h.flags[1] else h.frame
        else:
            mine = h.frame
            for how, *a in h.marks or ():
                if how == 1:
                    if kept.pop(h.frame - a[0] - 1, None) is None: return n, "one goes that is not there"
                elif how == 2:
                    if kept.pop("P%d" % a[0], None) is None: return n, "a place is made free that is free"
                elif how == 4: places = a[0]; kept = {k: 1 for k in kept if type(k) is int or int(k[1:]) < places}
                elif how == 3:
                    if a[1] >= places or kept.pop(h.frame - a[0] - 1, None) is None: return n, "a place that is not allowed, or nothing to keep there"
                    kept["P%d" % a[1]] = 1
                elif how == 6:
                    if a[0] >= places: return n, "a place that is not allowed"
                    mine = "P%d" % a[0]
                else: return n, "an order that should not be there"
            if h.marks is None and len(kept) >= sps["keeps"]: return n, "the oldest one would go by itself, whosever it is"
        kept[mine] = 1
        if len(kept) > sps["keeps"]: return n, "too many are kept"
    return ()


def same(folder, name, order, main, second, alone, leaves=()):
    out, what = join(order, main, second, leaves); bad = obeys(out)
    if bad: return False, bad
    got, said = raw(folder, name, out); wrong = [i for i, (whose, k) in enumerate(what) if i >= len(got) or got[i] != alone[whose][k]]
    kinds = [u[0] & 31 for p in out for u in p]
    return (not wrong and not said and len(got) == len(what) and kinds.count(5) >= 1 and kinds[2:].count(7) == 0 and all(5 not in [u[0] & 31 for u in p] for p in out[1:])), (len(wrong), wrong[:5], len(got), len(what), said[:3])


def main():
    global LIB
    with tempfile.TemporaryDirectory() as folder:
        LIB = library(folder); moving, plan = "testsrc2=s=748x856:r=30:d=4", "mandelbrot=s=640x384:r=30:start_scale=2:end_scale=0.4:end_pts=60"
        wanted = {"car": (moving,), "map": (plan,), "car3": (moving, (W, H), 4, ":slices=3"), "map3": (plan, (W, H), 4, ":slices=2"), "carkey": (moving, (W, H), 4, ":keyint=11:min-keyint=11"), "mapkey": (plan, (W, H), 4, ":keyint=9:min-keyint=9"),
                  "mapother": (plan, (W, H), 4, ":keyint=9:min-keyint=9", 4), "map1": (plan, (W, H), 1), "car2": (moving, (W, H), 2), "mapsmall": (plan, (640, 384)), "maplower": (plan, (W, H - 16)), "car8": (moving, (W, H), 8), "maptimes": (plan, (W, H), 4, ":trellis=2:me=umh:subme=9:deblock=2,1")}
        with ThreadPoolExecutor(8) as pool:
            made = dict(zip(wanted, pool.map(lambda k: encode(folder, k, *wanted[k]), wanted))); mixing = random.Random(5); mixed = lambda order: mixing.sample(order, len(order)); made.update(carname=by_name(made["car"]), mapname=by_name(made["map"]), carmixed=by_name(made["car"], mixed), mapmixed=by_name(made["map"], mixed))
            made.update({k: clip(k) for k in LONG}, longname=by_name_long(clip("longcar")), longlater=by_name_long(clip("longmap"), later=True))
            alone = dict(zip(made, pool.map(lambda k: raw(folder, k, made[k])[0] if k not in ("mapsmall", "maplower") else [], made)))
            check("(the videos are there)", all(len(x) == PICTURES for x in alone.values() if x) and alone["carname"] == alone["car"] and alone["mapname"] == alone["map"] and alone["longname"] == alone["longcar"] and alone["longlater"] == alone["longmap"], {k: len(v) for k, v in alone.items()})
            dice, each = random.Random(7), [i % 2 for i in range(2 * PICTURES)]
            some = [0, 0, 0] + dice.sample([0] * 40 + [1] * 24, 64); long_main, long_second = [0] * 30 + each[:16], [0, 0] + [1] * 40 + each[:12]
            sets = [("in turns", each, "car", "map", ()), ("in any order", some, "car", "map", ()), ("the main one goes on alone first", long_main, "car", "map", ()), ("the main one stands still", long_second, "car", "map", ()),
                    ("each picture names what it needs", some, "carname", "mapname", ()), ("one names, the other does not", each, "car", "mapname", ()), ("the needed ones in any order", some, "carmixed", "mapmixed", ()), ("pictures in several slices", some, "car3", "map3", ()),
                    ("whole pictures in between", some, "carkey", "mapkey", ()), ("other second settings", some, "car", "mapother", ()), ("other second settings, and whole ones of both", each, "carkey", "mapother", ()),
                    ("the second one keeps one picture", some, "car", "map1", ()), ("the main one keeps two", each, "car2", "map", ()), ("other ways of coding", each, "car", "maptimes", ()),
                    ("the second one ends, and comes back", [0] + [1] * 9 + [0] * 12 + [1] * 9 + [0, 1] * 3, "car", "mapkey", (22,)), ("ends and comes back with other settings", [0] + [1] * 9 + [0] * 3 + [1] * 9 + [0, 1] * 3, "car", "mapother", (13,)),
                    ("kept for long, in turns", each, "longcar", "longmap", ()), ("kept for long, in any order", some, "longcar", "longmap", ()), ("kept for long, and whole ones in between", some, "longcarkey", "longmapkey", ()),
                    ("kept for long in the main one only", some, "longcar", "map", ()), ("kept for long in the second one only", some, "car", "longmap", ()), ("kept for long, the main one stands still", long_second, "longcar", "longmap", ()),
                    ("kept for long, the main one goes on alone first", long_main, "longcar", "longmap", ()), ("kept for long, the second one ends, and comes back", [0] + [1] * 9 + [0] * 12 + [1] * 9 + [0, 1] * 3, "longcar", "longmapkey", (22,)),
                    ("kept for long only later, and let go by its place", some, "longname", "longlater", ())]
            for (name, *_), (ok, more) in zip(sets, pool.map(lambda x: same(folder, "both-%d" % sets.index(x), x[1], made[x[2]], made[x[3]], (alone[x[2]], alone[x[3]]), x[4]), sets)): check("both are right: " + name, ok, more)
        car, plan_ = made["car"], made["map"]
        turns.FRAME_BITS = 16; theirs = turns.in_turns(car, plan_); ours, _ = join(each, car, plan_); check("turns.py gives the same bytes", theirs == ours, next(((i, a[-1][:24].hex(), b[-1][:24].hex()) for i, (a, b) in enumerate(zip(theirs, ours)) if a != b), ""))
        t = Turns(); check("the second one cannot begin it", t.picture(SECOND, plan_[0]) is None and t.picture(MAIN, car[1]) is None and t.picture(MAIN, car[0]))
        check("nor come in with a picture that is not whole", t.picture(SECOND, plan_[1]) is None and t.picture(SECOND, plan_[0]))
        check("a missing picture is noticed, in both", t.picture(SECOND, plan_[2]) is None and t.picture(MAIN, car[2]) is None and t.picture(SECOND, plan_[1]) and t.picture(MAIN, car[1]))
        check("another size does not fit", all(Turns_with(car[0]).picture(SECOND, made[k][0]) is None for k in ("mapsmall", "maplower"))); check("nor does a main one that keeps too many", Turns().picture(MAIN, made["car8"][0]) is None)
        t = Turns_with(car[0]); check("nor a second one that keeps too many", t.picture(SECOND, made["car8"][0]) is None and t.picture(MAIN, car[1])); settings_later(made["car8"], car, plan_); keeps_all = by_name(car[:12], ends_none=True); t = Turns(); got = [t.picture(MAIN, p) is not None for p in keeps_all]; check("a video that keeps more and more pictures than it said is not taken from then on", got == [True] * 4 + [False] * 8, got); t = Turns_with(car[0]); assert t.picture(SECOND, plan_[0]) and t.picture(MAIN, car[1])
        check("no room, no picture, and it can be tried again", t.picture(MAIN, car[2], room=40) is None and t.picture(MAIN, car[2]))
        joints(car); joints(made["longcar"]); stands_still(car, made["mapkey"], made["carkey"]); long_still(made["longcarkey"], made["longmapkey"]); refused_long(made["longcar"]); broken(car, plan_); broken(made["longcar"], made["longmap"])
        finer(folder)
    print("%d checks, %d FAILED" % tuple(SEEN)); return SEEN[1] != 0


def finer(folder):
    """the same with both videos as large as High resolution has them"""
    global SIZE, W, H
    for w, h in ((940, 1080), (880, 1008)):              # High resolution, and the size in between
        was = SIZE, W, H; W, H = w, h; SIZE = W * H * 3 // 2
        moving, plan = "testsrc2=s=%dx%d:r=30:d=4" % (w, h), "mandelbrot=s=640x384:r=30:start_scale=2:end_scale=0.4:end_pts=60"; dice = random.Random(11); some = [0, 0, 0] + dice.sample([0] * 40 + [1] * 30, 70)
        made = {"car": encode(folder, "finecar", moving, (W, H)), "map": encode(folder, "mapfine", plan, (W, H)), "carkey": encode(folder, "finecarkey", moving, (W, H), 4, ":keyint=11:min-keyint=11"), "mapkey": encode(folder, "mapfinekey", plan, (W, H), 4, ":keyint=9:min-keyint=9")}
        alone = {k: raw(folder, "fine" + k, v)[0] for k, v in made.items()}; check("(the finer videos are there)", all(len(x) == PICTURES and len(x[0]) == SIZE for x in alone.values()), {k: len(v) for k, v in alone.items()})
        for name, order, a, b in (("in turns", [i % 2 for i in range(2 * PICTURES)], "car", "map"), ("in any order", some, "car", "map"), ("whole pictures in between", some, "carkey", "mapkey")):
            ok, more = same(folder, "fine-both", order, made[a], made[b], (alone[a], alone[b])); check("%d x %d, both" % (w, h) + " are right: " + name, ok, more)
        SIZE, W, H = was


def Turns_with(first): t = Turns(); assert t.picture(MAIN, first); return t


def settings_later(many, car, plan_):
    """settings of a video that keeps more, in places where none belong: they must not count"""
    sets = [u for u in many[0] if u[0] & 31 in SETS]
    t = Turns_with(car[0]); assert t.picture(SECOND, plan_[0]); check("other settings with a picture that is not whole", t.picture(SECOND, sets + plan_[1]) is None and t.picture(SECOND, plan_[1]) and t.picture(MAIN, car[1]))
    t = Turns_with(car[0]); check("settings behind a picture's first slice", t.picture(SECOND, plan_[0] + sets) is None and t.picture(SECOND, plan_[0]) and t.picture(SECOND, plan_[1]) and t.picture(MAIN, car[1]))
    t = Turns_with(car[0]); check("the same settings again do no harm", t.picture(SECOND, plan_[0]) and t.picture(SECOND, [u for u in plan_[0] if u[0] & 31 in SETS] + plan_[1]))


def stands_still(car, plan_, keys):
    """a page of CarPlay on which nothing moves for half an hour, while the map goes on"""
    t = Turns_with(car[0]); n = 1; period = plan_[9:18]; assert t.picture(SECOND, plan_[0])
    for i in range(1, 9): assert t.picture(SECOND, plan_[i])
    while t.picture(SECOND, period[(n - 1) % 9]): n += 1
    check("the second one goes on for more than half an hour, and stops before the numbers come round", 60000 < n < 65536, n)
    check("then the main one needs a whole one, and takes it", t.picture(MAIN, car[1]) is None and t.picture(MAIN, keys[11]) and t.picture(MAIN, keys[12])); check("and the second one can come back", t.picture(SECOND, plan_[9]) and t.picture(SECOND, plan_[10]))
    t = Turns_with(keys[0]); period = keys[11:22]; assert t.picture(SECOND, plan_[0])
    for i in range(1, 11): assert t.picture(MAIN, keys[i])
    for i in range(66000): assert t.picture(MAIN, period[i % 11]), i
    check("the other way round the main one never stops, and the second one needs a whole one", t.picture(SECOND, plan_[1]) is None and t.picture(SECOND, plan_[9]) and t.picture(SECOND, plan_[10]))


def long_still(car, plan_):
    """all that the main one keeps is kept for long: such pictures have no number that could come round, and stay good however long it stands still"""
    t = Turns_with(car[0]); assert t.picture(SECOND, plan_[0]); period = plan_[9:18]
    for p in car[1:4]: assert t.picture(MAIN, p)
    for p in plan_[1:9]: assert t.picture(SECOND, p)
    went = all(t.picture(SECOND, period[i % 9]) for i in range(70000)); check("a main one that keeps all for long may stand still for longer than the numbers last", went and t.picture(MAIN, car[4]) and t.picture(SECOND, period[70000 % 9]))


def refused_long(car):
    """what cannot be done is said, and nothing has changed after it"""
    sets = settings_of(car)
    def tried(**changes):
        t = Turns_with(car[0]); h = Head(car[1][0], *sets); [setattr(h, k, v) for k, v in changes.items()]; no = t.picture(MAIN, [h.unit()]) is None; return no and t.picture(MAIN, car[1]) is not None
    check("(the first picture after a whole one is the iPhone's own)", car[1][0][:8] == bytes.fromhex("21e0020012567588")[:7] + car[1][0][7:8] and Head(car[1][0], *sets).unit() == car[1][0])
    for name, changes in (("all are forgotten at once", {"marks": [(5,)]}), ("a place that is too high", {"marks": [(4, 8), (6, 4)]}), ("too many places", {"marks": [(4, 9)]}), ("one that is not there is to be kept for long", {"marks": [(4, 2), (3, 5, 1)]}),
                          ("a place where nothing is is named", {"names": [(2, 1)]}), ("a place far away is named", {"names": [(2, 70000)]}), ("a number that only one kept for long has", {"names": [(0, 0)]}), ("an order that does not exist", {"marks": [(7,)]})):
        ARGS.setdefault(7, 0); check("refused, and the right one goes on: " + name, tried(**changes))


def plain(unit): return re.sub(rb"\x00\x00\x03", b"\0\0", unit)
def with_threes(data): return re.sub(rb"\x00\x00(?=[\x00-\x03])", b"\0\0\3", data)
def joints(car):
    """the data begin with zeros right behind the head, which is as long as it likes: no start code may come out, and none of the data may be lost"""
    bad, seen = [], 0
    for begins in (b"\0\0\0\0", b"\0\0\1\0", b"\0\1\0\0\2", b"\0\0\0\3\0", b"\1\0\0\3", b"\0\0\0\0\0\0\0\1"):
        t = Turns_with(car[0])
        for p in car[1:]:
            was = plain(p[0]); now = plain(Turns_with_same(t).picture(MAIN, p)[0]); l = next(i for i in range(len(was)) if was[-1 - i] != now[-1 - i]); l = min(l, len(was) - 12); at = len(was) - l
            unit = with_threes(was[:at] + begins + was[at + len(begins):]); got = t.picture(MAIN, [unit])[0]; seen += 1
            if re.search(rb"\x00\x00[\x00-\x02]", got) or not plain(got).endswith(plain(unit)[at:]): bad.append((begins, unit[:20].hex(), got[:24].hex()))
    check("zeros where the head ends: nothing is lost, and no start code comes out", seen > 200 and not bad, (len(bad), bad[:2]))


def Turns_with_same(t): c = Turns(); c.room.raw = t.room.raw[:Turns.BYTES]; return c


def broken(car, plan_):
    """bytes that are wrong: any answer will do, but it has to come, and nothing may be written elsewhere"""
    dice, came = random.Random(3), 0
    for _ in range(4000):
        t = Turns_with(car[0]); t.picture(SECOND, plan_[0]); units = [bytearray(u) for u in dice.choice((car, plan_))[dice.choice((0, 1))]]; u = dice.choice(units)
        for _ in range(dice.randint(1, 4)): u[dice.randrange(min(len(u), 40))] = dice.randrange(256)
        if dice.random() < .3: del u[dice.randrange(1, len(u)):]
        came += t.picture(dice.randrange(2), [bytes(x) for x in units]) is not None
    check("(broken ones: %d of 4000 look right)" % came, came < 4000)


if __name__ == "__main__": sys.exit(main())
