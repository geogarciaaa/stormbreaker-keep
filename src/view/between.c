/* between.c - An iPhone sends some 22 to 30 pictures of its map in a second, at uneven times (mib2q-carplay-rgi, December 2026: Apple Maps draws no more for a driver display). While somebody drives, one picture is nearly
 * the one before, moved by some dots. So the app can show the newest one again a moment later, moved on by as much as the map has moved meanwhile. The unit's scaler does it, in a few ms (second.c).
 *
 * Tried first with a map drawn on a computer, 60 a second, of which each second one was left out (tests/between_test.c): straight on, what is made is like the true picture (40 to 49 dB, and 27 to 33 for the old one shown again).
 *
 * What is needed: how far the map moves, from narrow strips of two pictures, read from the display's memory, as nobody can read the decoder's in the car (view/graph30.c, keep_last). And what does NOT move with it: the card with the
 * next turn, the arrow. That is found block by block, a band of the picture at a time: a block with something in it that stays where it is while the map moves. Boxes around such blocks are drawn where they were.
 * A map that is tilted, as an iPhone shows it on a route, does not move by the same everywhere: it comes out of the horizon. So some horizons are tried as well, and then the map is drawn in bands, each one as far down and as wide as
 * it belongs there.
 * In a turn, or when the map changes its scale, no single movement explains the picture. Then nothing is made, and the iPhone's own pictures are shown as ever. */
#include "between.h"
typedef unsigned char u8;
typedef volatile unsigned dot;

enum { STRIPS = 4, STRIP = 32, INNER = 16, SIDE = (STRIP - INNER) / 2, TOP = 16, ROWS = 352, UP = 14 };      /* so many strips, so wide; the middle of each is looked for, up to SIDE to the left and right, and up to UP up and down */
static const int STRIP_AT[STRIPS] = { 112, 376, 232, 496 };      /* the first two are those of between_lean() */
static int strips = STRIPS;
void between_lean(int on) { strips = on ? STRIPS / 2 : STRIPS; between_anew(); }
/* The display's memory has no cache in front of it: word by word each one is a journey of its own. Eight at once take little longer than one */
static inline void eight(const dot *from, unsigned *to)
{
#ifdef __arm__
  register const dot *f __asm__("r0") = from; register unsigned *t __asm__("r1") = to;
  __asm__ volatile("ldmia r0!, {r2, r3, r4, r5}\n ldmia r0!, {r8, r9, r10, r12}\n stmia r1!, {r2, r3, r4, r5}\n stmia r1!, {r8, r9, r10, r12}" : "+r"(f), "+r"(t) : : "r2", "r3", "r4", "r5", "r8", "r9", "r10", "r12", "memory");
#else
  for (int i = 0; i < 8; i++) to[i] = from[i];
#endif
}
static void greens(const dot *from, u8 *to, int n)     /* n: a multiple of 8 */
{
  unsigned w[8];
  for (; n > 0; n -= 8, from += 8, to += 8) { eight(from, w); for (int i = 0; i < 8; i++) to[i] = (u8)(w[i] >> 8); }
}
enum { BLOCK = 16, ACROSS = BET_W / BLOCK, DOWN = BET_H / BLOCK, BAND = 2, BANDS = DOWN / BAND, STEP = 2, BAND_ROWS = BAND * BLOCK + STEP };      /* what stands still is looked for in squares, two rows of them at a time */
enum { NOISE = 10, CAP = 24, LEAST_BLOCKS = 10, SURE_OF_100 = 62 };      /* NOISE: a change by more is one; CAP: one dot says no more than this; SURE: what is left of the difference once the map is moved */
enum { SMOOTH = 6, MOST_AGE = 70, MOST_SHIFT = 12, GAP_MS = 250, LONE = 2, PASSES = 3 };      /* the movement is the mean of so many; no picture is moved on for longer, or farther; no picture for so long: it stood still; so often a block has to be found still */
enum { WIDE_OF_100 = 45, MARGIN = 8 };

static u8 strip[2][STRIPS][ROWS][STRIP];               /* the green of the last two pictures */
static u8 band[2][BAND_ROWS][BET_W];
static int cur, have, band_at, band_have, covered;     /* covered: so many bands were looked at while the map moved */
static bet_move gone, band_was;                        /* how far the map has moved since the first picture of the band, and how that one was drawn */
static int band_age, known[BANDS];                     /* 0: the map moves too little there to tell what stands still */
static unsigned last_came;
static struct { bet_move m; unsigned ms; } past[SMOOTH];
static int npast;
static signed char still[DOWN][ACROSS];                /* 0: moves or empty; LONE and more: it stands still */
static bet_box box[BET_STILL_MOST];
static int nbox, wide, area_was, settled;              /* settled: so many bands were looked at since the boxes grew last; once that is a whole round, it may begin */
static bet_sums sums;

/* Horizons, in rows; the first one stands for none. On a tilted plain, whatever is u rows below the horizon moves down by c * u * u, and to the side by c * u for each dot that it is off the middle */
static const int HORIZON[] = { 0, -900, -420, -200, -90, -20 };
enum { HORIZONS = sizeof HORIZON / sizeof *HORIZON };
static float down_at(const bet_move *m, float y)       /* so far down in row y */
{
  float d = (float)m->y16 / 16, u, all;
  if (!m->tilt) return d;
  u = y - (float)HORIZON[m->tilt]; all = (float)(BET_ROW - HORIZON[m->tilt]);
  return d * u * u / (all * all);
}
static float wider_at(const bet_move *m, float y)      /* by so much of itself */
{
  if (!m->tilt) return 0;
  float u = y - (float)HORIZON[m->tilt], all = (float)(BET_ROW - HORIZON[m->tilt]);
  return (float)m->y16 / 16 * u / (all * all);
}
static float side_at(const bet_move *m, float x, float y) { return m->tilt ? (x - BET_W / 2) * wider_at(m, y) : (float)m->x; }
static int near(float v) { return v < 0 ? -(int)(-v + 0.5f) : (int)(v + 0.5f); }
int between_none(bet_move m) { return !m.x && m.y16 < 8 && m.y16 > -8; }

static void new_view(int t);
static int diff(int a, int b) { int d = a - b; return d < 0 ? -d : d; }
static int at_most(int v, int most) { return v < most ? v : most; }
void between_anew(void)
{
  have = band_have = npast = nbox = covered = band_at = wide = area_was = settled = 0; new_view(-1);
  for (int i = 0; i < BANDS; i++) known[i] = 0;
  for (int r = 0; r < DOWN; r++) for (int c = 0; c < ACROSS; c++) still[r][c] = 0;
}
bet_sums between_sums(void) { bet_sums is = sums; sums = (bet_sums){ 0 }; return is; }

/* The picture may have been drawn moved. The part of it that stands still was not: there the two do not fit, which is noise in a strip */
static void read_strips(const dot *dots, const bet_move *m, u8 to[STRIPS][ROWS][STRIP])
{
  for (int r = 0; r < ROWS; r++) {
    int y = TOP + r, from = near((float)y + down_at(m, (float)y));
    from = from < 0 ? 0 : at_most(from, BET_H - 1);
    const dot *row = dots + from * BET_W;
    for (int s = 0; s < strips; s++) {
      int x = STRIP_AT[s] + near(side_at(m, (float)(STRIP_AT[s] + STRIP / 2), (float)y));
      greens(row + x, to[s][r], STRIP);
    }
  }
}
static void read_band(const dot *dots, int b, u8 to[BAND_ROWS][BET_W]) { for (int r = 0; r < BAND_ROWS; r++) greens(dots + at_most(b * BAND * BLOCK + r, BET_H - 1) * BET_W, to[r], BET_W); }

static bet_box cover;
void between_cover(bet_box b) { cover = b; }
static int covered_rows(int from, int to) { return cover.h && from < cover.y + cover.h && to > cover.y; }
static unsigned char changed[STRIPS][(ROWS - 2 * UP) / BLOCK];      /* the pieces of the strips in which anything is different: the others say nothing about a movement */
enum { PIECES = (ROWS - 2 * UP) / BLOCK };
static int mark_changed(const u8 a[STRIPS][ROWS][STRIP], const u8 b[STRIPS][ROWS][STRIP])
{
  int n = 0;
  for (int s = 0; s < strips; s++) for (int p = 0; p < PIECES; p++) {
    int is = 0;
    if (covered_rows(TOP + p * BLOCK, TOP + UP + (p + 1) * BLOCK + UP)) { changed[s][p] = 0; continue; }      /* with as much above and below it as the map may have moved */
    for (int r = UP + p * BLOCK; r < UP + (p + 1) * BLOCK && !is; r += 2) for (int i = SIDE; i < SIDE + INNER; i++) if (diff(a[s][r][i], b[s][r][i]) > NOISE) { is = 1; break; }
    changed[s][p] = (u8)is; n += is;
  }
  return n;
}
static int error_of(const u8 a[STRIPS][ROWS][STRIP], const u8 b[STRIPS][ROWS][STRIP], const bet_move *m, int step, int most)      /* most: it is worse than that already */
{
  int e = 0;
  for (int p = 0; p < PIECES; p++) for (int half = 0; half < 2; half++) {      /* eight rows at a time go the same way */
    float row = (float)(TOP + UP + p * BLOCK + half * BLOCK / 2 + BLOCK / 4);
    int y = near(down_at(m, row));
    if (y > UP || y < -UP) return 0x7FFFFFFF;
    for (int s = 0; s < strips; s++) {
      if (!changed[s][p]) continue;
      int x = near(side_at(m, (float)(STRIP_AT[s] + STRIP / 2), row));
      if (x > SIDE || x < -SIDE) return 0x7FFFFFFF;
      for (int r = UP + p * BLOCK + half * BLOCK / 2; r < UP + p * BLOCK + (half + 1) * BLOCK / 2; r += step) for (int i = SIDE; i < SIDE + INNER; i += step) e += at_most(diff(a[s][r][i], b[s][r + y][i + x]), CAP);
    }
    if (e > most) return e;
  }
  return e;
}
static bet_move refined(const u8 a[STRIPS][ROWS][STRIP], const u8 b[STRIPS][ROWS][STRIP], bet_move from, int *least)      /* with the same horizon */
{
  bet_move best = from;
  *least = 0x7FFFFFFF;
  if (!from.tilt) for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) { bet_move m = { 0, from.x + dx, from.y16 + dy * 16 }; int e = error_of(a, b, &m, 2, *least); if (e < *least) { *least = e; best = m; } }
  else for (int dy = -12; dy <= 12; dy += 4) { bet_move m = { from.tilt, 0, from.y16 + dy }; if (m.y16 <= 0) continue; int e = error_of(a, b, &m, 2, *least); if (e < *least) { *least = e; best = m; } }
  return best;
}
enum { NOISE_OF_ALL = 600, FLATTER = 85, ANY = 0x7FFFFFFF, FINE = 2, ROUGH = 4 };
static bet_move best_of(const u8 a[STRIPS][ROWS][STRIP], const u8 b[STRIPS][ROWS][STRIP], int t, int *least)      /* the movement that explains it best, seen with this horizon */
{
  int rough = ANY; bet_move guess = { t, 0, t ? 16 : 0 };
  if (t) for (int y = 16; y <= UP * 16; y += 16) { bet_move m = { t, 0, y }; int e = error_of(a, b, &m, ROUGH, rough); if (e < rough) { rough = e; guess = m; } }
  else for (int dy = -UP + 1; dy < UP; dy++) for (int dx = -SIDE + 2; dx < SIDE; dx += 2) { bet_move m = { 0, dx, dy * 16 }; int e = error_of(a, b, &m, ROUGH, rough); if (e < rough) { rough = e; guess = m; } }
  return refined(a, b, guess, least);
}
/* How the map lies does not change from one picture to the next, and a single picture often cannot tell: on a tilted map few streets cross, and a video encoder blurs what is far. So one view is kept. At each picture one other horizon
 * is tried beside it, and only if that explains the pictures better over some time, it is the view. Until 0.13.0 each picture chose anew, and each change of mind, or one picture without a clear answer, began everything from the start: on a tilted
 * map that looks like the iPhone's and has gone through an encoder there was not one picture of our own (tests/real_test.c), which is what the driver saw on 30 December 2026: 30 a second, whatever was asked for */
static int view = -1, rival_next; static struct { float better; int n; } rival[HORIZONS];
static void new_view(int t) { view = t; for (int i = 0; i < HORIZONS; i++) { rival[i].better = 0; rival[i].n = 0; } }
static int first_view(const u8 a[STRIPS][ROWS][STRIP], const u8 b[STRIPS][ROWS][STRIP], bet_move *is, int none)
{
  int least = ANY, flat = ANY; bet_move best = { 0, 0, 0 }, level = best_of(a, b, 0, &flat);
  for (int t = 1; t < HORIZONS; t++) { int e; bet_move m = best_of(a, b, t, &e); if (e < least) { least = e; best = m; } }
  if (flat != ANY && flat / 100 * FLATTER <= least) { best = level; least = flat; }      /* a flat map that goes by a part of a dot is nearly as well explained by a far horizon */
  if (least > none / 100 * SURE_OF_100) return -1;
  *is = best; new_view(best.tilt);
  return !between_none(best);
}
static bet_move sum_of(unsigned *ms);
static int movement(const u8 a[STRIPS][ROWS][STRIP], const u8 b[STRIPS][ROWS][STRIP], unsigned ms, bet_move *is)      /* from a to b, which came ms later. 1: it is sure; 0: there is none; -1: something else has happened */
{
  enum { LIKE_BEFORE = 97, NEARLY = 85, NEAR_OF_100 = 35, BETTER = 10, TRIES = 5, NO_WORSE = 108, UNSURE_MOST = 8, LITTLE = 4500, LITTLE_MOST = 60, SURE_LEAST = 1500, QUIET_MOST = 20, KNEW_MS = 30000, SURER = 50, GOOD_LEAST = 24 };
  static int unsure, quiet;                            /* so many pictures one after the other were taken for what was to be expected */
  int n = mark_changed(a, b), few = n < LEAST_BLOCKS * strips / STRIPS; unsigned all_ms;
  bet_move no = { 0, 0, 0 }, all = sum_of(&all_ms), was = all;
  int goes = view >= 0 && npast >= 2 && all_ms && !between_none(all);
  if (goes) { was.x = all.x * (int)ms / (int)all_ms; was.y16 = all.y16 * (int)ms / (int)all_ms; }
  /* It has stood still, or was lost: what it did last is the first guess. In an empty part of the map there is little to go by, and once "no movement" was believed nothing ever said otherwise */
  static bet_move good; static unsigned good_ms, good_age;
  int knew = view >= 0 && !goes && good_ms && (good_age += ms) < KNEW_MS;
  if (knew) { was = good; was.tilt = view; if (view) was.x = 0; was.x = was.x * (int)ms / (int)good_ms; was.y16 = was.y16 * (int)ms / (int)good_ms; }
  if (few) {
    if (!goes) {
      *is = no;
      if (n < 3 || view < 0) return 0;
      int none = error_of(a, b, &no, FINE, ANY), e = knew ? error_of(a, b, &was, FINE, ANY) : ANY;
      if (e != ANY && e <= none / 100 * NEARLY) { *is = was; return 1; }
      bet_move best = best_of(a, b, view, &e);
      if (e != ANY && e <= none / 100 * SURER && !between_none(best)) { *is = best; return 1; }
      return 0;
    }
    /* Hardly anything is different. Either the car has stopped, and then the picture is not where it would be by now; or there is nothing to see on the map just here */
    for (int s = 0; s < strips; s++) for (int p = 0; p < PIECES; p++) changed[s][p] = !covered_rows(TOP + p * BLOCK, TOP + UP + (p + 1) * BLOCK + UP);
    int stays = error_of(a, b, &no, FINE, ANY), moved = error_of(a, b, &was, FINE, ANY);
    if (moved > 2 * stays + NOISE_OF_ALL / 4 || ++quiet > QUIET_MOST) { *is = no; return 0; }      /* an encoder leaves out what has moved by less than a dot: so it is not quite the same picture while the car still moves */
    *is = was; return 1;
  }
  quiet = 0;
  int none = error_of(a, b, &no, FINE, ANY), least;
  if (view >= 0 && !npast) {
    int e = knew ? error_of(a, b, &was, FINE, ANY) : ANY;
    if (e != ANY && (e <= none / 100 * NEARLY || (none < LITTLE && e <= none / 100 * NO_WORSE && ++unsure <= LITTLE_MOST))) { *is = was; return 1; }
    bet_move best = best_of(a, b, view, &e);
    if (e != ANY && e <= none / 100 * SURE_OF_100 && !between_none(best)) { *is = best; return 1; }
  }
  if (view < 0 || !npast) return first_view(a, b, is, none);
  bet_move best = best_of(a, b, view, &least);
  rival_next = (rival_next + 1) % HORIZONS; if (rival_next == view) rival_next = (rival_next + 1) % HORIZONS;
  if (none > 0 && least != ANY) {
    int e, t = rival_next; bet_move m = best_of(a, b, t, &e); float now = e == ANY ? -100 : 100.f * (float)(least - e) / (float)none;
    rival[t].better = rival[t].n ? (rival[t].better * 3 + now) / 4 : now; if (rival[t].n < TRIES) rival[t].n++;
    if (rival[t].n >= TRIES && rival[t].better > BETTER && e <= none / 100 * SURE_OF_100) { new_view(t); best = m; least = e; }
  }
  if (least <= none / 100 * SURE_OF_100) { unsure = 0; *is = best; if (best.y16 >= GOOD_LEAST || best.y16 <= -GOOD_LEAST) {      /* the mean of the sure ones, and those with more to go by count more: a car does not change its speed from one to the next */
      int y = best.y16 * 32 / (int)ms, w = none - least > SURE_LEAST ? 4 : 1; if (!good_ms || good.tilt != view || good_age > KNEW_MS / 4) { good = best; good.y16 = y; } else { good.y16 += (y - good.y16) * w / 16; good.x = best.x * 32 / (int)ms; }
      good.tilt = view; good_ms = 32; good_age = 0;
    } return !between_none(best); }
  if (goes && was.tilt == view) {                      /* not sure by itself; but is it what was to be expected? */
    int away = best.y16 - was.y16, most = (was.y16 < 0 ? -was.y16 : was.y16) * NEAR_OF_100 / 100 + 8;
    if (least <= none / 100 * NEARLY && away <= most && away >= -most && diff(best.x, was.x) <= 1) { *is = best; return 1; }
    int e = error_of(a, b, &was, FINE, ANY);
    if (e <= none / 100 * LIKE_BEFORE || (e <= none / 100 * NO_WORSE && ++unsure <= (none < LITTLE ? LITTLE_MOST : UNSURE_MOST))) { *is = was; return 1; }      /* LITTLE: not much is to be seen of the map in the strips, and names of places, which stay upright, go other ways. In a turn there is a lot */
  }
  return -1;
}

/* ---- what stands still ---- */
/* By its edges: one that is at the same place in both pictures, and would not be there if it went with the map, belongs to something that stands still. What is beside it may move, so the dots themselves say little */
enum { EDGE = 26, LIKE = 12, VOTES = 3, STRONG = 7, ENOUGH = 5, PATIENCE = 24, MOST_STILL = 8 };      /* ENOUGH: dots that the map has to have moved between two pictures of a band, however many came in between; so many at most */
enum { DOUBTS = 4 };
static u8 doubts[DOWN][ACROSS];
static void look_at_band(const u8 a[BAND_ROWS][BET_W], const u8 b[BAND_ROWS][BET_W], int at, const bet_move *now, const bet_move *shown, const bet_move *shown_before)
{
  for (int r = 0; r < BAND; r++) for (int c = 0; c < ACROSS; c++) {
    int stays = 0, moves = 0;
    if (covered_rows((at * BAND + r) * BLOCK - UP, (at * BAND + r + 1) * BLOCK + UP) && (c + 1) * BLOCK + UP > cover.x && c * BLOCK - UP < cover.x + cover.w) { still[at * BAND + r][c] = 0; continue; }
    float mx = (float)(c * BLOCK + BLOCK / 2), my = (float)((at * BAND + r) * BLOCK + BLOCK / 2);
    /* each of the two may have been drawn moved: then the map has gone another way there than in the iPhone's pictures. What stands still is where it was all the same */
    int x = near(side_at(now, mx, my) + side_at(shown, mx, my) - side_at(shown_before, mx, my)), y = near(down_at(now, my) + down_at(shown, my) - down_at(shown_before, my));
    if (x < ENOUGH - 1 && x > -ENOUGH + 1 && y < ENOUGH - 1 && y > -ENOUGH + 1) continue;
    for (int i = r * BLOCK; i < (r + 1) * BLOCK; i += 2) for (int k = c * BLOCK; k < (c + 1) * BLOCK; k += 2) for (int to_side = 0; to_side < 2; to_side++) {
      int i2 = i + (to_side ? 0 : STEP), k2 = k + (to_side ? STEP : 0), fi = i - y, fk = k - x, fi2 = i2 - y, fk2 = k2 - x;
      if (k2 >= BET_W || fi < 1 || fi2 >= BAND_ROWS - 1 || fk < 1 || fk2 >= BET_W - 1) continue;
      int now = b[i2][k2] - b[i][k];
      if (now < EDGE && now > -EDGE) continue;
      int was = a[i2][k2] - a[i][k];
      int same = diff(now, was) <= LIKE && (diff(a[i][k], b[i][k]) <= LIKE || diff(a[i2][k2], b[i2][k2]) <= LIKE), went = 0;
      static const signed char BESIDE[5][2] = { { 0, 0 }, { 0, 1 }, { 0, -1 }, { 1, 0 }, { -1, 0 } };      /* a street that runs the way the map moves looks as if it stood still. A dot more or less, and it is found where it should have come from */
      for (int q = 0; q < 5 && !went; q++) went = diff(now, a[fi2 + BESIDE[q][0]][fk2 + BESIDE[q][1]] - a[fi + BESIDE[q][0]][fk + BESIDE[q][1]]) <= LIKE;
      stays += same && !went; moves += went && !same;
    }
    signed char *is = &still[at * BAND + r][c];
    if (stays >= VOTES && stays > 2 * moves) { *is = (signed char)at_most(*is + (stays >= STRONG ? 2 : 1), MOST_STILL); }
    else if (moves > 2 * stays + VOTES && !stays) *is = (signed char)(*is > 3 ? *is - 3 : 0);      /* not at the first word: a part of a card's edge can be hidden by what moves behind it */
    else if (*is > 0 && (*is < LONE || moves > stays || ++doubts[at * BAND + r][c] >= DOUBTS)) { --*is; doubts[at * BAND + r][c] = 0; }      /* nothing is seen of it just now: an edge before a street of its colour. That alone does not make it go, or the card's edge is carried off with the map */
  }
}
static int touch(const bet_box *a, const bet_box *b)       /* or nearly: the middle of a card has no edges */
{
  enum { NEAR = 2 * BLOCK };
  return a->x <= b->x + b->w + NEAR && b->x <= a->x + a->w + NEAR && a->y <= b->y + b->h + NEAR && b->y <= a->y + a->h + NEAR;
}
static void join(bet_box *a, const bet_box *b)
{
  int x = a->x < b->x ? a->x : b->x, y = a->y < b->y ? a->y : b->y, r = a->x + a->w > b->x + b->w ? a->x + a->w : b->x + b->w, d = a->y + a->h > b->y + b->h ? a->y + a->h : b->y + b->h;
  *a = (bet_box){ x, y, r - x, d - y };
}
static int is_still(int r, int c)                      /* or probably, beside one that is */
{
  if (still[r][c] >= LONE) return 1;
  if (still[r][c] < 1) return 0;
  for (int i = r - 1; i <= r + 1; i++) for (int k = c - 1; k <= c + 1; k++) if (i >= 0 && i < DOWN && k >= 0 && k < ACROSS && still[i][k] >= LONE) return 1;
  return 0;
}
static int has_company(int r, int c)                   /* one square alone is no card and no arrow */
{
  int n = 0;
  for (int i = r - 1; i <= r + 1; i++) for (int k = c - 1; k <= c + 1; k++) if ((i != r || k != c) && i >= 0 && i < DOWN && k >= 0 && k < ACROSS) n += is_still(i, k);
  return n >= 2;
}
static void find_boxes(void)
{
  enum { ROOM = 24, SOLID = 3 };
  static unsigned char group[DOWN][ACROSS];            /* 0: none, or not looked at yet */
  static short todo[DOWN * ACROSS];
  bet_box all[ROOM];
  int n = 0, area = 0, full = 0;
  for (int r = 0; r < DOWN; r++) for (int c = 0; c < ACROSS; c++) group[r][c] = 0;
  for (int r = 0; r < DOWN; r++) for (int c = 0; c < ACROSS; c++) {
    if (group[r][c] || !is_still(r, c) || !has_company(r, c)) continue;
    int have_n = 0, at_n = 0, solid = 0;
    bet_box one = { c * BLOCK, r * BLOCK, BLOCK, BLOCK };
    todo[have_n++] = (short)(r * ACROSS + c); group[r][c] = 1;
    while (at_n < have_n) {
      int y = todo[at_n] / ACROSS, x = todo[at_n] % ACROSS;
      bet_box this = { x * BLOCK, y * BLOCK, BLOCK, BLOCK };
      at_n++; join(&one, &this); solid += still[y][x] >= LONE + 1;
      for (int i = y - 1; i <= y + 1; i++) for (int k = x - 1; k <= x + 1; k++) if (i >= 0 && i < DOWN && k >= 0 && k < ACROSS && !group[i][k] && is_still(i, k)) { group[i][k] = 1; todo[have_n++] = (short)(i * ACROSS + k); }
    }
    if (solid < SOLID) continue;                       /* a piece of a street */
    if (n < ROOM) all[n++] = one; else full = 1;
  }
  for (int again = 1; again;) {
    again = 0;
    for (int i = 0; i < n && !again; i++) for (int k = i + 1; k < n; k++) if (touch(&all[i], &all[k])) { join(&all[i], &all[k]); all[k] = all[--n]; again = 1; break; }
  }
  while (n > BET_STILL_MOST) {                         /* the two that make the smallest one together */
    int bi = 0, bk = 1, least = 0x7FFFFFFF;
    for (int i = 0; i < n; i++) for (int k = i + 1; k < n; k++) { bet_box j = all[i]; join(&j, &all[k]); int more = j.w * j.h - all[i].w * all[i].h - all[k].w * all[k].h; if (more < least) { least = more; bi = i; bk = k; } }
    join(&all[bi], &all[bk]); all[bk] = all[--n];
  }
  for (int i = 0; i < n; i++) area += all[i].w * all[i].h;
  wide = full || area * 100 > BET_W * BET_H * WIDE_OF_100;
  if (settled < BANDS) settled = area > area_was ? 0 : settled + 1;
  area_was = area;
  nbox = 0;
  for (int i = 0; i < n; i++) box[nbox++] = all[i];
}

static int turning;                                    /* how many of the last pictures had no single movement */
static void keep_going(void) { have = 1; npast = 0; band_have = 0; }
void between_saw(const dot *dots, bet_move drawn, unsigned came)
{
  unsigned ms = came - last_came;
  bet_move is;
  last_came = came;
  sums.seen++;
  read_strips(dots, &drawn, strip[!cur]);
  cur = !cur;
  if (!have || ms > GAP_MS || !ms) { keep_going(); return; }
  int how = movement((const u8 (*)[ROWS][STRIP])strip[!cur], (const u8 (*)[ROWS][STRIP])strip[cur], ms, &is);
  turning = how < 0 ? at_most(turning + 1, 8) : turning > 0 ? turning - 1 : 0;
  if (how < 0) {
    sums.lost++;
    keep_going(); return;                              /* movement() has already allowed for what is only hard to see, and knows how it was going */
  }
  sums.moved += (unsigned)how;
  if (how > 0) for (int i = 0; i < npast; i++) if (past[i].m.tilt != is.tilt) { past[i].m.tilt = is.tilt; if (is.tilt) past[i].m.x = 0; }      /* another view: at BET_ROW the map has moved by the same */
  for (int i = SMOOTH - 1; i > 0; i--) past[i] = past[i - 1];
  if (!how && npast) is.tilt = past[1].m.tilt;
  past[0].m = is; past[0].ms = ms;
  if (npast < SMOOTH) npast++;
  if (!band_have) { read_band(dots, band_at, band[0]); band_have = 1; band_age = 0; gone = (bet_move){ is.tilt, 0, 0 }; band_was = drawn; return; }
  if (how && gone.tilt != is.tilt) { if (gone.y16) { band_have = 0; return; } gone.tilt = is.tilt; }
  gone.x += is.x; gone.y16 += is.y16; band_age++;
  float middle = (float)(band_at * BAND * BLOCK + BAND * BLOCK / 2), down = down_at(&gone, middle) + down_at(&drawn, middle) - down_at(&band_was, middle);
  int side = gone.tilt ? 0 : gone.x + drawn.x - band_was.x, moved = down >= ENOUGH || down <= -ENOUGH || side >= ENOUGH || side <= -ENOUGH;
  if (!moved && band_age < PATIENCE) return;
  if (!how && !moved) { band_have = 0; return; }       /* it stands still just now */
  if (moved && down < BAND * BLOCK - BLOCK && down > -BAND * BLOCK + BLOCK) {
    read_band(dots, band_at, band[1]);
    look_at_band((const u8 (*)[BET_W])band[0], (const u8 (*)[BET_W])band[1], band_at, &gone, &drawn, &band_was);
    find_boxes();
  }
  else if (settled < BANDS) settled++;
  known[band_at] = moved;
  if (covered < PASSES * BANDS) covered++;
  band_have = 0; band_at = (band_at + 1) % BANDS;
}
static bet_move sum_of(unsigned *ms)
{
  bet_move m = { npast ? past[0].m.tilt : 0, 0, 0 };
  *ms = 0;
  for (int i = 0; i < npast; i++) { m.x += past[i].m.x; m.y16 += past[i].m.y16; *ms += past[i].ms; }
  if (m.x * 96 < (m.y16 < 0 ? -m.y16 : m.y16) && m.x * 96 > -(m.y16 < 0 ? -m.y16 : m.y16)) m.x = 0;      /* less than a sixth of the way down: noise, on a map that turns with the car */
  return m;
}
int between_says(void)
{
  unsigned ms;
  bet_move m = sum_of(&ms);
  if (npast < 3) return turning > 2 ? BET_TURNS : BET_STILL;
  if (between_none(m)) return BET_STILL;
  if (covered < PASSES * BANDS || settled < BANDS) return BET_LEARNS;
  if (wide) return BET_WIDE;
  if (!m.tilt) for (int i = 0; i < BANDS; i++) if (!known[i]) return BET_LEARNS;
  return BET_MOVES;
}
/* So far from one picture of the iPhone to the next that the small arrow of the car is not told from the map any more, and would be smeared (tests/speed_test.c: right at 9.2 dots, wrong at 10.4). It is so on a fast road while the iPhone sends few */
enum { FAR16 = 154 };
static int too_far(void) { unsigned ms; bet_move m = sum_of(&ms); return npast > 0 && (m.y16 > FAR16 * npast || m.y16 < -FAR16 * npast || m.x * 16 > FAR16 * npast || m.x * 16 < -FAR16 * npast); }
int between_moves(void) { int is = between_says(); sums.wide += is == BET_WIDE; return is == BET_MOVES && !too_far(); }
static int part_of(int all, unsigned age, unsigned ms) { int v = all * (int)age, half = (int)ms / 2; return v < 0 ? -((-v + half) / (int)ms) : (v + half) / (int)ms; }
static int within(int v, int most) { return v > most ? most : v < -most ? -most : v; }
bet_move between_shift(unsigned age)
{
  unsigned ms;
  bet_move m = sum_of(&ms);
  if (age > MOST_AGE) age = MOST_AGE;
  if (!ms) return (bet_move){ 0, 0, 0 };
  m.x = within(part_of(m.x, age, ms) & ~1, MOST_SHIFT);      /* to the side by even numbers only: so the part begins at an even place, and the target at the row's beginning or a multiple of 8 bytes */
  m.y16 = within(part_of(m.y16, age, ms), MOST_SHIFT * 16);
  m.y16 = (m.y16 + (m.y16 < 0 ? -8 : 8)) / 16 * 16;    /* whole dots, so that nothing is drawn again for less than one */
  if (between_none(m)) return (bet_move){ 0, 0, 0 };
  return m;
}
static int bands_of(const bet_move *m, bet_part *to)   /* a tilted map */
{
  enum { HIGH = BET_H / BET_BANDS };
  int n = 0;
  for (int i = 0; i < BET_BANDS; i++) {
    int top = i * HIGH, low = top + HIGH;
    if (!known[top / (BAND * BLOCK)] || !known[(low - 1) / (BAND * BLOCK)] || down_at(m, (float)low) < 0.75f) { to[n++] = (bet_part){ 0, top, BET_W, HIGH, 0, top, BET_W }; continue; }
    int from = near((float)top - down_at(m, (float)top)), until = near((float)low - down_at(m, (float)low));      /* what comes to these rows was so far above them */
    int even = from < 0 ? 0 : from & ~1, start = top - (from - even), h = (until - even + 3) & ~3, less = near(BET_W * wider_at(m, (float)(top + HIGH / 2)) / 4) * 4;
    if (start < 0) { start = 0; }
    if (h > BET_H - even) h = (BET_H - even) & ~3;
    if (h > BET_H - start) h = (BET_H - start) & ~3;
    if (less < 0) less = 0;
    if (h > 0) to[n++] = (bet_part){ less / 2, even, BET_W - less, h, 0, start, BET_W };      /* a row or two more than needed: the next one is drawn over them */
  }
  return n;
}
int between_parts(bet_move m, bet_part to[BET_PARTS], int *map)
{
  int n = 0, y = m.y16 / 16, left = m.x < 0 ? m.x : 0, right = m.x > 0 ? m.x : 0;
  *map = 1;
  if (between_none(m)) { to[0] = (bet_part){ 0, 0, BET_W, BET_H, 0, 0, BET_W }; return 1; }
  if (m.tilt) *map = n = bands_of(&m, to);
  else {
    int fx = -left, fy = y < 0 ? (-y + 1) & ~1 : 0, tx = fx + m.x, ty = fy + y, w = (BET_W - (fx > tx ? fx : tx)) & ~3;
    to[n++] = (bet_part){ fx, fy, w, (BET_H - (fy > ty ? fy : ty)) & ~3, tx, ty, w };
  }
  for (int i = 0; i < nbox; i++) {                     /* and as much around it as the map has carried it */
    int down = near(down_at(&m, (float)(box[i].y + box[i].h))), sl = left, sr = right;
    if (m.tilt) { int off = near(side_at(&m, (float)box[i].x, (float)(box[i].y + box[i].h))), of = near(side_at(&m, (float)(box[i].x + box[i].w), (float)(box[i].y + box[i].h))); sl = off < 0 ? off - 1 : 0; sr = of > 0 ? of + 1 : 0; }
    int l = box[i].x - MARGIN + sl, r = box[i].x + box[i].w + MARGIN + sr, u = box[i].y - MARGIN + (down < 0 ? down : 0), d = box[i].y + box[i].h + MARGIN + (down > 0 ? down : 0);
    l = l < 0 ? 0 : l & ~3; u = u < 0 ? 0 : u & ~3; r = r > BET_W ? BET_W : (r + 3) & ~3; d = d > BET_H ? BET_H : (d + 3) & ~3;
    to[n++] = (bet_part){ l, u, r - l, d - u, l, u, r - l };
  }
  return n;
}
