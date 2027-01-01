/* player.c - see player.h.
 *
 * How long it has played is counted here: the car's CarPlay program is told the title, who it is by, and whether it plays, but not the time. So a song that was there already when this began has no time until the next one begins, and
 * a jump within a song is not noticed. How long a song is, and what comes after it, is learned by listening: known.c. */
#include "player.h"
#include "known.h"
volatile int player_y = PLAYER_Y;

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

enum { STRIPS = 6 };                                   /* a new one is drawn into the one that was shown longest ago */
static u32 strip[STRIPS][PLAYER_W * PLAYER_H] __attribute__((aligned(16)));
static u32 sheet[PLAYER_W * PLAYER_H] __attribute__((aligned(16))), before[PLAYER_W * PLAYER_H] __attribute__((aligned(16)));      /* what is to be there, and what was there when the fade began */
static const u32 *volatile shown; static volatile u32 changes; static int next;
enum { GROUND = 0xFF101626, EDGE = 0xFF5FE0B5, WORDS = 0xFFFFFFFF, SOFT = 0xFFA9B4D6, DARK = 0xFF0B1220 };
/* How the line looks: the owner's colour from the page (qml/Theme.js has the same ones), on dark, on light, or the colour itself with dark words */
typedef struct { u32 edge, ground, words, soft, track; } looks_of;
static looks_of look = { EDGE, GROUND, WORDS, SOFT, 0xFF33436B }, calm_look = { EDGE, GROUND, WORDS, SOFT, 0xFF33436B }, pop_look = { DARK, EDGE, DARK, DARK, 0xFF46AC8B };
static u32 blend(u32 under, u32 over, u32 a)             /* a: 0 to 255 */
{
  u32 out = 0xFF000000u;
  for (int k = 0; k < 24; k += 8) { u32 u = under >> k & 255, o = over >> k & 255; out |= ((u * (255 - a) + o * a + 127) / 255) << k; }
  return out;
}
/* One picture of the line takes the place of another within OVER_IN_MS, in some steps. Only if player_tick() is called often enough; else at once, as it was until 0.15.0 */
enum { OVER_IN_MS = 240, STEP_MS = 30, TICKS_MS = 100 };
static struct { u32 since, step, ticked; int on, ticks; } fade;
static u32 mix_dots(u32 a, u32 b, u32 k)                    /* k of 256 of b. Two of the four bytes in one go */
{
  u32 x = a & 0xFF00FF, y = a >> 8 & 0xFF00FF;
  return ((x * (256 - k) + (b & 0xFF00FF) * k) >> 8 & 0xFF00FF) | ((y * (256 - k) + (b >> 8 & 0xFF00FF) * k) & 0xFF00FF00) | 0xFF000000;
}
static void publish(u32 k)                             /* 256: the new one alone */
{
  u32 *to = strip[next];
  if (k >= 256) memcpy(to, sheet, sizeof sheet);
  else for (int i = 0; i < PLAYER_W * PLAYER_H; i++) to[i] = before[i] == sheet[i] ? sheet[i] : mix_dots(before[i], sheet[i], k);
  __sync_synchronize();
  shown = to; next = (next + 1) % STRIPS; changes++;
}
static u32 how_far(u32 now) { u32 k = (now - fade.since) * 256 / OVER_IN_MS; return k >= 256 ? 256 : k * k * (768 - 2 * k) >> 16; }      /* begins and ends gently */
static void ready(u32 now, int softly)                 /* the sheet is drawn */
{
  int may = softly && shown && fade.ticks;
  if (may) { memcpy(before, shown, sizeof before); fade.on = 1; fade.since = fade.step = now; return; }      /* its first step comes with the next tick */
  if (fade.on && !softly) { if (now - fade.since < OVER_IN_MS) return; }      /* the time went on by a second meanwhile: the steps that are left take it with them */
  fade.on = 0; publish(256);
}
static void at_once(void) { fade.on = 0; publish(256); }
void player_tick(u32 now)
{
  fade.ticks = now - fade.ticked <= TICKS_MS; fade.ticked = now;
  if (!fade.on || now - fade.step < STEP_MS) return;
  if (!shown) { fade.on = 0; return; }
  fade.step = now;
  u32 k = how_far(now);
  publish(k);
  if (k >= 256) fade.on = 0;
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
static void sign(u32 *to, int plays, u32 colour)                   /* a triangle, or two bars */
{
  enum { X = 14, MID = PLAYER_H / 2, HALF = 8 };
  for (int r = -HALF; r <= HALF; r++) for (int c = 0; c < 2 * HALF; c++) {
    int in = plays ? c <= 2 * (HALF - (r < 0 ? -r : r)) * 7 / 8 : c < 5 || (c >= 9 && c < 14);
    if (in) to[(MID + r) * PLAYER_W + X + c] = colour;
  }
}

static struct { song is; int any, begun, side, lost, ends, in_order; u32 plays_since, ms, side_at, second, key, length, bar; } now_on;      /* begun: we saw its beginning; ms: how long it had played when it was paused last; side: what is on show if there is room for one only; in_order: it is the one that was expected, only then the next one's name is said, as with songs in any order it would be wrong; lost: its time is not that of the iPhone; ends: what comes next is on show; length: 0, not known; bar: how far, in 16ths of a dot */
static struct { int bar, next, rate; const char *note; int rate_drawn; const char *note_drawn; int redraw, brief; u32 woke; char info[64], info_drawn[64]; } wants = { 0, 0, -1, 0, -1, 0, 0, 0, 0, "", "" };      /* brief: the song is there only when something changes; woke: when that was */
static int same(const u16 *a, const u16 *b) { while (*a && *a == *b) a++, b++; return *a == *b; }
static u32 played(u32 now) { return now_on.ms + (now_on.is.plays ? now - now_on.plays_since : 0); }
static struct { call_is is; u32 since; int seen_begin; } call;      /* since: it has been answered; seen_begin: we saw it ring, so that is known */
static int pops; static u32 pop_from; static int popping;
enum { POP_MS = 4500, CALLS = 0xFF39D98A };
void player_pops(int on) { pops = on; }
static int put_time(u32 *to, int end, u32 ms, u32 colour)      /* at the right. Gives where what is before it has to end */
{
  enum { GAP = 14 };
  char c[16]; u16 t[16]; int n = 0;
  u32 all = ms / 1000;
  if (all >= 3600) fmt(c, sizeof c, "%d:%02d:%02d", all / 3600, all / 60 % 60, all % 60); else fmt(c, sizeof c, "%d:%02d", all / 60, all % 60);
  for (; c[n]; n++) t[n] = (u16)c[n];
  t[n] = 0;
  int w = width(t);
  put(to, end - w, end, t, colour);
  return end - w - GAP;
}
static int put_plain(u32 *to, int end, const char *s, u32 colour)      /* the same for a word */
{
  enum { GAP = 14 };
  u16 t[24]; int n = 0;
  for (; s[n] && n < 23; n++) t[n] = (u16)s[n];
  t[n] = 0;
  int w = width(t);
  put(to, end - w, end, t, colour);
  return end - w - GAP;
}
static void draw_call(u32 now)                         /* one that rings stands out: dark on green. One that goes on is as the song is */
{
  enum { TEXT_X = 40, EDGE_X = 12, MID = PLAYER_H / 2 };
  static const u16 NOBODY[] = { 'P', 'h', 'o', 'n', 'e', ' ', 'c', 'a', 'l', 'l', 0 };
  static const u16 HANDSET[16] = { 0x3000, 0x7800, 0xF800, 0xF800, 0xF000, 0x7000, 0x7000, 0x3800, 0x3C00, 0x1E0C, 0x0F1E, 0x07FF, 0x03FF, 0x01FE, 0x007C, 0x0000 };
  u32 *to = sheet;
  int rings = call.is.state == CALL_COMES, end = PLAYER_W - EDGE_X;
  u32 words = rings ? DARK : WORDS, soft = rings ? DARK : SOFT;
  for (int i = 0; i < PLAYER_W * PLAYER_H; i++) to[i] = rings || i < 2 * PLAYER_W ? CALLS : GROUND;
  for (int r = 0; r < 16; r++) for (int c = 0; c < 16; c++) if (HANDSET[r] >> (15 - c) & 1) to[(MID - 7 + r) * PLAYER_W + 14 + c] = rings ? DARK : CALLS;
  if (call.is.state == CALL_ON && call.seen_begin) end = put_time(to, end, now - call.since, soft);
  else end = put_plain(to, end, rings ? "Incoming" : call.is.state == CALL_GOES_OUT ? "Calling" : call.is.state == CALL_WAITS ? "On hold" : "On a call", soft);
  put_short(to, TEXT_X, end, player_readable(call.is.name) ? call.is.name : NOBODY, words);
  at_once();
}
/* How far the song is: the line at the top of it, which moves by parts of a dot, as one a second would be seen as steps */
enum { BAR_H = 3, SMALLER = 16 };
static u32 bar_at(u32 now)
{
  u32 at = played(now);
  if (!wants.bar || !now_on.length || now_on.lost || !now_on.begun) return 0;
  if (at > now_on.length) at = now_on.length;
  return 1 + (at / 16) * (PLAYER_W * SMALLER) / (now_on.length / 16);      /* an hour, the most that is learned, just has room in 32 bits */
}
static void draw_bar(u32 *to, u32 at)
{
  u32 fill = look.edge, under = look.track;
  if (!at) return;
  int whole = (int)(at - 1) / SMALLER;
  for (int y = 0; y < BAR_H; y++) for (int x = 0; x < PLAYER_W; x++) to[y * PLAYER_W + x] = x < whole ? fill : x == whole ? mix_dots(under, fill, (at - 1) % SMALLER * 256 / SMALLER) : under;
}
/* The map's pictures a second, as a half ring that fills up to 60. Whole numbers only: a direction for each 5 of them, 1024 long */
static int put_rate(u32 *to, int end, int rate, u32 colour)
{
  enum { R = 14, IN = 9, MID_Y = PLAYER_H / 2 + 7, PER = 3, GAP = 14, MOST = 60, STEP = 5 };
  static const short COS[] = { 1024, 989, 887, 724, 512, 265, 0, -265, -512, -724, -887, -989, -1024 }, SIN[] = { 0, 265, 512, 724, 887, 989, 1024, 989, 887, 724, 512, 265, 0 };
  int is = rate < 0 ? 0 : rate > MOST ? MOST : rate, k = is / STEP, part = is % STEP;
  int c = COS[k], s = SIN[k];
  if (part) { c += (COS[k + 1] - c) * part / STEP; s += (SIN[k + 1] - s) * part / STEP; }
  char t[8]; fmt(t, sizeof t, "%d", rate < 0 ? 0 : rate);
  end = put_plain(to, end, t, colour) + GAP - 6;
  int mid = end - R;
  u32 lit = look.edge == DARK ? DARK : rate >= 45 ? CALLS : rate >= 25 ? look.edge : 0xFFF2B84B;
  for (int y = -R; y <= 0; y++) for (int x = -R; x < R; x++) {
    int in = 0, on = 0;
    for (int q = 0; q < PER * PER; q++) {
      int px = (x * PER + q % PER) * 2 + 1, py = -((y * PER + q / PER) * 2 + 1), d = px * px + py * py;      /* in sixths of a dot, up is more */
      if (py < 0 || d > 4 * PER * PER * R * R || d < 4 * PER * PER * IN * IN) continue;
      in++; on += is && px * s + py * c <= 0;       /* from the left end on, up to its direction */
    }
    if (in) { u32 *at = &to[(MID_Y + y) * PLAYER_W + mid + x]; *at = blend(*at, blend(look.track, lit, (u32)on * 255 / (u32)in), (u32)in * 255 / (PER * PER)); }
  }
  return end - 2 * R - GAP;
}
static void put_words(u32 *to, int x, int end, const char *s, u32 colour) { u16 t[SONG_ROOM]; int n = 0; for (; s[n] && n < SONG_ROOM - 1; n++) t[n] = (u8)s[n]; t[n] = 0; put_short(to, x, end, t, colour); }
static void draw_other(u32 now, int softly)            /* no song, or something that is more important than it for a moment */
{
  enum { EDGE_X = 16 };
  int end = PLAYER_W - EDGE_X;
  static const looks_of STANDS_OUT = { DARK, 0xFFFFB02E, DARK, DARK, 0xFFB87A10 };
  int warns = wants.note && wants.note[0] == '!';
  look = warns ? STANDS_OUT : calm_look;
  for (int i = 0; i < PLAYER_W * PLAYER_H; i++) sheet[i] = i < 2 * PLAYER_W ? look.edge : look.ground;
  if (wants.note) put_words(sheet, EDGE_X, end, wants.note + warns, look.words);
  else { if (wants.rate >= 0) end = put_rate(sheet, end, wants.rate, look.soft); put_words(sheet, EDGE_X, end, wants.info[0] ? wants.info : "Driver map speed", wants.info[0] ? look.words : look.soft); }
  wants.note_drawn = wants.note; wants.rate_drawn = wants.rate; memcpy(wants.info_drawn, wants.info, sizeof wants.info);
  ready(now, softly);
}
static void draw(u32 now, int softly)
{
  if (call.is.state) { draw_call(now); return; }
  if (wants.note) { draw_other(now, softly); return; }
  wants.note_drawn = 0; wants.rate_drawn = wants.rate;
  look = popping ? pop_look : calm_look;
  enum { TEXT_X = 40, EDGE_X = 12 };
  static const u16 DASH[] = { ' ', 0x2013, ' ', 0 };
  u32 *to = sheet;
  const song *s = &now_on.is;
  int end = PLAYER_W - EDGE_X, title = player_readable(s->title), artist = player_readable(s->artist);
  for (int i = 0; i < PLAYER_W * PLAYER_H; i++) to[i] = i < 2 * PLAYER_W ? look.edge : look.ground;
  u32 words = look.words, soft = look.soft;
  now_on.bar = bar_at(now);
  draw_bar(to, now_on.bar);
  sign(to, s->plays, look.edge);
  if (wants.rate >= 0 && !popping) end = put_rate(to, end, wants.rate, soft);
  if (now_on.ends) {
    static const u16 NEXT[] = { 'U', 'p', ' ', 'n', 'e', 'x', 't', ' ', ' ', 0 };
    const u16 *is = now_on.in_order >= known_least(now_on.key) ? known_next(now_on.key) : 0;
    u32 at = played(now);
    end = put_time(to, end, at < now_on.length ? now_on.length - at + 999 : 0, soft);
    if (is && player_readable(is)) put_short(to, put(to, TEXT_X, end, NEXT, look.edge), end, is, words); else put_words(to, TEXT_X, end, "Next song in", words);
    ready(now, softly);
    return;
  }
  if (now_on.begun) end = put_time(to, end, played(now), soft);
  if (!title && !artist) { static const u16 MUSIC[] = { 'M', 'u', 's', 'i', 'c', 0 }; put(to, TEXT_X, end, MUSIC, words); }
  else if (title && artist && TEXT_X + width(s->title) + width(DASH) + width(s->artist) <= end) put(to, put(to, put(to, TEXT_X, end, s->title, words), end, DASH, soft), end, s->artist, soft);
  else if (title && (!artist || !now_on.side)) put_short(to, TEXT_X, end, s->title, words);
  else put_short(to, TEXT_X, end, s->artist, soft);
  ready(now, softly);
}
void player_looks(int colour, int style)
{
  static const u32 COLOURS[] = { EDGE, 0xFF7BE27A, 0xFFA99BF5, 0xFF6FCDF2, 0xFFFFB454, 0xFFFF8FA3, 0xFFE8D36A, 0xFFDCE4F2 }, DEEP[] = { 0xFF0E8F68, 0xFF2C8A2B, 0xFF6353C4, 0xFF1779A3, 0xFFB06A08, 0xFFC4405A, 0xFF8A7610, 0xFF4A5878 };
  static int was = -1;
  int n = colour < 0 || colour >= (int)(sizeof COLOURS / sizeof *COLOURS) ? 0 : colour, is = n * 4 + style;
  if (is == was) return;
  was = is;
  u32 c = COLOURS[n];
  looks_of dark = { c, GROUND, WORDS, SOFT, 0xFF33436B }, full = { DARK, c, DARK, DARK, mix_dots(c, DARK, 72) }, light = { DEEP[n], 0xFFF2F5FA, DARK, 0xFF47556F, 0xFFC6D0E2 };
  looks_of night = { mix_dots(c, DARK, 128), 0xFF080B12, 0xFF9AA3BC, 0xFF5E6884, 0xFF1C2438 };
  calm_look = style == LINE_NIGHT ? night : style == LINE_LIGHT ? light : style == LINE_FULL ? full : dark;
  pop_look = style == LINE_NIGHT ? dark : style == LINE_FULL ? dark : full;
  wants.redraw = 1;
}
void player_brief(int on) { wants.brief = on; }
static void nothing(void) { if (shown) { shown = 0; fade.on = 0; changes++; } }
void player_shows(int bar, int next, int rate) { wants.bar = bar; wants.next = next; wants.rate = rate; }
void player_info(const char *text) { int i = 0; for (; text && text[i] && i < 63; i++) wants.info[i] = text[i]; for (; i < 64; i++) wants.info[i] = 0; }
void player_note(const char *text) { wants.note = text; }
void player_song(const song *s, u32 now)
{
  enum { SIDE_MS = 5000, ENDS_MS = 10000, OVER_MS = 4000, BRIEF_MS = 10000 };      /* so long before its end what comes next is on show; so much longer than it should be, and what was learned is wrong */
  if (!letters || !s || (!s->title[0] && !s->artist[0])) {
    now_on.any = popping = 0;
    if (call.is.state) return;
    if (!letters || (!wants.note && wants.rate < 0 && !wants.info[0])) nothing();
    else if (!shown || wants.redraw || wants.note != wants.note_drawn || wants.rate != wants.rate_drawn || memcmp(wants.info, wants.info_drawn, sizeof wants.info) || now_on.second != ~0u) { now_on.second = ~0u; wants.redraw = 0; draw_other(now, wants.note != wants.note_drawn); }
    return;
  }
  int softly = now_on.any, other = !now_on.any || !same(s->title, now_on.is.title) || !same(s->artist, now_on.is.artist);
  if (other) {
    /* its name may come before who it is by: that is no other song */
    int more = now_on.any && same(s->title, now_on.is.title) && s->title[0] && !now_on.is.artist[0];
    if (!more) {
      u32 key = known_key(s->title, s->artist);
      now_on.in_order = !(now_on.any && now_on.begun && !now_on.lost && now_on.key && known_ended(now_on.key, played(now) - SONG_LATE_MS, s->title, key)) ? 0 : now_on.in_order + 1;      /* the car hears of both equally late */
      now_on.key = key; now_on.length = known_length(key); now_on.lost = now_on.ends = 0;
    }
    if (!more) { popping = pops && now_on.any; pop_from = now; now_on.begun = now_on.any; now_on.ms = SONG_LATE_MS; now_on.plays_since = now; now_on.side = 0; now_on.side_at = now; }
    int plays = now_on.is.plays;
    now_on.is = *s;
    if (more) { now_on.is.plays = plays; now_on.key = known_key(s->title, s->artist); now_on.length = known_length(now_on.key); }
    now_on.any = 1;
  }
  if (s->plays != now_on.is.plays) { if (s->plays) now_on.plays_since = now; else now_on.ms = played(now); now_on.is.plays = s->plays; other = 1; }
  if (s->wound) now_on.lost = 1;
  { u32 at = played(now);
    if (now_on.length && at > now_on.length + OVER_MS) now_on.lost = 1;      /* the same song once more, or somebody went back */
    int ends = wants.next && now_on.begun && !now_on.lost && now_on.length && now_on.is.plays && at + ENDS_MS >= now_on.length && at <= now_on.length + OVER_MS;
    if (ends != now_on.ends) { now_on.ends = ends; other = 1; now_on.side_at = now; } }
  if (wants.redraw) { wants.redraw = 0; other = 1; softly = 1; }
  if (other || !wants.brief || now_on.ends || wants.note) wants.woke = now;
  if (now - now_on.side_at >= SIDE_MS) { now_on.side = !now_on.side; now_on.side_at = now; other = 1; }
  if (popping && now - pop_from >= POP_MS) { popping = 0; now_on.side_at = now; other = 1; }
  if (call.is.state) return;                           /* it has the place; the song is drawn again after it */
  if (wants.brief && now - wants.woke >= BRIEF_MS) { nothing(); now_on.second = ~0u; return; }
  u32 second = now_on.begun ? played(now) / 1000 : 0;
  if (other || second != now_on.second || !shown) { int alone = !other && shown; now_on.second = second; draw(now, !alone && softly); return; }
  if (wants.note != wants.note_drawn) { draw(now, 1); return; }
  if (wants.note) return;
  if (wants.rate != wants.rate_drawn) { draw(now, 0); return; }
  u32 bar = bar_at(now);
  if (bar != now_on.bar) { now_on.bar = bar; if (bar) { draw_bar(sheet, bar); if (!fade.on) publish(256); } else draw(now, 0); }      /* only the line at the top is new */
}
void player_call(const call_is *c, u32 now)
{
  static u32 second;
  int was = call.is.state, is = c && letters ? c->state : CALL_NONE;
  if (!is) {
    if (!was) return;
    call.is.state = CALL_NONE; call.seen_begin = 0; popping = 0;
    if (now_on.any || wants.note || wants.rate >= 0 || wants.info[0]) { if (now_on.any) draw(now, 0); else draw_other(now, 0); } else nothing();
    return;
  }
  int other = is != was || !same(c->name, call.is.name);
  if (is == CALL_COMES || is == CALL_GOES_OUT) call.seen_begin = 1;
  if (is == CALL_ON && (was == CALL_COMES || was == CALL_GOES_OUT)) call.since = now;
  call.is = *c;
  u32 s = is == CALL_ON && call.seen_begin ? (now - call.since) / 1000 : 0;
  if (other || s != second || !shown) { second = s; draw_call(now); }
}
const u32 *player_strip(void) { return shown; }
u32 player_changes(void) { return changes; }
