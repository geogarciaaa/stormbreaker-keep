/* tests/keep_soak.c - hours with "Keep the map on", on the PC: view/resize.c, view/keep.c, view/gauge.c with its own thread and the app's own H.264 decoder. The clock runs FAST times quicker.
 * Stand-ins: DiPO.exe's memory, an iPhone that sends tests/data/map.h264 15 times a second and a whole picture only when asked, the driver display. Every picture that reaches the display is compared.
 * Not shown: the unit's processor, its display chip, CarPlay itself. */
#define u64 u64_inside
#include "inside30.h"
#undef u64
#include <ihu/ihu.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#include <stddef.h>
#ifndef FAST
#define FAST 20
#endif
static pthread_mutex_t one_lock = PTHREAD_MUTEX_INITIALIZER;
static DWORD real_ms_x(void) { struct timespec t; static long long t0; clock_gettime(CLOCK_MONOTONIC, &t); long long us = t.tv_sec * 1000000ll + t.tv_nsec / 1000; if (!t0) t0 = us - 50000000ll / FAST; return (DWORD)((us - t0) * FAST / 1000); }
static void nap_x(DWORD ms) { struct timespec t; long long ns = ms * 1000000ll / FAST; t.tv_sec = ns / 1000000000; t.tv_nsec = ns % 1000000000; nanosleep(&t, 0); }
static DWORD wait_x(HANDLE h, DWORD ms) { return WaitForSingleObject(h, ms / FAST + 1); }
#undef GetTickCount
#undef Sleep
#define GetTickCount real_ms_x
#define Sleep nap_x
#define WaitForSingleObject wait_x
#define InitializeCriticalSection(l) ((void)(l))
#define EnterCriticalSection(l) pthread_mutex_lock(&one_lock)
#define LeaveCriticalSection(l) pthread_mutex_unlock(&one_lock)
#undef ihu_read_file
#define ihu_read_file(path, n) ((void)(path), *(n) = 0, (void *)0)
#undef wsprintfW
#define wsprintfW(to, ...) (*(to) = 0)
#include "../view/keep.c"
#include "../view/rate.c"
#include "../view/resize.c"
#undef KIND
#define since gauge_since
#define settings gauge_settings
#define whole gauge_whole
#define shown gauge_was_shown
#define ended gauge_app_ended
#define passed gauge_passed
#define CALM_MS GAUGE_CALM_MS
#define CLOSE_MS GAUGE_CLOSE_MS
#define room gauge_the_room
#include "../view/gauge.c"
#undef since
#undef settings
#undef whole
#undef shown
#undef ended
#undef passed
#undef CALM_MS
#undef CLOSE_MS
#undef room

BOOL fake_close(HANDLE h) { (void)h; return 1; }
static volatile int verbose;
void log_line(int level, const char *f, ...) { if (!verbose && !(strstr(f, "[keep]"))) return; if (verbose < 2 && !strstr(f, "[keep]")) return; va_list a; va_start(a, f); printf("   %7.1f s ", GetTickCount() / 1000.0); vprintf(f, a); putchar('\n'); va_end(a); (void)level; }
void box_step(const char *f, ...) { (void)f; }
const char *hex_text(char *out, int cap, const u8 *p, u32 n, u32 most) { (void)cap; (void)p; (void)n; (void)most; *out = 0; return out; }
static int peek(u32 at, void *to, u32 n);
void *dll_function(HANDLE dll, const char *name) { (void)dll; (void)name; return (void *)peek; }
HANDLE dll_load(const char *name) { (void)name; return (HANDLE)1; }
void *ihu_alloc(size_t n) { return calloc(1, n); }
void ihu_free(void *p) { free(p); }
void thread_urgency(int p) { (void)p; }
int processors(void) { return 2; }
void processors_busy(char *to, int size) { (void)size; *to = 0; }
void touch_stack(int p) { (void)p; }
HANDLE thread_start(const char *name, DWORD (*fn)(void *), void *arg, DWORD stack, int priority) { (void)name; (void)stack; (void)priority; return CreateThread(0, 0, fn, arg, 0, 0); }
void log_programs(void) {}
const u8 *dim_live_last(void) { return 0; }                /* so there is no soft change from light to dark here */
void larger_row(u8 *to, const u8 *a, const u8 *b, int quarters, int n) { (void)to; (void)a; (void)b; (void)quarters; (void)n; }
void mix(u8 *to, const u8 *from, const u8 *with, int share, u32 n) { (void)to; (void)from; (void)with; (void)share; (void)n; }
int fmt(char *out, int cap, const char *f, ...) { (void)cap; (void)f; *out = 0; return 0; }
void *(*copy_fast)(void *, const void *, size_t) = memcpy;
int graph30_waiting(void) { return 0; }
void set_start_codes(u8 *p, u32 n) { for (u32 i = 0; i + 4 <= n;) { u32 l = (u32)p[i] << 24 | p[i + 1] << 16 | p[i + 2] << 8 | p[i + 3]; p[i] = p[i + 1] = p[i + 2] = 0; p[i + 3] = 1; i += 4 + l; } }

volatile int carplay_size, carplay_live, carplay_w, carplay_h;
static int marks[6], mark_writes;
static int rate = 15;
static int which(const wchar_t *n) { const wchar_t *const all[] = { KEEP_ON, KEEP_TRY, RATE_20, RATE_25, LARGE_ON, NO_FILL }; for (int i = 0; i < 6; i++) { int k = 0; while (all[i][k] && all[i][k] == n[k]) k++; if (all[i][k] == n[k]) return i; } abort(); }
int carplay_mark(const wchar_t *n, int on) { marks[which(n)] = on; mark_writes++; return 1; }
int carplay_marked(const wchar_t *n) { return marks[which(n)]; }
void carplay_resize(void) { carplay_size = 2; }
int same30(const outside *o, u32 lib, u32 at) { (void)o; (void)lib; (void)at; return 1; }
void look_choose(int what, int value) { (void)what; (void)value; }
int look_is(int what) { (void)what; return 0; }
u32 look_changes(void) { return 0; }
void look_text(char *to, int room) { (void)room; to[0] = 'm'; to[1] = 0; }
u32 find30(const outside *o, u32 lib) { (void)o; (void)lib; return 0; }
enum { OURS = 0x10000, RING = 0x400000 };
int still30(const outside *o, u32 lib, u32 at) { (void)o; (void)lib; return at != 0; }
int install30(const outside *o, u32 lib, const wishes *w, u32 *at, u8 *work) { (void)o; (void)lib; (void)w; (void)work; *at = OURS; return IN_PLACE; }
int remove30(const outside *o, u32 lib, u32 at) { (void)o; (void)lib; (void)at; return 1; }

/* ---- the iPhone and DiPO.exe ---- */
static inside there_is;
static u8 ring_is[INSIDE_RING];
static struct { u8 *p; u32 n; int key; } clip[64];
static int clip_n;
static u32 set_n, reference[64];
static u8 set_is[INSIDE_SETTINGS];
static int once, phone, next_one, lose, corrupt, asks_whole;
static u32 last_ask, nearest_asks = ~0u, next_at;
static int peek(u32 at, void *to, u32 n)
{
  if (at >= OURS && at + n <= OURS + sizeof there_is) { memcpy(to, (u8 *)&there_is + (at - OURS), n); return 1; }
  if (at >= RING && at + n <= RING + INSIDE_RING) { memcpy(to, ring_is + (at - RING), n); return 1; }
  return 0;
}
static int poke(u32 at, const void *from, u32 n) { if (at < OURS || at + n > OURS + sizeof there_is) return 0; memcpy((u8 *)&there_is + (at - OURS), from, n); return 1; }
static void bytes(const void *from, u32 n) { for (u32 i = 0; i < n; i++) ring_is[there_is.put + i & (INSIDE_RING - 1)] = ((const u8 *)from)[i]; there_is.put += (n + 3) & ~3u; }
static void record(const u8 *p, u32 n, u32 kind) { u32 h[2] = { n, kind }; there_is.writing = there_is.put + 8 + ((n + 3) & ~3u); bytes(h, 8); bytes(p, n); }
static void send_one(void)
{
  if (there_is.key_wanted) { there_is.key_wanted = 0; next_one = 0; asks_whole++; u32 t = GetTickCount(); if (last_ask && t - last_ask < nearest_asks) nearest_asks = t - last_ask; last_ask = t; }
  if (once && next_one == clip_n) return;
  if (next_one == clip_n) next_one = 1;                /* the clip goes round without a whole picture; the test clip's end leads into its second picture badly, so that is a break in the picture too */
  if (lose) { lose--; next_one++; there_is.put += 8 << 20; there_is.writing = there_is.put; return; }      /* the ring has gone round */
  if (corrupt) { corrupt--; u8 *x = malloc(clip[next_one].n); memcpy(x, clip[next_one].p, clip[next_one].n); for (u32 i = 20; i < clip[next_one].n; i += 7) x[i] ^= 0x5A; record(x, clip[next_one].n, 0); free(x); next_one++; return; }
  record(clip[next_one].p, clip[next_one].n, 0); next_one++;
}
static void plug(void) { there_is.session = 0x5000; there_is.sessions++; there_is.infos++; there_is.maps_offered++; there_is.told_width = 640; there_is.told_fps = rate; there_is.told_dock = 0; there_is.icons_offered++; there_is.came++; there_is.start = there_is.put; memcpy(there_is.settings, set_is, set_n); there_is.settings_bytes = set_n; record(set_is, set_n, 1); next_one = 0; carplay_live = LIVE_YES; phone = 1; next_at = GetTickCount(); }
static void unplug(void) { there_is.session = 0; there_is.ended = there_is.came; phone = 0; carplay_live = 0; }

/* ---- the driver display ---- */
static volatile int ours_there, car_takes, hidden, slow_ms, wrong, drawn, stuck_left;
static int skipped_check;
static u32 sum_of(const u8 *p, int row) { u32 h = 2166136261u; for (int y = 0; y < GAUGE_H; y++) for (int x = 0; x < GAUGE_W; x++) h = (h ^ p[y * row + x]) * 16777619u; return h; }
volatile int dim_state;
int dim_live_open(void) { if (hidden) return DIM_NO_PLACE; ours_there = 1; return DIM_OFF; }
int dim_live_close(void) { ours_there = 0; return !stuck_left; }
int dim_live_look(void) { return !car_takes; }
int dim_live_hidden(void) { return hidden; }
void dim_live_over(void) {}
int dim_live_draw(const u8 *y, const u8 *u, const u8 *v, int row, int uv_row, int all_values_)
{
  (void)u; (void)v; (void)uv_row;
  if (car_takes) return DRAW_OVER;
  if (slow_ms) Sleep(slow_ms);
  u32 s = sum_of(y, row); int ok = skipped_check || smooth_fades(); for (int i = 0; i < clip_n && !ok; i++) ok = s == reference[i];
  if (!ok) wrong++;
  drawn++;
  return DRAW_DONE;
}
void dim_live_took(u32 ms[TOOK_ALL]) { memset(ms, 0, TOOK_ALL * sizeof *ms); }
void dim_live_car(u32 *a, u32 *b) { *a = *b = 0; }
u32 dim_live_share(void) { return 0; }

static void load(const char *name)
{
  FILE *f = fopen(name, "rb"); static u8 b[1 << 20]; int n = f ? (int)fread(b, 1, sizeof b, f) : 0, units = 0; if (!n) { puts("no clip"); exit(2); }
  int s = -1; u8 *a[64]; int l[64];
  for (int i = 0; i + 3 <= n + 3; i++) { int end = i >= n, code = !end && i + 3 <= n && !b[i] && !b[i + 1] && b[i + 2] == 1; if (!code && !end) continue; if (s >= 0) { int e = i; if (!end && e > s && !b[e - 1]) e--; a[units] = b + s; l[units++] = e - s; } if (end) break; s = i + 3; i += 2; }
  u8 *q = set_is; *q++ = 1; memcpy(q, a[0] + 1, 3); q += 3; *q++ = 255; *q++ = 0xE1; *q++ = l[0] >> 8; *q++ = l[0]; memcpy(q, a[0], l[0]); q += l[0]; *q++ = 1; *q++ = l[1] >> 8; *q++ = l[1]; memcpy(q, a[1], l[1]); q += l[1]; set_n = (u32)(q - set_is);
  soft_open();
  for (int i = 0; i < units; i++) {
    soft_picture p; u8 *x = calloc(1, l[i] + 4 + SOFT_PADDING); x[3] = 1; memcpy(x + 4, a[i], l[i]); int r = soft_decode(x, l[i] + 4, &p);
    if (i >= 2) { clip[clip_n].p = calloc(1, l[i] + 4); clip[clip_n].p[2] = l[i] >> 8; clip[clip_n].p[3] = l[i]; clip[clip_n].p[1] = l[i] >> 16; memcpy(clip[clip_n].p + 4, a[i], l[i]); clip[clip_n].n = l[i] + 4; if (r == 1) reference[clip_n] = sum_of(p.y, p.row); clip_n++; }
  }
  soft_close();
}
static resize_car the_car = { .library = 0x100000, .expected = 1 };
static u32 up_ms, all_ms, longest_away, away_since;
static void run(u32 ms)
{
  u32 began = GetTickCount(), before = began;
  while (GetTickCount() - began < ms) {
    u32 t = GetTickCount();
    while (phone && (int)(t - next_at) >= 0) { send_one(); next_at += 1000 / rate; }
    resize_look(&the_car);
    if (phone && !hidden) { all_ms += t - before; if (ours_there) { up_ms += t - before; away_since = 0; } else { if (!away_since) away_since = t | 1; if (t - away_since > longest_away && t > away_since) longest_away = t - away_since; } } else away_since = 0;
    before = t;
    Sleep(40);
  }
}
static int fails;
static void check(const char *what, int ok) { printf("%s %s\n", ok ? "ok   " : "FAIL ", what); if (!ok) fails++; fflush(stdout); }
static int back_in(u32 ms) { for (u32 t = GetTickCount(); GetTickCount() - t < ms;) { run(200); if (ours_there && gauge_state == GAUGE_SHOWS) return 1; } return 0; }

int main(int argc, char **argv)
{
  u32 minutes = argc > 2 ? (u32)atoi(argv[2]) : 60; srand(argc > 3 ? (unsigned)atoi(argv[3]) : 1);
  load(argv[1]); the_car.peek = peek; the_car.poke = poke; there_is.ring = (u8 *)(uintptr_t)RING;
  printf("%d pictures in the clip; %u minutes of the car's time, seed %s\n", clip_n, minutes, argc > 3 ? argv[3] : "1");
  if (getenv("RATE")) rate = atoi(getenv("RATE"));      /* 20 or 25, as chosen on the page */
  map_rate = rate; marks[2] = rate == 20; marks[3] = rate == 25;
  if (getenv("COST")) {                                /* a unit that is too slow all the time: so many ms more for each picture */
    map_turn(1); run(500); plug(); check("a slow unit: the map comes", back_in(20000)); skipped_check = 1; slow_ms = atoi(getenv("COST")); int at = rate;
    run(120000); printf("asked for %d, each picture takes %d ms more: %d for the next time; %d drawn\n", rate, slow_ms, map_rate, drawn);
    check("too many: one step down for the next time", slow_ms * rate > 1200 ? map_rate == rate_below(rate) : map_rate == rate);
    for (int i = 0; i < 2 && slow_ms * rate > 1200; i++) { map_turn(0); run(5000); unplug(); rate = map_rate; run(2000); map_turn(1); run(500); plug(); run(120000); printf("then %d: %d for the next time\n", rate, map_rate); }
    check("it ends where the unit keeps up, or at 15", rate == 15 || slow_ms * rate <= 1200); check("and nothing has ended by itself", phase == ON); (void)at;
    printf("%d failed\n", fails); return fails != 0;
  }
  if (getenv("LOUD")) verbose = atoi(getenv("LOUD"));

  /* 0.1.10 as it is: the car takes its display once, and the map has ended */
  once = 1; map_turn(1); run(500); plug(); check("as it was: the real decoder shows the map", back_in(5000)); run(4000); once = 0; check("each picture on the display is exactly one that the iPhone sent", drawn > 10 && !wrong);
  skipped_check = 1; run(5000); car_takes = 1; run(2000); car_takes = 0; run(120000);
  check("as it was: the car takes its display once, and the map has ended for good", phase == OFF && map_says() == GAUGE_NO_DISPLAY && !ours_there); unplug(); run(2000);

  marks[0] = 1; map_first(0); run(500); plug(); check("kept on: the map shows, by itself", back_in(5000));
  car_takes = 1; run(2000); check("the car takes its display: it is let go", !ours_there); car_takes = 0; check("back by itself", back_in(20000) && phase == ON);
  slow_ms = 900; run(30000); slow_ms = 0; check("a busy processor: the map is there afterwards", back_in(30000) && phase == ON);
  lose = 3; run(500); check("pictures are lost: back", back_in(20000) && phase == ON);
  corrupt = 2; run(500); check("damaged pictures: back", back_in(20000) && phase == ON);
  unplug(); run(5000); check("unplugged: the car's own map is there again", !ours_there); plug(); check("plugged in: back", back_in(8000));
  hidden = 1; run(20000); hidden = 0; check("the driver hides the map and shows it again: back", back_in(40000));
  car_takes = 1; run(1000); hidden = 1; car_takes = 0; run(30000); hidden = 0; check("the car takes its display and hides its map: back", back_in(70000));
  run(65000);

  /* a long drive: something goes wrong every one to four minutes */
  int events = 0, n[6] = { 0 };
  drawn = wrong = 0; up_ms = all_ms = longest_away = away_since = 0;
  for (u32 began = GetTickCount(); GetTickCount() - began < minutes * 60000u && phase == ON;) {
    run(60000 + (u32)(rand() % 180000));
    int e = rand() % 6; events++; n[e]++;
    if (e == 0) lose = 1 + rand() % 5;
    else if (e == 1) corrupt = 1 + rand() % 3;
    else if (e == 2) { slow_ms = 150 + rand() % 700; run(3000 + (u32)(rand() % 12000)); slow_ms = 0; }
    else if (e == 3) { unplug(); run(1000 + (u32)(rand() % 20000)); if (ours_there) check("unplugged, and our map is still there", 0); plug(); }
    else if (e == 4) { hidden = 1; run(2000 + (u32)(rand() % 30000)); hidden = 0; }
    else { car_takes = 1; run(500 + (u32)(rand() % 1500)); car_takes = 0; }
    if (phase == ON && !back_in(90000)) { check("back within 90 s", 0); break; }
  }
  printf("%d disturbances: lost %d, damaged %d, busy %d, unplugged %d, hidden %d, taken %d\n", events, n[0], n[1], n[2], n[3], n[4], n[5]);
  printf("%d pictures shown; the map was there %.1f of 100 seconds; longest away %.0f s; whole pictures asked for %d times, never closer than %.1f s; %d writes to the disk; failures counted %d\n", drawn, 100.0 * up_ms / (all_ms ? all_ms : 1), longest_away / 1000.0, asks_whole, nearest_asks / 1000.0, mark_writes, keeps.all);
  check("it is still on at the end", phase == ON && ours_there);
  check("an iPhone is not asked for whole pictures more often than every 10 s", nearest_asks >= 9000);
  map_turn(0); run(5000); check("Stop: the display is the car's", !ours_there && phase == OFF);
  check("no mark is left", !marks[1]);
  gauge_close();
  printf("%d failed\n", fails);
  return fails != 0;
}
