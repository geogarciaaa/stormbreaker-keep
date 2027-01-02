"""makes view/sound_sets.h: the filters of the tones, for each number of samples a second. Run it after a change: python3 tests/make_sound.py. The formulas are those of Robert Bristow-Johnson's Audio EQ Cookbook"""
import math, os
RATES = (44100, 48000)
FLAT = ("none", 0, 0, 0)
TONES = (("Flat", ()), ("Bass", (("low", 95, 7.0, 0.8), ("peak", 320, -1.5, 0.9))), ("Warm", (("low", 140, 4.0, 0.7), ("peak", 3400, -1.5, 0.9), ("high", 9000, -3.0, 0.7))),
         ("Voice", (("low", 130, -3.0, 0.7), ("peak", 320, -2.0, 0.9), ("peak", 2300, 4.0, 0.8))), ("Bright", (("peak", 3200, 1.5, 0.8), ("high", 7000, 5.0, 0.7))),
         # the profiles. Chosen by what is known of sound in a car (doors boom at 200 to 300), not measured in one, and not taken from any maker's system
         ("Studio", (("low", 60, 2.0, 0.7), ("peak", 250, -2.0, 0.9), ("peak", 3500, 1.0, 0.9), ("high", 10000, 1.5, 0.7))),
         ("Stage", (("peak", 250, -1.5, 0.9), ("peak", 2000, 2.0, 0.8), ("high", 8000, 2.0, 0.7))),
         ("Concert", (("low", 90, 2.5, 0.7), ("peak", 3000, -1.5, 0.9), ("high", 9000, -1.0, 0.7))),
         ("Signature", (("low", 70, 5.0, 0.7), ("peak", 250, -3.0, 0.8), ("peak", 3000, 1.5, 0.9), ("high", 9000, 3.5, 0.7))),
         ("Deep bass", (("low", 55, 8.0, 0.8), ("peak", 200, -2.5, 0.9))),
         ("Night", (("low", 100, -3.0, 0.7), ("peak", 3000, 1.0, 0.8))),
         ("My EQ", ()))      # its filters are in EQ
EQ = (("low", 80, 0.7), ("peak", 250, 0.9), ("peak", 1000, 0.9), ("peak", 3500, 0.9), ("high", 9000, 0.7))
EQ_MOST = 6
STEPS = [0] + list(range(1, EQ_MOST + 1)) + list(range(-1, -EQ_MOST - 1, -1))      # 0 to 12, as they are kept: 0 is none, so that it is so at first
def one(kind, f, db, q, rate):
    if kind == "none": return [1, 0, 0, 0, 0]
    A = 10 ** (db / 40); w = 2 * math.pi * f / rate; c = math.cos(w); a = math.sin(w) / (2 * q); r = 2 * math.sqrt(A) * a
    if kind == "peak": b, d = [1 + a * A, -2 * c, 1 - a * A], [1 + a / A, -2 * c, 1 - a / A]
    elif kind == "low": b, d = [A * ((A + 1) - (A - 1) * c + r), 2 * A * ((A - 1) - (A + 1) * c), A * ((A + 1) - (A - 1) * c - r)], [(A + 1) + (A - 1) * c + r, -2 * ((A - 1) + (A + 1) * c), (A + 1) + (A - 1) * c - r]
    else: b, d = [A * ((A + 1) + (A - 1) * c + r), -2 * A * ((A - 1) + (A + 1) * c), A * ((A + 1) + (A - 1) * c - r)], [(A + 1) - (A - 1) * c + r, 2 * ((A - 1) - (A + 1) * c), (A + 1) - (A - 1) * c - r]
    return [x / d[0] for x in b + d[1:]]
def share(f, rate): return round(32768 * (1 - math.exp(-2 * math.pi * f / rate)))
def text():
    out = ["/* made by tests/make_sound.py: do not change by hand */", "enum { TONES = %d, SOUND_RATES = %d, WIDES = 3 };" % (len(TONES), len(RATES)), "static const int SOUND_RATE[SOUND_RATES] = { %s };" % ", ".join(map(str, RATES)),
           "/* half of what a tone raises is taken away before, the limiter has the rest */", "static const int BEFORE[TONES] = { %s };" % ", ".join(str(round(32768 * 10 ** (-0.5 * max([0] + [b[2] for b in t]) / 20))) for _, t in TONES),
           "static const int TONE_BANDS[TONES] = { %s };" % ", ".join(str(len(t)) for _, t in TONES), "static const int FILTERS[SOUND_RATES][TONES][5][5] = {"]
    for r in RATES:
        out.append("  {")
        for name, t in TONES: out.append("    { " + ", ".join("{ %s }" % ", ".join(str(round(v * (1 << 28))) for v in one(*b, r)) for b in (list(t) + [FLAT] * 5)[:5]) + " },      /* %s */" % name)
        out.append("  },")
    out.append("};")
    out.append("/* the owner's own: for each band what each of its 13 steps is, 0, 1 to 6 up, 1 to 6 down */")
    out.append("enum { EQ_BANDS = %d, EQ_STEPS = %d, EQ_MOST = %d };" % (len(EQ), len(STEPS), EQ_MOST))
    out.append("static const int EQ_BEFORE[EQ_MOST + 1] = { %s };" % ", ".join(str(round(32768 * 10 ** (-0.5 * g / 20))) for g in range(EQ_MOST + 1)))
    out.append("static const int EQ[SOUND_RATES][EQ_BANDS][EQ_STEPS][5] = {")
    for r in RATES:
        out.append("  {")
        for kind, f, q in EQ: out.append("    { " + ", ".join("{ %s }" % ", ".join(str(round(v * (1 << 28))) for v in (one(kind, f, g, q, r) if g else one(*FLAT, r))) for g in STEPS) + " },      /* %d */" % f)
        out.append("  },")
    out.append("};")
    out.append("static const struct { int wide, room, ms10; } WIDTH[WIDES] = { { 0, 0, 0 }, { %d, %d, 110 }, { %d, %d, 170 } };" % (0.5 * 32768, 0.25 * 32768, 1.0 * 32768, 0.45 * 32768))
    out.append("static const int LOW[SOUND_RATES] = { %s }, HIGH[SOUND_RATES] = { %s };" % (", ".join(str(share(180, r)) for r in RATES), ", ".join(str(share(5000, r)) for r in RATES)))
    return "\n".join(out) + "\n"
if __name__ == "__main__": open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "view", "sound_sets.h"), "w").write(text())
