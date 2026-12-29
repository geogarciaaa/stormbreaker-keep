#!/usr/bin/env python3
"""break_turns.py [number ...] - breaks what puts two videos into one stream (view/turns.c), or what takes them apart again behind the decoder (view/graph30.c), on purpose, one place at a time in a copy of
the app, and sees whether turns_test.py, or the part of graph30_test.c about two videos, notices.   needs: ffmpeg, Docker"""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AT_ONCE, MOST_SECONDS = 4, 150
T, G = "view/turns.c", "view/graph30.c"
BREAKS = [
    (T, "put(w, t->n, FRAME_BITS);", "put(w, t->n & 15, FRAME_BITS);", "the pictures' numbers go round too soon"),
    (T, "put(w, 2 * t->n, COUNT_BITS);", "put(w, t->n, COUNT_BITS);", "(each picture is shown one place later: the order is the same)"),
    (T, "whose == TURNS_SECOND && other_sets", "whose == TURNS_MAIN && other_sets", "the second video is read with CarPlay's settings"),
    (T, "if (refs != s->refs) put_ue(w, refs - 1);", "if (refs != s->refs) put_ue(w, refs);", "how many pictures it may need is not as it was"),
    (T, "put_ue(w, d > 0 ? NAMED_LATER : NAMED_EARLIER);", "put_ue(w, NAMED_EARLIER);", "a newer picture after an older one in the list"),
    (T, "for (int i = 0; i < k->ndoes; i++) {\n    const order", "for (int i = 0; i < 0; i++) {\n    const order", "nothing says which pictures go"),
    (T, "    if (!counts || k->nafter < (int)q->keeps) return 1;", "    return 1;", "a video keeps more and more"),
    (T, "while (k->nafter) goes(k, whose, 0); k->mine", "k->nafter = 0; k->mine", "after a whole one the old ones are still kept"),
    (T, "!whole && ((frame - v->last)", "0 && ((frame - v->last)", "a missing picture is not noticed"),
    (T, "for (int i = v->nkept - 1; i >= 0; i--) if", "for (int i = 0; i < v->nkept; i++) if", "the list begins with the oldest"),
    (T, "while (r.i < r.n && (r.z || w->zeros)) put_byte(w, bits(&r, 8));", "", "(second line of defence: what keeps start codes out where the head ends. The head never ends with a byte of zeros)"),
    (T, "a->w != b->w || a->h != b->h || ", "", "another size goes in"),
    (T, "return t->n - v->kept[i].n > OLDEST;", "return 0;", "a video that stood still for an hour names pictures that nobody knows"),
    (T, "return b->keeps <= KEEPS ||", "return 1 ||", "a second video that keeps more than its share"),
    # pictures that are kept for long, as an iPhone's (car, 29 December 2026)
    (T, "for (int place = 0; place < KEEPS_MOST; place++) { int one", "for (int place = KEEPS_MOST - 1; place >= 0; place--) { int one", "those that are kept for long are counted from the highest place down"),
    (T, "return whose == TURNS_SECOND ? KEEPS + place : place; }", "return place; }", "both videos use the same places"),
    (T, "k->mine = is_long ? 0 : TURNS_SHORT;", "k->mine = TURNS_SHORT;", "a whole picture that is kept for long gets no place"),
    (T, "put(w, k->mine != TURNS_SHORT, 1); }", "put(w, 0, 1); }", "the common stream does not say so of its first picture"),
    (T, "if (k->mine != TURNS_SHORT) { put_ue(w, THIS_LONG);", "if (0) { put_ue(w, THIS_LONG);", "nor of any other"),
    (T, "if (places) { put_ue(w, PLACES); put_ue(w, KEEPS_MOST); }", "", "it does not say how many places there are"),
    (T, "    while (i < k->nafter && k->after[i].place != TURNS_SHORT) i++;\n", "", "the oldest one goes by itself, although it is kept for long"),
    (T, "if (there >= 0) drop_from(k, there);", "", "the one that had the place before is thought to be there still"),
    (T, "if (how == FORGET_LONG) { if (there >= 0) goes(k, whose, there); continue; }", "if (how == FORGET_LONG) continue;", "one that goes by its place stays"),
    (T, "tell(k, KEEP_LONG, k->after[i].n, place_of(whose, (int)place));", "", "an earlier picture that is kept for long from now on: the common stream does not hear of it"),
    (T, "if (i == k->nafter) return refuse(t, \"all of its pictures are kept for long\", 0);", "if (i == k->nafter) return 1;", "(a video that breaks its own word: then it keeps more than it said, which is noticed as well)"),
    (T, "if (place >= KEEPS) return refuse", "if (0) return refuse", "a place that is too high lands in the other video"),
    (T, "if (how == FORGET_ALL || how > THIS_LONG || r->i > r->n) return refuse", "if (how > THIS_LONG || r->i > r->n) return refuse", "all are forgotten at once, and nobody notices"),
    (T, "if (v->kept[i].place == TURNS_SHORT) return t->n", "return t->n", "one that is kept for long counts as too old, and the video needs a whole picture for nothing"),
    (T, "if (how == KEEP_LONG && i < 0) return refuse", "if (0) return refuse", "one that is not there is kept for long"),
    (T, "n >= 0 && v->kept[n].nth == v->came - (u32)v->recent; n--)", "n >= 0; n--)", "places in the decoder's memory count as safe that are not", 4),
    # the chain
    (G, "if (x && (!head || two.its_turn))", "if (x)", "CarPlay waits behind all of the second video's pictures"),
    (G, "two.slot[y->time % TWO_SLOTS].second = x->second;", "two.slot[y->time % TWO_SLOTS].second = 0;", "the second video comes on the screen in CarPlay's place"),
    (G, "M(sample, 6, u32 *, u32 *)(sample, 0, 0);", "", "the renderer gets pictures with a time"),
    (G, "two.proven >= TWO_PROVEN", "1", "the second video goes in before it is known that the numbers come back"),
    (G, "return two.came - came + back < SECOND_STAYS && ", "return ", "(second line of defence: more came just while it was looked for)"),
    (G, "back < SECOND_STAYS && back < came", "back < TWO_SLOTS && back < came", "(second line of defence: a place that is in use again; the last look says no as well)"),
    (G, "if (two.in != two.out) { ihu_free(y); if (gate && !quit) two_break(\"the decoder has not given a picture back\"); return 0; }", "", "the decoder swallows a picture, and from then on each has the number of the one before"),
    (G, "GetTickCount() - t < TWO_LEVEL_MS", "0", "a decoder that is some pictures behind counts as broken"),
    (G, "if (x->second && (fresh || !two.on || x->run != two.run)) { drop(x); continue; }", "", "what was given for the last stream goes into the new one"),
    (G, "if (ADD(two.breaks, 1) >= TWO_TRIES) two.alone = 1;", "ADD(two.breaks, 1);", "it breaks again and again, and CarPlay with it"),
    (G, "if (!y || both.never) two.alone = 1; two_break(what);", "two_break(what);", "a CarPlay stream that cannot go in is tried twice"),
    (G, "two.never |= both.never; both.never = 0;", "both.never = 0;", "a second video that never fits is tried for ever"),
    (G, "    turns_leave(&both); ADD(two.run, 1);\n", "    turns_leave(&both);\n", "nobody hears that the second video has to begin with a whole picture"),
    (G, "if (x->first) { turns_begin(&both); two_anew(); }", "if (x->first) turns_begin(&both);", "(second line of defence: with new filters two_fresh() has done it)"),
    (G, "if (is && two.waits >= TWO_WAIT) { is = 0; ReleaseMutex(qm); }", "", "the second video's pictures pile up without an end"),
    (T, "if (slices) ok = refuse(t, \"settings in the middle of a picture\", 0);\n      else if", "if", "settings behind a slice count for the next picture"),
    (T, "if (!whole && others)", "if (!whole && others > 1)", "settings of a video that keeps more come in with any picture"),
    (T, "if (n >= most || n >= TURNS_KEPT) return 0;", "if (n >= most + TURNS_KEPT) return 0;", "a video that keeps more than it said"),
    (G, "(int)(which - two.oldest) >= 0", "1", "after a whole one those before it are given out, although their places are free"),
    (G, "for (int i = 0; lent && i < INSIDE_MS / INSIDE_POLL_MS; i++) Sleep(INSIDE_POLL_MS);", "", "the chips are stopped while the scaler reads"),
    (G, "if ((int)(a[0] - two.anew) > 0) ADD(two.proven, 1);", "ADD(two.proven, 1);", "(what was on its way when the stream began anew counts as well: a little sooner)"),
    (G, "  two_drop();\n  two.in", "  two.in", "(second line of defence: what is left from the last run; closing has thrown it away)"),
    (G, "two.on = graph30_two && !two.alone;", "two.on = graph30_two;", "CarPlay is not left alone after too many breaks"),
    (G, "capture = 1; two.on = 0; FENCE();", "capture = 1; FENCE();", "without a renderer the second video is taken all the same"),
    (G, "drop(x); I.fed += !whose;", "drop(x); I.fed++;", "the second video's pictures count as CarPlay's"),
    (G, "  if (two.on && two_took(sample)) return 0;\n  I.decoded++;", "  I.decoded++;\n  if (two.on && two_took(sample)) return 0;", "the same, behind the decoder"),
    (G, "|| a[0] - two.out - 1 >= two.in - two.out) {", ") {", "(second line of defence: a number that was never given)"),
    (G, "if (y) say_head(x);", "", "the log does not show what was refused"),
    (G, "  places_left(a[0]);\n", "", "(only for the log: how soon a place is used again)"),
    # new filters after the plane was away, 29 December 2026: part 0
    (G, "if (started && !capture) { renew(); looked = 0; return; }", "", "the kept filters go on, and refuse the first picture", 0),
    (G, "enter(); down(); started = 0; leave();", "enter(); started = 0; leave();", "the old filters are not let go", 0),
    (G, "if (left_behind != before) {", "if (left_behind) {", "filters that an earlier opening left behind end each later one with the first camera", 0),
    (G, "I.decoded == I.renewed_at + 1", "I.decoded == 1", "the renderer does not get the first picture of the new filters, which may carry a new type", 2),
    (G, "last_at = 0; I.fails = 0; I.renewed++;", "I.fails = 0; I.renewed++;", "(an address of the old filters is remembered: only its drawing again would use it)", 0),
    (G, "if (sour || spoiled(bad)) {", "if (sour) {", "a renderer that refuses all is kept to the end", 0),
    (G, "if (I.spoiled >= SPOILED_TIMES) return 0;", "", "a renderer that always refuses gets new filters without an end", 0),
    (G, "if (I.drawn - I.spoiled_at >= SPOILED_OVER) I.spoiled = 0;", "", "three refusals in a long drive are the end", 0),
    (G, "I.fails + bad < SPOILED) return 0;", "I.fails + bad < 1) return 0;", "one refused picture is enough for new filters", 0),
    (G, "  two_fresh();\n  last_at = 0;", "  last_at = 0;", "the second video goes on in filters that know nothing of it", 4),
]


def try_one(i):
    file, old, new, _, *part = BREAKS[i]                 # part: of graph30_test. Else it is turns_test.py for turns.c, and for graph30.c the one about two videos
    with tempfile.TemporaryDirectory(prefix="turns-") as at:
        copy = os.path.join(at, "app"); shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns("build", "__pycache__"))
        path = os.path.join(copy, file); text = open(path).read()
        if text.count(old) != 1: return i, "NO PLACE", text.count(old)
        open(path, "w").write(text.replace(old, new))
        how = ["tests/turns_test.py"] if file == T and not part else ["tests/graph30.py", str((part or [4])[0]), "--x86"]
        try: r = subprocess.run([sys.executable] + how, cwd=copy, capture_output=True, text=True, timeout=MOST_SECONDS)
        except subprocess.TimeoutExpired: return i, "noticed", "it does not come to an end"
        said = [x for x in (r.stdout + r.stderr).splitlines() if x.startswith(("FAIL", "ld.lld", "error")) or "error:" in x or "stopped:" in x]
        return i, "noticed" if r.returncode else "NOT NOTICED", (said or [""])[0][:110]


def main():
    todo = [int(x) for x in sys.argv[1:]] or list(range(len(BREAKS))); left = []
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for i, how, where in pool.map(try_one, todo):
            print("%2d %-12s %-75s %s" % (i, how, BREAKS[i][3], where), flush=True)
            if how != "noticed": left.append(i)
    print("%d of %d noticed; not: %s" % (len(todo) - len(left), len(todo), left)); sys.exit(1 if left else 0)


if __name__ == "__main__": main()
