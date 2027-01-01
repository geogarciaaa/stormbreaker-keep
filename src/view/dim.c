/* dim.c - what is ours between the gauges: the test picture, Stormbreaker's axe for ten seconds, and the iPhone's map, which gauge.c brings (at the end of this file).
 * Then the car's own map is there again.
 *
 * The unit's display chip has two outputs. Each shows layers, and the chip's registers say for each layer where its picture is in memory, how large it is and where it lies.
 * Seen in this car on 28 December 2026: one output has the middle screen, the other one layer of 640 x 480 with two pictures of four bytes a dot, as on an IHU 3.2. That is
 * the car's map between the gauges: the test picture was seen there, the first way. The two ways of the test picture:
 *   1  our picture goes into the memory of a layer that no output shows, and the map's layer is led there: its two addresses are changed, nothing else. The car goes on drawing its map
 *      where nobody sees it. (The way of Sensus-CarPlay-Core on a 3.2, core/display.c)
 *   2  our picture is painted over both pictures of the map's layer. No register is written. For when the first way is refused, or is not seen
 * The iPhone's map goes the first way, with two pictures of ours in turn: one is on show while the other one is drawn.
 * Whatever was in the memory before is put back. If the app breaks in the first way, log.c has the layer led back at once (dim_crash); if it is ended by force, its next start does that
 * (data\\dim-led); so does a restart of the unit.
 *
 * The chip itself is not touched. The unit's display driver, DTD1:, reads and writes a register for whoever gives it the register's number: that is how the unit's own GraphicsLib.dll
 * does it (read in this car's file, December 2026), and it maps pictures through PhysicalMemory.dll, as is done here. Only two registers are ever written: lead(). */
#include "pace.h"
#include "player.h"
#include "unit.h"

#define DRIVER L"DTD1:"
#define DRIVER_VERSION L"11.37"                        /* of the unit's library. The numbers below hold for this one only: another driver is asked for nothing more */
#define CALL_VERSION 0x12090003u                       /* is the driver of this version? */
#define CALL_READ 0x8000000Cu                          /* a register's number in, its value out */
#define CALL_WRITE 0x80000008u                         /* how many; then for each its number, its value, and which bits of it count */
#define PICTURE L"app\\driver.bin"                     /* DIM_W x DIM_H dots of blue, green, red, 255; made by build.py */
#define NOTE L"dim-led"

enum { DIM_W = 640, DIM_H = 480, DOT = 4, BYTES = DIM_W * DIM_H * DOT, PAGE = 4096 };
enum { HOLD_MS = 10000, LOOK_MS = 200, NAP_MS = 20 };  /* so long the picture is there; how often the layer is looked at meanwhile */
enum { TAKEN_MS = 100, SETTLE_MS = 60, BACK_MOST = 10, AGAIN_MOST = 5 };      /* for the chip to take new addresses over, which it does between two pictures; tries to lead the layer back; how often it is led to ours again if the car takes it back */
enum { STUCK_MS = 3000 };                              /* so long one answer of the driver may take before the page says that none comes */
enum { END_MS = 3000 };                                /* so long the end of the app waits until all is put back */
enum { MIDDLE_W = 768, MIDDLE_H = 1024 };              /* the middle screen */

/* ---- the registers: the driver's numbers for them ---- */
enum { RULE, ORDER_A, ORDER_B, HEADS };
static const u16 HEAD[HEADS] = {
  0x272,                                               /* bit 0: the two orders count, else an old one */
  0x273, 0x274,                                        /* which layers are on an output: four bits for each place, the layer's number or 0 */
};
enum { STATUS = 0x172 };                               /* DSSR. Bit 15 + n: which of layer n's two pictures is on show */
enum { ORDERS_COUNT = 1 };
enum { LAYERS = 8, LAYER_1 = 0x197, NEXT_LAYER = 22 };
enum { MODE, ROW, ALPHA, WIDE, HIGH, AT_X, AT_Y, PICTURE_1, PICTURE_2, PICTURE_3, FROM_X, FROM_Y, PARTS };      /* PnMR, MWR, ALPHAR, DSXR, DSYR, DPXR, DPYR, DSA0R, DSA1R, DSA2R, SPXR, SPYR, in the driver's order */
enum { KIND_BITS = 0x33, PLAIN = 1 };                  /* of MODE: 16 or 32 bits a dot, and the app says which picture is on show; a layer for video has others */

typedef struct { u32 head[HEADS], status, layer[LAYERS][PARTS]; } setup;
typedef struct { int layer; u32 at[2]; } place;        /* layer: 0 to 7 */

volatile int dim_on, dim_state, dim_way;
static volatile int wanted;
static volatile u32 waits_since;                       /* 0: no call of the driver is under way */
static HANDLE driver = INVALID_HANDLE_VALUE;
static BOOL (*control)(HANDLE, DWORD, const void *, DWORD, void *, DWORD, DWORD *, void *);

static int call_driver(u32 what, const void *in, u32 in_bytes, void *out, u32 out_bytes)
{
  DWORD got = 0;
  waits_since = GetTickCount() | 1;
  int ok = control(driver, what, in, in_bytes, out, out_bytes, out ? &got : 0, 0);
  waits_since = 0;
  return ok;
}
static int read_one(u32 number, u32 *value)
{
  *value = 0;
  if (call_driver(CALL_READ, &number, sizeof number, value, sizeof *value)) return 1;
  LOGE("[dim] the display driver does not read register %x, error %u", number, GetLastError());
  return 0;
}
static u32 number_of(int layer, int part) { return (u32)(LAYER_1 + layer * NEXT_LAYER + part); }
static int read_all(setup *s)
{
  int ok = read_one(STATUS, &s->status);
  for (int i = 0; i < HEADS && ok; i++) ok = read_one(HEAD[i], &s->head[i]);
  for (int i = 0; i < LAYERS * PARTS && ok; i++) ok = read_one(number_of(i / PARTS, i % PARTS), &s->layer[i / PARTS][i % PARTS]);
  return ok;
}
static int read_place(int layer, u32 at[2]) { return read_one(number_of(layer, PICTURE_1), &at[0]) && read_one(number_of(layer, PICTURE_2), &at[1]); }
/* The only place where the chip is told something: where the two pictures of a layer are, both at once */
static int lead(int layer, u32 first, u32 second)
{
  enum { TWO = 2, ALL_BITS = -1, ANSWER_WORDS = 4 };
  struct { u32 count; struct { u32 number, value, bits; } one[TWO]; } say = { TWO, { { number_of(layer, PICTURE_1), first, (u32)ALL_BITS }, { number_of(layer, PICTURE_2), second, (u32)ALL_BITS } } };
  u32 answer[ANSWER_WORDS] = { 0 };
  int ok = call_driver(CALL_WRITE, &say, sizeof say, answer, sizeof answer);
  if (!ok) LOGE("[dim] the display driver does not lead layer %d to %x and %x, error %u", layer + 1, first, second, GetLastError());
  return ok;
}
/* A layer's MODE says whether the display looks at the fourth byte of each dot, how much of it is to be seen: for the car's map it does. The unit's scaler leaves that byte at 0, in each of 57 cases in the logs of six cars, and to
 * set it 245,760 times for each picture took the processor 35 to 40 ms. But CarPlay's own layer has this bit at 0. What the bits are called is in Linux' driver for these chips, rcar_du_regs.h: PnMR_SPIM_ALP, alpha blending, and
 * PnMR_SPIM_TP_OFF, no transparent colour. All of this, down to looks_again(), and what is watched below, is from Stormbreaker 0.3.1 (mazzarin), where it ran in a car on 30 December 2026: "Faster DIM" */
enum { LOOKS_THROUGH = 0x1000, HOW_THROUGH = 0x7000, AS_THE_MAP = 0x5000 };      /* the bit; all bits about that; and how the car has them for its map: with anything else nothing is touched */
#define PASSES L"dim-passes"                           /* a mark on the disk while the bit is ours */
static volatile int passes;                            /* the layer, from 1 on, that passes over the fourth bytes because of us */
static int pass_over(int layer, int yes)
{
  struct { u32 count, number, value, bits; } say = { 1, number_of(layer, MODE), yes ? 0 : LOOKS_THROUGH, LOOKS_THROUGH };
  u32 answer[4] = { 0 };
  int ok = call_driver(CALL_WRITE, &say, sizeof say, answer, sizeof answer);
  if (!ok) LOGE("[dim] the display driver does not change how it looks at layer %d, error %u", layer + 1, GetLastError());
  return ok;
}
static int looks_again(int layer)                      /* at them, as the car has it. Only if all of that is as we have left it: otherwise the car has set it since. 0: that cannot be done */
{
  enum { NAP = 5, TAKES_MS = 300 };
  u32 mode = 0;
  for (u32 t = GetTickCount();; Sleep(NAP)) {
    if (read_one(number_of(layer, MODE), &mode) && (mode & HOW_THROUGH) != (AS_THE_MAP & ~LOOKS_THROUGH)) break;
    if (GetTickCount() - t >= TAKES_MS) { LOGE("[dim] layer %d still passes over the fourth bytes: mode %x", layer + 1, mode); return 0; }
    pass_over(layer, 0);
  }
  passes = 0;
  carplay_mark(PASSES, 0);
  return 1;
}
static volatile int dying;                             /* the app breaks: from now on no thread leads the layer to our pictures */
static int lead_ours(int layer, u32 first, u32 second) { return !dying && lead(layer, first, second) && !dying; }      /* 0: it has to be led back, as this may have come after dim_crash() */
static int is_led(int layer, u32 first, u32 second)    /* 1: it is so now; it may take a moment */
{
  u32 at[2] = { 0, 0 };
  for (u32 t = GetTickCount();; Sleep(NAP_MS)) {
    if (!read_place(layer, at)) return 0;
    if (at[0] == first && at[1] == second) return 1;
    if (GetTickCount() - t >= TAKEN_MS) break;
  }
  LOG("[dim] layer %d is at %x and %x, not at %x and %x", layer + 1, at[0], at[1], first, second);
  return 0;
}

/* ---- which layer ---- */
static int layer_in(u32 order, int i)                  /* 0 to 7; -1: none is in this place */
{
  int n = (int)(order >> (i * 4) & 15);
  return n >= 1 && n <= LAYERS ? n - 1 : -1;
}
static int has(u32 order, int layer) { for (int i = 0; i < LAYERS; i++) if (layer_in(order, i) == layer) return 1; return 0; }
static int is_middle(const u32 *l) { return l[WIDE] == MIDDLE_W && l[HIGH] == MIDDLE_H; }
static int has_middle(const setup *s, u32 order) { for (int n = 0; n < LAYERS; n++) if (has(order, n) && is_middle(s->layer[n])) return 1; return 0; }
static u32 apart(const u32 *l) { return l[PICTURE_1] < l[PICTURE_2] ? l[PICTURE_2] - l[PICTURE_1] : l[PICTURE_1] - l[PICTURE_2]; }
static int plain(const u32 *l)                         /* two pictures of its own, large enough for ours, four bytes a dot, which the app that draws them changes by itself */
{
  return (l[MODE] & KIND_BITS) == PLAIN && !(l[PICTURE_1] % PAGE) && !(l[PICTURE_2] % PAGE) && l[PICTURE_1] && l[PICTURE_2] && l[ROW] == l[WIDE] && !l[FROM_X] && !l[FROM_Y] && apart(l) == l[WIDE] * l[HIGH] * DOT;
}
static void fill(place *p, const setup *s, int n) { p->layer = n; p->at[0] = s->layer[n][PICTURE_1]; p->at[1] = s->layer[n][PICTURE_2]; }
static int find_map(const setup *s, place *p)          /* the output that does not have the middle screen shows one layer, of the size that was seen in this car. Anything else is left alone */
{
  u32 a = s->head[ORDER_A], b = s->head[ORDER_B];
  int in_a = has_middle(s, a), found = 0;
  if (!(s->head[RULE] & ORDERS_COUNT) || in_a == has_middle(s, b)) return 0;
  for (int n = 0; n < LAYERS; n++) {
    if (!has(in_a ? b : a, n)) continue;
    const u32 *l = s->layer[n];
    if (found++ || has(in_a ? a : b, n) || l[WIDE] != DIM_W || l[HIGH] != DIM_H || !plain(l)) return 0;
    fill(p, s, n);
  }
  return found;
}
static int find_spare(const setup *s, place *p)        /* a layer as large as the middle screen that is on neither output: its memory is there, and nobody sees it */
{
  for (int n = LAYERS - 1; n >= 0; n--)
    if (is_middle(s->layer[n]) && plain(s->layer[n]) && !has(s->head[ORDER_A], n) && !has(s->head[ORDER_B], n)) { fill(p, s, n); return 1; }
  return 0;
}
static void log_layers(const setup *s)
{
  LOG("[dim] orders %x and %x (rule %x), status %x", s->head[ORDER_A], s->head[ORDER_B], s->head[RULE], s->status);
  for (int n = 0; n < LAYERS; n++) {
    const u32 *l = s->layer[n];
    int a = has(s->head[ORDER_A], n), b = has(s->head[ORDER_B], n);
    LOG("[dim] layer %d, %s: %u x %u at %u,%u, from %u,%u, row %u, mode %x, alpha %x, pictures at %x %x %x", n + 1, a && b ? "in both orders" : a ? "in the first order" : b ? "in the second order" : "not on show",
        l[WIDE], l[HIGH], l[AT_X], l[AT_Y], l[FROM_X], l[FROM_Y], l[ROW], l[MODE], l[ALPHA], l[PICTURE_1], l[PICTURE_2], l[PICTURE_3]);
  }
}

/* ---- the memory of pictures. The unit's GraphicsLib.dll has the same two ways, for different pictures ---- */
enum { MAP_IT = 1, LET_GO = 2, MAP_THERE = 3 };        /* what PhysicalMemory.dll is asked for */
enum { RESERVE = 0x2000, NO_ACCESS = 1, PIECE = 2 << 20, BY_NUMBER_LOAD = 1671, BY_NUMBER_CALL = 1489 };      /* the least that GraphicsLib.dll reserves; coredll.dll's numbers for the two functions, by which that library has them */
#define THIS_PROGRAM ((HANDLE)0x42)                    /* GetCurrentProcess() of Windows CE */
static HANDLE memory;
static BOOL (*ask_memory)(HANDLE, DWORD, void *, DWORD, void *, DWORD, DWORD *);
static BOOL (*read_memory)(HANDLE, const void *, void *, DWORD, DWORD *);
static void *(*reserve)(void *, DWORD, DWORD, DWORD);

static void *function_or_number(HANDLE dll, const char *name, u32 number)
{
  void *f = dll_function(dll, name);
  return f ? f : GetProcAddressW(dll, (const wchar_t *)number);
}
static int memory_open(void)
{
  if (memory) return 1;
  HANDLE core = dll_load("coredll.dll");
  HANDLE (*load)(const wchar_t *) = core ? function_or_number(core, "LoadKernelLibrary", BY_NUMBER_LOAD) : 0;
  ask_memory = core ? function_or_number(core, "KernelLibIoControl", BY_NUMBER_CALL) : 0;
  read_memory = dll_function(core, "ReadProcessMemory"); reserve = dll_function(core, "VirtualAlloc");
  if (!load || !ask_memory || !read_memory || !reserve) return 0;
  HANDLE m = load(L"PhysicalMemory.dll");
  if (!m || m == INVALID_HANDLE_VALUE) { LOGE("[dim] the unit's library for its memory cannot be had, error %u", GetLastError()); return 0; }
  memory = m;
  return 1;
}
static int can_be_read(const u32 *va)                  /* asked through Windows, so that memory which is not there is an answer and not the end of the app */
{
  u32 one;
  DWORD got = 0;
  return read_memory(THIS_PROGRAM, va, &one, sizeof one, &got) && read_memory(THIS_PROGRAM, va + BYTES / DOT - 1, &one, sizeof one, &got);
}
static volatile u32 *map(u32 at, int *how)
{
  u32 where[2] = { at, BYTES }, va = 0;
  *how = MAP_IT;
  if (ask_memory(memory, MAP_IT, where, sizeof where, &va, sizeof va, 0) && va && can_be_read((const u32 *)va)) return (volatile u32 *)va;
  LOG("[dim] %x cannot be had the first way: %x, error %u", at, va, GetLastError());
  if (va) { u32 gone[2] = { va, 0 }; ask_memory(memory, LET_GO, gone, sizeof gone, 0, 0, 0); }
  u32 there[3] = { (u32)reserve(0, PIECE, RESERVE, NO_ACCESS), at, PIECE };
  *how = MAP_THERE; va = 0;
  if (there[0] && ask_memory(memory, MAP_THERE, there, sizeof there, &va, sizeof va, 0) && va && can_be_read((const u32 *)va)) return (volatile u32 *)va;
  LOGE("[dim] %x cannot be had the second way: %x, error %u", at, va, GetLastError());
  return 0;
}
static void unmap(volatile u32 *va, int how)           /* the second way's memory stays until the app ends, as in GraphicsLib.dll */
{
  u32 where[2] = { (u32)va, 0 };
  if (va && how == MAP_IT) ask_memory(memory, LET_GO, where, sizeof where, 0, 0, 0);
}
static u32 *ours, *kept[2];                            /* the test picture; what was there before */
/* word by word: this memory is not cached, and may not be like other memory for the processor */
static void to_screen(volatile u32 *to, const u32 *from) { for (u32 i = 0; i < BYTES / DOT; i++) to[i] = from[i]; }
static void from_screen(u32 *to, const volatile u32 *from) { for (u32 i = 0; i < BYTES / DOT; i++) to[i] = from[i]; }
static void put_back(volatile u32 *to, const u32 *was, const u32 *mine) { for (u32 i = 0; i < BYTES / DOT; i++) if (to[i] == mine[i]) to[i] = was[i]; }      /* where the car has drawn meanwhile, that stays */
static u32 differ(const volatile u32 *a, const u32 *b, u32 step) { u32 n = 0; for (u32 i = 0; i < BYTES / DOT; i += step) n += a[i] != b[i]; return n; }

static int load_picture(void)
{
  if (ours) return 1;
  wchar_t path[300];
  DWORD got = 0;
  wsprintfW(path, L"%s" PICTURE, g_base);
  HANDLE f = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  u32 *p = f == INVALID_HANDLE_VALUE ? 0 : ihu_alloc(BYTES);
  int ok = p && ReadFile(f, p, BYTES, &got, 0) && got == BYTES;
  if (!ok) { LOGE("[dim] the test picture cannot be read: %u bytes, error %u", got, GetLastError()); if (p) ihu_free(p); }
  if (f != INVALID_HANDLE_VALUE) CloseHandle(f);
  if (ok) ours = p;
  return ok;
}
static int have_room(int n) { return kept[n] || (kept[n] = ihu_alloc(BYTES)) != 0; }

/* ---- a note on the disk while the layer is led away: for the next start, if this one is ended by force ---- */
enum { NOTE_MARK = 0x44494D32 };
typedef struct { u32 mark, layer, was[2], ours[2], sum; } note;      /* ours: the test picture, twice, or the two pictures of the iPhone's map */
static note led;                                       /* the newest one; it counts while led_away is 1 */
static volatile int led_away;
static u32 sum_of(const note *n) { return n->mark ^ n->layer ^ n->was[0] ^ n->was[1] * 3 ^ n->ours[0] * 5 ^ n->ours[1] * 7; }
static const wchar_t *path_of(const wchar_t *name) { static wchar_t path[300]; wsprintfW(path, L"%s%s", g_data, name); return path; }      /* for the one thread that has claimed the display */
static int write_note(const place *p, const u32 our[2])
{
  note n = { NOTE_MARK, (u32)p->layer, { p->at[0], p->at[1] }, { our[0], our[1] }, 0 };
  DWORD done = 0;
  n.sum = sum_of(&n);
  HANDLE f = CreateFileW(path_of(NOTE), GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL | WRITE_AT_ONCE, 0);
  if (f == INVALID_HANDLE_VALUE) { LOGE("[dim] no note can be written, error %u", GetLastError()); return 0; }
  int ok = WriteFile(f, &n, sizeof n, &done, 0) && done == sizeof n;
  if (!ok) LOGE("[dim] the note cannot be written: %u bytes, error %u", done, GetLastError());
  CloseHandle(f);
  if (ok) { led = n; led_away = 1; }
  return ok;
}
static void forget_note(void) { led_away = 0; DeleteFileW(path_of(NOTE)); }
static int read_note(note *n)
{
  DWORD got = 0;
  HANDLE f = CreateFileW(path_of(NOTE), GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (f == INVALID_HANDLE_VALUE) return 0;
  int ok = ReadFile(f, n, sizeof *n, &got, 0) && got == sizeof *n && n->mark == NOTE_MARK && n->layer < LAYERS && n->sum == sum_of(n);
  CloseHandle(f);
  return ok;
}

/* ---- the two ways ---- */
enum { NOT_POSSIBLE, DONE, LEFT };                     /* NOT_POSSIBLE: and all is as it was; LEFT: the layer cannot be led back */
static int nap(u32 ms)                                 /* 0: it is to end */
{
  for (u32 t = GetTickCount(); wanted && GetTickCount() - t < ms;) Sleep(NAP_MS);
  return wanted;
}
/* The borrowed layer's pictures are as large as the middle screen, so each has room for two of ours: a third one lies behind the first. Also in what an earlier run has noted: nobody else has a picture there */
enum { THIRD_AT = (BYTES + PAGE - 1) & ~(PAGE - 1) };
_Static_assert(THIRD_AT + BYTES <= MIDDLE_W * MIDDLE_H * DOT, "a third picture fits into the borrowed one");
static int is_our(u32 at, const u32 our[2]) { return at == our[0] || at == our[1] || at == our[0] + THIRD_AT; }
static int lead_back(int layer, u32 was[2], const u32 our[2])      /* only where the layer is led to one of `our` now. What the car has set itself meanwhile stays, and is in `was` after this */
{
  for (int i = 0; i < BACK_MOST; i++) {
    u32 at[2] = { our[0], our[0] };
    if (read_place(layer, at)) for (int k = 0; k < 2; k++) if (!is_our(at[k], our)) was[k] = at[k];
    if (!is_our(at[0], our) && !is_our(at[1], our)) return 1;
    lead(layer, was[0], was[1]);
    if (is_led(layer, was[0], was[1])) return 1;
  }
  LOGE("[dim] layer %d cannot be led back to %x and %x", layer + 1, was[0], was[1]);
  return 0;
}
static int read_now(int layer, u32 order[2], u32 at[2]) { return read_one(HEAD[ORDER_A], &order[0]) && read_one(HEAD[ORDER_B], &order[1]) && read_place(layer, at); }
static int on_show(const u32 order[2], int layer) { return has(order[0], layer) || has(order[1], layer); }
static void hold_led(place *p, const place *spare)     /* and what the car does meanwhile */
{
  const u32 our[2] = { spare->at[0], spare->at[0] };
  u32 began = GetTickCount(), again = 0, order[2] = { 0, 0 }, at[2] = { 0, 0 };
  while (nap(LOOK_MS) && GetTickCount() - began < HOLD_MS) {
    if (!read_now(p->layer, order, at)) return;
    if (on_show(order, spare->layer)) { LOG("[dim] the car needs layer %d itself: orders %x and %x", spare->layer + 1, order[0], order[1]); return; }
    if (at[0] == spare->at[0] && at[1] == spare->at[0]) continue;
    LOG("[dim] the car has led its layer to %x and %x", at[0], at[1]);
    for (int i = 0; i < 2; i++) if (at[i] != spare->at[0]) p->at[i] = at[i];      /* it wants these from now on */
    if (again++ >= AGAIN_MOST || !write_note(p, our) || !lead_ours(p->layer, spare->at[0], spare->at[0])) return;
  }
}
static int way_1(place *p, const place *spare)
{
  const u32 our[2] = { spare->at[0], spare->at[0] };
  int how = 0, is = NOT_POSSIBLE;
  volatile u32 *va = have_room(0) ? map(spare->at[0], &how) : 0;
  if (!va) return is;
  from_screen(kept[0], va);
  box_step("the test picture goes into the memory of layer %d, which nobody sees, at %x", spare->layer + 1, spare->at[0]);
  to_screen(va, ours);
  u32 wrong = differ(va, ours, 1);
  if (wrong) LOGE("[dim] that memory does not keep it: %u dots are wrong", wrong);
  else if (wanted && write_note(p, our)) {
    box_step("layer %d is led there, from %x and %x", p->layer + 1, p->at[0], p->at[1]);
    if (lead_ours(p->layer, spare->at[0], spare->at[0]) && is_led(p->layer, spare->at[0], spare->at[0])) {
      LOG("[dim] the test picture is on show, way 1");
      dim_way = 1; dim_state = DIM_SHOWS;
      hold_led(p, spare);
      is = DONE;
    }
    if (!lead_back(p->layer, p->at, our)) return LEFT;      /* our picture stays where it is, and the note, too */
    forget_note();
    LOG("[dim] layer %d is at %x and %x again", p->layer + 1, p->at[0], p->at[1]);
    Sleep(SETTLE_MS);
  }
  put_back(va, kept[0], ours);
  unmap(va, how);
  return is;
}
static int way_2(const place *p)
{
  enum { STEP = 97 };                                  /* every so many dots are enough to see that the car has drawn */
  volatile u32 *va[2] = { 0, 0 };
  int how[2] = { 0, 0 }, is = NOT_POSSIBLE;
  u32 drawn = 0;
  for (int i = 0; i < 2; i++) if (have_room(i)) va[i] = map(p->at[i], &how[i]);
  if (va[0] && va[1] && wanted) {
    for (int i = 0; i < 2; i++) from_screen(kept[i], va[i]);
    box_step("the test picture is painted over the two pictures of layer %d", p->layer + 1);
    for (int i = 0; i < 2; i++) to_screen(va[i], ours);
    LOG("[dim] the test picture is on show, way 2");
    dim_way = 2; dim_state = DIM_SHOWS;
    for (u32 began = GetTickCount(), order[2], at[2]; nap(LOOK_MS) && GetTickCount() - began < HOLD_MS;) {
      if (!read_now(p->layer, order, at)) break;
      if (!on_show(order, p->layer) || at[0] != p->at[0] || at[1] != p->at[1]) { LOG("[dim] the car shows something else now: orders %x and %x, layer %d at %x and %x", order[0], order[1], p->layer + 1, at[0], at[1]); break; }      /* this memory may be for something else */
      for (int i = 0; i < 2; i++) if (differ(va[i], ours, STEP)) { drawn++; to_screen(va[i], ours); }
    }
    for (int i = 0; i < 2; i++) put_back(va[i], kept[i], ours);
    LOG("[dim] the two pictures are as they were; the car had drawn %u times meanwhile", drawn);
    is = DONE;
  }
  for (int i = 0; i < 2; i++) unmap(va[i], how[i]);
  return is;
}

/* ---- a test ---- */
static int open_driver(void)                           /* as GraphicsLib.dll opens it; DIM_OFF: it is there */
{
  static const wchar_t version[] = DRIVER_VERSION;
  if (!control) control = dll_function(dll_load("coredll.dll"), "DeviceIoControl");
  if (!control) return DIM_NO_DRIVER;
  driver = CreateFileW(DRIVER, GENERIC_READ | GENERIC_WRITE, 0, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (driver == INVALID_HANDLE_VALUE) { LOGE("[dim] the display driver cannot be opened, error %u", GetLastError()); return DIM_NO_DRIVER; }
  if (call_driver(CALL_VERSION, version, sizeof version, 0, 0)) return DIM_OFF;
  LOG("[dim] the display driver is not of version %S, error %u: it is asked for nothing more", version, GetLastError());
  return DIM_OTHER_DRIVER;
}
static void close_driver(void) { if (driver != INVALID_HANDLE_VALUE) { CloseHandle(driver); driver = INVALID_HANDLE_VALUE; } }
static int test(int way)                               /* gives what the page says at its end */
{
  static setup s;
  place p, spare;
  int how = 0, is = NOT_POSSIBLE;
  if (led_away) return DIM_LEFT;                       /* from before: it could not be led back */
  if (!read_all(&s)) return DIM_NO_ANSWER;
  log_layers(&s);
  if (!find_map(&s, &p)) { LOG("[dim] no second output with one layer of %d x %d", DIM_W, DIM_H); return DIM_NO_PLACE; }
  LOG("[dim] the map is layer %d, its pictures are at %x and %x", p.layer + 1, p.at[0], p.at[1]);
  if (!load_picture() || !memory_open()) return DIM_NO_MEMORY;
  volatile u32 *va = map(p.at[0], &how);
  if (!va) return DIM_NO_MEMORY;
  unmap(va, how);
  if (way == 1 && wanted) {
    if (find_spare(&s, &spare)) is = way_1(&p, &spare); else LOG("[dim] every layer that would do is in use");
    if (is == NOT_POSSIBLE && wanted) LOG("[dim] way 1 is not possible: now way 2");
  }
  if (is == NOT_POSSIBLE && wanted) is = way_2(&p);
  if (read_all(&s)) log_layers(&s);
  return is == LEFT ? DIM_LEFT : !wanted ? DIM_OFF : is == DONE ? DIM_ASKS : DIM_NO_MEMORY;
}
static int repair(void)                                /* the last start was ended while the layer was led to our picture */
{
  note n;
  u32 at[2] = { 0, 0 };
  enum { FIRST_MAP = 1 };                              /* where the car's map was in each car that has been seen */
  int layer = FIRST_MAP;
  if (GetFileAttributesW(path_of(NOTE)) == INVALID_FILE_ATTRIBUTES) LOG("[dim] an earlier start ended while the display passed over the fourth bytes");
  else if (!read_note(&n)) LOG("[dim] the note of an earlier start cannot be read: nothing is done");
  else {
    layer = (int)n.layer;
    if (!read_place((int)n.layer, at)) return DIM_NO_ANSWER;      /* the note stays for the next start */
    if (!is_our(at[0], n.ours) && !is_our(at[1], n.ours)) LOG("[dim] an earlier start ended in the test, and the car has its layer again");
    else if (!lead_back((int)n.layer, n.was, n.ours)) return DIM_LEFT;
    else LOG("[dim] an earlier start ended in the test: layer %u is led back to %x and %x", n.layer + 1, n.was[0], n.was[1]);
  }
  if (carplay_marked(PASSES) && !looks_again(layer)) return DIM_NO_ANSWER;      /* both notes stay */
  forget_note();
  return DIM_OFF;
}
static DWORD dim_thread(void *way)                     /* 0: only repair */
{
  box_step("the display driver is opened");
  int is = open_driver();
  if (is == DIM_OFF) is = way ? test((int)way) : repair();
  close_driver();
  box_step("the display driver is let go: %d", is);
  if (!way && is != DIM_OFF) { LOGE("[dim] an earlier start may have left the layer led to our picture, and that cannot be mended now: %d", is); is = DIM_LEFT; }
  dim_state = is;
  dim_on = 0;
  return 0;
}
static int claim(void) { int nobody = 0; return __atomic_compare_exchange_n(&dim_on, &nobody, 1, 0, __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST); }      /* the display is for one thing at a time: a test picture, the iPhone's map, or repair() */
static void begin(int way)
{
  HANDLE th = thread_start("driver display", dim_thread, (void *)way, 0, 251);
  if (th) CloseHandle(th); else { dim_state = DIM_NO_DRIVER; dim_on = 0; }
}

/* ---- the iPhone's map: gauge.c calls these four, on its own thread ---- */
#define TRY L"gauge-memory"                            /* a mark on the disk while the unit's library is asked for memory: if the app ends there, it is not asked again */
#define BLACK 0xFF000000u
enum { TOP = DIM_H / 12, GROUP = 16, GROUPS = DIM_W / GROUP };      /* what can be seen between the gauges begins this many rows down (Sensus-CarPlay-Core, measured on a 3.2); dots that are written in one go */
enum { PAIRS = GAUGE_H / 2, ANYWAY = 16, SAME_MS = 100, CHECK_STEP = 97 };      /* rows go in pairs, as two share their colours. One pair of so many is written though nothing of it is new, in case somebody else has been there; so often at least, also if the iPhone sends the same picture again and again; one dot of so many is read back at the beginning */
#define EVERY_GROUP (((u64)1 << GROUPS) - 1)
static const u8 SHAPE[] = { MODE, ROW, WIDE, HIGH };   /* what has to stay as it was for our pictures to fit into the car's layer */
/* Of MODE: which of the layer's two pictures is on show. The car draws into the other one and then changes this, so it does it whenever its own map moves, as in a car that drives. That takes nothing from us: both
 * addresses are of the same picture of ours. 0.1.4 took it for another shape, and its map ended there (in the car, 28 December 2026) */
enum { SECOND_ONE = 0x80 };
static u32 shape_of(u32 value, int part) { return part == MODE ? value & ~(u32)(SECOND_ONE | LOOKS_THROUGH) : value; }      /* and that bit may be ours, see solid_look() */
volatile int dim_quick;                                /* resize.c: the iPhone was asked for 60 a second. With REST_MS, and what drawing takes, no more than some 38 fit in; with REST_QUICK_MS some 45. That is one refresh of a display with 60 a second; that ours is one is NOT known. If it is slower, pictures tear */
enum { REST_QUICK_MS = 17 };
enum { REST_MS = 20, TAKEN_SPAN_MS = 60000 };          /* after so long the display has let go of the picture before; if the car takes its layer back more than AGAIN_MOST times, each less than this after the last one, it can have it */
static struct { void *(*make)(int, int, u32 *), *(*end)(void *); u32 (*where)(void *); } gfx;      /* of the unit's GraphicsLib.dll: a picture that is on no screen, four bytes a dot */
static u32 *in_it[2];                                  /* what is in our two pictures: that memory is slow to read */
static u8 *last_one;                                   /* the iPhone's last picture, as it came from the decoder: y, u, v */
static struct {
  place map, spare;                                    /* the car's layer, and the one whose memory is used, if it is not our own */
  u32 at[2], round[2], shape[sizeof SHAPE], taken, taken_at, looked_at, last, written, all;
  volatile u32 *va[2];
  void *own[2];
  u64 due[2][PAIRS];                                   /* what is new since this picture of ours was drawn, a bit for each group */
  u32 took[TOOK_ALL];
  int how[2], borrowed, next, hidden, first, counted, told_so, all_values, by_chip[2], chip_shows, light;      /* by_chip: somebody else than draw_row() has drawn into this picture of ours, so in_it does not say what is in it; chip_shows: and the one on show is such a one */      /* counted: that the car has taken its layer back, until it is led to ours again */
  volatile u32 *third; int third_how, third_kept, last_place, before_place;      /* the third picture, for more of them in a second, see fast(); last_place, before_place: 0 to 2, which one was shown last, and which one before that */
  u32 watched_since, moves; int solid, tried, bare[3];      /* solid: SOLID_, who sees to it that nothing can be seen through our dots; watched_since: when the display began to pass over the fourth bytes; moves: how often the car has shown its other picture since then; bare: this picture of ours has none */
  u32 mode, changes, led;                              /* the layer's MODE at the last look; how often the car has shown its other picture, and how often it has set its addresses, since that was asked last. Seen by chance: at least */
} live;

static struct { u32 since, step_at; int from, too_slow; } fade;      /* a soft change while the scaler draws, see fade_begins(). since: 0, or when it began; step_at: when its last step did; from: which of our two pictures is the old one */
static int own_memory(void)                            /* from the unit's library: nobody else draws there. Only if no layer is free: when the app is ended by force this memory goes, and the display would still show it */
{
  enum { ABOUT_WORDS = 6 };
  if (GetFileAttributesW(path_of(TRY)) != INVALID_FILE_ATTRIBUTES) { LOG("[dim] an earlier start ended while it asked the unit for memory: not asked again"); return 0; }
  HANDLE g = dll_load("GraphicsLib.dll");
  if (!g) return 0;
  gfx.make = dll_function(g, "NGFX_CreatePixmapSurface"); gfx.end = dll_function(g, "NGFX_DeletePixmapSurface"); gfx.where = dll_function(g, "?GetCurrent3DRenderAddress@NSurface@@QAAKXZ");
  if (!gfx.make || !gfx.end || !gfx.where || !carplay_mark(TRY, 1)) return 0;
  for (int i = 0; i < 2; i++) {
    u32 about[ABOUT_WORDS] = { 0 };
    live.own[i] = gfx.make(DIM_W, DIM_H, about);
    live.at[i] = live.own[i] ? gfx.where(live.own[i]) : 0;
  }
  carplay_mark(TRY, 0);
  LOG("[dim] memory of our own at %x and %x", live.at[0], live.at[1]);
  return live.at[0] && live.at[1] && !(live.at[0] % PAGE) && !(live.at[1] % PAGE) && (live.at[0] < live.at[1] ? live.at[1] - live.at[0] : live.at[0] - live.at[1]) >= BYTES;
}
static int map_both(void) { for (int i = 0; i < 2; i++) if (!(live.va[i] = map(live.at[i], &live.how[i]))) return 0; return 1; }
static int make_black(void)                            /* and does that memory keep what is written to it? */
{
  u32 wrong = 0;
  for (int i = 0; i < 2; i++) {
    for (u32 d = 0; d < BYTES / DOT; d++) in_it[i][d] = BLACK;
    to_screen(live.va[i], in_it[i]);
    wrong += differ(live.va[i], in_it[i], CHECK_STEP);
  }
  if (wrong) LOGE("[dim] that memory does not keep what is written to it: %u dots are wrong", wrong);
  return !wrong;
}
static u32 *third_was;                                 /* what was there before */
static void let_go(void)                               /* and a borrowed layer has its pictures again */
{
  for (int i = 0; i < 2; i++) {
    if (live.borrowed && live.by_chip[i]) from_screen(in_it[i], live.va[i]);
    if (live.borrowed) put_back(live.va[i], kept[i], in_it[i]);
    unmap(live.va[i], live.how[i]); live.va[i] = 0;
    if (live.own[i]) { gfx.end(live.own[i]); live.own[i] = 0; }
  }
  if (live.third && live.third_kept) to_screen(live.third, third_was);
  if (live.third) unmap(live.third, live.third_how);
  live.third = 0; live.third_kept = 0;
  live.borrowed = 0;
}
static int borrow(const setup *s)                      /* the two pictures of a layer that nobody sees: the test picture was there, in this car */
{
  if (!find_spare(s, &live.spare)) { LOG("[dim] every layer that would do is in use"); return 0; }
  LOG("[dim] the memory of layer %d is used, at %x and %x", live.spare.layer + 1, live.spare.at[0], live.spare.at[1]);
  for (int i = 0; i < 2; i++) live.at[i] = live.spare.at[i];
  if (!have_room(0) || !have_room(1) || !map_both()) return 0;
  for (int i = 0; i < 2; i++) from_screen(kept[i], live.va[i]);
  live.borrowed = 1;
  return 1;
}
static int find_room(void)
{
  static setup s;
  if (!read_all(&s)) return DIM_NO_ANSWER;
  log_layers(&s);
  if (!find_map(&s, &live.map)) { LOG("[dim] no second output with one layer of %d x %d", DIM_W, DIM_H); return DIM_NO_PLACE; }
  for (int i = 0; i < 2; i++) if (!in_it[i] && !(in_it[i] = ihu_alloc(BYTES))) return DIM_NO_MEMORY;
  if (!last_one && !(last_one = ihu_alloc(GAUGE_W * GAUGE_H * 3 / 2))) return DIM_NO_MEMORY;
  if (!memory_open()) return DIM_NO_MEMORY;
  for (u32 i = 0; i < sizeof SHAPE; i++) live.shape[i] = shape_of(s.layer[live.map.layer][SHAPE[i]], SHAPE[i]);
  live.mode = s.layer[live.map.layer][MODE];
  if (borrow(&s) && make_black()) return DIM_OFF;
  let_go();
  return own_memory() && map_both() && make_black() ? DIM_OFF : DIM_NO_MEMORY;
}
int dim_live_open(void)                                /* DIM_OFF: it can begin, and dim_live_close has to come at the end; anything else: why not */
{
  if (!claim()) return DIM_BUSY;
  if (led_away) { dim_on = 0; return DIM_LEFT; }       /* from before: it could not be led back */
  memset(&live, 0, sizeof live);
  live.first = 1;
  for (int i = 0; i < 2; i++) for (int r = 0; r < PAIRS; r++) live.due[i][r] = EVERY_GROUP;
  box_step("the display driver is opened for the iPhone's map");
  int is = open_driver();
  if (is == DIM_OFF) is = find_room();
  if (is != DIM_OFF) dim_live_close();
  return is;
}
/* Whether the car sets the whole MODE each time that it shows its other picture, and so the bit as well, is in none of the files that we have. So the bytes go on being set for WATCH_MS while the display passes over them already. If
 * the bit comes back, now or later, they are set again at once in both pictures, first in the one that is on show, and the bit is the car's for good. So that can be seen for a moment, once */
enum { SOLID_BY_HAND, SOLID_WATCHED, SOLID_BY_DISPLAY, WATCH_MS = 5000, TELLS_MS = 500 };
#define PASSES_NOT L"dim-passes-not-" APP_VERSION
int forget_refusal;                                     /* tests/third_test.c */
/* One driver's head unit restarted twice with this on, in Stormbreaker, and nobody knows yet whether it was the reason; and here one froze when the iPhone was disconnected (31 December 2026). So if a run with it ends badly, this
 * version does without it from then on */
static void went_down(void)
{
  LOGE("[dim] the last run ended badly while the display passed over the fourth bytes: this version does without that from now on");
  carplay_mark(PASSES_NOT, 1);
}
static int refuses_it(void) { static int is = -1; if (is < 0 || forget_refusal) is = carplay_marked(PASSES_NOT); return is; }
static void make_solid(volatile u32 *va);
static void by_hand(void)                              /* the picture that is on show has its fourth bytes again, and then the others */
{
  live.solid = SOLID_BY_HAND;
  int shown = live.third ? live.last_place : !live.next;
  for (int k = 0; k < 3; k++) {
    int i = (shown + k) % 3;
    volatile u32 *va = i == 2 ? live.third : live.va[i];
    if (live.bare[i] && va) make_solid(va);
    live.bare[i] = 0;
  }
}
static void solid_look(u32 mode, u32 t)                /* at each look at the layer */
{
  if (live.solid == SOLID_BY_HAND) return;
  if (mode & LOOKS_THROUGH) {
    if (live.solid == SOLID_WATCHED && !live.moves && t - live.watched_since < TELLS_MS) return;      /* it may take a moment */
    LOG("[dim] the display looks at the fourth bytes again after %u ms, mode %x; the car has shown its other picture %u times meanwhile. From now on they are set, as before", t - live.watched_since, mode, live.moves);
    passes = 0; live.tried = 1;
    by_hand();
    carplay_mark(PASSES_NOT, 1); carplay_mark(PASSES, 0);
  } else if (live.solid == SOLID_WATCHED && t - live.watched_since >= WATCH_MS) {
    LOG("[dim] the display passes over the fourth bytes, mode %x; the car has shown its other picture %u times in %u ms. So they are not set any more", mode, live.moves, t - live.watched_since);
    live.solid = SOLID_BY_DISPLAY;
  }
}
static void solid_begins(void)                         /* a picture by the scaler is on show, with its fourth bytes set */
{
#ifndef STABLE
  if (live.solid != SOLID_BY_HAND || live.first || live.tried || (live.mode & HOW_THROUGH) != AS_THE_MAP) return;
  live.tried = 1;
  if (refuses_it() || !carplay_mark(PASSES, 1)) return;
  passes = live.map.layer + 1; live.watched_since = GetTickCount(); live.moves = 0;
  if (!dying && pass_over(live.map.layer, 1) && !dying) live.solid = SOLID_WATCHED; else looks_again(live.map.layer);      /* this may have come after dim_crash() */
#endif
}
static int same_shape(void)
{
  for (u32 i = 0, is; i < sizeof SHAPE; i++) {
    if (!read_one(number_of(live.map.layer, SHAPE[i]), &is)) return 0;
    if (shape_of(is, SHAPE[i]) != live.shape[i]) { LOG("[dim] the car has made something else of layer %d: %x instead of %x at %d", live.map.layer + 1, is, live.shape[i], SHAPE[i]); return 0; }
    if (SHAPE[i] == MODE) solid_look(is, GetTickCount());
    if (SHAPE[i] != MODE || !((is ^ live.mode) & ~(u32)LOOKS_THROUGH)) { if (SHAPE[i] == MODE) live.mode = is; continue; }
    if (!live.told_so++) LOG("[dim] the car shows its other picture of layer %d, mode %x: its own map moves. Both lead to ours", live.map.layer + 1, is);
    live.mode = is; live.changes++; live.moves++;
  }
  return 1;
}
static int still_ours(int again)                       /* 0: the car wants its layer, or the memory of ours, more than we do. again: what the car has set does not count once more, only what is new since the last look */
{
  u32 order[2] = { 0, 0 }, at[2] = { 0, 0 }, t = GetTickCount(), changed = 0;
  live.looked_at = t;
  if (!read_now(live.map.layer, order, at) || !same_shape()) return 0;
  if (live.borrowed && on_show(order, live.spare.layer)) { LOG("[dim] the car needs layer %d itself: orders %x and %x", live.spare.layer + 1, order[0], order[1]); return 0; }
  int hidden = !on_show(order, live.map.layer);
  if (hidden != live.hidden) LOG("[dim] the car %s its map: orders %x and %x", hidden ? "hides" : "shows", order[0], order[1]);
  live.hidden = hidden;
  for (int i = 0; i < 2; i++) if (!is_our(at[i], live.at) && !((again || live.first || live.counted) && at[i] == live.map.at[i])) { live.map.at[i] = at[i]; changed = 1; }      /* it wants these from now on */
  if (!changed || live.first) return 1;                /* the note comes with the first picture */
  if (live.counted) return write_note(&live.map, live.at);
  live.counted = 1; live.led++;
  if (t - live.taken_at > TAKEN_SPAN_MS) live.taken = 0;
  live.taken_at = t;
  LOG("[dim] the car has led its layer to %x and %x", at[0], at[1]);
  return live.taken++ < AGAIN_MOST && write_note(&live.map, live.at);
}
static u32 took(int what, u32 since) { u32 t = GetTickCount(); live.took[what] += t - since; return t; }
static int something_new(const u8 *y, const u8 *u, const u8 *v, int row, int uv_row)
{
  u8 *const y_was = last_one, *const u_was = y_was + GAUGE_W * GAUGE_H, *const v_was = u_was + GAUGE_W * GAUGE_H / 4;
  u64 any = 0;
  for (int r = 0; r < PAIRS; r++) {
    const u8 *const now[] = { y + 2 * r * row, y + (2 * r + 1) * row, u + r * uv_row, v + r * uv_row };
    u8 *const was[] = { y_was + 2 * r * GAUGE_W, y_was + (2 * r + 1) * GAUGE_W, u_was + r * GAUGE_W / 2, v_was + r * GAUGE_W / 2 };
    u64 is = rows_new(now, was, GROUPS);
    live.due[0][r] |= is; live.due[1][r] |= is; any |= is;
  }
  return any != 0;
}
static void draw_row(int n, u32 r, u64 which, const u8 *y, const u8 *u, const u8 *v)      /* its groups with a bit in `which` */
{
  u32 at = (TOP + r) * DIM_W;
  for (u32 g = 0, e; g < GROUPS; g = e + 1) {
    for (e = g; e < GROUPS && which >> e & 1; e++) ;
    if (e == g) continue;
    row_colours(in_it[n] + at + g * GROUP, y + g * GROUP, u + g * GROUP / 2, v + g * GROUP / 2, (int)((e - g) * GROUP), live.all_values);
    copy_groups((u32 *)live.va[n] + at + g * GROUP, in_it[n] + at + g * GROUP, e - g);
    live.written += e - g;
  }
}
/* The song's line, see player.h: over each picture before it is shown, whoever has drawn that. And at once into the one on show when it changes, as an iPhone sends nothing while its map stands still */
static u32 player_was; static u8 has_player[3]; static short has_at[3]; static u8 has_high[3];      /* where; */ /* which of our pictures have it */
/* One with rounded ends: its whole dots as they are, and those that are partly the map's mixed with that. They are read from the display's memory, which is slow: 4 or so in a row, and only while nothing of ours lies there yet, as they
 * would be mixed twice */
static void add_rounded(u32 *to, const u32 *s, int mixes)
{
  static u8 part[PLAYER_MOST][ROUND_MOST], whole[PLAYER_MOST]; static int known;
  int in = player_in(), high = player_high();
  if (known != player_design) {
    known = player_design;
    for (int y = 0; y < high; y++) { whole[y] = ROUND_MOST; for (int x = ROUND_MOST - 1; x >= 0; x--) { part[y][x] = (u8)player_part(in + x, y); if (part[y][x] == EDGE_PARTS) whole[y] = (u8)x; } }
  }
  for (int y = 0; y < high; y++, to += DIM_W, s += PLAYER_W) {
    int from = in + whole[y], end = PLAYER_W - from, a = (from + GROUP - 1) / GROUP * GROUP, b = end / GROUP * GROUP;
    for (int x = from; x < a; x++) to[x] = s[x];
    copy_groups(to + a, s + a, (u32)(b - a) / GROUP);
    for (int x = b; x < end; x++) to[x] = s[x];
    if (mixes) for (int x = 0; x < whole[y]; x++) if (part[y][x]) for (int k = 0; k < 2; k++) {
      int at = k ? PLAYER_W - 1 - in - x : in + x;
      u32 p = part[y][x], q = EDGE_PARTS - p, m = to[at], o = s[at];
      to[at] = (((m & 0xFF00FF) * q + (o & 0xFF00FF) * p) / EDGE_PARTS & 0xFF00FF) | (((m & 0xFF00) * q + (o & 0xFF00) * p) / EDGE_PARTS & 0xFF00) | 0xFF000000;
    }
  }
}
static void add_player(int n, volatile u32 *va, int fresh)      /* fresh: the map was just drawn there */
{
  const u32 *s = player_strip();
  int y = player_y, mixes = fresh || !has_player[n];
  has_player[n] = s != 0; has_at[n] = (short)y; has_high[n] = (u8)player_high();
  if (player_design != DESIGN_LINE) { if (s && va) add_rounded((u32 *)va + (TOP + (u32)y) * DIM_W + PLAYER_X, s, mixes); return; }
  if (s && va) for (u32 r = 0; r < PLAYER_H; r++) copy_groups((u32 *)va + (TOP + (u32)y + r) * DIM_W + PLAYER_X, s + r * PLAYER_W, PLAYER_W / GROUP);
}
static int rest(u32 *t)                                /* until the display has let go of the picture that was there before ours. 0: the car wants its layer */
{
  u32 all = dim_quick ? REST_QUICK_MS : REST_MS;
  if (!live.first && *t - live.last < all) Sleep(all - (*t - live.last));
  *t = took(TOOK_REST, *t);
  if (dim_quick && !live.first && *t - live.looked_at < 2 * REST_MS) return 1;      /* it was looked at right before the last picture was shown, and is again before this one is: once for each is enough here, and saves some ms */
  int is = still_ours(0);
  *t = took(TOOK_DRIVER, *t);
  return is;
}
static pace paced;                                     /* each picture that is shown counts, whichever way it was drawn */
static int show_next(u32 t)                            /* the picture that nobody sees yet is ready */
{
  int n = live.next, layer = live.map.layer;
  add_player(n, live.va[n], 1);
  __sync_synchronize();                                /* all of it is in the memory before the display is led there */
  t = took(TOOK_WRITE, t);
  if (!still_ours(1)) return DRAW_OVER;                /* once more: the car may have set its addresses while this was drawn, and they would be lost */
  if (live.first && !write_note(&live.map, live.at)) return DRAW_OVER;
  if (live.first) box_step("layer %d is led to the iPhone's map, from %x and %x", layer + 1, live.map.at[0], live.map.at[1]);
  if (!lead_ours(layer, live.at[n], live.at[n]) || (live.first && !is_led(layer, live.at[n], live.at[n]))) return DRAW_OVER;
  live.first = live.counted = 0; live.next = !n; live.before_place = live.last_place; live.last_place = n; live.chip_shows = live.by_chip[n];
  live.last = took(TOOK_DRIVER, t);
  pace_shown(&paced, live.last);
  return DRAW_DONE;
}
int dim_live_draw(const u8 *y, const u8 *u, const u8 *v, int row, int uv_row, int all_values)      /* GAUGE_W x GAUGE_H dots. Gives DRAW_ */
{
  int n = live.next;
  u32 t = GetTickCount();
  fade.since = 0;                                      /* the processor draws again, over what that needs */
  int is_new = something_new(y, u, v, row, uv_row);
  live.all += GAUGE_H * GROUPS; live.all_values = all_values;
  t = took(TOOK_COMPARE, t);
  int goes = !player_strip() && has_player[!n];        /* the song's line is on show, and is not to be there any more */
  if (!is_new && !live.first && !live.chip_shows && !goes && t - live.last < SAME_MS) return DRAW_SAME;      /* what is on show has all of it */
  u32 turn = live.round[n]++ % ANYWAY;
  if (!rest(&t)) return DRAW_OVER;
  if (has_player[n]) for (u32 r = (u32)has_at[n] / 2; r < ((u32)has_at[n] + has_high[n]) / 2; r++) live.due[n][r] = EVERY_GROUP;      /* the map is not there under it */
  for (u32 r = 0; r < PAIRS; r++) {
    u64 which = r % ANYWAY == turn ? EVERY_GROUP : live.due[n][r];
    if (!which) continue;
    live.due[n][r] = 0;
    for (u32 k = 0; k < 2; k++) draw_row(n, 2 * r + k, which, y + (2 * r + k) * (u32)row, u + r * (u32)uv_row, v + r * (u32)uv_row);
  }
  live.by_chip[n] = live.bare[n] = 0;                  /* every group of it was due, see chip_draws() */
  return show_next(t);
}
/* ---- the same place, drawn by somebody else than the processor: the unit's scaler, see second.c ---- */
static u32 chip_place(int n) { return live.at[n] + TOP * DIM_W * DOT; }
static void chip_draws(int n)                          /* so the next one by the processor has to be drawn whole */
{
  live.by_chip[n] = 1;
  for (int r = 0; r < PAIRS; r++) live.due[n][r] = EVERY_GROUP;
}
/* The display shows what is behind a dot whose fourth byte is not 255. This memory is slow for each access and not for each byte: byte by byte it took 35 to 40 ms in two cars (Stormbreaker, 30 December 2026). So sixteen dots at a
 * time are read, set and written. Better still is not to need it, see solid_begins() */
static struct { u32 n, ms; } solid_way;
static void make_solid(volatile u32 *va)
{
  u32 t = GetTickCount();
  fill_fourth((u32 *)va + TOP * DIM_W, GAUGE_W * GAUGE_H / GROUP);
  solid_way.ms += GetTickCount() - t;
  if (++solid_way.n == 32) { LOG("[dim] the fourth bytes of a picture take %u ms", solid_way.ms / solid_way.n); solid_way.n /= 2; solid_way.ms /= 2; }
}
int dim_solid_ms(void) { return live.solid == SOLID_BY_DISPLAY || solid_way.n < 4 ? 0 : (int)(solid_way.ms / solid_way.n) + 1; }
int dim_passes(void) { return live.solid; }
static int scaled_solid(int n, int solid)              /* the scaler has drawn into this one */
{
  live.bare[n] = solid && live.solid == SOLID_BY_DISPLAY;
  if (solid && !live.bare[n]) make_solid(n == 2 ? live.third : live.va[n]);
  return 1;
}
/* From a light map to a dark one, and back, it goes softly here, too (smooth.c does it for what the processor draws). Both pictures are in the display's memory, which is slow to read: they are read once, into
 * in_it, which nobody needs while the scaler draws. Meanwhile the map stands still. */
enum { SAMPLE = 16, READ_MOST_MS = 60, READ_LOOK = 32 };      /* one dot of so many each way tells the brightness; if reading both takes longer than that in this car, there is no soft change; so many rows are read between two looks at the clock */
static int light_in(int n)                             /* 0 to 255 */
{
  u32 sum = 0;
  for (u32 r = SAMPLE / 2; r < GAUGE_H; r += SAMPLE) for (u32 x = SAMPLE / 2; x < GAUGE_W; x += SAMPLE) {
    u32 dot = live.va[n][(TOP + r) * DIM_W + x];
    sum += ((dot & 255) + 2 * (dot >> 8 & 255) + (dot >> 16 & 255)) / 4;      /* the eye counts green most */
  }
  return (int)(sum / (GAUGE_W / SAMPLE * (GAUGE_H / SAMPLE)));
}
static int read_both(u32 t)                            /* 0: it takes too long */
{
  for (u32 r = 0; r < GAUGE_H; r++) {
    u32 at = (TOP + r) * DIM_W;
    for (int i = 0; i < 2; i++) copy_groups(in_it[i] + at, (const u32 *)live.va[i] + at, GROUPS);
    if (r % READ_LOOK || GetTickCount() - t <= READ_MOST_MS) continue;
    LOG("[dim] %u of %d rows were read in %u ms: too slow for a soft change, so there is none", r, GAUGE_H, GetTickCount() - t);
    fade.too_slow = 1;
    return 0;
  }
  return 1;
}
static int fade_begins(int n, int was)                 /* picture n is ready, and the other one is on show */
{
  int is = live.light = light_in(n);
  if (!live.chip_shows || fade.too_slow || (is - was < FADE_FROM && was - is < FADE_FROM)) return 0;
  u32 t = GetTickCount();
  if (!read_both(t)) return 0;
  LOG("[dim] the map changes from %d to %d of 255 in brightness: softly; both pictures were read in %u ms", was, is, GetTickCount() - t);
  fade.from = !n; fade.since = (t - FADE_STEP_MS) | 1;
  return 1;
}
static int fade_step(u32 t)
{
  static u32 row[GAUGE_W] __attribute__((aligned(16)));
  int n = live.next, from = fade.from;
  u32 gone = t - fade.since;
  fade.step_at = t;
  int share = gone < FADE_MS ? (int)(gone * MIX_ALL / FADE_MS) : MIX_ALL;
  for (u32 r = 0; r < GAUGE_H; r++) {
    u32 at = (TOP + r) * DIM_W;
    mix((u8 *)row, (const u8 *)(in_it[from] + at), (const u8 *)(in_it[!from] + at), share, sizeof row);
    if (live.bare[0] | live.bare[1]) for (u32 x = 0; x < GAUGE_W; x++) row[x] |= BLACK;      /* so each step has them, whatever the display does with them meanwhile */
    copy_groups((u32 *)live.va[n] + at, row, GROUPS);
  }
  if (share == MIX_ALL) fade.since = 0;
  live.all += GAUGE_H * GROUPS; live.written += GAUGE_H * GROUPS;
  return show_next(t);
}
int dim_live_fades(void) { return fade.since != 0; }
int dim_live_fade(void)
{
  u32 t = GetTickCount();
  if (t - fade.step_at < FADE_STEP_MS) return DRAW_SAME;
  return rest(&t) ? fade_step(t) : DRAW_OVER;
}
/* ---- as many as the display takes ----
 * With two pictures each new one has to wait until the display has let go of the one before: 17 ms, and only then it is drawn. With a third one it is drawn at once, into the one that was shown before the last two. Only the
 * display's own 60 a second are left to be kept: two in one of its refreshes would be one too many. Nothing else is different: the same layer, led in the same way, the same looks at it. */
enum { REFRESH_MS = 17 };
static int have_third(void)                            /* 0: there is none, and it goes on with two */
{
  static int never;
  if (live.third) return 1;
  if (never || !live.borrowed) return 0;
  never = 1;                                           /* until it has gone well */
  if (!third_was && !(third_was = ihu_alloc(BYTES))) return 0;
  live.third = map(live.at[0] + THIRD_AT, &live.third_how);
  if (!live.third) return 0;
  from_screen(third_was, live.third);
  live.third_kept = 1;
  for (u32 d = 0; d < BYTES / DOT; d++) live.third[d] = BLACK;
  u32 wrong = 0;
  for (u32 d = 0; d < BYTES / DOT; d += CHECK_STEP) wrong += live.third[d] != BLACK;
  LOG("[dim] a third picture at %x%s", live.at[0] + THIRD_AT, wrong ? ": that memory does not keep what is written to it" : "");
  if (wrong) { to_screen(live.third, third_was); unmap(live.third, live.third_how); live.third = 0; live.third_kept = 0; return 0; }
  never = 0;
  live.last_place = !live.next; live.before_place = live.next;
  return 1;
}
static u32 place_at(int n) { return n == 2 ? live.at[0] + THIRD_AT : live.at[n]; }
static volatile u32 *place_va(int n) { return n == 2 ? live.third : live.va[n]; }
static int free_place(void) { return live.last_place == live.before_place ? (live.last_place + 1) % 3 : 3 - live.last_place - live.before_place; }      /* the display may still show the one before the last, until its next refresh: so neither of the two */
const volatile u32 *dim_live_dots(int next)            /* what is between the gauges now, or, with next, what is being drawn: GAUGE_W to a row. Slow to read */
{
  int n = live.third ? next ? free_place() : live.last_place : next ? live.next : !live.next;
  volatile u32 *va = place_va(n);
  return va ? va + TOP * DIM_W : 0;
}
void dim_live_player(void)                             /* often, on the thread that draws */
{
  u32 is = player_changes();
  if (is == player_was || live.first || fade.since) return;
  player_was = is;
  if (!player_strip()) return;                         /* it goes with the next picture */
  int n = live.third ? live.last_place : !live.next;
  add_player(n, place_va(n), 0);
}
u32 dim_live_due(void) { return pace_due(&paced); }
static int fast(dim_writer *write, void *about, int solid, u32 t)
{
  int n = free_place(), seen = dim_quick ? pace_seen(&paced, t) : 0;
  if (seen) { Sleep((u32)seen); t = GetTickCount(); }
  if (n < 2) chip_draws(n);
  if (!write(place_at(n) + TOP * DIM_W * DOT, about)) return DRAW_SAME;
  scaled_solid(n, solid);
  add_player(n, place_va(n), 1);
  __sync_synchronize();
  t = took(TOOK_WRITE, t);
  if (dim_quick) { int early = (int)(pace_due(&paced) - t); if (early > 0 && early <= REFRESH_MS + 1) Sleep((u32)early); }
  else if (t - live.last < REFRESH_MS) Sleep(REFRESH_MS - (t - live.last));
  t = took(TOOK_REST, t);
  if (!still_ours(1)) return DRAW_OVER;
  if (!lead_ours(live.map.layer, place_at(n), place_at(n))) return DRAW_OVER;
  live.first = live.counted = 0; live.chip_shows = 1; live.before_place = live.last_place; live.last_place = n; live.next = n == 0;      /* next, for the processor: not the one that is on show */
  live.all += GAUGE_H * GROUPS; live.written += GAUGE_H * GROUPS;
  live.last = took(TOOK_DRIVER, t);
  pace_shown(&paced, live.last);
  if (solid) solid_begins();
  return DRAW_DONE;
}
int dim_live_scaled(dim_writer *write, void *about, int solid)
{
  if (dim_quick && !live.first && !fade.since && have_third()) return fast(write, about, solid, GetTickCount());
  int n = live.next;
  u32 t = GetTickCount();
  if (!rest(&t)) return DRAW_OVER;
  chip_draws(n);
  if (!write(chip_place(n), about)) return DRAW_SAME;
  scaled_solid(n, solid);
  if (fade_begins(n, live.light)) return fade_step(GetTickCount());
  live.all += GAUGE_H * GROUPS; live.written += GAUGE_H * GROUPS;
  int is = show_next(t);
  if (is == DRAW_DONE && solid) solid_begins();
  return is;
}
/* Is what the chip draws the same picture as ours? It goes to the place that nobody sees yet, which was spoilt before that. In squares of 16 x 16 dots, of which each fourth row counts, the mean of each colour has to be near ours: a
 * scaler has its own way with edges. Squares with little in them would be right in the wrong place, too, and grey ones with red and blue exchanged: so there have to be some of the other kinds */
enum { SQUARE = 16, EACH_ROW = 4, NEAR = 30, LIVELY = 40, COLOURED = 45, SPOILT = 0x5AFF00FF, COLOURS = 3 };
int dim_live_try(dim_writer *write, void *about, const u8 *y, const u8 *u, const u8 *v, int row, int uv_row, int all_values, dim_check *c)
{
  static u32 now[GAUGE_W], ours_row[GAUGE_W];
  int n = live.next, off[COLOURS] = { 0 };
  memset(c, 0, sizeof *c);
  u32 t = GetTickCount();
  if (live.first || !live.va[n] || !rest(&t)) return 0;      /* the display may still show it for a moment */
  volatile u32 *at = live.va[n] + TOP * DIM_W;
  chip_draws(n);
  for (u32 r = 0; r < GAUGE_H; r += EACH_ROW) for (u32 x = 0; x < GAUGE_W; x++) at[r * DIM_W + x] = SPOILT;
  __sync_synchronize();
  if (!write(chip_place(n), about)) return 0;
  for (u32 top = 0; top < GAUGE_H; top += SQUARE) {
    static int sum[GAUGE_W / SQUARE][2][COLOURS], least[GAUGE_W / SQUARE], most[GAUGE_W / SQUARE];
    memset(sum, 0, sizeof sum);
    for (u32 s = 0; s < GAUGE_W / SQUARE; s++) { least[s] = BLACK >> 24; most[s] = 0; }
    for (u32 r = top; r < top + SQUARE; r += EACH_ROW) {
      row_colours(ours_row, y + r * (u32)row, u + r / 2 * (u32)uv_row, v + r / 2 * (u32)uv_row, GAUGE_W, all_values);
      for (u32 x = 0; x < GAUGE_W; x++) now[x] = at[r * DIM_W + x];
      for (u32 x = 0; x < GAUGE_W; x++) {
        u32 s = x / SQUARE;
        const u8 *is = (const u8 *)&now[x], *wanted = (const u8 *)&ours_row[x];
        c->clear += is[COLOURS] != BLACK >> 24; c->untouched += now[x] == SPOILT;
        for (int k = 0; k < COLOURS; k++) { sum[s][0][k] += is[k]; sum[s][1][k] += wanted[k]; }
        if (wanted[1] < least[s]) least[s] = wanted[1];
        if (wanted[1] > most[s]) most[s] = wanted[1];
      }
    }
    for (u32 s = 0; s < GAUGE_W / SQUARE; s++) {
      enum { DOTS = SQUARE * SQUARE / EACH_ROW };
      int wrong = 0, blue = sum[s][1][0] / DOTS, red = sum[s][1][COLOURS - 1] / DOTS;
      for (int k = 0; k < COLOURS; k++) { int d = (sum[s][0][k] - sum[s][1][k]) / DOTS; off[k] += d; wrong |= d > NEAR || d < -NEAR; }
      int lively = most[s] - least[s] >= LIVELY, coloured = red - blue >= COLOURED || blue - red >= COLOURED;
      c->squares++; c->wrong += wrong; c->lively += lively; c->lively_wrong += lively && wrong; c->coloured += coloured; c->coloured_wrong += coloured && wrong;
    }
  }
  for (int k = 0; k < COLOURS; k++) c->off[k] = off[k] / c->squares;
  return 1;
}
void dim_live_took(u32 ms[TOOK_ALL]) { memcpy(ms, live.took, sizeof live.took); memset(live.took, 0, sizeof live.took); }
int dim_live_look(void) { return GetTickCount() - live.looked_at < LOOK_MS || still_ours(1); }      /* between two pictures. 0: it is over */
void dim_live_car(u32 *changes, u32 *led)              /* what the car has done with its layer since this was asked last, at least: shown its other picture, set its addresses */
{
  *changes = live.changes; *led = live.led;
  live.changes = live.led = 0;
}
const u8 *dim_live_last(void) { return live.first || live.chip_shows ? 0 : last_one; }      /* what is between the gauges now: y, u, v, without gaps; 0: nothing of ours yet, or nobody knows */
int dim_live_hidden(void) { return live.hidden; }      /* at the last look the car did not show its map, and so not ours either */
u32 dim_live_share(void)                               /* of 100 dots so many were written since this was asked last */
{
  enum { HUNDRED = 100 };
  u32 share = live.all / HUNDRED ? live.written / (live.all / HUNDRED) : 0;
  live.written = live.all = 0;
  return share;
}
/* The page's label is drawn over CarPlay's picture, and the owner saw nothing of it. The page's layer lies above the one with the picture (the orders, 28 December 2026). So is the label in that layer's memory, or not?
 * Not there: the unit does not put our window into it. There: the chip does not show it. Nothing is written */
void dim_live_over(void)
{
  enum { PAGE = 0, SIDE = 16, LOOKS_MOST = 6 };        /* the layer; so many dots each way are looked at; and so often, until the app ends */
  static int looks;
  static const struct { const char *what; u32 x, y; } SPOT[] = { { "our label", 524, 76 }, { "CarPlay", 300, 200 }, { "the unit's own bar", 376, 20 } };      /* on the whole screen */
  enum { SPOTS = sizeof SPOT / sizeof *SPOT };
  static const u8 WANTED[] = { MODE, ROW, ALPHA, WIDE, HIGH, AT_X, AT_Y };
  u32 order[2] = { 0, 0 }, at[2] = { 0, 0 }, is[PARTS] = { 0 };
  if (looks >= LOOKS_MOST || !read_now(PAGE, order, at)) return;
  looks++;
  for (u32 i = 0; i < sizeof WANTED; i++) if (!read_one(number_of(PAGE, WANTED[i]), &is[WANTED[i]])) return;
  LOG("[over] orders %x and %x; layer %d: %u x %u at %u,%u, row %u, mode %x, alpha %x, pictures at %x and %x", order[0], order[1], PAGE + 1, is[WIDE], is[HIGH], is[AT_X], is[AT_Y], is[ROW], is[MODE], is[ALPHA], at[0], at[1]);
  if (is[WIDE] != MIDDLE_W || is[HIGH] != MIDDLE_H || is[ROW] != MIDDLE_W || is[AT_X] || is[AT_Y] || (is[MODE] & KIND_BITS) != PLAIN) { LOG("[over] this is not the layer that the page was in"); return; }
  for (int n = 0; n < 2; n++) {
    int how;
    volatile u32 *va = map(at[n], &how);
    if (!va) return;
    for (u32 s = 0; s < SPOTS; s++) {
      u32 solid = 0, first = va[SPOT[s].y * MIDDLE_W + SPOT[s].x];
      for (u32 k = 0; k < SIDE * SIDE; k++) solid += va[(SPOT[s].y + k / SIDE) * MIDDLE_W + SPOT[s].x + k % SIDE] >> 24 != 0;
      LOG("[over] picture %d, %s: %u of %u dots are not see-through, the first is %08x", n + 1, SPOT[s].what, solid, SIDE * SIDE, first);
    }
    unmap(va, how);
    if (how == MAP_THERE) looks = LOOKS_MOST;          /* had this way it stays until the app ends: once is enough */
  }
}
int dim_live_close(void)                               /* 0: the car's map is not back. Then our two pictures stay where they are, and the note, too */
{
  int is_back = 1;
  fade.since = 0;
  if (led_away) {
    is_back = lead_back(live.map.layer, live.map.at, live.at) && (!passes || looks_again(live.map.layer));
    if (is_back) { forget_note(); box_step("layer %d is the car's again, at %x and %x", live.map.layer + 1, live.map.at[0], live.map.at[1]); Sleep(SETTLE_MS); }
  }
  if (is_back) let_go();
  close_driver();
  dim_on = 0;
  return is_back;
}
void dim_crash(void)                                   /* the app is about to end, on any thread: the layer goes back as fast as possible */
{
  static volatile int busy;
  dying = 1;
  if (!led_away || busy || driver == INVALID_HANDLE_VALUE) return;
  busy = 1;
  lead((int)led.layer, led.was[0], led.was[1]);
  int one = passes;                                    /* another thread may set it to 0 just now */
  if (one) pass_over(one - 1, 0);                      /* the mark for it stays, and the next start looks */
  busy = 0;
}

/* ---- for the page, on its thread ---- */
void dim_start(void)
{
  if (box_end_was != BOX_WELL && carplay_marked(PASSES)) went_down();
  if ((GetFileAttributesW(path_of(NOTE)) != INVALID_FILE_ATTRIBUTES || carplay_marked(PASSES)) && claim()) begin(0);
}
void dim_turn(int way)
{
  if (!way) wanted = 0;
  if (!way || carplay_live > LIVE_NO || !claim()) return;      /* one at a time: the one before may still be on its way out. And not under CarPlay's picture */
  wanted = 1; dim_state = DIM_LOOKS; dim_way = 0;
  begin(way == 2 ? 2 : 1);
}
void dim_seen(int yes) { LOG("[dim] the owner %s the test picture, way %d", yes ? "HAS SEEN" : "has NOT seen", dim_way); }
int dim_says(void)
{
  u32 since = waits_since;
  return since && (int)(GetTickCount() - since) > STUCK_MS ? DIM_STUCK : dim_state;
}
void dim_end(void)
{
  wanted = 0;
  if (led_away && claim()) begin(0);                   /* it could not be led back: once more, before our memory goes with the app */
  for (u32 t = GetTickCount(); dim_on && GetTickCount() - t < END_MS;) Sleep(NAP_MS);
  if (dim_on) LOGE("[dim] the display driver has not answered yet");
}
