"""turns.py - two H.264 videos in one stream, a picture of each in turns, so that one decoder takes both. Nothing is encoded again: only the heads of the slices are written anew, and what follows them
is copied. Each picture then names the picture that it needs, and which of its own video is needed no more, as in between there are always some of the other video.

It takes what an iPhone's stream has, as far as it was seen in the car's log (December 2026): High profile, CABAC, whole frames only, one order of the pictures for decoding and for showing, no
weights. Both videos need the same settings but for the level and the number of kept pictures. What does not fit ends it."""
P, I, IDR, SPS, PPS, PLAIN = 0, 2, 5, 7, 8, 1
LEVEL = 40                                              # for so many kept pictures of this size


class Bits:
    def __init__(s, unit):
        o, zeros = bytearray(), 0
        for b in unit:
            if zeros >= 2 and b == 3: zeros = 0; continue
            o.append(b); zeros = zeros + 1 if b == 0 else 0
        s.d, s.at = bytes(o), 0
    def u(s, n):
        v = 0
        for _ in range(n): v = v << 1 | s.d[s.at >> 3] >> (7 - (s.at & 7)) & 1; s.at += 1
        return v
    def ue(s):
        n = 0
        while not s.u(1): n += 1
        return (1 << n) - 1 + s.u(n)
    def se(s): k = s.ue(); return (k + 1) // 2 if k & 1 else -(k // 2)


class Out:
    def __init__(s): s.b = ""
    def u(s, v, n): s.b += format(v, "0%db" % n) if n else ""
    def ue(s, v): k = format(v + 1, "b"); s.b += "0" * (len(k) - 1) + k
    def se(s, v): s.ue(2 * v - 1 if v > 0 else -2 * v)
    def unit(s, head, rest=b""):
        assert len(s.b) % 8 == 0
        out, zeros = bytearray([head]), 0
        for b in bytes(int(s.b[i:i + 8], 2) for i in range(0, len(s.b), 8)) + rest:
            if zeros >= 2 and b <= 3: out.append(3); zeros = 0
            out.append(b); zeros = zeros + 1 if b == 0 else 0
        return bytes(out)


def read_sps(unit):
    """what the heads of the slices depend on, and the size"""
    r = Bits(unit); r.u(8); assert r.u(8) == 100; r.u(16); assert r.ue() == 0
    assert (r.ue(), r.ue(), r.ue(), r.u(1), r.u(1)) == (1, 0, 0, 0, 0)      # colours in halves, 8 bits, no tables of its own
    s = {"frame": r.ue() + 4, "order": r.ue()}; assert s["order"] in (0, 2); s["count"] = r.ue() + 4 if s["order"] == 0 else 0
    s["keeps"] = r.ue(); assert r.u(1) == 0; s["w"], s["h"] = r.ue() + 1, r.ue() + 1; assert r.u(1) == 1; s["eights"] = r.u(1)
    s["cut"] = [r.ue() for _ in range(4)] if r.u(1) else []; return s


FRAME_BITS, COUNT_BITS = 12, 13                         # as the iPhone has them


def sps_for_both(q, keeps):
    """in the iPhone's own shape (the car's log of 28 December 2026), but for the level and the number of kept pictures"""
    o = Out(); o.u(100, 8); o.u(0, 8); o.u(LEVEL, 8)
    for v in (0, 1, 0, 0): o.ue(v)
    o.u(0, 2); o.ue(FRAME_BITS - 4); o.ue(0); o.ue(COUNT_BITS - 4); o.ue(keeps); o.u(0, 1); o.ue(q["w"] - 1); o.ue(q["h"] - 1); o.u(1, 1); o.u(q["eights"], 1); o.u(bool(q["cut"]), 1)
    for v in q["cut"]: o.ue(v)
    o.u(1, 1); o.u(0, 2)                                # how it is to be shown: nothing of the shape of a dot or of the edges
    o.u(1, 1); o.u(5, 3); o.u(1, 1); o.u(1, 1); [o.u(v, 8) for v in (1, 13, 6)]      # the colours
    o.u(0, 5); o.u(1, 1); o.u(1, 1)                     # neither times nor buffers; but limits:
    for v in (2, 1, 16, 16, 0, keeps): o.ue(v)          # the last two: no picture comes later than it was decoded
    o.u(1, 1); o.b += "0" * (-len(o.b) % 8); return o.unit(3 << 5 | SPS)


def read_pps(unit):
    r = Bits(unit); r.u(8); assert (r.ue(), r.ue()) == (0, 0); p = {"cabac": r.u(1)}; assert p["cabac"] == 1 and r.u(1) == 0 and r.ue() == 0
    p["refs"] = r.ue() + 1; r.ue(); assert r.u(1) == 0; r.u(2); r.se(); r.se(); r.se(); p["edges"] = r.u(1); r.u(1); assert r.u(1) == 0
    return p


class Video:
    """one of the two: which pictures it keeps, by its own numbers, and by those in the common stream"""
    def __init__(s, sps, pps): s.sps, s.pps, s.kept, s.most = read_sps(sps), read_pps(pps), [], read_sps(sps)["keeps"]


class Both:
    mix = staticmethod(lambda order: order)                # for turns_test.py: another order of the pictures that one may need
    ends_none = False                                      # for turns_test.py: says that no kept picture goes, although there are more and more
    def __init__(s, videos): s.videos, s.n = videos, 0      # n: the common stream's number for the next picture
    def slice(s, v, unit):
        r, q, p = Bits(unit), v.sps, v.pps; head = r.u(8); kind, needed = head & 31, head >> 5
        first, what, _ = r.ue(), r.ue() % 5, r.ue(); assert what in (P, I) and kind in (PLAIN, IDR) and needed
        frame = r.u(q["frame"]); modulo = 1 << q["frame"]
        if kind == IDR: r.ue()
        if q["order"] == 0: r.u(q["count"])
        if first == 0: s.gone = v.kept if kind == IDR else []; v.kept = [] if kind == IDR else v.kept      # what this picture ends for its own video
        refs, changes = p["refs"], []
        if what == P:
            if r.u(1): refs = r.ue() + 1
            order = sorted(v.kept, key=lambda k: -((k[0] - frame - 1) % modulo)); at = frame
            if r.u(1):
                i = 0
                while (op := r.ue()) != 3:
                    assert op in (0, 1), "a picture that is kept for long"
                    d = r.ue() + 1; at = (at - d if op == 0 else at + d) % modulo; one = next(k for k in v.kept if k[0] == at)
                    order = order[:i] + [one] + [k for k in order[i:] if k is not one]; i += 1
            order = s.mix(order[:refs]); assert len(order) == refs
        gone = list(s.gone)
        if kind == IDR: r.u(2)
        elif r.u(1):
            while op := r.ue():
                assert op == 1, "an order for the kept pictures that is not known: %d" % op
                at = (frame - r.ue() - 1) % modulo; gone += [k for k in v.kept if k[0] == at]
        elif len(v.kept) >= v.most: gone += [min(v.kept, key=lambda k: (k[0] - frame - 1) % modulo)]
        start = s.n == 0
        cabac = r.ue() if what == P else None; quality = r.se(); edges = (r.ue(),) if p["edges"] else None
        if edges and edges[0] != 1: edges += (r.se(), r.se())
        while r.at & 7: assert r.u(1) == 1
        o = Out(); o.ue(first); o.ue(what); o.ue(0); o.u(s.n % (1 << FRAME_BITS), FRAME_BITS)
        if start: o.ue(0)
        o.u(2 * s.n % (1 << COUNT_BITS), COUNT_BITS)
        if what == P:
            o.u(refs != p["refs"], 1)
            if refs != p["refs"]: o.ue(refs - 1)
            o.u(1, 1); at = s.n
            for k in order:                             # each one that it may need, by name
                d = k[1] - at; assert d; o.ue(0 if d < 0 else 1); o.ue(abs(d) - 1); at = k[1]
            o.ue(3)
        if start: o.u(0, 2)
        else:
            o.u(bool(gone) or s.ends_none, 1)
            for k in [] if s.ends_none else gone: o.ue(1); o.ue(s.n - k[1] - 1)
            if gone or s.ends_none: o.ue(0)
        if cabac is not None: o.ue(cabac)
        o.se(quality)
        if edges: o.ue(edges[0]); [o.se(e) for e in edges[1:]]
        o.b += "1" * (-len(o.b) % 8)
        s.after = [k for k in v.kept if k not in gone] + [(frame, s.n)]
        return o.unit(needed << 5 | (IDR if start else PLAIN), r.d[r.at >> 3:])
    def picture(s, which, units):
        v = s.videos[which]; out = [s.slice(v, u) for u in units if u[0] & 31 in (PLAIN, IDR)]
        v.kept = s.after; s.n += 1
        return out


def in_turns(a, b, order=None):
    """a, b: pictures, each as its units, the settings with the first one. order: whose picture comes next, 0 or 1; else in turns. Gives the pictures of the common stream"""
    sets = [{u[0] & 31: u for u in v[0]} for v in (a, b)]; videos = [Video(x[SPS], x[PPS]) for x in sets]
    same = lambda q: {k: q[k] for k in ("w", "h", "eights", "cut")}; assert same(videos[0].sps) == same(videos[1].sps) and sets[0][PPS] == sets[1][PPS], "the two are too different"
    both, out, left = Both(videos), [], [list(a), list(b)]
    for which in order or [i % 2 for i in range(2 * min(len(a), len(b)))]: out.append(both.picture(which, left[which].pop(0)))
    out[0] = [sps_for_both(videos[0].sps, sum(v.most for v in videos)), sets[0][PPS]] + out[0]
    return out
