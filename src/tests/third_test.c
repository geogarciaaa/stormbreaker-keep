/* tests/third_test.c - the third picture on the driver display (view/dim.c, fast()), on the PC: against a stand-in for the unit's display driver and its memory.
 *   python tests/keep.py
 * Shown: which place is drawn into while the display still shows another one, how many pictures fit into a second, and that all is as it was at the end. Not shown: the car's display itself. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <ihu/ihu.h>
static unsigned now_ms = 100000;
static unsigned test_clock(void) { return now_ms; }
#undef GetTickCount
#define GetTickCount test_clock
#undef Sleep
static void later(unsigned ms);
#define Sleep(ms) later(ms)
#undef wsprintfW
#define wsprintfW(to, ...) (*(to) = 0)
#undef CreateFileW
#undef WriteFile
#undef ReadFile
#undef CloseHandle
#undef DeleteFileW
#undef GetFileAttributesW
#undef GetLastError
#define INVALID ((HANDLE)(intptr_t)-1)
#ifndef INVALID_FILE_ATTRIBUTES
#define INVALID_FILE_ATTRIBUTES 0xFFFFFFFFu
#endif
static unsigned char disk[64]; static unsigned disk_n; static int note_there;
#define CreateFileW(...) ((HANDLE)(intptr_t)5)
static int put_file(const void *p, unsigned n, DWORD *done) { memcpy(disk, p, n); disk_n = n; *done = n; note_there = 1; return 1; }
static int get_file(void *p, unsigned n, DWORD *got) { *got = note_there && disk_n <= n ? disk_n : 0; memcpy(p, disk, *got); return 1; }
#define WriteFile(h, p, n, d, o) put_file(p, n, d)
#define ReadFile(h, p, n, d, o) get_file(p, n, d)
#define CloseHandle(h) ((void)(h), 1)
#define DeleteFileW(p) ((void)(p), note_there = 0, 1)
#define GetFileAttributesW(p) ((void)(p), note_there ? 0u : INVALID_FILE_ATTRIBUTES)
#define GetLastError() 0u
#include "../view/dim.c"
static u32 line_is[PLAYER_W * PLAYER_H]; static const u32 *line_now; static u32 line_changes; const u32 *player_strip(void) { return line_now; } u32 player_changes(void) { return line_changes; }
static void line(u32 colour) { for (int i = 0; i < PLAYER_W * PLAYER_H; i++) line_is[i] = colour; line_now = colour ? line_is : 0; line_changes++; }
static int line_on_show(u32 colour) { const volatile u32 *d = dim_live_dots(0); int n = 0, beside = 0; for (int y = PLAYER_Y - 2; y < PLAYER_Y + PLAYER_H + 2; y++) for (int x = PLAYER_X - 2; x < PLAYER_X + PLAYER_W + 2; x++) { int in = y >= PLAYER_Y && y < PLAYER_Y + PLAYER_H && x >= PLAYER_X && x < PLAYER_X + PLAYER_W, is = d[y * GAUGE_W + x] == colour; n += in && is; beside += !in && is; } return n == PLAYER_W * PLAYER_H && !beside; }

static int checks, fails;
static void check(const char *what, int ok) { checks++; if (!ok) fails++; printf("%s %s\n", ok ? "ok   " : "FAIL ", what); }

/* ---- the unit: its memory, its registers, and a display that takes new addresses over at each refresh ---- */
enum { LAYER_MAP = 2, LAYER_FREE = 5, CARS = 0x100000 };
static u8 *memory_is;                                  /* below 4 GB, so that an address fits into a word */
static u32 at_map[2], at_free[2], regs[0x400], showing, torn, late, refreshes, last_refresh, no_driver;
static void refresh(void) { u32 at = regs[LAYER_1 + LAYER_MAP * NEXT_LAYER + PICTURE_1]; refreshes++; showing = at; }
static void later(unsigned ms) { while (ms--) { now_ms++; if ((now_ms * 60) / 1000 != last_refresh) { last_refresh = (now_ms * 60) / 1000; refresh(); } } }
static BOOL device(HANDLE h, DWORD what, const void *in, DWORD n, void *out, DWORD m, DWORD *got, void *o)
{
  const u32 *w = in; (void)h; (void)n; (void)m; (void)o;
  if (got) *got = 4;
  if (no_driver) return 0;
  if (what == CALL_VERSION) { if (out) *(u32 *)out = 1; return 1; }
  if (what == CALL_READ) { *(u32 *)out = regs[w[0]]; return 1; }
  if (what == CALL_WRITE) { for (u32 i = 0; i < w[0]; i++) regs[w[1 + 3 * i]] = w[2 + 3 * i]; return 1; }
  return 0;
}
static BOOL ask(HANDLE h, DWORD what, void *in, DWORD n, void *out, DWORD m, DWORD *got) { (void)h; (void)n; (void)m; (void)got; if (what == MAP_IT) *(u32 *)out = *(u32 *)in; return 1; }
static BOOL peek(HANDLE h, const void *p, void *to, DWORD n, DWORD *got) { (void)h; memcpy(to, p, n); *got = n; return 1; }
static void *room_for(void *a, DWORD b, DWORD c, DWORD d) { (void)a; (void)b; (void)c; (void)d; return 0; }
static HANDLE load_it(const wchar_t *n) { (void)n; return (HANDLE)(intptr_t)3; }
void *dll_function(HANDLE dll, const char *name)
{
  (void)dll;
  if (!strcmp(name, "DeviceIoControl")) return device;
  if (!strcmp(name, "KernelLibIoControl")) return ask;
  if (!strcmp(name, "ReadProcessMemory")) return peek;
  if (!strcmp(name, "VirtualAlloc")) return room_for;
  if (!strcmp(name, "LoadKernelLibrary")) return load_it;
  return 0;
}
HANDLE dll_load(const char *name) { (void)name; return (HANDLE)(intptr_t)3; }
const wchar_t *g_data = L""; wchar_t g_base[260];
volatile int carplay_live;
void *ihu_alloc(size_t n) { return aligned_alloc(64, (n + 63) & ~(size_t)63); }
void *fake_function(HANDLE dll, const wchar_t *name) { (void)dll; (void)name; return 0; }
void log_line(int level, const char *f, ...) { (void)level; (void)f; }
void box_step(const char *f, ...) { (void)f; }
int carplay_mark(const wchar_t *n, int on) { (void)n; (void)on; return 1; }
HANDLE thread_start(const char *n, DWORD (*f)(void *), void *a, unsigned s, int p) { (void)n; (void)f; (void)a; (void)s; (void)p; return 0; }
void row_colours(u32 *to, const u8 *y, const u8 *u, const u8 *v, int n, int all) { (void)u; (void)v; (void)all; for (int i = 0; i < n; i++) to[i] = BLACK | y[i] * 0x10101u; }
void fill_fourth(u32 *at, u32 n) { for (u32 i = 0; i < n * GROUP; i++) at[i] |= 0xFF000000; }
void copy_groups(u32 *to, const u32 *from, u32 n) { memcpy(to, from, n * GROUP * 4); }
u64 rows_new(const u8 *const now[4], u8 *const was[4], int n) { (void)now; (void)was; (void)n; return ~(u64)0; }
void mix(u8 *to, const u8 *a, const u8 *b, int share, u32 n) { (void)b; (void)share; memcpy(to, a, n); }

static u32 *words(u32 at) { return (u32 *)(uintptr_t)at; }
static u32 sum(u32 at, u32 bytes) { u32 s = 1; for (u32 i = 0; i < bytes / 4; i++) s = (s ^ words(at)[i]) * 16777619u; return s; }
static void set_layer(int n, u32 w, u32 h, u32 a, u32 b) { u32 *l = regs + LAYER_1 + n * NEXT_LAYER; l[MODE] = PLAIN; l[ROW] = l[WIDE] = w; l[HIGH] = h; l[PICTURE_1] = a; l[PICTURE_2] = b; }
static u32 paint;
static int draws(u32 to, void *about)                  /* what the scaler does: 5 ms. Never into what the display shows */
{
  (void)about;
  u32 base = to - TOP * DIM_W * DOT;
  torn += base == showing || base == regs[LAYER_1 + LAYER_MAP * NEXT_LAYER + PICTURE_1];
  u32 *p = words(to); paint++;
  for (u32 i = 0; i < GAUGE_W * GAUGE_H; i++) p[i] = BLACK | paint;
  later(5);
  torn += base == showing;
  return 1;
}
/* as gauge.c does it: while a soft change goes on nothing else is drawn */
static int show_one(void) { while (dim_live_fades()) { dim_live_fade(); later(5); } return dim_live_scaled(draws, 0, 0) == DRAW_DONE; }
static u8 grey[GAUGE_W * GAUGE_H];
int main(void)
{
  u32 bytes = MIDDLE_W * MIDDLE_H * 4, all = 4 * bytes;
  memory_is = mmap(0, all + PAGE, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_32BIT, -1, 0);
  if (memory_is == MAP_FAILED) { printf("no memory below 4 GB\n"); return 1; }
  u32 base = (u32)(uintptr_t)memory_is;
  for (u32 i = 0; i < all / 4; i++) words(base)[i] = i * 2654435761u;
  at_free[0] = base; at_free[1] = base + bytes; at_map[0] = base + 2 * bytes; at_map[1] = at_map[0] + BYTES;
  regs[HEAD[RULE]] = ORDERS_COUNT; regs[HEAD[ORDER_A]] = 1; regs[HEAD[ORDER_B]] = LAYER_MAP + 1;
  set_layer(0, MIDDLE_W, MIDDLE_H, base + 3 * bytes - 2 * PAGE, base + 3 * bytes); set_layer(LAYER_MAP, DIM_W, DIM_H, at_map[0], at_map[1]); set_layer(LAYER_FREE, MIDDLE_W, MIDDLE_H, at_free[0], at_free[1]);
  u32 was = sum(base, 2 * bytes), car = sum(at_map[0], 2 * BYTES);

  for (int again = 0; again < 2; again++) {
    int is = dim_live_open(); check("the display is had", is == DIM_OFF); if (is != DIM_OFF) { printf("%d\n", is); return 1; }
    for (int i = 0; i < 4; i++) { check("the processor draws at first", dim_live_draw(grey, grey, grey, GAUGE_W, GAUGE_W / 2, 1) == DRAW_DONE); later(20); }
    dim_quick = 0; int n = 0; u32 end = now_ms + 5000; while (now_ms < end) n += show_one(); printf("      two pictures: up to %d a second\n", n / 5); check("two pictures: never into the one on show", !torn && n / 5 >= 35);
    dim_quick = 1; n = 0; end = now_ms + 10000; u32 r = refreshes; while (now_ms < end) n += show_one();
    printf("      three pictures: up to %d a second, on a display with %u\n", n / 10, (refreshes - r) / 10); check("three pictures: 55 at least, and never into the one on show", n / 10 >= 55 && n / 10 <= 60 && !torn && live.third);
    { const volatile u32 *d = dim_live_dots(0); check("what is on show is known", d && d[5] == (BLACK | paint) && (u32)(uintptr_t)d - TOP * DIM_W * DOT == regs[LAYER_1 + LAYER_MAP * NEXT_LAYER + PICTURE_1]); }
    /* the song's line, whoever draws the map */
    line(0xFF112233); int whole = 1; for (int i = 0; i < 9; i++) { show_one(); whole &= line_on_show(0xFF112233); } check("the song's line is in each of the three pictures", whole && !torn);
    line(0xFF445566); dim_live_player(); check("another one is there at once, while the map stands still", line_on_show(0xFF445566)); whole = 1; for (int i = 0; i < 4; i++) { show_one(); whole &= line_on_show(0xFF445566); } check("and in the next ones", whole);
    line(0); dim_live_player(); for (int i = 0; i < 3; i++) show_one(); check("it goes with the next picture", !line_on_show(0xFF445566) && dim_live_dots(0)[PLAYER_Y * GAUGE_W + PLAYER_X] == (BLACK | paint)); dim_quick = 0; for (int i = 0; i < 4; i++) { dim_live_draw(grey, grey, grey, GAUGE_W, GAUGE_W / 2, 1); later(20); }
    line(0xFF778899); whole = 1; for (int i = 0; i < 4; i++) { later(120); dim_live_draw(grey, grey, grey, GAUGE_W, GAUGE_W / 2, 1); whole &= line_on_show(0xFF778899); later(20); } line(0xFF99AABB); dim_live_player(); check("the same when the processor draws", whole && line_on_show(0xFF99AABB));
    line(0); for (int i = 0; i < 2; i++) { dim_live_draw(grey, grey, grey, GAUGE_W, GAUGE_W / 2, 1); later(20); } check("and the map is there again under it", dim_live_dots(0)[PLAYER_Y * GAUGE_W + PLAYER_X] == BLACK && dim_live_dots(0)[(PLAYER_Y + PLAYER_H - 1) * GAUGE_W + PLAYER_X + PLAYER_W - 1] == BLACK); dim_quick = 1; for (int i = 0; i < 6; i++) show_one();
    /* the car sets its own addresses in between, as it does now and then */
    regs[LAYER_1 + LAYER_MAP * NEXT_LAYER + PICTURE_1] = at_map[1]; regs[LAYER_1 + LAYER_MAP * NEXT_LAYER + PICTURE_2] = at_map[0]; later(30);
    { int is_quick = dim_quick, bad = 0, n = 0; dim_quick = 1; for (int i = 0; i < 20; i++) { bad += dim_live_scaled(draws, 0, 1) != DRAW_DONE; later(20); const volatile u32 *d = dim_live_dots(0); for (u32 k = 0; k < GAUGE_W * GAUGE_H; k += 7) n += d[k] >> 24 != 255; }
      check("a scaler that leaves the fourth bytes empty: they are set in each picture, one way and the other", !bad && !n && solid_way.n == 2 * SOLID_TRIES); dim_quick = is_quick; }
    check("the car takes its layer back once: ours is there again", dim_live_scaled(draws, 0, 0) == DRAW_DONE && is_our(regs[LAYER_1 + LAYER_MAP * NEXT_LAYER + PICTURE_1], live.at)); later(20);
    dim_quick = 0; for (int i = 0; i < 30; i++) show_one(); check("back to two pictures, in the middle of it", !torn);
    dim_quick = 1; for (int i = 0; i < 31 + again; i++) show_one(); check("and to three", !torn);
    for (int i = 0; i < 5; i++) { dim_live_draw(grey, grey, grey, GAUGE_W, GAUGE_W / 2, 1); later(3); } check("and to the processor", !torn);
    for (int i = 0; i < 32; i++) show_one();
    u32 on_it = regs[LAYER_1 + LAYER_MAP * NEXT_LAYER + PICTURE_1]; note noted; memcpy(&noted, disk, sizeof noted);
    check("the note for the next start knows each of the three", note_there && is_our(on_it, noted.ours) && is_our(live.at[0] + THIRD_AT, noted.ours) && is_our(noted.ours[1], noted.ours));
    check("it ends: the car's map is there again", dim_live_close() && !note_there && !is_our(regs[LAYER_1 + LAYER_MAP * NEXT_LAYER + PICTURE_1], live.at) && regs[LAYER_1 + LAYER_MAP * NEXT_LAYER + PICTURE_1] == at_map[1]);
    check("and all of the borrowed memory is as it was, to the last dot", sum(base, 2 * bytes) == was && sum(at_map[0], 2 * BYTES) == car);
    later(100);
  }
  printf("%d checks, %d failed\n", checks, fails);
  return fails != 0;
}
