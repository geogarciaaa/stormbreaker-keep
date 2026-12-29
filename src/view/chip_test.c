/* chip_test.c - can the unit's video decoder have two videos at the same time? CarPlay's picture goes through it already; if it takes a second one, the iPhone's map can go through it, too.
 *
 * A tap starts it, in a parked car, without an iPhone. Nothing is drawn. The clips are in the app, each with a checksum for every picture that has to come out, so that a wrong picture is told from a right one. The steps:
 *   1  CarPlay's clip alone, with all of the decoder's memory
 *   2  the common clip: CarPlay's and the map's pictures in one video, in turns (tests/data/turns.py). For the decoder that is one video, so there is no memory to be divided. That is the question
 *      since 0.1.8. In that step it is also looked at which pages of its memory the decoder writes to
 *   Only if the common clip does not come out right, the older question: two videos, each with its own part of the memory.
 *   3  the map's clip alone. How much memory does the decoder take for each? If that is too much for both, each is told as wider than it is, for which it takes less
 *   4  the map alone, with only its part of the memory: does the decoder keep to it? At first that is the upper part, and if that does not go, the lower one
 *   5  CarPlay's clip in the rest, and while it is open the map's in its part. If it is taken: a picture of each in turns
 *   6  if there was no room: what is the least memory with which it opens a video? And would the two drivers let somebody else in as well?
 *   At the end, if the first step was right:
 *   7  CarPlay's clip alone once more: is all as it was? And how long does it take to copy a picture out of that memory?
 * It ends at once when the camera, a call or an iPhone comes, when the app ends, or when an answer takes more than a second. Whatever is open is closed on every way out.
 *
 * Two marks are there while it runs. data\\chip-try stays after a restart of the unit. The other one is in \\Temp, which is empty after a restart, and it is the one with which graph30.c and
 * Mjolnir say that somebody has the decoder open: as long as it is there, neither of them touches the decoder. Both there at the start of the app: it ended in the middle of a test, and the unit
 * has not been restarted since. Both also stay if the decoder did not answer or could not be closed. */
#include "chip.h"
#include "graph30.h"

#define TRY L"chip-try"
#define PROVEN L"chip-two"                             /* in data\\: this unit's decoder has taken two videos */
#define DECODER_OPEN L"\\Temp\\Nemoplay-decoder.open"  /* LEFT_OPEN in graph30.c */
enum { SOMEBODY_HAS_IT = -1 };                         /* what graph30.c writes into it (JOINED) */

enum { MB = 1 << 20, WHOLE = 0, PART_STEP = MB, PLACE_STEP = 64 << 10 };      /* WHOLE: a part that is all of the memory; PART_STEP: a part is so many times this large; PLACE_STEP: the least step, which the decoder keeps for its own places, too */
enum { ALONE = 10, FIRST = 4, TURNS = 30, TURNS_LEAST = 10, AFTER = 10 };      /* pictures in a step: 4 + 30 + 10 are all that the first clip has */
enum { TEST_MOST_MS = 25000, TURNS_MOST_MS = 3000 };   /* the test is given up after so long; the turns end early after so long */
enum { WRONG_MOST = 3, LOOKS = 4, LOOK_AGAIN_MS = 10, DRAIN_MOST = 6, HELD_BACK = 4 };      /* a step ends after so many wrong pictures; how often a wrong one is looked at, as it may not be finished; how many pictures the decoder may keep to itself at the end */
enum { NAP_MS = 10, END_MS = 3000, CRASH_MS = 1500, STACK = 128 * 1024 };
enum { ENDED = 100 };                                  /* why nothing goes on, besides the CHIP_ ones: a tap has ended it, or the app ends */

/* ---- the clips: tests/data/make_chip.py says how they look ---- */
enum { CLIP_MARK = 0x31504843, HEAD_WORDS = 7, PICTURE_WORDS = 3, UNITS_MOST = 8, CLIP_PICTURES = 64, SIDE_MOST = 1920 };
typedef struct { const wchar_t *file; const char *name; u32 w, h, told_w, told_h, pictures; const u32 *at[CLIP_PICTURES]; } clip;      /* at: how many units, the sum of the brightness, that of the colours; then the units */
static clip main_clip = { .file = L"app\\chip-main.bin", .name = "CarPlay's clip" }, map_clip = { .file = L"app\\chip-map.bin", .name = "the map's clip" }, common_clip = { .file = L"app\\chip-both.bin", .name = "the common clip" };

static int load(clip *c)
{
  wchar_t path[320];
  DWORD bytes = 0;
  if (c->pictures) return 1;
  wsprintfW(path, L"%s%s", g_base, c->file);
  const u32 *p = ihu_read_file(path, &bytes), *end;
  if (!p) { LOGE("[chip] %S cannot be read, error %u", path, GetLastError()); return 0; }
  end = p + bytes / sizeof *p;
  int ok = bytes >= HEAD_WORDS * sizeof *p && p[0] == CLIP_MARK && p[6] == bytes / sizeof *p - HEAD_WORDS && p[5] && p[5] <= CLIP_PICTURES && !(p[1] % sizeof *p) && !(p[2] & 1)
    && p[1] && p[2] && p[1] <= p[3] && p[2] <= p[4] && p[3] <= SIDE_MOST && p[4] <= SIDE_MOST;
  const u32 *q = p + HEAD_WORDS;
  for (u32 i = 0; ok && i < p[5]; i++) {
    c->at[i] = q;
    ok = end - q > PICTURE_WORDS && q[0] && q[0] <= UNITS_MOST;
    u32 units = ok ? q[0] : 0;
    q += PICTURE_WORDS;
    for (; ok && units; units--) {
      ok = q < end && *q && *q <= (u32)(end - q - 1) * sizeof *q;
      if (ok) q += 1 + (*q + sizeof *q - 1) / sizeof *q;
    }
  }
  if (!ok) { LOGE("[chip] %S is not as it has to be: %u bytes", path, bytes); ihu_free((void *)p); return 0; }
  c->w = p[1]; c->h = p[2]; c->told_w = p[3]; c->told_h = p[4]; c->pictures = p[5];
  return 1;
}

/* ---- may it go on? ---- */
static volatile int running, wanted, state;
static u32 began;
static int why;                                        /* what the page is to say if it has been stopped; 0: it has not been */
static int not_now(void)                               /* what is in the way: a CHIP_ state, or 0 */
{
  if (carplay_live > LIVE_NO || carplay_covered || graph30_covered()) return CHIP_NOT_NOW;
  if (carplay_link == LINK_PHONE) return CHIP_PHONE;
  return carplay_link == LINK_READY ? 0 : CHIP_NOT_NOW;      /* without the car's program nobody tells that the camera comes */
}
static int may_go_on(void)
{
  int is = not_now();
  if (why) return 0;
  if (chip_trust() != CHIP_FINE) why = chip_trust() == CHIP_NOT_TAKEN ? CHIP_NO_DRIVER : CHIP_RESTART;
  else if (!wanted) why = ENDED;
  else if (is) { why = is; LOG("[chip] stopped: %s", is == CHIP_PHONE ? "an iPhone is connected" : "CarPlay, the camera or a call has come"); }
  else if (GetTickCount() - began > TEST_MOST_MS) { why = CHIP_NO_RESULT; LOGE("[chip] stopped: it has taken %u ms", GetTickCount() - began); }
  return !why;
}

/* ---- one video, and how it went ---- */
typedef struct {
  chip_stream s;
  const clip *c;
  u32 given, came, next, right, wrong, missed, behind;      /* next: which picture is expected now; missed: so many were left out in the middle; behind: so many it has kept to itself at most */
  u32 decode_ms, decode_most, look_ms, look_most, late_most;      /* late: so long after the decoder's answer a picture was right at last */
  int failed, ended;                                   /* ended: the decoder was told that there is no more */
} video;
static video first_video, second_video;
enum { SPOILED = 0x5AA5C33C };                         /* what is written into each picture before the decoder has it: what was there before could look right */

/* A picture does not lie in the memory row by row, but in blocks of 32 bytes by some rows, one block behind the other. All blocks that are beside each other take as many bytes as their rows would, with
 * CHIP_ROW each. In the car's log of 28 December 2026 are 32 bytes of the clip's first picture: they are right in this shape, and nowhere in the picture if it lay in rows. The colours' blocks are 8 rows
 * high; for those of the brightness the log leaves more than one height, so the others are tried as well, and at last rows. Since 0.1.5 in the car it is 16 */
enum { BLOCK = 32, SHAPES = 5, UNKNOWN = -1 };
static const struct { u32 brightness, colours; } HIGH[SHAPES] = { { 16, 8 }, { 32, 8 }, { 24, 8 }, { 48, 8 }, { 1, 1 } };
static int shape;                                      /* which one it is: the first picture that is right says it */
static int shape_now(void) { return shape == UNKNOWN ? 0 : shape; }
static u32 byte_at(u32 at, u32 x, u32 row, u32 high) { return at + row / high * high * CHIP_ROW + x / BLOCK * BLOCK * high + row % high * BLOCK + x % BLOCK; }
static u32 sum_of(u32 at, u32 w, u32 h, u32 high)      /* FNV-1a over words of four bytes, row by row */
{
  enum { BEGIN = 0x811C9DC5, TIMES = 0x01000193, WORDS = BLOCK / sizeof(u32) };
  u32 sum = (u32)BEGIN, all = w / sizeof(u32);
  for (u32 r = 0; r < h; r++) for (u32 i = 0; i < all; i += WORDS) {
    const volatile u32 *p = chip_memory(byte_at(at, i * sizeof *p, r, high));
    for (u32 k = 0; k < WORDS && i + k < all; k++) sum = (sum ^ p[k]) * TIMES;
  }
  return sum;
}
static u32 brightness_of(const video *v, u32 at, int in) { return sum_of(at, v->c->w, v->c->h, HIGH[in].brightness); }
static u32 colours_of(const video *v, u32 at, int in) { return sum_of(at + v->s.rows * CHIP_ROW, v->c->w, v->c->h / 2, HIGH[in].colours); }
static volatile u32 *mark_in(const video *v, u32 at, int i)      /* five places: the first, middle and last row of the brightness, the first and last one of the colours */
{
  enum { FIRST_OF_COLOURS = 3 };
  const u32 row[] = { 0, v->c->h / 2, v->c->h - 1, 0, v->c->h / 2 - 1 }, middle = v->c->w / 2 & ~(u32)(BLOCK - 1);      /* whole blocks: what is logged of one lies in one row */
  int in = shape_now();
  return chip_memory(i < FIRST_OF_COLOURS ? byte_at(at, middle, row[i], HIGH[in].brightness) : byte_at(at + v->s.rows * CHIP_ROW, middle, row[i], HIGH[in].colours));
}
enum { MARKS = 5 };
static void spoil(const video *v) { for (u32 i = 0; i < v->s.pictures; i++) for (int k = 0; k < MARKS; k++) *mark_in(v, v->s.at[i], k) = SPOILED; }
static void show(const char *what, u32 number, const volatile u32 *at)
{
  enum { WORDS = 4 };
  char t[80];
  u32 some[WORDS];
  for (int k = 0; k < WORDS; k++) some[k] = at[k];
  LOG("[chip]   %s %x: %s", what, number, hex_text(t, sizeof t, (const u8 *)some, sizeof some, sizeof some));
}
static void describe(const video *v, u32 at)
{
  static const u32 TELLING[] = { 0x200, 0x8000 }, TELLING_COLOURS[] = { 0x100, 0x4000 };      /* there the shapes differ: a look at the clip's first picture says which one it is */
  int left = 0, in = shape_now();
  for (int i = 0; i < MARKS; i++) left += *mark_in(v, at, i) == SPOILED;
  const u32 *want = v->c->at[v->next];
  LOG("[chip] %s: picture %u, at %x, is wrong. Brightness %x, not %x; colours %x, not %x; in %d of %d places the decoder has written nothing", v->s.name, v->next, at, brightness_of(v, at, in), want[1], colours_of(v, at, in), want[2], left, MARKS);
  for (int i = 0; i < MARKS; i++) show("place", (u32)i, mark_in(v, at, i));
  for (u32 i = 0; i < sizeof TELLING / sizeof *TELLING; i++) {
    show("the brightness at", TELLING[i], chip_memory(at + TELLING[i]));
    show("the colours at", TELLING_COLOURS[i], chip_memory(at + v->s.rows * CHIP_ROW + TELLING_COLOURS[i]));
  }
}
static u32 number_of(const video *v, u32 at, int in)   /* which picture of the clip it is, from the expected one on, if they lie in that shape; as many as the clip has: none */
{
  const clip *c = v->c;
  if (v->s.rows % HIGH[in].brightness) return c->pictures;
  u32 brightness = brightness_of(v, at, in), colours = colours_of(v, at, in), k = v->next;
  while (k < c->pictures && (c->at[k][1] != brightness || c->at[k][2] != colours)) k++;
  return k;
}
static void look_at(video *v, u32 at)
{
  const clip *c = v->c;
  u32 t = GetTickCount(), k;
  v->came++;
  for (int look = 1;; look++) {
    int in = shape_now(), all = shape == UNKNOWN && (look == 1 || look == LOOKS);
    for (k = number_of(v, at, in); all && k == c->pictures && ++in < SHAPES;) k = number_of(v, at, in);
    if (k < c->pictures && shape == UNKNOWN) { shape = in; LOG("[chip] A PICTURE IS RIGHT. It lies in blocks of %d bytes by %u rows, the colours by %u rows", BLOCK, HIGH[in].brightness, HIGH[in].colours); }
    u32 took = GetTickCount() - t;
    if (look == 1) { v->look_ms += took; if (took > v->look_most) v->look_most = took; }
    else if (k < c->pictures && took > v->late_most) v->late_most = took;
    if (k < c->pictures || look == LOOKS) break;
    Sleep(LOOK_AGAIN_MS);
  }
  if (k < c->pictures) { v->right++; v->missed += k - v->next; v->next = k + 1; return; }
  if (!v->wrong++ && v->next < c->pictures) describe(v, at);
  v->next++;
}
static int give(video *v, const u32 *units, u32 n)     /* and looks at what comes. No units: the end of the input, and then what is still there. 0: the test is over */
{
  if (!may_go_on()) return 0;
  if (!(n || v->ended++ ? chip_decode(&v->s, units, n) : chip_ends(&v->s))) { v->failed = 1; return may_go_on(); }
  v->decode_ms += v->s.took;
  if (v->s.took > v->decode_most) v->decode_most = v->s.took;
  for (int i = 0; i < v->s.came && v->next < v->c->pictures; i++) look_at(v, v->s.out[i]);
  return 1;
}
static int is_well(const video *v) { return !v->failed && v->wrong < WRONG_MOST; }
static int give_some(video *v, u32 n)
{
  for (; n && is_well(v) && v->given < v->c->pictures; n--) {
    const u32 *p = v->c->at[v->given];
    v->given++;
    if (!give(v, p + PICTURE_WORDS, p[0])) return 0;
    if (v->given > v->came + v->behind) v->behind = v->given - v->came;
  }
  return 1;
}
static int all_right(const video *v) { return !v->failed && !v->wrong && !v->missed && v->right && v->right + HELD_BACK >= v->given; }
static int begin(video *v, const clip *c, const char *name, chip_part part, u32 w, u32 h, int first, int slots)      /* as chip_open */
{
  memset(v, 0, sizeof *v);
  v->c = c;
  int is = chip_open(&v->s, name, part, w, h, first, slots);
  if (is > 0 && v->s.rows < c->h) { LOG("[chip] %s: %u rows are too few", name, v->s.rows); return -1; }
  if (is > 0) spoil(v);
  return is;
}
static int finish(video *v)                            /* the last pictures, and closed. 0: the test is over */
{
  int go_on = 1;
  for (int i = 0; i < DRAIN_MOST && go_on && is_well(v) && v->came < v->given; i++) {
    u32 had = v->came;
    go_on = give(v, 0, 0);
    if (v->came == had) Sleep(NAP_MS);
  }
  if (!chip_close(&v->s)) go_on = 0;
  LOG("[chip] %s: %u pictures given, %u came, %u right, %u wrong, %u left out; decoding %u ms on average, %u at most; a look at one %u ms, %u at most; the latest was right after %u ms more; at most %u behind; lost, as the decoder says, %u", v->s.name, v->given, v->came,
      v->right, v->wrong, v->missed, v->given ? v->decode_ms / v->given : 0, v->decode_most, v->came ? v->look_ms / v->came : 0, v->look_most, v->late_most, v->behind, v->s.lost);
  return go_on && may_go_on();
}

/* ---- the steps ---- */
enum { STOPPED, RIGHT, NOT_RIGHT, REFUSED, ELSEWHERE };      /* ELSEWHERE: not in the part of the memory that it was given */
static const char *const SAID[] = { "stopped", "right", "NOT right", "refused", "not in its part of the memory" };
static int have_decoder(chip_part *whole)
{
  int is = may_go_on() ? chip_connect(whole) : 0;
  if (!is && !why) why = CHIP_NO_DRIVER;
  if (is < 0) why = CHIP_BUSY;
  return is > 0;
}
/* The memory in two parts, the map's with so many bytes. low: it begins at the beginning, else it ends at the end */
static chip_part maps_part(chip_part whole, u32 bytes, int low) { return (chip_part){ low ? whole.from : whole.from + whole.bytes - bytes, bytes }; }
static chip_part rest_of(chip_part whole, u32 bytes, int low) { return (chip_part){ low ? whole.from + bytes : whole.from, whole.bytes - bytes }; }
static u32 took;                                       /* bytes, from the beginning of its part to the end of the last place that the decoder has made there for the last video, in whole PLACE_STEPs */
static u32 whole_bytes;
static void copy_speed(const video *v)                 /* a picture has to get out of that memory before it can be drawn, and word by word it is slow */
{
  enum { PIECE = 64 };
  if (!v->s.is_open || !v->right) return;
  u32 bytes = CHIP_ROW * (v->s.rows + v->s.rows / 2), t;
  u32 *to = ihu_alloc(bytes);
  if (!to) { LOGE("[chip] no memory to copy a picture of %u bytes", bytes); return; }
  const u32 *from = (const u32 *)chip_memory(v->s.at[0]);
  t = GetTickCount();
  copy_groups(to, from, bytes / PIECE);
  LOG("[chip] a picture of %u bytes copied in pieces of %d: %u ms", bytes, PIECE, GetTickCount() - t);
  t = GetTickCount();
  copy_fast(to, from, bytes);
  LOG("[chip] the same with the unit's own memcpy: %u ms", GetTickCount() - t);
  ihu_free(to);
}
/* Which pages of its memory does the decoder write to? For a video it wants 25 to 38 MB more than its pictures take (in the car, December 2026). If it never writes there, two videos could share that.
 * Before the video is opened a word is put into some places of each page, and at the end it is looked at which have changed. The word is another one at each place, so that nothing is taken for it by chance. */
enum { PAGE_BYTES = 4096, IN_PAGE = 4, PLACE_BYTES = PAGE_BYTES / IN_PAGE, AREAS_MOST = 24, PAGE_GAP = 16 };      /* pages written to that are no more than PAGE_GAP apart are one area in the log */
static u32 word_for(u32 at) { return SPOILED ^ at; }
static void mark_pages(chip_part p) { for (u32 at = p.from; at - p.from < p.bytes; at += PLACE_BYTES) *chip_memory(at) = word_for(at); }
static int page_changed(u32 at)
{
  for (u32 k = 0; k < PAGE_BYTES; k += PLACE_BYTES) if (*chip_memory(at + k) != word_for(at + k)) return 1;
  return 0;
}
static int is_input(const chip_stream *s, u32 at)       /* there we write ourselves: the list and the ring of its input */
{
  u32 end = at + PAGE_BYTES;
  return (s->list.from < end && at < s->list.from + s->list.bytes) || (s->ring.from < end && at < s->ring.from + s->ring.bytes);
}
static void log_pages(chip_part p, const chip_stream *s)
{
  u32 pages = p.bytes / PAGE_BYTES, begins = 0, last = 0, changed = 0, areas = 0;
  for (u32 i = 0; i <= pages; i++) {
    int is = i < pages && !is_input(s, p.from + i * PAGE_BYTES) && page_changed(p.from + i * PAGE_BYTES);
    if (changed && (i == pages || (is && i - last > PAGE_GAP)) && areas++ < AREAS_MOST) LOG("[chip]   written to: from %u kB to %u kB", begins * (PAGE_BYTES >> 10), (last + 1) * (PAGE_BYTES >> 10));
    if (!is) continue;
    if (!changed++ || i - last > PAGE_GAP) begins = i;
    last = i;
  }
  LOG("[chip] of its %u pages the decoder has written to %u, in %u areas, besides those of its input", pages, changed, areas);
}
static int alone(const clip *c, const char *name, u32 part, int low, u32 w, u32 h, int last)      /* part: so many bytes, as in maps_part; last: the last step */
{
  u32 t = GetTickCount();
  chip_part whole;
  int is = STOPPED;
  took = 0;
  if (have_decoder(&whole)) {
    int common = c == &common_clip;
    whole_bytes = whole.bytes;
    if (common) mark_pages(whole);
    int open = begin(&first_video, c, name, part == WHOLE ? whole : maps_part(whole, part, low), w, h, 0, CHIP_SLOTS), go_on = 1;
    if (open > 0) { took = (chip_takes(&first_video.s) + PLACE_STEP - 1) & ~(u32)(PLACE_STEP - 1); go_on = give_some(&first_video, common ? c->pictures : ALONE); }
    if (last && go_on) copy_speed(&first_video);
    if (open) go_on &= finish(&first_video);
    if (common && open > 0 && go_on) log_pages(whole, &first_video.s);
    is = !go_on || !may_go_on() ? STOPPED : open < 0 ? ELSEWHERE : !open ? REFUSED : all_right(&first_video) ? RIGHT : NOT_RIGHT;
  }
  chip_disconnect();
  LOG("[chip] %s, told %u x %u: %s, %u kB of %u kB, %u pictures, %u ms", name, w, h, SAID[is], took >> 10, whole_bytes >> 10, is == RIGHT ? first_video.s.pictures : 0, GetTickCount() - t);
  return is;
}
static int turns(video *a, video *b)                   /* 0: the test is over */
{
  u32 n = 0, t = GetTickCount();
  box_step("a picture of each in turns");
  for (; n < TURNS && is_well(a) && is_well(b) && (n < TURNS_LEAST || GetTickCount() - t < TURNS_MOST_MS); n++) if (!give_some(b, 1) || !give_some(a, 1)) return 0;
  LOG("[chip] %u turns in %u ms", n, GetTickCount() - t);
  return 1;
}
static const char *const MAIN_ALONE = "CarPlay's clip alone";
static int tried;                                      /* the decoder was asked for a second video while the first one was open */
typedef struct { u32 w, h, takes; } told;              /* a size that the decoder is told, and how much memory it takes for it. takes 0: it has not been right that way */
static int both(const told *large, const told *small, u32 part, int low)      /* RIGHT: two at the same time */
{
  enum { SHARE = CHIP_SLOTS / 2 };
  video *a = &first_video, *b = &second_video;
  chip_part whole;
  int is = STOPPED;
  if (have_decoder(&whole)) {
    int open = begin(a, &main_clip, "CarPlay's clip, in the rest", rest_of(whole, part, low), large->w, large->h, 0, SHARE), second = 0;
    int go_on = open > 0 ? give_some(a, FIRST) : 1;
    if (open > 0 && go_on && is_well(a)) {
      tried = 1;
      second = begin(b, &map_clip, "the map's clip, beside it", maps_part(whole, part, low), small->w, small->h, SHARE, SHARE);
      LOG("[chip] THE SECOND VIDEO IS %s while the first one is open", second ? "TAKEN" : "NOT TAKEN");
      if (second > 0 && (b->s.handle == a->s.handle || chip_clash(&a->s, &b->s))) { LOG("[chip] but the two are not apart: handles %x and %x", a->s.handle, b->s.handle); second = -1; }
      if (second > 0) go_on = turns(a, b);
      if (second) go_on &= finish(b);
      if (go_on) go_on = give_some(a, AFTER);          /* does the first one go on as if nothing had been? */
    }
    if (open) go_on &= finish(a);
    is = !go_on || !may_go_on() ? STOPPED : open < 0 || second < 0 ? ELSEWHERE : !open || (!second && is_well(a)) ? REFUSED : all_right(a) && all_right(b) && b->given >= TURNS_LEAST ? RIGHT : NOT_RIGHT;
  }
  chip_disconnect();
  LOG("[chip] two at the same time: %s", SAID[is]);
  return is;
}
static void doors(void)
{
  chip_part whole;
  if (have_decoder(&whole)) { box_step("each of the decoder's drivers is opened a second time"); chip_doors(); }
  chip_disconnect();
}
static void measure(const clip *c, const char *name, u32 w, u32 h, told *best)      /* alone. The size for which the decoder takes the least memory is kept */
{
  if (!why && alone(c, name, WHOLE, 0, w, h, 0) == RIGHT && (!best->takes || took < best->takes)) *best = (told){ w, h, took };
}
static int fits(const told *large, const told *small) { return large->takes <= whole_bytes && small->takes <= whole_bytes - large->takes; }
static int divided(const told *large, const told *small)      /* the memory for both, first with the map's part above CarPlay's, then below it. RIGHT: two at the same time */
{
  static const char *const PLACE[] = { "the map's clip in the upper part", "the map's clip in the lower part" };
  u32 spare = whole_bytes - large->takes - small->takes, part = (small->takes + spare / 2) & ~(u32)(PART_STEP - 1);
  int is = NOT_RIGHT;
  if (part < small->takes) part = small->takes;        /* so little is to spare */
  LOG("[chip] of %u kB CarPlay's clip takes %u, and the map's %u: it gets %u", whole_bytes >> 10, large->takes >> 10, small->takes >> 10, part >> 10);
  for (int low = 0; low < 2 && is != RIGHT && !why; low++) if (alone(&map_clip, PLACE[low], part, low, small->w, small->h, 0) == RIGHT) is = both(large, small, part, low);
  return is;
}
/* The least memory with which it opens CarPlay's video. Only opened and closed; a "no" comes at once */
static void least(u32 w, u32 h, u32 no)                /* no: with so many bytes it has to say no, as its pictures alone take more */
{
  chip_part whole;
  if (why) return;
  if (have_decoder(&whole)) {
    u32 yes = whole.bytes;
    box_step("the least memory for a video that is told as %u x %u", w, h);
    while (yes - no > PLACE_STEP && may_go_on() && chip_trust() == CHIP_FINE) {
      u32 bytes = no + ((yes - no) / 2 & ~(u32)(PLACE_STEP - 1));
      if (bytes == no) break;
      int open = chip_open(&first_video.s, "CarPlay's clip, only opened", (chip_part){ whole.from, bytes }, w, h, 0, CHIP_SLOTS);
      if (open && !chip_close(&first_video.s)) break;
      if (open > 0) yes = bytes; else no = bytes;      /* below 0: open, but its places are not all in what it was given */
    }
    LOG("[chip] told %u x %u it opens with %u kB, and not with %u", w, h, yes >> 10, no >> 10);
  }
  chip_disconnect();
}
/* How many pictures the decoder keeps depends on the size that it is told, not on what the video needs: 33 for 640x384 and 748x480, 23 for 960x840, 22 for 960x856 (in this car, December 2026), so fewer for a larger one.
 * Its rows are CHIP_ROW bytes apart whatever the width is. So told as wider than it is, a video takes much less memory, and it is decoded all the same: CarPlay's 748 dots have always been told as 960 */
static int apart(told *large, told *small)             /* two videos, each with its own part of the memory. RIGHT: two at the same time */
{
  static const u32 WIDER[] = { 1280, 1920 }, OTHER_W = 748, OTHER_H = 480;      /* that size this car has taken */
  static const char *const MAP_ALONE = "the map's clip alone";
  int is = NOT_RIGHT;
  measure(&map_clip, MAP_ALONE, map_clip.told_w, map_clip.told_h, small);
  if (!small->takes) measure(&map_clip, MAP_ALONE, OTHER_W, OTHER_H, small);
  if (why || !small->takes) return is;
  u32 map_rows = small->h;
  for (u32 i = 0; !why; i++) {
    if (fits(large, small)) is = divided(large, small);
    else LOG("[chip] both together take %u kB, and there are %u", (large->takes + small->takes) >> 10, whole_bytes >> 10);
    if (is == RIGHT || tried || i == sizeof WIDER / sizeof *WIDER) break;
    measure(&main_clip, MAIN_ALONE, WIDER[i], main_clip.told_h, large);
    measure(&map_clip, MAP_ALONE, WIDER[i], map_rows, small);
  }
  if (!tried) least(large->w, large->h, PLACE_STEP);
  doors();
  return is;
}
static int test(void)                                  /* gives what the page says */
{
  told large = { 0 }, small = { 0 };
  int is = NOT_RIGHT;
  tried = 0;
  measure(&main_clip, MAIN_ALONE, main_clip.told_w, main_clip.told_h, &large);
  if (why) return why;
  if (!large.takes) return CHIP_NO_RESULT;
  int common = alone(&common_clip, "the common clip", WHOLE, 0, common_clip.told_w, common_clip.told_h, 0) == RIGHT;
  if (why) return why;
  LOG("[chip] TWO VIDEOS IN ONE, IN TURNS: %s", common ? "RIGHT" : "NOT RIGHT");
  if (!common) is = apart(&large, &small);
  if (why) return why;
  int again = alone(&main_clip, "CarPlay's clip alone, once more", WHOLE, 0, main_clip.told_w, main_clip.told_h, 1);
  if (why) return why;
  if (again != RIGHT) { LOGE("[chip] the decoder is not as it was before"); return CHIP_RESTART; }
  return common ? CHIP_TURNS : !small.takes ? CHIP_NO_RESULT : is == RIGHT ? CHIP_YES : tried ? CHIP_NO : CHIP_NO_ROOM;
}

/* ---- the marks ---- */
static int leave_marks(void)
{
  int have = SOMEBODY_HAS_IT;
  DWORD put = 0;
  if (!carplay_mark(TRY, 1)) return 0;
  HANDLE h = CreateFileW(DECODER_OPEN, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  int ok = h != INVALID_HANDLE_VALUE && WriteFile(h, &have, sizeof have, &put, 0) && put == sizeof have;
  if (!ok) LOGE("[chip] %S cannot be written, error %u", DECODER_OPEN, GetLastError());
  if (h != INVALID_HANDLE_VALUE) CloseHandle(h);
  return ok;
}
static void take_marks_away(void)
{
  if (!DeleteFileW(DECODER_OPEN)) LOGE("[chip] %S cannot be deleted, error %u: CarPlay's picture cannot come before the unit is restarted", DECODER_OPEN, GetLastError());
  carplay_mark(TRY, 0);
}
static void look_back(void)                            /* once, at the start of the app */
{
  static int looked;
  wchar_t w[320];
  if (looked) return;
  looked = 1;
  wsprintfW(w, L"%s" TRY, g_data);
  if (!ihu_file_exists(w)) return;
  if (ihu_file_exists(DECODER_OPEN)) { state = CHIP_LEFT; LOGE("[chip] an earlier start ended in the test with the decoder, and the unit was not restarted since: the decoder is left alone"); return; }
  LOG("[chip] an earlier start ended in the test with the decoder; the unit was restarted since");
  carplay_mark(TRY, 0);
}

/* ---- the thread ---- */
static const u8 *stack_at;                             /* about where the stack of that thread is */
static DWORD test_thread(void *unused)
{
  u8 here = 0;
  (void)unused;
  stack_at = &here;
  why = 0; shape = UNKNOWN; began = GetTickCount();
  box_step("the test with the decoder begins");
  int marked = leave_marks(), is = marked && load(&main_clip) && load(&map_clip) && load(&common_clip) ? test() : CHIP_NO_FILES;
  chip_disconnect();
  if (chip_trust() != CHIP_FINE) is = CHIP_RESTART;
  if (is == ENDED) is = CHIP_OFF;
  if (is >= CHIP_YES) carplay_mark(PROVEN, is == CHIP_YES);      /* two apart */
  if (is != CHIP_RESTART) take_marks_away();
  box_step("the test with the decoder is over after %u ms: %d, %s", GetTickCount() - began, is, is == CHIP_TURNS ? "YES, two in one, in turns" : is == CHIP_YES ? "YES, it takes two" : is == CHIP_NO ? "NO, it does not take two" : is == CHIP_NO_ROOM ? "NO ROOM: each alone, but not in a part of the memory" : is == CHIP_RESTART ? "THE UNIT HAS TO BE RESTARTED" : "no result");
  state = is;
  stack_at = 0;
  running = 0;
  return 0;
}

/* ---- for the page, on Qt's thread, and for the end of the app ---- */
static int in_the_way(void)
{
  int is = not_now();
  if (is) return is;
  if (graph30_state() != G30_NONE || video_opening || ihu_file_exists(DECODER_OPEN)) return CHIP_BUSY;
  return !graph30_held() ? 0 : graph30_left_events() ? CHIP_OURS : CHIP_BUSY;
}
void chip_turn(int on)
{
  int nobody = 0;
  look_back();
  if (!on) { wanted = 0; return; }
  if (state == CHIP_LEFT || state == CHIP_RESTART || !__atomic_compare_exchange_n(&running, &nobody, 1, 0, __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST)) return;
  int is = in_the_way();
  if (is) { LOG("[chip] the test does not begin: %d", is); state = is; running = 0; return; }
  wanted = 1; state = CHIP_RUNS;
  HANDLE th = thread_start("decoder test", test_thread, 0, STACK, 251);
  if (th) CloseHandle(th); else { state = CHIP_NO_FILES; running = 0; }
}
int chip_says(void) { look_back(); return chip_stuck() ? CHIP_RESTART : state; }
void chip_end(void)
{
  wanted = 0;
  for (u32 t = GetTickCount(); running && GetTickCount() - t < END_MS;) Sleep(NAP_MS);
  if (running) LOGE("[chip] the decoder is not closed: the unit has to be restarted");
}
void chip_crash(void)                                  /* if the test itself breaks, its two marks stay, and the next start asks for a restart. Else it ends as by a tap */
{
  static volatile int busy;
  u8 here = 0;
  if (!running || busy) return;
  busy = 1; wanted = 0;
  chip_hurry();
  if (stack_at && (u32)(stack_at - &here) < STACK) chip_disconnect();      /* it was that thread which broke */
  else for (u32 t = GetTickCount(); running && GetTickCount() - t < CRASH_MS;) Sleep(NAP_MS);
  busy = 0;
}
