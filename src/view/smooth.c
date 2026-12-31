/* smooth.c - what is done with the iPhone's map between the decoder and the display:
 *
 *   a small one is made larger. An iPhone draws streets and letters for a certain number of dots, whatever it is told about the size in millimetres (seen by DiPlay in a BYD). So a picture with three quarters
 *   of the dots each way, stretched, has larger streets and letters, and there is a little more than half as much to decode;
 *   from a light map to a dark one, and back, it goes softly: the last picture becomes the new one within FADE_MS. Android Auto+ does it for its map, through black. */
#include "smooth.h"

enum { EIGHTH_W = GAUGE_W / 8, EIGHTH_H = GAUGE_H / 8, FEWEST = 5, MOST = 9, LARGE = 6, DOTS = GAUGE_W * GAUGE_H, ALL = DOTS * 3 / 2 };
enum { EACH_W = 16, EACH_H = 16 };                     /* one dot of so many each way is looked at */

static u8 *room;                                       /* the picture as it is to be; the one before the change; what is between them */
static u32 fade_since;                                 /* 0: no change goes on */
static int all_values;

static soft_picture planes(u8 *at) { return (soft_picture){ at, at + DOTS, at + DOTS + DOTS / 4, GAUGE_W, GAUGE_W / 2, GAUGE_W, GAUGE_H, all_values }; }
static u8 *goal(void) { return room; }
static u8 *before(void) { return room + ALL; }
static u8 *between(void) { return room + 2 * ALL; }

int smooth_open(void) { return room || (room = ihu_alloc(3 * ALL)); }
int smooth_takes(int w, int h) { int n = w / EIGHTH_W; return n >= FEWEST && n <= MOST && w == n * EIGHTH_W && h == n * EIGHTH_H; }
int smooth_fades(void) { return fade_since != 0; }
void smooth_stop(void) { fade_since = 0; }

static void enlarge(u8 *to, int to_row, const u8 *from, int row, int w, int h)
{
  for (int r = 0; r < h * 4 / 3; r++) {
    const u8 *a = from + r * 3 / 4 * row;
    larger_row(to + r * to_row, a, r * 3 / 4 + 1 < h ? a + row : a, r * 3 % 4, w);
  }
}
/* Any other size, smaller or larger: between two dots, and two rows. Without larger_row()'s own instructions, as only sizes that few choose come here, and only while the processor draws */
static void any_size(u8 *to, int to_row, const u8 *from, int row, int w, int h)
{
  enum { ONE = 256 };
  static struct { u16 at; u8 part; } col[GAUGE_W];
  const int eighths = w * 8 / to_row, to_h = h * 8 / eighths;
  for (int x = 0; x < to_row; x++) { int f = x * eighths * (ONE / 8); col[x].at = (u16)(f / ONE); col[x].part = (u8)(f % ONE); }
  for (int r = 0; r < to_h; r++, to += to_row) {
    int f = r * eighths * (ONE / 8), y = f / ONE, down = f % ONE;
    const u8 *a = from + y * row, *b = y + 1 < h ? a + row : a;
    for (int x = 0; x < to_row; x++) {
      int i = col[x].at, k = i + 1 < w ? i + 1 : i, part = col[x].part;
      int up = a[i] * (ONE - part) + a[k] * part, low = b[i] * (ONE - part) + b[k] * part;
      to[x] = (u8)((up * (ONE - down) + low * down + ONE * ONE / 2) / (ONE * ONE));
    }
  }
}
static void copy(u8 *to, int to_row, const u8 *from, int row, int w, int h) { for (int r = 0; r < h; r++) copy_fast(to + r * to_row, from + r * row, (size_t)w); }
static void to_goal(const soft_picture *p)
{
  void (*const way)(u8 *, int, const u8 *, int, int, int) = p->w == GAUGE_W ? copy : p->w == LARGE * EIGHTH_W ? enlarge : any_size;
  way(goal(), GAUGE_W, p->y, p->row, p->w, p->h);
  way(goal() + DOTS, GAUGE_W / 2, p->u, p->uv_row, p->w / 2, p->h / 2);
  way(goal() + DOTS + DOTS / 4, GAUGE_W / 2, p->v, p->uv_row, p->w / 2, p->h / 2);
}
static int light(const u8 *y, int row)                 /* of the whole picture, 0 to 255 */
{
  int sum = 0;
  for (int r = EACH_H / 2; r < GAUGE_H; r += EACH_H) for (int x = EACH_W / 2; x < GAUGE_W; x += EACH_W) sum += y[r * row + x];
  return sum / (GAUGE_W / EACH_W * (GAUGE_H / EACH_H));
}
int smooth_next(u32 t, soft_picture *out)
{
  if (!fade_since) return 0;
  u32 gone = t - fade_since;
  *out = planes(goal());
  if ((int)gone >= FADE_MS) { fade_since = 0; return 1; }
  mix(between(), before(), goal(), (int)gone > 0 ? (int)gone * MIX_ALL / FADE_MS : 0, ALL);
  *out = planes(between());
  return 1;
}
void smooth_put(const soft_picture *p, int may_fade, u32 t, soft_picture *out)
{
  int is_small = p->w != GAUGE_W;
  const u8 *last = dim_live_last();
  all_values = p->all_values;
  *out = *p;
  if (is_small) { to_goal(p); *out = planes(goal()); }
  if (!may_fade || !last) fade_since = 0;
  else if (!fade_since) {
    int was = light(last, GAUGE_W), now = light(out->y, out->row);
    if (now - was >= FADE_FROM || was - now >= FADE_FROM) {
      LOG("[gauge] the map changes from %d to %d of 255 in brightness: softly", was, now);
      copy_fast(before(), last, ALL);
      fade_since = t | 1;
    }
  }
  if (!fade_since) return;
  if (!is_small) to_goal(p);
  smooth_next(t, out);
}
