/* display30.c - the driver display of an IHU 3.0: the iPhone's map in the place of the car's own. display.c does it on a 3.2, whose chip is another one.
 *
 * The chip is not touched here. The unit's display driver, DTD1:, reads and writes a register for whoever gives it the register's number, as the unit's
 * own GraphicsLib.dll has it do. One of its two outputs has the middle screen, the other one layer of 640 x 480 with two pictures, four bytes a dot: the car's map
 * between the gauges. As on a 3.2, the car goes on drawing there, and that layer's two addresses are led to pictures of our own. Nothing else is written.
 *
 * That it is so, all the numbers, and that a picture led there is seen, are from mazzarin's Stormbreaker 0.1.16 (view/dim.c, GPL 2), who had it in one car
 * with an IHU 3.0. We have no such car: this file has run in the emulator only.
 *
 * That memory is slow, and it takes most of the time (Salru13's measurements for Android Auto+ in an S90). So only rows that are new are written.
 * Behind each of our pictures is noted where the layer was led to before: for a start after one that was ended by force. */
#include "internal.h"

enum { READ_REGISTER = (int)0x8000000C, WRITE_REGISTERS = (int)0x80000008, IS_VERSION = 0x12090003 };
#define VERSION L"11.37"                               /* the numbers below are this one's. Another driver is asked for nothing more */
enum { RULE = 0x272, ORDER_A, ORDER_B };               /* bit 0 of RULE: the two orders count. Four bits for each place: a layer's number, or 0 */
enum { LAYERS = 8, LAYER_1 = 0x197, NEXT_LAYER = 22 };
enum { MODE, ROW, ALPHA, WIDE, HIGH, AT_X, AT_Y, PICTURE_1, PICTURE_2, PICTURE_3, FROM_X, FROM_Y, PARTS };
enum { KIND_BITS = 0x33, PLAIN = 1, SECOND_ONE = 0x80 };      /* of MODE. SECOND_ONE: which of its pictures the car shows; it changes that whenever its map moves */
enum { W = 640, H = 480, TOP = H / 12, BYTES = W * H * 4, PAGE = 4096, ROOM = BYTES + PAGE, MIDDLE_W = 768, MIDDLE_H = 1024 };      /* above TOP the display has a line of text of its own */
enum { MOST_ROWS = H - TOP, PAIRS = MOST_ROWS / 2, NOTE = 0x4E4F5445, AGAIN_MOST = 5, SPAN_MS = 60000, LOOK_MS = 50, TAKEN_MS = 100 };

static HANDLE driver = INVALID_HANDLE_VALUE;
static BOOL (*control)(HANDLE, DWORD, const void *, DWORD, void *, DWORD, DWORD *, void *);
static struct {
  int layer, spare, next, lost, hidden;                /* spare: whose memory it is, -1: `piece`; next: the picture that nobody sees; lost: how often the car took its layer back within SPAN_MS */
  volatile int led;
  u32 was[2], at[2], shape[3], lost_at, looked_at;
  u8 *va[2], *kept[2];
  piece piece;
  u8 due[2][PAIRS];                                    /* two rows of the map share their colours: which of them are new since this picture was drawn */
} o;
static u8 *last;                                       /* the map's last picture: its rows, and the colours behind them */

static int call(u32 what, const void *in, u32 n, void *out, u32 out_n) { DWORD got = 0; return control(driver, what, in, n, out, out_n, out ? &got : 0, 0); }
static int get(u32 number, u32 *v)
{
  *v = 0;
  if (call((u32)READ_REGISTER, &number, 4, v, 4)) return 1;
  LOGE("[screen] the display driver does not read %x, error %u", number, GetLastError());
  return 0;
}
static u32 number_of(int layer, int part) { return (u32)(LAYER_1 + layer * NEXT_LAYER + part); }
static int where(u32 at[2]) { return get(number_of(o.layer, PICTURE_1), &at[0]) && get(number_of(o.layer, PICTURE_2), &at[1]); }
static int lead(u32 first, u32 second)                 /* the only place where the display is told something. Both at once */
{
  struct { u32 n; struct { u32 number, v, bits; } one[2]; } say = { 2, { { number_of(o.layer, PICTURE_1), first, ~0u }, { number_of(o.layer, PICTURE_2), second, ~0u } } };
  u32 answer[4] = { 0 };
  return call((u32)WRITE_REGISTERS, &say, sizeof say, answer, sizeof answer);
}
static int ours(u32 at) { return at == o.at[0] || at == o.at[1]; }
static int has(u32 order, int layer) { for (int i = 0; i < LAYERS; i++) if ((int)(order >> (i * 4) & 15) == layer + 1) return 1; return 0; }
void display30_crashed(void) { if (o.led && lead(o.was[0], o.was[1])) o.led = 0; }

static int driver_open(void)
{
  static const wchar_t version[] = VERSION;
  if (!control) control = dll_function(dll_load("coredll.dll"), "DeviceIoControl");
  if (!control) return 0;
  driver = CreateFileW(L"DTD1:", GENERIC_READ | GENERIC_WRITE, 0, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (driver == INVALID_HANDLE_VALUE) { LOGE("[screen] the display driver cannot be opened, error %u", GetLastError()); return 0; }
  if (call(IS_VERSION, version, sizeof version, 0, 0)) return 1;
  LOGE("[screen] the display driver is not of version %S: it is asked for nothing more", version);
  return 0;
}

/* ---- which layer ---- */
typedef struct { u32 rule, a, b, layer[LAYERS][PARTS]; } setup;
static int read_all(setup *s)
{
  int ok = get(RULE, &s->rule) && get(ORDER_A, &s->a) && get(ORDER_B, &s->b);
  for (int i = 0; i < LAYERS * PARTS && ok; i++) ok = get(number_of(i / PARTS, i % PARTS), &s->layer[i / PARTS][i % PARTS]);
  return ok;
}
static int of_size(const u32 *l, u32 w, u32 h) { return l[WIDE] == w && l[HIGH] == h && l[ROW] == w && !l[FROM_X] && !l[FROM_Y] && (l[MODE] & KIND_BITS) == PLAIN; }
static int two_pictures(const u32 *l)
{
  u32 a = l[PICTURE_1], b = l[PICTURE_2];
  return a && b && !(a % PAGE) && !(b % PAGE) && (a < b ? b - a : a - b) == l[WIDE] * l[HIGH] * 4;
}
static int has_middle(const setup *s, u32 order) { for (int n = 0; n < LAYERS; n++) if (has(order, n) && s->layer[n][WIDE] == MIDDLE_W && s->layer[n][HIGH] == MIDDLE_H) return 1; return 0; }
static int find_map(const setup *s)                    /* the output without the middle screen shows one layer, of the size and kind that was seen in a car. Anything else is left alone */
{
  int in_a = has_middle(s, s->a), found = -1;
  if (!(s->rule & 1) || in_a == has_middle(s, s->b)) return -1;
  for (int n = 0; n < LAYERS; n++) {
    if (!has(in_a ? s->b : s->a, n)) continue;
    if (found >= 0 || has(in_a ? s->a : s->b, n) || !of_size(s->layer[n], W, H)) return -1;
    found = n;
  }
  return found;
}

/* ---- memory for our two pictures ---- */
static void note(void) { for (int i = 0; i < 2; i++) { u32 *n = (u32 *)(void *)(o.va[i] + BYTES); n[1] = o.was[0]; n[2] = o.was[1]; n[3] = o.was[0] ^ o.was[1]; n[0] = NOTE; } }
/* That memory is another layer's of the car's, which may have drawn there again by now. What is there is compared with what we have drawn: only that is taken away, and what the car has drawn stays.
 * A row that is due holds an older picture of the map, which nobody has any more: it goes the way of the others. By mazzarin's Stormbreaker 0.2.0, which keeps a copy of each picture for that */
static void put_back(int n)
{
  static u32 mine[W] __attribute__((aligned(64))), there[W] __attribute__((aligned(64)));
  u8 *va = o.va[n], *was = o.kept[n];
  int theirs = 0;
  for (int unknown = 0; unknown < 2; unknown++) {
    for (int k = 0; k < H && !(unknown && theirs); k++) {
      int m = k - TOP, r = m / 2;
      if ((m >= 0 && o.due[n][r]) != unknown) continue;
      if (!unknown) {
        if (m >= 0) row_colours(mine, last + m * W, last + W * MOST_ROWS + r * W, W); else for (int x = 0; x < W; x++) mine[x] = 0xFF000000u;
        copy_large((u8 *)there, va + k * W * 4, W * 4);
        if (memcmp(there, mine, W * 4)) { theirs = 1; continue; }
      }
      copy_large(va + k * W * 4, was + k * W * 4, W * 4);
    }
  }
  if (*(volatile u32 *)(void *)(va + BYTES) == NOTE) memcpy(va + BYTES, was + BYTES, 4 * sizeof(u32));
  if (theirs) LOG("[screen] the car has drawn in the memory of layer %d again: that stays", o.spare + 1);
}
static void memory_back(void)
{
  for (int i = 0; i < 2; i++) {
    if (o.kept[i]) { if (o.va[i]) put_back(i); ihu_free(o.kept[i]); }
    if (o.va[i] && o.spare >= 0) memory_unmap(o.va[i]);
    o.kept[i] = o.va[i] = 0;
  }
  piece_end(&o.piece);
}
static int memory_get(const setup *s)                  /* the pictures of a layer as large as the middle screen that is on neither output, as it was in that car; else a piece from the unit's library */
{
  for (int n = LAYERS - 1; n >= 0; n--) {
    if (!of_size(s->layer[n], MIDDLE_W, MIDDLE_H) || !two_pictures(s->layer[n]) || has(s->a, n) || has(s->b, n)) continue;
    int ok = 1;
    o.spare = n;
    for (int i = 0; i < 2; i++) {
      o.at[i] = s->layer[n][PICTURE_1 + i];
      if (!(o.kept[i] = ihu_alloc(ROOM)) || !(o.va[i] = memory_map(o.at[i], ROOM))) { if (o.kept[i]) { ihu_free(o.kept[i]); o.kept[i] = 0; } ok = 0; break; }
      copy_large(o.kept[i], o.va[i], ROOM);
    }
    if (ok) return 1;
    memory_back();
  }
  o.spare = -1;
  if (!piece_make_any(&o.piece, W * 4, (2 * ROOM + W * 4 - 1) / (W * 4))) return 0;
  for (int i = 0; i < 2; i++) { o.at[i] = o.piece.at + (u32)i * ROOM; o.va[i] = o.piece.va + i * ROOM; }
  return 1;
}
static int memory_works(void)                          /* black, and does it keep what is written to it? */
{
  static u32 black[W] __attribute__((aligned(64)));
  u32 wrong = 0;
  for (int x = 0; x < W; x++) black[x] = 0xFF000000u;
  for (int i = 0; i < 2; i++) {
    for (int r = 0; r < H; r++) copy_large(o.va[i] + r * W * 4, (const u8 *)black, W * 4);
    for (u32 k = 0; k < W * H; k += 97) wrong += ((volatile u32 *)(void *)o.va[i])[k] != 0xFF000000u;
  }
  if (wrong) LOGE("[screen] that memory does not keep what is written to it: %u dots are wrong", wrong);
  return !wrong;
}
static int led_before(const u32 *l)                    /* by a start that was ended by force: given back */
{
  u32 at = l[PICTURE_1], n[4];
  if (!at || at % PAGE || at != l[PICTURE_2]) return 0;
  u8 *va = memory_map(at, ROOM);
  if (!va) return 0;
  memcpy(n, va + BYTES, sizeof n);
  int is = n[0] == NOTE && n[3] == (n[1] ^ n[2]) && n[1] != n[2] && n[1] && n[2] && !(n[1] % PAGE) && !(n[2] % PAGE);
  if (is) {
    LOG("[screen] the last start was ended while the layer was led aside: given back to %x, %x", n[1], n[2]);
    is = lead(n[1], n[2]);
    if (is) { Sleep(40); memset(va + BYTES, 0, sizeof n); }
  }
  memory_unmap(va);
  return is;
}

static int begin(void)
{
  static setup s;
  static int told;                                     /* map.c tries again every ten seconds */
  memset(&o, 0, sizeof o);
  if (!driver_open() || !read_all(&s)) return 0;
  LOG("[screen] orders %x and %x, rule %x", s.a, s.b, s.rule);
  for (int n = 0; n < LAYERS && told < 3; n++) {
    const u32 *l = s.layer[n];
    LOG("[screen]   layer %d: %u x %u at %u,%u from %u,%u, row %u, mode %x, alpha %x, pictures at %x %x %x", n + 1, l[WIDE], l[HIGH], l[AT_X], l[AT_Y], l[FROM_X], l[FROM_Y], l[ROW], l[MODE], l[ALPHA], l[PICTURE_1], l[PICTURE_2], l[PICTURE_3]);
  }
  told++;
  o.layer = find_map(&s);
  if (o.layer >= 0 && led_before(s.layer[o.layer]) && !read_all(&s)) return 0;
  if (o.layer < 0 || !two_pictures(s.layer[o.layer])) { LOG("[screen] the car's own map is not there"); return 0; }
  const u32 *l = s.layer[o.layer];
  o.was[0] = l[PICTURE_1]; o.was[1] = l[PICTURE_2]; o.shape[0] = l[MODE] & ~(u32)SECOND_ONE;
  if (!last && !(last = ihu_alloc(W * MOST_ROWS * 3 / 2))) return 0;
  if (!memory_get(&s)) { LOGE("[screen] no memory for the map"); return 0; }
  memset(o.due, 1, sizeof o.due);
  note();
  if (!memory_works()) return 0;
  LOG("[screen] the car's map is layer %d, at %x and %x; ours is at %x and %x (%s %d)", o.layer + 1, o.was[0], o.was[1], o.at[0], o.at[1], o.spare >= 0 ? "layer" : "memory of our own", o.spare + 1);
  return 1;
}
static void end(void)
{
  if (o.led) {                                         /* what the car has set itself meanwhile stays */
    u32 at[2] = { o.at[0], o.at[0] };
    int back = 0;
    for (int i = 0; i < 10 && !back; i++, Sleep(20)) {
      if (!where(at)) continue;
      for (int k = 0; k < 2; k++) if (!ours(at[k])) o.was[k] = at[k];
      back = !ours(at[0]) && !ours(at[1]);
      if (!back) lead(o.was[0], o.was[1]);
    }
    if (!back) { LOGE("[screen] the layer cannot be led back"); goto keep; }      /* our pictures stay where they are, with the note */
    o.led = 0;
    Sleep(40);                                         /* until the display has let go of the last one */
  }
  memory_back();
keep:
  if (driver != INVALID_HANDLE_VALUE) { CloseHandle(driver); driver = INVALID_HANDLE_VALUE; }
}

static int still_ours(u32 t)                           /* 0: the car wants its layer, or the memory of ours, more than we do */
{
  u32 a, b, at[2], mode, wide, high;
  o.looked_at = t;
  if (!get(ORDER_A, &a) || !get(ORDER_B, &b) || !where(at) || !get(number_of(o.layer, MODE), &mode) || !get(number_of(o.layer, WIDE), &wide) || !get(number_of(o.layer, HIGH), &high)) return 0;
  if ((mode & ~(u32)SECOND_ONE) != o.shape[0] || wide != W || high != H) { LOG("[screen] the car has made something else of its layer: %u x %u, mode %x", wide, high, mode); return 0; }
  if (o.spare >= 0 && (has(a, o.spare) || has(b, o.spare))) { LOG("[screen] the car needs layer %d itself: orders %x and %x", o.spare + 1, a, b); return 0; }
  int hidden = !has(a, o.layer) && !has(b, o.layer), again = 0;
  if (hidden != o.hidden) LOG("[screen] the car %s its map", (o.hidden = hidden) ? "hides" : "shows");
  if (o.led) for (int i = 0; i < 2; i++) if (!ours(at[i])) { o.was[i] = at[i]; again = 1; }
  if (!again) return 1;
  o.led = 0;                                           /* the next picture leads it to ours again */
  if (t - o.lost_at > SPAN_MS) o.lost = 0;
  o.lost_at = t;
  LOG("[screen] the car has set the layer up again: %x, %x", at[0], at[1]);
  note();
  return ++o.lost <= AGAIN_MOST;
}

/* ---- drawing ---- */
static int same(const u8 *a, const u8 *b, u32 n)       /* n: a multiple of 16 */
{
  const u32 *p = (const u32 *)(const void *)a, *q = (const u32 *)(const void *)b;
  u32 not = 0;
  for (u32 i = 0; i < n / 4 && !not; i += 4) not = (p[i] ^ q[i]) | (p[i + 1] ^ q[i + 1]) | (p[i + 2] ^ q[i + 2]) | (p[i + 3] ^ q[i + 3]);
  return !not;
}
static int something_new(const u8 *y, const u8 *uv, int pairs)
{
  int any = 0;
  for (int r = 0; r < pairs; r++) {
    const u8 *l = y + 2 * r * W, *c = uv + r * W;
    u8 *l0 = last + 2 * r * W, *c0 = last + W * MOST_ROWS + r * W;
    if (same(l, l0, 2 * W) && same(c, c0, W)) continue;
    copy_fast(l0, l, 2 * W); copy_fast(c0, c, W);
    o.due[0][r] = o.due[1][r] = 1; any = 1;
  }
  return any;
}
static int draw(const u8 *y, const u8 *uv, int pairs, u32 *rows)      /* 0: it is over */
{
  static u32 row[W] __attribute__((aligned(64)));
  int n = o.next;
  for (int r = 0; r < pairs; r++) {
    if (!o.due[n][r]) continue;
    o.due[n][r] = 0; *rows += 2;
    for (int k = 2 * r; k < 2 * r + 2; k++) {
      row_colours(row, y + k * W, uv + r * W, W);
      copy_large(o.va[n] + (TOP + k) * W * 4, (const u8 *)row, W * 4);
    }
  }
  (void)*(volatile u32 *)(void *)(o.va[n] + BYTES - 4);      /* read back: all has arrived there */
  if (!still_ours(GetTickCount())) return 0;           /* the car may have set its addresses while this was drawn */
  int first = !o.led;
  o.led = 1;                                           /* before it is: if the program ends right here, that is led back */
  if (!lead(o.at[n], o.at[n])) { LOGE("[screen] the display driver does not lead the layer to ours, error %u", GetLastError()); return 0; }
  for (u32 t = GetTickCount(), at[2]; first;) {
    if (!where(at) || GetTickCount() - t > TAKEN_MS) { LOGE("[screen] the layer does not go to ours"); return 0; }
    if (at[0] == o.at[n] && at[1] == o.at[n]) break;
    Sleep(5);
  }
  o.next = !n;
  return 1;
}

int display30_run(const volatile int *wanted, int what)      /* on display.c's thread. Gives DISPLAY_OFF, or DISPLAY_NONE: it cannot be done now */
{
  u32 seen = 0, tried = 0, last_at = 0, cost = 0, drawn = 0, spent = 0, rows = 0;
  int open = 0, is = DISPLAY_OFF;
  touch_stack(8);
  while (*wanted == what) {
    int w = 0, h = 0;
    const u8 *uv = 0, *y = map_look(&uv, &w, &h);
    u32 t = GetTickCount(), newest = map_pictures;
    if (!y) { if (open) { end(); open = 0; } Sleep(100); continue; }      /* the map stands still: the car's own is better */
    if (w != W || h < 2 || h > MOST_ROWS) { LOGE("[screen] a map of %d x %d is not shown", w, h); is = DISPLAY_NONE; break; }
    if (!open) {
      open = 1; tried = 0;
      if (!begin()) { is = DISPLAY_NONE; break; }
    }
    if ((tried != newest || !o.led) && t - last_at >= (u32)map_gap() && t - last_at >= 2 * cost && carplay_waits() < 6) {      /* never more than half of the time, and not while the middle screen is behind */
      tried = newest;
      if (something_new(y, uv, h / 2) || !seen || !o.led) {
        last_at = t; seen = 1;
        if (!draw(y, uv, h / 2, &rows)) { is = DISPLAY_NONE; break; }
        cost = GetTickCount() - t; spent += cost; display_ms += cost; drawn++; display_drawn++;
      }
    }
    if (t - o.looked_at >= LOOK_MS && !still_ours(t)) { is = DISPLAY_NONE; break; }
    Sleep(5);
  }
  if (open) end();
  LOG("[screen] over: drawn %u times in %u ms, %u rows each", drawn, spent, drawn ? rows / drawn : 0);
  return is;
}
