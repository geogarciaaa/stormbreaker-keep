/* turns.c - two H.264 videos in one stream, picture by picture as they come, so that one decoder takes both.
 *
 * The unit has one video decoder, and CarPlay's video has it. That decoder is fast enough for both videos (car, 28 December 2026: 6 ms a picture, and 60 of 60 pictures right with a prepared stream),
 * but it takes one stream. Nothing is encoded again here: only the head of each slice is written anew, and what follows is copied. Each picture then says by name which pictures it needs, and which of its
 * own video are needed no more, as between two pictures of one video there may be any number of the other one's. The decoder sees one video whose pictures all have the same size.
 * tests/data/turns.py is the same in Python, with which the stream for the car was prepared; tests/turns.py compares the two, and compares each decoded picture with what its own video gives.
 *
 * It takes what an iPhone sends, as far as it was seen in the car's logs: High profile, CABAC, whole frames only, one order of the pictures for decoding and for showing, no weights, each picture needed by
 * later ones. Some of its pictures are kept "for long": they have a place instead of their number, and stay until another one gets that place. An iPhone begins each stream that way (98 of 98 in the logs), and
 * the unit's own CarPlay has the decoder take it each day. In the common stream each video has places of its own. Anything else is refused, and then all goes on as without this. */
#include "turns.h"
#include "bits.h"

enum { SLICE = 1, WHOLE = 5, REMARK = 6, FIRST_SETS = 7, SECOND_SETS = 8, MARK = 9, FILLING = 12, KIND = 31, NEEDED = 3 << 5 };      /* kinds of units; the bits of a head that say that later pictures need it */
enum { P_SLICE, I_SLICE = 2, SLICE_KINDS = 5 };        /* the kinds of slices; five more numbers mean the same and that all of a picture's slices are alike */
enum { FORGET = 1, FORGET_LONG = 2, KEEP_LONG = 3, PLACES = 4, FORGET_ALL = 5, THIS_LONG = 6 };      /* what a picture's head may say about the kept ones, by the standard's numbers; 0 ends it */
enum { NAMED_EARLIER, NAMED_LATER, NAMED_LONG, NO_MORE };      /* and how it names the ones that it needs */
enum { HIGH_PROFILE = 100, LEVEL = 40, KEEPS = 4, KEEPS_MOST = 8, FRAME_BITS = 16, COUNT_BITS = 13, LENGTH = 4 };      /* of the common stream: this level allows for 8 kept pictures of up to 940 x 1080; KEEPS: as many the second video may keep, as an iPhone does */
enum { OLDEST = (1 << FRAME_BITS) - 4096 };             /* one video may stand still while the other one goes on: a kept picture that is older than this could not be named any more */
enum { HEAD_BYTES = 128 };                             /* longer than any head of a slice that is written here */

/* ---- writing ---- */
typedef struct { u8 *p; u32 n, room; int zeros; u32 b, held; } writer;      /* held: bits in b that wait for a full byte */
static void put_byte(writer *w, u32 v)
{
  if (w->zeros >= 2 && v <= 3) { if (w->n < w->room) w->p[w->n] = 3; w->n++; w->zeros = 0; }
  if (w->n < w->room) w->p[w->n] = (u8)v;
  w->n++; w->zeros = v ? 0 : w->zeros + 1;
}
static void put(writer *w, u32 v, int n) { while (n--) { w->b = w->b << 1 | (v >> n & 1); if (++w->held == 8) { put_byte(w, w->b & 255); w->held = 0; } } }
static void put_ue(writer *w, u32 v) { int n = 0; v++; while (v >> (n + 1)) n++; put(w, 0, n); put(w, v, n + 1); }
static void put_se(writer *w, int v) { put_ue(w, v > 0 ? (u32)v * 2 - 1 : (u32)-v * 2); }
static void begin_unit(writer *w, u32 head)            /* its length is known at the end */
{
  for (int i = 0; i < LENGTH; i++) { if (w->n < w->room) w->p[w->n] = 0; w->n++; }
  w->zeros = 0; w->held = 0;
  put_byte(w, head);
}
static void end_unit(writer *w, u32 at)                /* at: where begin_unit was called */
{
  u32 n = w->n - at - LENGTH;
  if (w->n <= w->room) for (int i = 0; i < LENGTH; i++) w->p[at + (u32)i] = (u8)(n >> (8 * (LENGTH - 1 - i)));
}
static void end_settings(writer *w, u32 at) { put(w, 1, 1); while (w->held) put(w, 0, 1); end_unit(w, at); }

/* ---- the settings ---- */
static int refuse(turns *t, const char *why, int never) { t->why = why; t->never |= never; return 0; }
static int read_first(turns_first *s, const u8 *p, u32 n)
{
  bit_reader r = { p, n, 1, 0, 0, 0 };
  memset(s, 0, sizeof *s);
  if (bits(&r, 8) != HIGH_PROFILE) return 0;
  bits(&r, 16);
  if (ue(&r) || ue(&r) != 1 || ue(&r) || ue(&r) || bit(&r) || bit(&r)) return 0;      /* number 0; colours in halves, 8 bits, no tables of its own */
  s->frame_bits = ue(&r) + 4; s->order = ue(&r);
  if (s->order == 1 || s->order > 2 || s->frame_bits > 16) return 0;
  if (!s->order) s->count_bits = ue(&r) + 4;
  s->keeps = ue(&r);
  if (bit(&r) || s->count_bits > 16) return 0;
  s->w = ue(&r) + 1; s->h = ue(&r) + 1;
  if (!bit(&r)) return 0;                              /* whole frames only */
  s->eights = bit(&r); s->is_cut = bit(&r);
  if (s->is_cut) for (int i = 0; i < 4; i++) s->cut[i] = ue(&r);
  return s->keeps && s->keeps <= TURNS_KEPT && r.i <= r.n;
}
static int read_second(turns_second *s, const u8 *p, u32 n)
{
  bit_reader r = { p, n, 1, 0, 0, 0 };
  if (ue(&r) || ue(&r) || !bit(&r) || bit(&r) || ue(&r)) return 0;      /* number 0, for settings 0; CABAC; nothing about halves of frames; one group */
  s->refs = ue(&r) + 1; ue(&r);
  if (bit(&r)) return 0;                               /* weights */
  bits(&r, 2); se(&r); se(&r); se(&r);
  s->edges = bit(&r); bit(&r);
  return !bit(&r) && s->refs <= TURNS_KEPT && r.i <= r.n;
}
/* In the shape of the iPhone's own (the car's log, 28 December 2026), but for the level and the number of kept pictures */
static void put_first(writer *w, const turns_first *s)
{
  enum { NONE_LATER = 1, BYTES_LEAST = 2, BITS_LEAST = 1, LONGEST = 16, ANY_KIND = 5, PRIMARIES = 1, TRANSFER = 13, MATRIX = 6 };
  u32 at = w->n;
  begin_unit(w, NEEDED | FIRST_SETS);
  put(w, HIGH_PROFILE, 8); put(w, 0, 8); put(w, LEVEL, 8);
  put_ue(w, 0); put_ue(w, 1); put_ue(w, 0); put_ue(w, 0); put(w, 0, 2);
  put_ue(w, FRAME_BITS - 4); put_ue(w, 0); put_ue(w, COUNT_BITS - 4); put_ue(w, KEEPS_MOST); put(w, 0, 1);
  put_ue(w, s->w - 1); put_ue(w, s->h - 1); put(w, 1, 1); put(w, s->eights, 1); put(w, s->is_cut, 1);
  if (s->is_cut) for (int i = 0; i < 4; i++) put_ue(w, s->cut[i]);
  put(w, 1, 1); put(w, 0, 2);                          /* how it is to be shown: nothing of the shape of a dot or of the edges */
  put(w, 1, 1); put(w, ANY_KIND, 3); put(w, 1, 1); put(w, 1, 1); put(w, PRIMARIES, 8); put(w, TRANSFER, 8); put(w, MATRIX, 8);      /* the colours: all values from 0 to 255 */
  put(w, 0, 5); put(w, NONE_LATER, 1); put(w, 1, 1);   /* neither times nor buffers, but limits: */
  put_ue(w, BYTES_LEAST); put_ue(w, BITS_LEAST); put_ue(w, LONGEST); put_ue(w, LONGEST); put_ue(w, 0); put_ue(w, KEEPS_MOST);      /* the last two: no picture comes out later than it was decoded */
  end_settings(w, at);
}
static void put_second(writer *w, const u8 *p, u32 n, u32 number)      /* the same with another number */
{
  bit_reader r = { p, n, 1, 0, 0, 0 }, ends;
  u32 at = w->n, all = 0, last = 0;
  ue(&r); ue(&r); ends = r;
  while (ends.i < ends.n || ends.left) { all++; if (bit(&ends)) last = all; }      /* the last 1 is their end */
  begin_unit(w, NEEDED | SECOND_SETS);
  put_ue(w, number); put_ue(w, 0);
  for (u32 i = 1; i < last; i++) put(w, bit(&r), 1);
  end_settings(w, at);
}
static int same_sets(const turns_video *v, int i, const u8 *p, u32 n) { return v->nsets[i] == n && !memcmp(v->sets[i], p, n); }
static int keep_sets(turns *t, turns_video *v, int i, const u8 *p, u32 n)
{
  if (same_sets(v, i, p, n)) return 1;
  if (n > TURNS_SETTINGS) return refuse(t, "its settings are too long", 1);
  if (!(i ? read_second(&v->second, p, n) : read_first(&v->first, p, n))) return refuse(t, i ? "its second settings are of another kind" : "its settings are of another kind", 1);
  memcpy(v->sets[i], p, n); v->nsets[i] = n;
  return 1;
}

/* ---- a picture ---- */
/* What becomes of the kept pictures with this one. `after`: those of its own video that are kept from then on; does: what the common stream has to be told, by the standard's numbers, with the picture's number or its place
 * there; mine: the place of this picture itself in its own stream, or TURNS_SHORT */
typedef struct { int how, place; u32 n; } order;
typedef struct { u32 frame; int started, mine, nafter, ndoes; turns_kept after[TURNS_KEPT]; order does[4 * TURNS_KEPT]; } work;
static int place_of(int whose, int place) { return whose == TURNS_SECOND ? KEEPS + place : place; }      /* in the common stream; both have places of their own */
static void tell(work *k, int how, u32 n, int place) { if (k->ndoes < (int)(sizeof k->does / sizeof *k->does)) k->does[k->ndoes++] = (order){ how, place, n }; }
static void drop_from(work *k, int i) { k->nafter--; for (; i < k->nafter; i++) k->after[i] = k->after[i + 1]; }
static void goes(work *k, int whose, int i)            /* it is needed no more */
{
  const turns_kept *x = &k->after[i];
  if (x->place == TURNS_SHORT) tell(k, FORGET, x->n, 0); else tell(k, FORGET_LONG, 0, place_of(whose, x->place));
  drop_from(k, i);
}
static int kept_as(const turns_kept *x, int n, u32 frame) { for (int i = 0; i < n; i++) if (x[i].place == TURNS_SHORT && x[i].frame == frame) return i; return -1; }
static int kept_at(const turns_kept *x, int n, int place) { for (int i = 0; i < n; i++) if (x[i].place == place) return i; return -1; }      /* place: not TURNS_SHORT */

/* The pictures that a slice may need, in the order in which it counts them: the newest first, then those that are kept for long by their places, and then as it wishes. Gives how many; 0: one of them is not there */
enum { LISTED = 2 * TURNS_KEPT + 1 };
static int needs(const turns_video *v, bit_reader *r, u32 frame, int list[LISTED])
{
  u32 at = frame, how;
  int n = 0;
  for (int i = v->nkept - 1; i >= 0; i--) if (v->kept[i].place == TURNS_SHORT) list[n++] = i;      /* they are kept in the order in which they came */
  for (int place = 0; place < KEEPS_MOST; place++) { int one = kept_at(v->kept, v->nkept, place); if (one >= 0) list[n++] = one; }
  if (!bit(r)) return n;
  for (int i = 0; (how = ue(r)) != NO_MORE; i++) {
    if (how > NAMED_LONG || i >= TURNS_KEPT || r->i > r->n) return 0;
    u32 d = ue(r);
    if (how != NAMED_LONG) at = (how == NAMED_EARLIER ? at - d - 1 : at + d + 1) & ((1u << v->first.frame_bits) - 1);
    int one = how == NAMED_LONG ? d < KEEPS_MOST ? kept_at(v->kept, v->nkept, (int)d) : -1 : kept_as(v->kept, v->nkept, at), is = i;
    if (one < 0 || i > n) return 0;
    while (is < n && list[is] != one) is++;            /* it leaves its place for this one, or is there twice */
    if (is == n) n++;
    for (; is > i; is--) list[is] = list[is - 1];
    list[i] = one;
  }
  return n;
}
/* What the head says about the kept pictures. The first slice counts, as all of a picture say the same */
static int marks(turns *t, const turns_video *v, int whose, int whole, u32 frame, bit_reader *r, work *k)
{
  const turns_first *q = &v->first;
  int counts = !k->started;
  if (whole) {
    bit(r);
    int is_long = bit(r);
    if (counts) { while (k->nafter) goes(k, whose, 0); k->mine = is_long ? 0 : TURNS_SHORT; }
    return 1;
  }
  if (!bit(r)) {                                       /* nothing: when there are too many the oldest one goes, but none that is kept for long */
    if (!counts || k->nafter < (int)q->keeps) return 1;
    int i = 0;
    while (i < k->nafter && k->after[i].place != TURNS_SHORT) i++;
    if (i == k->nafter) return refuse(t, "all of its pictures are kept for long", 0);
    goes(k, whose, i);
    return 1;
  }
  for (u32 how; (how = ue(r)) != 0;) {
    if (how == FORGET_ALL || how > THIS_LONG || r->i > r->n) return refuse(t, "an order for the kept pictures that is not known", 1);
    int i = how == FORGET || how == KEEP_LONG ? kept_as(k->after, k->nafter, (frame - ue(r) - 1) & ((1u << q->frame_bits) - 1)) : -1;
    u32 place = how != FORGET ? ue(r) : 0;             /* with PLACES: how many there are from now on */
    if (place > KEEPS_MOST) return refuse(t, "a place for a kept picture that is not known", 1);
    if (!counts) continue;
    if (how == FORGET) { if (i >= 0) goes(k, whose, i); continue; }
    if (how == PLACES) { for (i = k->nafter - 1; i >= 0; i--) if (k->after[i].place >= (int)place) goes(k, whose, i); continue; }
    if (place >= KEEPS) return refuse(t, "a place for a kept picture that is not known", 1);
    int there = kept_at(k->after, k->nafter, (int)place);
    if (how == FORGET_LONG) { if (there >= 0) goes(k, whose, there); continue; }
    if (how == KEEP_LONG && i < 0) return refuse(t, "a picture that is to be kept for long is not there", 0);
    if (how == KEEP_LONG) { k->after[i].place = (int)place; tell(k, KEEP_LONG, k->after[i].n, place_of(whose, (int)place)); }
    else k->mine = (int)place;
    if (there >= 0) drop_from(k, there);               /* the one that was there goes by itself, in the common stream as well */
  }
  return 1;
}
static void put_marks(const turns *t, int whose, const work *k, writer *w)
{
  int places = k->mine != TURNS_SHORT;
  for (int i = 0; i < k->ndoes; i++) places |= k->does[i].how == KEEP_LONG;
  put(w, k->ndoes || places, 1);
  if (!k->ndoes && !places) return;
  if (places) { put_ue(w, PLACES); put_ue(w, KEEPS_MOST); }      /* each time, as an iPhone does it */
  for (int i = 0; i < k->ndoes; i++) {
    const order *x = &k->does[i];
    put_ue(w, (u32)x->how);
    if (x->how != FORGET_LONG) put_ue(w, t->n - x->n - 1);
    if (x->how != FORGET) put_ue(w, (u32)x->place);
  }
  if (k->mine != TURNS_SHORT) { put_ue(w, THIS_LONG); put_ue(w, (u32)place_of(whose, k->mine)); }
  put_ue(w, 0);
}
static int slice(turns *t, turns_video *v, int whose, int other_sets, const u8 *p, u32 n, writer *w, work *k)
{
  const turns_first *q = &v->first;
  const turns_second *s = &v->second;
  bit_reader r = { p, n, 1, 0, 0, 0 };
  int whole = (*p & KIND) == WHOLE, list[LISTED], count = 0;
  u32 first = ue(&r), kind = ue(&r) % SLICE_KINDS, refs = s->refs, at = w->n;
  if (kind != P_SLICE && kind != I_SLICE) return refuse(t, "a picture of a kind that is not known", 1);
  if (!(*p & NEEDED)) return refuse(t, "a picture that no later one needs", 1);
  if (ue(&r)) return refuse(t, "a picture with other settings", 1);
  u32 frame = bits(&r, (int)q->frame_bits);
  if (whole) ue(&r);
  if (!q->order) bits(&r, (int)q->count_bits);
  if (!k->started) {
    if (first) return refuse(t, "the beginning of a picture is missing", 0);
    if (!whole && ((frame - v->last) & ((1u << q->frame_bits) - 1)) != 1) return refuse(t, "a picture is missing", 0);
    k->frame = frame;
  } else if (frame != k->frame) return refuse(t, "two pictures in one", 0);
  if (kind == P_SLICE) {
    if (bit(&r)) refs = ue(&r) + 1;
    count = whole ? 0 : needs(v, &r, frame, list);
    if (!count || refs > TURNS_KEPT) return refuse(t, "a picture that is needed is not there", 0);
    if (count > (int)refs) count = (int)refs;
  }
  if (!marks(t, v, whose, whole, frame, &r, k)) return 0;
  k->started = 1;
  u32 cabac = kind == P_SLICE ? ue(&r) : 0;
  int quality = se(&r), edge[2] = { 0, 0 };
  u32 edges = s->edges ? ue(&r) : 0;
  if (s->edges && edges != 1) for (int i = 0; i < 2; i++) edge[i] = se(&r);
  while (r.left) if (!bit(&r)) return refuse(t, "the head of a picture is not as expected", 1);
  if (r.i >= r.n) return refuse(t, "a picture is cut off", 0);

  begin_unit(w, (*p & NEEDED) | (t->n ? SLICE : WHOLE));
  put_ue(w, first); put_ue(w, kind); put_ue(w, whose == TURNS_SECOND && other_sets); put(w, t->n, FRAME_BITS);
  if (!t->n) put_ue(w, 0);
  put(w, 2 * t->n, COUNT_BITS);
  if (kind == P_SLICE) {
    put(w, refs != s->refs, 1);
    if (refs != s->refs) put_ue(w, refs - 1);
    put(w, 1, 1);
    u32 last = t->n;
    for (int i = 0; i < count; i++) {                  /* each one that it may need, by name */
      const turns_kept *x = &v->kept[list[i]];
      if (x->place != TURNS_SHORT) { put_ue(w, NAMED_LONG); put_ue(w, (u32)place_of(whose, x->place)); continue; }
      int d = (int)(x->n - last);
      if (!d) return refuse(t, "the same picture twice", 1);
      put_ue(w, d > 0 ? NAMED_LATER : NAMED_EARLIER); put_ue(w, (u32)(d < 0 ? -d : d) - 1);
      last = x->n;
    }
    put_ue(w, NO_MORE);
  }
  if (!t->n) { put(w, 0, 1); put(w, k->mine != TURNS_SHORT, 1); }
  else put_marks(t, whose, k, w);
  if (kind == P_SLICE) put_ue(w, cabac);
  put_se(w, quality);
  if (s->edges) { put_ue(w, edges); if (edges != 1) for (int i = 0; i < 2; i++) put_se(w, edge[i]); }
  while (w->held) put(w, 1, 1);
  if (w->n - at > HEAD_BYTES) return refuse(t, "the head of a picture is too long", 1);
  while (r.i < r.n && (r.z || w->zeros)) put_byte(w, bits(&r, 8));      /* until neither side has zeros before it: then the rest is the same, byte by byte */
  if (r.i < r.n) { if (w->n + (r.n - r.i) <= w->room) memcpy(w->p + w->n, r.p + r.i, r.n - r.i); w->n += r.n - r.i; }
  end_unit(w, at);
  return 1;
}
static int too_old(const turns *t, int whose)          /* one that is kept for long has no number that could become too old */
{
  const turns_video *v = &t->video[whose];
  for (int i = 0; i < v->nkept; i++) if (v->kept[i].place == TURNS_SHORT) return t->n - v->kept[i].n > OLDEST;
  return 0;
}
static int fits(turns *t)                              /* the second video to the main one */
{
  const turns_first *a = &t->video[TURNS_MAIN].first, *b = &t->video[TURNS_SECOND].first;
  if (a->w != b->w || a->h != b->h || a->eights != b->eights || a->is_cut != b->is_cut || memcmp(a->cut, b->cut, sizeof a->cut)) return refuse(t, "the two videos have not the same size", TURNS_SIZES);
  return b->keeps <= KEEPS || refuse(t, "the second video keeps too many pictures", 1);
}
static int now_kept(const turns *t, turns_video *v, const work *k)      /* 0: these are more than it said */
{
  int n = k->nafter, most = (int)v->first.keeps;
  if (n >= most || n >= TURNS_KEPT) return 0;
  memcpy(v->kept, k->after, sizeof v->kept);
  v->kept[n] = (turns_kept){ k->frame, t->n, ++v->came, k->mine };
  v->nkept = n + 1; v->last = k->frame;
  for (v->recent = 0, n = v->nkept - 1; n >= 0 && v->kept[n].nth == v->came - (u32)v->recent; n--) v->recent++;
  return 1;
}
void turns_begin(turns *t) { memset(t, 0, sizeof *t); t->why = ""; }
void turns_leave(turns *t)
{
  turns_video *v = &t->video[TURNS_SECOND];
  for (int i = 0; i < v->nkept; i++) t->leaves[t->nleaves++] = v->kept[i];
  v->nkept = v->recent = 0;
}
u32 turns_picture(turns *t, int whose, const u8 *p, u32 n, u8 *out, u32 room)
{
  turns_video is = t->video[whose];                    /* the new one counts at the end, if all went well */
  turns_video *const v = &t->video[whose], *const main = &t->video[TURNS_MAIN];
  writer w = { out, 0, room, 0, 0, 0 };
  work k;
  int whole = 0, slices = 0, others = 0;               /* others: with this picture come other settings than before */
  memset(&k, 0, sizeof k);
  for (u32 at = 0, l; at < n; at += LENGTH + l) {
    if (n - at <= LENGTH) return (u32)refuse(t, "a unit is cut off", 0);
    l = (u32)p[at] << 24 | (u32)p[at + 1] << 16 | (u32)p[at + 2] << 8 | p[at + 3];
    if (!l || l > n - at - LENGTH) return (u32)refuse(t, "a unit is cut off", 0);
    const u8 *u = p + at + LENGTH;
    int kind = *u & KIND, ok = 1;
    if (kind == FIRST_SETS || kind == SECOND_SETS) {
      others |= !same_sets(v, kind == SECOND_SETS, u, l);
      if (slices) ok = refuse(t, "settings in the middle of a picture", 0);
      else if (whose == TURNS_MAIN && t->n && !same_sets(v, kind == SECOND_SETS, u, l)) ok = refuse(t, "the main video has other settings now", 0);
      else ok = keep_sets(t, &is, kind == SECOND_SETS, u, l);
    } else if (kind == SLICE || kind == WHOLE) {
      if (!slices++) {
        whole = kind == WHOLE;
        if (!is.nsets[0] || !is.nsets[1] || (!whole && !is.nkept)) return (u32)refuse(t, "a whole picture has to come first", 0);
        if (!whole && others) return (u32)refuse(t, "other settings without a whole picture", 0);
        if (whose == TURNS_SECOND) {
          if (!t->n) return (u32)refuse(t, "the main video has not begun", 0);
          turns now = { .n = 0 };
          now.video[TURNS_MAIN].first = main->first; now.video[TURNS_SECOND].first = is.first;
          if (whole && !fits(&now)) return (u32)refuse(t, now.why, now.never);
        } else if (is.first.keeps > KEEPS_MOST - KEEPS) return (u32)refuse(t, "the main video keeps too many pictures", 1);
        if (too_old(t, TURNS_MAIN) && !(whole && whose == TURNS_MAIN)) return (u32)refuse(t, "the main video has stood still for too long", 0);
        if (too_old(t, TURNS_SECOND) && !(whole && whose == TURNS_SECOND)) { turns_leave(t); if (whose == TURNS_SECOND) return (u32)refuse(t, "the second video has stood still for too long", 0); }
        for (k.nafter = 0; k.nafter < t->nleaves; k.nafter++) k.after[k.nafter] = t->leaves[k.nafter];
        while (k.nafter) goes(&k, TURNS_SECOND, 0);
        memcpy(k.after, is.kept, sizeof k.after); k.nafter = is.nkept; k.mine = TURNS_SHORT;
        if (!t->n) { put_first(&w, &is.first); put_second(&w, is.sets[1], is.nsets[1], 0); }
        else if (whole && whose == TURNS_SECOND && !same_sets(main, 1, is.sets[1], is.nsets[1])) put_second(&w, is.sets[1], is.nsets[1], 1);
      }
      ok = (kind == WHOLE) == whole ? slice(t, &is, whose, !same_sets(main, 1, is.sets[1], is.nsets[1]) && t->n, u, l, &w, &k) : refuse(t, "two pictures in one", 0);
    } else if (kind != REMARK && kind != MARK && kind != FILLING) ok = refuse(t, "a unit of a kind that is not known", 1);
    if (!ok) return 0;
  }
  if (!slices) return (u32)refuse(t, "no picture is in it", 0);
  if (w.n > room) return (u32)refuse(t, "a picture is too large", 0);
  if (!now_kept(t, &is, &k)) return (u32)refuse(t, "a video keeps more pictures than it said", 1);
  *v = is; t->n++; t->nleaves = 0;
  return w.n;
}
