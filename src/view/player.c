/* player.c - see player.h.
 *
 * How long it has played is counted here: the car's CarPlay program is told the title, who it is by, and whether it plays, but not the time. So a song that was there already when this began has no time until the next one begins, and
 * a jump within a song is not noticed. */
#include "player.h"

typedef struct { u16 code; u8 w; signed char left; u8 on, no, no2, no3; u32 at; } letter;
typedef char letter_is_12[sizeof(letter) == 12 ? 1 : -1];
static const letter *letters; static const u8 *ink; static int nletters, high;
int player_letters(const void *file, u32 bytes)
{
  const u8 *p = file;
  letters = 0;
  if (bytes < 8 || p[0] != 'N' || p[1] != 'L' || p[2] != '0' || p[3] != '1') return 0;
  int n = p[4] | p[5] << 8, h = p[6] | p[7] << 8;
  if (h < 1 || h > PLAYER_H || 8 + (u32)n * sizeof(letter) > bytes) return 0;
  const letter *l = (const letter *)(const void *)(p + 8);
  u32 room = bytes - 8 - (u32)n * sizeof(letter);
  for (int i = 0; i < n; i++) if ((i && l[i].code <= l[i - 1].code) || l[i].at > room || (u32)l[i].w * (u32)h > room - l[i].at) return 0;
  letters = l; ink = p + 8 + (u32)n * sizeof(letter); nletters = n; high = h;
  return n > 0;
}
static const letter *find(u32 code)
{
  int a = 0, b = nletters - 1;
  while (a <= b) { int m = (a + b) / 2; if (letters[m].code == code) return &letters[m]; if (letters[m].code < code) a = m + 1; else b = m - 1; }
  return 0;
}
static int width(const u16 *t) { int w = 0; for (; *t; t++) { const letter *l = find(*t); w += l ? l->on : 0; } return w; }
/* Can it be read with our letters? Those of other scripts are not there, and half a title says less than none */
int player_readable(const u16 *t) { int all = 0, ours = 0; for (; *t; t++) if (*t != ' ') { all++; ours += find(*t) != 0; } return ours && ours * 10 >= all * 8; }

enum { STRIPS = 4 };                                   /* a new one is drawn into the one that was shown longest ago */
static u32 strip[STRIPS][PLAYER_W * PLAYER_H] __attribute__((aligned(16)));
static const u32 *volatile shown; static volatile u32 changes; static int next;
enum { GROUND = 0xFF101626, EDGE = 0xFF5FE0B5, WORDS = 0xFFFFFFFF, SOFT = 0xFFA9B4D6 };
static u32 blend(u32 under, u32 over, u32 a)             /* a: 0 to 255 */
{
  u32 out = 0xFF000000u;
  for (int k = 0; k < 24; k += 8) { u32 u = under >> k & 255, o = over >> k & 255; out |= ((u * (255 - a) + o * a + 127) / 255) << k; }
  return out;
}
static int put(u32 *to, int x, int end, const u16 *t, u32 colour)      /* from x on, not beyond end. Gives where the next letter would be */
{
  int top = (PLAYER_H + 1 - high) / 2 + 1;
  for (; *t; t++) {
    const letter *l = find(*t);
    if (!l) continue;
    if (x + l->on > end) break;
    const u8 *p = ink + l->at;
    for (int r = 0; r < high; r++) for (int c = 0; c < l->w; c++) {
      int px = x + l->left + c, py = top + r;
      if (p[r * l->w + c] && px >= 0 && px < PLAYER_W && py >= 0 && py < PLAYER_H) to[py * PLAYER_W + px] = blend(to[py * PLAYER_W + px], colour, p[r * l->w + c]);
    }
    x += l->on;
  }
  return x;
}
static int put_short(u32 *to, int x, int end, const u16 *t, u32 colour)      /* with dots at the end if it is too long */
{
  static const u16 DOTS[] = { 0x2026, 0 };
  if (x + width(t) <= end) return put(to, x, end, t, colour);
  int room = end - width(DOTS), w = x, n = 0;
  u16 part[SONG_ROOM];
  for (; t[n] && n < SONG_ROOM - 1; n++) { const letter *l = find(t[n]); int on = l ? l->on : 0; if (w + on > room) break; w += on; part[n] = t[n]; }
  while (n && part[n - 1] == ' ') n--;
  part[n] = 0;
  return put(to, put(to, x, end, part, colour), end, DOTS, colour);
}
static void sign(u32 *to, int plays)                   /* a triangle, or two bars */
{
  enum { X = 14, MID = PLAYER_H / 2, HALF = 8 };
  for (int r = -HALF; r <= HALF; r++) for (int c = 0; c < 2 * HALF; c++) {
    int in = plays ? c <= 2 * (HALF - (r < 0 ? -r : r)) * 7 / 8 : c < 5 || (c >= 9 && c < 14);
    if (in) to[(MID + r) * PLAYER_W + X + c] = EDGE;
  }
}

static struct { song is; int any, begun, side; u32 plays_since, ms, side_at, second; int drawn_plays; } now_on;      /* begun: we saw its beginning; ms: how long it had played when it was paused last; side: what is on show if there is room for one only */
static int same(const u16 *a, const u16 *b) { while (*a && *a == *b) a++, b++; return *a == *b; }
static u32 played(u32 now) { return now_on.ms + (now_on.is.plays ? now - now_on.plays_since : 0); }
static void draw(u32 now)
{
  enum { TEXT_X = 40, EDGE_X = 12, GAP = 14 };
  static const u16 DASH[] = { ' ', 0x2013, ' ', 0 };
  u32 *to = strip[next];
  const song *s = &now_on.is;
  int end = PLAYER_W - EDGE_X, title = player_readable(s->title), artist = player_readable(s->artist);
  for (int i = 0; i < PLAYER_W * PLAYER_H; i++) to[i] = i < 2 * PLAYER_W ? EDGE : GROUND;
  sign(to, s->plays);
  if (now_on.begun) {
    char c[16]; u16 t[16]; int n = 0;
    u32 all = played(now) / 1000;
    fmt(c, sizeof c, "%d:%02d", all / 60, all % 60);
    for (; c[n]; n++) t[n] = (u16)c[n];
    t[n] = 0;
    int w = width(t);
    put(to, end - w, end, t, SOFT);
    end -= w + GAP;
  }
  if (!title && !artist) { static const u16 MUSIC[] = { 'M', 'u', 's', 'i', 'c', 0 }; put(to, TEXT_X, end, MUSIC, WORDS); }
  else if (title && artist && TEXT_X + width(s->title) + width(DASH) + width(s->artist) <= end) put(to, put(to, put(to, TEXT_X, end, s->title, WORDS), end, DASH, SOFT), end, s->artist, SOFT);
  else if (title && (!artist || !now_on.side)) put_short(to, TEXT_X, end, s->title, WORDS);
  else put_short(to, TEXT_X, end, s->artist, SOFT);
  __sync_synchronize();
  shown = to; next = (next + 1) % STRIPS; changes++;
}
void player_song(const song *s, u32 now)
{
  enum { SIDE_MS = 5000 };
  if (!letters || !s || (!s->title[0] && !s->artist[0])) { if (shown) { shown = 0; changes++; } now_on.any = 0; return; }
  int other = !now_on.any || !same(s->title, now_on.is.title) || !same(s->artist, now_on.is.artist);
  if (other) {
    /* its name may come before who it is by: that is no other song */
    int more = now_on.any && same(s->title, now_on.is.title) && s->title[0] && !now_on.is.artist[0];
    if (!more) { now_on.begun = now_on.any; now_on.ms = SONG_LATE_MS; now_on.plays_since = now; now_on.side = 0; now_on.side_at = now; }
    int plays = now_on.is.plays;
    now_on.is = *s;
    if (more) now_on.is.plays = plays;
    now_on.any = 1;
  }
  if (s->plays != now_on.is.plays) { if (s->plays) now_on.plays_since = now; else now_on.ms = played(now); now_on.is.plays = s->plays; other = 1; }
  if (now - now_on.side_at >= SIDE_MS) { now_on.side = !now_on.side; now_on.side_at = now; other = 1; }
  u32 second = now_on.begun ? played(now) / 1000 : 0;
  if (other || second != now_on.second || !shown) { now_on.second = second; draw(now); }
}
const u32 *player_strip(void) { return shown; }
u32 player_changes(void) { return changes; }
