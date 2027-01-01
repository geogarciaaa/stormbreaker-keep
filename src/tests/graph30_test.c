/* tests/graph30_test.c - src/graph30.c on the PC, against stand-ins for the unit's filters, its COM and its display library.
 * The stand-ins do what was read out of the unit's files, and are strict about the order. So this shows that graph30.c does what it
 * should with them, not that the unit behaves like them. Built and run by tests/graph30.py. */
#include "../view/graph30.c"
#include "../view/ways.c"
#include <stdio.h>
#include <stdarg.h>

static int fails, checks;
static char said[1 << 16], calls[1 << 14];
enum { TOLD = 900 };                                   /* so much of the log's end with each failure */
static void more_of(void);
static void check(const char *what, int ok) { checks++; printf("%s %s\n", ok ? "ok   " : "FAIL ", what); if (!ok) { fails++; int n = (int)strlen(said); printf("...%s", said + (n > TOLD ? n - TOLD : 0)); more_of(); } }
static void called(const char *f, ...) { va_list a; va_start(a, f); vsnprintf(calls + strlen(calls), sizeof calls - strlen(calls) - 1, f, a); va_end(a); }

/* ---- what unit.h promises ---- */
const wchar_t *g_data = L"";
void log_line(int level, const char *f, ...)
{
  char t[600]; va_list a; (void)level;
#ifdef _WIN32
  for (char *p = (char *)f; (p = strstr(p, "%S")); ) p[1] = 'l', memmove(p + 3, p + 2, strlen(p + 2) + 1), p[2] = 's';
#endif
  va_start(a, f); vsnprintf(t, sizeof t, f, a); va_end(a);
  if (strlen(said) + strlen(t) + 2 < sizeof said) { strcat(said, t); strcat(said, "\n"); }
}
static size_t synced;                                 /* how much of `said` was on the disk */
void log_sync(void) { synced = strlen(said); }
static volatile int uneven;                             /* ways.c has said so, so often */
static volatile int came_back;                          /* from the decoder: that is told beside what the thread that draws tells, so its place is not known */
static char path[1 << 14];                             /* what trace.c would be told */
void trace(int what) { size_t n = strlen(path); if (n + 2 < sizeof path) { if (what == PATH_BACK) { came_back++; return; } if (what == PATH_UNEVEN) { uneven++; return; } path[n] = "cioxdsfwlLbyD"[what]; path[n + 1] = 0; } }
volatile u32 box_seen[SEEN_ALL];
void box_step(const char *f, ...)                      /* on the disk when it returns, as in view/box.c */
{
  char t[600];
  va_list ap;
  va_start(ap, f); vsnprintf(t, sizeof t, f, ap); va_end(ap);
  log_line(LOG_INFO, "[step] %s", t);
  log_sync();
}
int fmt(char *out, int cap, const char *f, ...) { va_list a; va_start(a, f); int n = vsnprintf(out, (size_t)cap, f, a); va_end(a); return n; }
const char *hex_text(char *out, int cap, const u8 *p, u32 n, u32 most) { *out = 0; for (u32 i = 0; i < n && i < most; i++) snprintf(out + 3 * i, (size_t)cap - 3 * i, "%02x ", p[i]); return out; }
static int blocks;
void *ihu_alloc(size_t n) { InterlockedIncrement((LONG *)&blocks); return calloc(1, n); }
void ihu_free(void *p) { InterlockedDecrement((LONG *)&blocks); free(p); }
static volatile LONG drawers;                          /* threads that draw, now */
static int no_drawer, late_drawer;                     /* it cannot be started; it begins so many ms later */
typedef struct { DWORD (*fn)(void *); void *arg; int draws; } begun;
static DWORD WINAPI thread_door(void *p)
{
  begun b = *(begun *)p;
  free(p);
  if (b.draws && late_drawer) Sleep((DWORD)late_drawer);
  DWORD r = b.fn(b.arg);
  if (b.draws) InterlockedDecrement(&drawers);
  return r;
}
HANDLE thread_start(const char *name, DWORD (*fn)(void *), void *arg, DWORD stack, int priority)
{
  DWORD id;
  begun *b = malloc(sizeof *b);
  (void)priority;
  b->fn = fn; b->arg = arg; b->draws = !strcmp(name, "drawing");
  if (b->draws && no_drawer) { free(b); return 0; }
  if (b->draws) InterlockedIncrement(&drawers);
  return CreateThread(0, stack, thread_door, b, 0, &id);
}

/* the one file: \Temp\Nemoview-decoder.open */
static int file_there, file_word;
#define FILE_H ((HANDLE)0x7777)
HANDLE fake_create(const wchar_t *name, DWORD a, DWORD b, void *c, DWORD d, DWORD e, HANDLE f) { (void)name; (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; file_there = 1; file_word = 0x55555555; return FILE_H; }
BOOL fake_write(HANDLE h, const void *p, DWORD n, DWORD *put, void *o) { (void)h; (void)o; memcpy(&file_word, p, n < 4 ? n : 4); *put = n; return 1; }
BOOL fake_delete(const wchar_t *name) { (void)name; file_there = 0; return 1; }
#undef CloseHandle
BOOL fake_close(HANDLE h) { return h == FILE_H ? 1 : CloseHandle(h); }
BOOL ihu_file_exists(LPCWSTR path) { (void)path; return file_there; }
void *ihu_read_file(LPCWSTR path, DWORD *size) { int *v = ihu_alloc(4); (void)path; *v = file_word; *size = 4; return v; }

/* ---- the display ---- */
static volatile int the_mode = 2, surfaces;
static void *d_make(void *o) { return o; }
static void d_end(void *o) { (void)o; }
/* the camera comes in the worst moments: right before our picture goes up, and right after the old mode has been put back */
static int before_up(void);
static volatile int comes_at_up, comes_at_back;
static int d_get(void *o) { (void)o; if (comes_at_up && before_up()) { comes_at_up = 0; the_mode = 7; } return the_mode; }
static int d_set(void *o, int m) { (void)o; called("set %d;", m); the_mode = m; if (comes_at_back && m == 2) { comes_at_back = 0; the_mode = 7; } return 1; }
static void *d_surface(void *o) { surfaces++; return o; }
static void d_surface_end(void *o) { (void)o; surfaces--; }
static void d_show(void *o, int x, int y, int w, int h, int a, int b, int c, int d) { (void)o; called("show %d,%d,%d,%d,%d%d%d%d;", x, y, w, h, a, b, c, d); }
static void plane_gone(void);
static void d_hide(void *o, int how) { (void)o; called("hide %d;", how); plane_gone(); }
static void d_disp(void *o, int n) { (void)o; called("disp %d;", n); }
static void d_init(void *o) { (void)o; called("init;"); }

/* ---- COM and the filters: every object is one of these, and every method goes through method() ---- */
enum { LISTED = 0x3231564E };                          /* 'NV12' */
enum { GRAPH = 1, DEC, REN, BAG, ENUM, DEC_IN, DEC_OUT, REN_IN, REN_MEM, DEC_MEM, BASIC, WINDOW, OUT_SAMPLE, TYPES, KINDS };
typedef struct thing { void **vt; int kind, refs, at; } thing;
static thing things[KINDS];
static struct {
  int com, made, offer_w, join, told_each, keeps_ms, most, most_w, only_true, silent, stubborn, second, stops, stop_hangs, slow, lists, unsynced, leak_events, hang, runs[2], style, dest[4], shape[2], told_w, got, in_w, in_h, bad_stream, order_bad;
  int steps, numbered, back, both, none_free, most_out;     /* each picture lies elsewhere; older ones after newer ones, two at once, no sample free; samples out at most */
  int anew;                                            /* a renderer that has not had a picture yet */
  int sour, dec_sour, refused;                         /* as in the unit: once a swap of its pictures has not come about the renderer refuses all that follows, for as long as it is there. The decoder does so too, once it has heard of that */
  int read_late;                                       /* the decoder was stopped while a thread that it does not know of read its picture, or held one */
  volatile int stuck, in_renderer;                     /* the renderer does not come back; so many are in it */
  u32 address, last, first;
  void *relay, *relay_mem;
  int swallow, no_number, timed;                       /* the decoder says nothing of this picture, or loses each one's time; so many came to the renderer with a time */
  volatile u32 times[64]; volatile int ntimes;         /* what the unit's filter does: it notes the time of each picture that goes in, and gives the earliest one to the next that comes out */
  int lags; volatile int late, most_late;              /* it returns before the picture is decoded: up to so many are on their way */
  HANDLE events, player;                               /* player: the unit's own one, which has the decoder and the renderer while this is there */
} W;
static void plane_gone(void) { if (W.runs[1] == 2) W.sour = 1; }      /* while the renderer runs: seen in the car, with each picture refused after that */
static void *p_make(void *o, u32 n) { (void)n; return o; }
static void p_end(void *o) { (void)o; }
static u32 p_stop(void *o)
{
  (void)o; called("player stop;");
  if (!W.stops && synced != strlen(said)) W.unsynced++;
  if (W.stop_hangs) Sleep(INFINITE);
  if (W.stops++) return (u32)W.second;
  if (!W.stubborn && W.player) { CloseHandle(W.player); W.player = 0; }
  return 0;
}
static u32 picture_address = 0x40000000;
static struct { thing t; u32 word, was, time; } sample[4];   /* the decoder's: four, as in the unit's file */
static int samples_out(void) { int n = 0; for (int i = 0; i < 4; i++) n += sample[i].t.refs != 0; return n; }
static thing *of(int kind) { things[kind].kind = kind; return &things[kind]; }
static hr query(thing *o, const guid *g, void **out)
{
  thing *t = 0;
  if (is(g, &IUNK) || (o->kind == GRAPH && is(g, &IGRAPH)) || ((o->kind == DEC || o->kind == REN) && is(g, &IFILTER)) || (o->kind >= DEC_IN && o->kind <= REN_IN && is(g, &IPIN))) t = o;
  else if (o->kind == DEC && is(g, &IBAG)) t = of(BAG);
  else if (o->kind == REN && is(g, &IBASICV)) t = of(BASIC);
  else if (o->kind == REN && is(g, &IWINDOW)) t = of(WINDOW);
  else if (o->kind == REN_IN && is(g, &IMEMIN)) t = of(REN_MEM);
  else if (o->kind == DEC_IN && is(g, &IMEMIN)) t = of(DEC_MEM);
  *out = t;
  if (!t) return E_NOIF;
  t->refs++;
  return 0;
}
enum { STEP_BYTES = 0x1000 };
static volatile int one_time, lagging;
static hr comes_out(void)
{
  int i, k = 0;
  for (;; W.none_free++, Sleep(1)) { for (i = 0; i < 4 && sample[i].t.refs; i++) ; if (i < 4) break; }
  sample[i].t.vt = things[OUT_SAMPLE].vt; sample[i].t.kind = OUT_SAMPLE; sample[i].t.at = i;
  sample[i].word = sample[i].was = picture_address + (u32)(W.steps ? W.numbered++ * STEP_BYTES : 0);
  while (ADD(one_time, 1) != 1) { ADD(one_time, -1); Sleep(0); }
  for (int j = 1; j < W.ntimes; j++) if (W.times[j] < W.times[k]) k = j;
  sample[i].time = W.ntimes ? W.times[k] : 0; if (W.ntimes) W.times[k] = W.times[--W.ntimes];
  ADD(one_time, -1);
  ADD(sample[i].t.refs, 1);
  int out = samples_out(); if (out > W.most_out) W.most_out = out;
  hr r = M(W.relay_mem, 6, void *)(W.relay_mem, &sample[i].t);
  if (r < 0) W.dec_sour = 1;
  M(&sample[i].t, 2)(&sample[i].t);
  return r;
}
static DWORD WINAPI lags_behind(void *unused)
{
  (void)unused;
  for (;;) { if (!W.late || W.runs[0] != 2) { if (W.late && W.runs[0] != 2) W.late = 0; Sleep(1); continue; } Sleep((DWORD)(W.slow ? W.slow : 1)); if (W.runs[0] == 2) { comes_out(); ADD(W.late, -1); } }
  return 0;
}
static hr decode(void *given)
{
  u8 *d = 0; int n = M(given, 11)(given), key = !M(given, 7)(given), i;
  M(given, 3, u8 **)(given, &d);
  for (int at = 0; at < n; ) { u32 k = (u32)d[at] << 24 | d[at + 1] << 16 | d[at + 2] << 8 | d[at + 3]; if (!k || at + 4 + (int)k > n) { W.bad_stream++; return 0; } at += 4 + (int)k; }
  if (!W.got && (!key || (d[4] & 31) != 7)) W.order_bad++;     /* the first one must be whole, with the stream's settings in front */
  W.got++;
  if (W.runs[0] != 2 || W.runs[1] != 2) { W.order_bad++; return 0; }
  if (W.silent) return 0;
  if (W.dec_sour) return (int)0x80004005;
  u32 from[2] = { 0, 0 }, to[2] = { 0, 0 };
  if (M(given, 5, u32 *, u32 *)(given, from, to) < 0 || W.no_number) from[0] = 0;
  while (ADD(one_time, 1) != 1) { ADD(one_time, -1); Sleep(0); }
  if (W.ntimes < 64) W.times[W.ntimes++] = from[0];
  ADD(one_time, -1);
  if (W.swallow && !--W.swallow) return 0;             /* its time stays behind, and the next picture gets it */
  if (!W.lags) { if (W.slow) Sleep((DWORD)W.slow); return comes_out(); }
  while (W.late >= W.lags && W.runs[0] == 2) Sleep(1);
  int l = ADD(W.late, 1); if (l > W.most_late) W.most_late = l;
  if (!lagging) { lagging = 1; CreateThread(0, 0, lags_behind, 0, 0, 0); }
  return 0;
}
static int method(thing *o, int i, int a, int b, int c, int d)
{
  if (i == 0) return query(o, (const guid *)a, (void **)b);
  if (i == 1) return ADD(o->refs, 1);
  if (i == 2 && o->kind == OUT_SAMPLE && o->refs == 1 && sample[o->at].word != sample[o->at].was) W.order_bad++;     /* the address must be as it was afterwards */
  if (i == 2) return ADD(o->refs, -1);
  if ((o->kind == DEC || o->kind == REN) && (i == 5 || i == 6) && synced != strlen(said)) W.unsynced++;     /* a step is on the disk before it is taken */
  if (W.player && (o->kind == DEC || o->kind == REN) && (i == 5 || i == 6)) W.order_bad++;     /* never run beside the unit's own player */
  switch (o->kind * 100 + i) {
  case GRAPH * 100 + 3: called("add %d;", ((thing *)a)->kind); ((thing *)a)->refs++; return 0;
  case GRAPH * 100 + 4: ((thing *)a)->refs--; return 0;
  case GRAPH * 100 + 9: return 0;
  case DEC * 100 + 4: case REN * 100 + 4: if (o->kind == DEC && apart && (W.in_renderer || waiting)) W.read_late++; W.runs[o->kind - DEC] = 0; called("stop %d;", o->kind); return 0;
  case DEC * 100 + 5: case REN * 100 + 5: if (W.hang == o->kind) Sleep(INFINITE); W.runs[o->kind - DEC] = 1; called("pause %d;", o->kind); return 0;
  case DEC * 100 + 6: case REN * 100 + 6: W.runs[o->kind - DEC] = 2; called("run %d;", o->kind); return 0;
  case DEC * 100 + 10: case REN * 100 + 10: of(ENUM)->at = o->kind == DEC ? DEC_IN : REN_IN; of(ENUM)->refs++; *(void **)a = of(ENUM); return 0;
  case BAG * 100 + 4: called("mode %d;", **(int **)(b + 8)); return 0;
  case ENUM * 100 + 3: { int k = o->at; if (k != DEC_IN && k != DEC_OUT && k != REN_IN) return 1; o->at = k == DEC_IN ? DEC_OUT : 0; of(k)->refs++; *(void **)b = of(k); *(u32 *)c = 1; return 0; }
  case DEC_IN * 100 + 9: case REN_IN * 100 + 9: *(u32 *)a = 0; return 0;
  case DEC_OUT * 100 + 9: *(u32 *)a = 1; return 0;
  case DEC_IN * 100 + 4: {                               /* our pin connects to the decoder's way in */
    const media_type *t = (const media_type *)b; const video_info *v = t->p;
    if (!is(&t->sub, &H264) || v->four != 0x31637661 || (W.only_true && v->w == 960)) return (int)0x8004022A;
    W.in_w = v->w; W.in_h = v->h;
    if (W.leak_events && !W.events) W.events = CreateEventW(0, 0, 0, L"AVCDECResEvent");
    return 0; }
  case DEC_OUT * 100 + 3: {                              /* the decoder offers its picture to what it believes is the renderer */
    static media_type t; static video_info v;
    if (b && ((const video_info *)((const media_type *)b)->p)->w != W.in_w) return (int)0x8004022A;     /* its own width, or it is not its type */
    memset(&t, 0, sizeof t); memset(&v, 0, sizeof v);
    t.major = VIDS; t.sub = b ? ((const media_type *)b)->sub : NV2X; t.format = VIDEO2; t.n = sizeof v; t.p = &v; v.w = W.offer_w ? W.offer_w : W.in_w; v.h = W.in_h; v.image = (u32)(v.w * 736 * 3 / 2);
    W.relay = (void *)a;
    hr r = M(W.relay, 4, void *, const media_type *)(W.relay, o, &t);
    if (r < 0) return b || r != (hr)0x80004005 ? r : (int)0x80040207;     /* without a type E_FAIL becomes "no acceptable types" */
    r = ask(W.relay, &IMEMIN, &W.relay_mem);
    return r < 0 ? r : M(W.relay_mem, 4, void *, u32)(W.relay_mem, 0, 0); }
  case REN_IN * 100 + 12: if (!W.lists) return E_NOTIMP; of(TYPES)->at = 0; of(TYPES)->refs++; *(void **)a = of(TYPES); return 0;
  case DEC_OUT * 100 + 12: return E_NOTIMP;
  case TYPES * 100 + 3: {                                /* a renderer that lists one type, another one than the decoder's own */
    static media_type t; static video_info v;
    if (o->at++) return 1;
    memset(&t, 0, sizeof t); memset(&v, 0, sizeof v);
    t.major = VIDS; t.sub = NV2X; t.sub.a = LISTED; t.format = VIDEO2; t.n = sizeof v; t.p = &v; v.w = 320; v.h = 240; v.four = LISTED;
    *(void **)b = &t; *(u32 *)c = 1; return 0; }
  case REN_MEM * 100 + 4: return 0;
  case REN_IN * 100 + 4: { const media_type *t = (const media_type *)b; const video_info *v = t->p; W.told_w = v->w; W.shape[0] = (int)v->ax; W.shape[1] = (int)v->ay;
    if (W.player) return (int)0x80004005;
    if (W.lists) return t->sub.a == LISTED && v->w == 748 ? 0 : (int)0x8004022A;
    W.told_each = (int)v->time[0];
    if (W.join) return W.join;
    if ((W.most && v->w * v->h * 3 > W.most) || (W.most_w && v->w > W.most_w)) return (int)0x8004022A;
    return is(&t->sub, &NV2X) && v->four == 0x3158324E ? 0 : (int)0x8004022A; }
  case REN_IN * 100 + 5: case DEC_IN * 100 + 5: case DEC_OUT * 100 + 5: return 0;
  case BASIC * 100 + 31: if ((a | b | c | d) & 3) return (int)0x80070057; W.dest[0] = a; W.dest[1] = b; W.dest[2] = c; W.dest[3] = d; called("place %d,%d,%d,%d;", a, b, c, d); return 0;
  case WINDOW * 100 + 9: W.style = a; called("style %d;", a); return 0;
  case WINDOW * 100 + 10: *(int *)a = W.style; return 0;
  case DEC_MEM * 100 + 6: return decode((void *)a);
  case REN_MEM * 100 + 6: {
    u8 *p = 0; M((void *)a, 3, u8 **)((void *)a, &p); W.timed += sample[((thing *)a)->at].time != 0;
    if (the_mode != 12 || W.runs[1] != 2) W.order_bad++;         /* never a picture while the plane is not ours */
    if (W.sour) { W.refused++; return (int)0x80004005; }
    if (ADD(W.in_renderer, 1) != 1) W.both++;
    if (W.steps && *(u32 *)p < W.address) W.back++;
    if (!W.last || W.anew) W.first = *(u32 *)p;
    W.anew = 0;
    W.address = *(u32 *)p; W.last++; if (W.keeps_ms) Sleep((u32)W.keeps_ms);
    while (W.stuck) Sleep(5);
    ADD(W.in_renderer, -1);
    return 0; }
  case OUT_SAMPLE * 100 + 3: *(void **)a = &sample[o->at].word; return 0;
  case OUT_SAMPLE * 100 + 11: return 4;
  case OUT_SAMPLE * 100 + 5: if (!sample[o->at].time) return E_NOTIME; ((u32 *)a)[0] = sample[o->at].time; ((u32 *)b)[0] = sample[o->at].time + 1; ((u32 *)a)[1] = ((u32 *)b)[1] = 0; return 0;
  case OUT_SAMPLE * 100 + 6: if (a || b) W.order_bad++; else sample[o->at].time = 0; return 0;
  }
  printf("FAIL  a method nobody is known to use: kind %d, number %d\n", o->kind, i); fails++;
  return E_NOTIMP;
}
#define F(i) static int f##i(thing *o, int a, int b, int c, int d) { return method(o, i, a, b, c, d); }
F(0) F(1) F(2) F(3) F(4) F(5) F(6) F(7) F(8) F(9) F(10) F(11) F(12) F(13) F(14) F(15) F(16) F(17) F(18) F(19) F(20) F(21) F(22) F(23) F(24) F(25) F(26) F(27) F(28) F(29) F(30) F(31)
static void *table[32] = { f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21, f22, f23, f24, f25, f26, f27, f28, f29, f30, f31 };
static hr c_init(void *a, u32 b) { (void)a; (void)b; W.com++; return 0; }
static void c_end(void) { W.com--; }
static hr c_make(const guid *c, void *a, u32 b, const guid *i, void **out)
{
  thing *t = of(is(c, &C_GRAPH) ? GRAPH : is(c, &C_DEC) ? DEC : REN);
  (void)a; (void)b; (void)i;
  if (W.com != 1) fails++;
  if (t->kind == REN) W.sour = 0, W.anew = 1;
  if (t->kind == DEC) W.dec_sour = 0;
  W.made++; t->refs++; *out = t;
  return 0;
}
static void *c_alloc(u32 n) { return malloc(n); }
int video_from_graph(const u8 *base, u32 stride, u32 luma_rows) { (void)base; (void)stride; (void)luma_rows; return 1; }    /* capture mode copies the picture here; the stand-in just accepts it */
/* the last picture is copied by video.c. When, and from where; `bad`: the decoder was gone by then, or had been stopped */
static struct { int n, drops, bad, may; const u8 *at; u32 stride, rows; } K;
int video_keep_may(void) { K.may++; return 1; }
int video_keep(const u8 *base, u32 stride, u32 luma_rows)
{
  if (!base && !stride) { K.drops++; return 0; }
  if (K.may != 1) K.bad++;                             /* asked first, each time */
  K.may = 0;
  K.n++; K.at = base; K.stride = stride; K.rows = luma_rows;
  if (!G.dec || W.runs[0] != 2 || W.runs[1] != 2) K.bad++;
  return base != 0;
}
volatile int video_keeps_none;
static int unreadable;                                 /* from this byte on */
static u32 asked_bytes;
static int bad_read(const void *p, u32 n) { (void)p; if (n > 1) { asked_bytes = n; if (!K.may) K.bad++; } return unreadable && n > (u32)unreadable; }
HANDLE fake_load(const wchar_t *name) { (void)name; return (HANDLE)1; }
void *fake_function(HANDLE dll, const wchar_t *name)
{
  static const struct { const wchar_t *name; void *f; } all[] = {
    { L"IsBadReadPtr", bad_read }, { L"CoInitializeEx", c_init }, { L"CoUninitialize", c_end }, { L"CoCreateInstance", c_make }, { L"CoTaskMemAlloc", c_alloc },
    { L"??0NDeviceLibInitializer@@QAA@XZ", d_make }, { L"?Initialize@NDeviceLibInitializer@@QAAXXZ", d_init },
    { L"??0NVideoPlayerSystem@@QAA@K@Z", p_make }, { L"??1NVideoPlayerSystem@@UAA@XZ", p_end }, { L"?Stop@NVideoPlayerSystem@@QAAKXZ", p_stop },
    { L"??0NMonitorSystem@@QAA@XZ", d_make }, { L"??1NMonitorSystem@@UAA@XZ", d_end }, { L"?GetMonitorMode@NMonitorSystem@@QAAHXZ", d_get }, { L"?SetMonitorMode@NMonitorSystem@@QAAHH@Z", d_set },
    { L"??0NVideoSurface@@QAA@XZ", d_surface }, { L"??1NVideoSurface@@UAA@XZ", d_surface_end }, { L"?Show@NVideoSurface@@QAAXHHHHHHHH@Z", d_show },
    { L"?Hide@NVideoSurface@@QAAXH@Z", d_hide }, { L"?RequestDisp@NVideoSurface@@AAAXH@Z", d_disp } };
  (void)dll;
  for (unsigned i = 0; i < sizeof all / sizeof *all; i++) if (!wcscmp(all[i].name, name)) return all[i].f;
  return 0;
}

/* ---- a phone's stream ---- */
static u8 stream[4096]; static int bit_at;
static u32 keeps = 4;                                  /* so many pictures are kept for later ones, as an iPhone says it */
static void put(u32 v, int n) { while (n--) { if (v >> n & 1) stream[bit_at >> 3] |= (u8)(0x80 >> (bit_at & 7)); bit_at++; } }
static void put_ue(u32 v) { int n = 0; v++; while (v >> (n + 1)) n++; put(0, n); put(v, n + 1); }
static int settings_of(int w, int h)                   /* start code, the settings for w x h, start code, the second settings */
{
  memset(stream, 0, sizeof stream); stream[3] = 1; bit_at = 32;
  put(0x67, 8); put(66, 8); put(0, 8); put(31, 8); put_ue(0); put_ue(0); put_ue(0); put_ue(0); put_ue(keeps); put(0, 1); put_ue((u32)(w + 15) / 16 - 1); put_ue((u32)(h + 15) / 16 - 1); put(1, 1); put(1, 1); put(0, 1); put(0, 1); put(1, 1);
  int n = (bit_at + 7) / 8;
  memcpy(stream + n, "\0\0\0\1\x68\xCE\x38\x80", 8);
  return n + 8;
}
static void picture_of(int kind) { u8 p[300] = { 0, 0, 0, 1, (u8)kind, 0x88 }; memset(p + 6, 0x5A, sizeof p - 6); graph30_give(p, sizeof p); }
static void picture(int whole) { picture_of(whole ? 0x65 : 0x41); }
static int until(volatile int *what, int is_, int ms) { for (int t = 0; t < ms && *what != is_; t += 5) Sleep(5); return *what == is_; }
static int until_state(int s, int ms) { for (int t = 0; t < ms && graph30_state() != s; t += 5) Sleep(5); return graph30_state() == s; }
static int asks_whole(void) { for (int n = 0; n < 400; n++, Sleep(10)) if (graph30_wants_key()) return 1; return 0; }
static int refs(void) { int n = 0; for (int i = 1; i < KINDS; i++) if (i != OUT_SAMPLE) n += things[i].refs; return n; }
static int before_up(void) { return gate && !on; }
static int untouched(void) { return !strstr(calls, "show") && !strstr(calls, "disp") && !strstr(calls, "hide"); }
static void up(void) { graph30_open(1280, 720, 320, 640, 748, 856); graph30_give(stream, (u32)settings_of(1280, 720)); graph30_place(10, 56, 748, 856); picture(1); until_state(G30_PICTURE, 3000); }
static void fresh(void) { for (int i = 0; i < KINDS; i++) things[i].vt = table, things[i].refs = 0; HANDLE e = W.events; memset(&W, 0, sizeof W); W.events = e; calls[0] = said[0] = 0; }

static HANDLE pm_held, pm_release;
static DWORD WINAPI hold_renderer_lock(void *unused)
{
  (void)unused;
  WaitForSingleObject(pm, INFINITE);
  SetEvent(pm_held);
  WaitForSingleObject(pm_release, INFINITE);
  ReleaseMutex(pm);
  return 0;
}

/* Each part is a run of its own (main), so none needs what another one did. */
#define PLAYER() (W.player = CreateEventW(0, 0, 0, L"AVCDECResEvent"))
#define CARPLAY() graph30_open(748, 856, 0, 748, 748, 856)
#define PLACE() graph30_place(10, 56, 748, 856)
#define SHOWN() (CARPLAY(), PLACE(), n = settings_of(748, 856), graph30_give(stream, (u32)n), picture(1), until_state(G30_PICTURE, 3000))
#define GIVEN(x) (picture_address + (u32)((x) - 1) * STEP_BYTES)
#define ALL_BACK() (!samples_out() && !refs() && !W.com && !drawers && !waiting && !inside && !drawing)

static int one_waits(int ms)                           /* one is being drawn, for so long, and a newer one waits */
{
  W.keeps_ms = ms;
  picture(0); if (!until(&W.in_renderer, 1, 1000)) return 0;
  picture(0); picture(0); return until((volatile int *)&I.decoded, 4, 1000) && waiting && W.in_renderer;
}

static void the_display(void)
{
  int n;

  /* 0: the run before died with its picture up */
  fresh(); file_there = 1; file_word = 2; the_mode = 12; graph30_check();
  check("a run that died with its picture up: the display gets its old mode back, and nothing is left up", the_mode == 2 && !graph30_covered() && file_word == -1);
  file_there = 1; file_word = 2; the_mode = 12; comes_at_back = 1; CloseHandle(pm); pm = 0; been_up = mode = 0; graph30_check();
  check("the camera comes just then: its surface is left alone", !comes_at_back && the_mode == 7 && graph30_covered());
  the_mode = 2; graph30_tidy(); check("and when it has gone CarPlay can be asked for again", !graph30_covered());
  file_there = 0; plane_state = been_up = mode = 0;

  /* 1: a good day */
  fresh();
  check("opens: joined", graph30_open(1280, 720, 320, 640, 748, 856) == 1 && graph30_state() == G30_READY);
  check("the display's library was started once, and nothing else was done to the display", !strcmp(calls, "init;add 2;mode 1;add 3;") || !strcmp(calls, "init;mode 1;add 2;add 3;"));
  check("the decoder was promised the whole stream, the renderer the middle of it in the shape of the place", W.in_w == 1280 && W.in_h == 720 && W.told_w == 640 && W.shape[0] == 561 && W.shape[1] == 560 && graph30_rows() == 840);
  check("the file that says the decoder is open is there", file_there && file_word == -1);
  n = settings_of(1280, 720); graph30_give(stream, (u32)n); picture(1);
  Sleep(300);
  check("nothing runs and nothing is shown before the picture has a place", !W.got && !W.runs[0] && the_mode == 2 && !strstr(calls, "show"));
  calls[0] = 0;
  graph30_place(10, 56, 748, 856);
  check("with a place the picture comes up", until_state(G30_PICTURE, 3000));
  check("in the order of the unit's own players: Show, RequestDisp(3), the mode; then the place, the way of drawing, and the start",
        !strcmp(calls, "show 10,56,748,856,0000;disp 3;set 12;place 0,0,748,840;style 0;style 5;pause 2;pause 3;run 2;run 3;"));
  check("the renderer gets the address of column 320, and the decoder's own stays as it was", W.address == picture_address + 320 && !W.order_bad && !W.bad_stream);
  check("while it is up the file holds the display's old mode", file_there && file_word == 2);
  for (int i = 0; i < 5; i++) { picture(0); until((volatile int *)&I.drawn, i + 2, 1000); }     /* else a newer one may take the place of one that waits */
  check("every picture reaches the renderer", W.last == 6 && graph30_shown() == 6);

  memset(&K, 0, sizeof K);
  calls[0] = 0; the_mode = 7;                           /* the camera, say, takes the display */
  check("another mode on the display: the picture steps aside", until_state(G30_READY, 1000) && until(&file_there, 0, 1000));
  check("neither that mode nor the one video surface is touched: the camera has it. The filters are let go", !strcmp(calls, "stop 3;stop 2;") && the_mode == 7 && !refs() && graph30_covered());
  check("the last picture is kept before that, from the decoder's own address, all of it readable", K.n == 1 && !K.drops && !K.bad && K.at == (const u8 *)picture_address && K.stride == 2048 && K.rows == 736 && asked_bytes == 2048 * 736 * 3 / 2);
  n = (int)W.last; picture(0); picture(0); graph30_tidy(); Sleep(400);
  check("nothing is drawn meanwhile, no whole picture is asked for, and the surface still is the camera's", (int)W.last == n && !graph30_wants_key() && the_mode == 7 && untouched());
  calls[0] = 0; the_mode = 2; Sleep(300); picture(1); Sleep(200);
  check("when the old mode is back nothing goes to filters that are gone", !calls[0] && the_mode == 2 && graph30_covered());
  graph30_tidy();
  check("what was left of the picture is taken away now", !strcmp(calls, "set 2;disp 0;hide 1;") && !surfaces && !graph30_covered());
  for (n = 0; n < 400 && !graph30_wants_key(); n++) Sleep(10);
  check("and it says that it has to begin anew", n < 400);
  last_at = (u32)&picture_address;                     /* a picture was still on its way into the renderer when the filters went */
  check("closes, and all is given back; the picture that was kept is left as it is", graph30_close() && !refs() && !W.com && !blocks && !file_there && K.n == 1);
  up(); check("with new filters the picture is back", graph30_state() == G30_PICTURE && the_mode == 12 && !W.order_bad);
  calls[0] = 0; the_mode = 7;
  check("ended while the camera is up: its surface is left alone", graph30_close() && untouched() && the_mode == 7 && !file_there);
  graph30_tidy(); check("for as long as it is", untouched() && surfaces);
  the_mode = 2; graph30_tidy(); check("and is hidden afterwards", !strcmp(calls, "stop 3;stop 2;set 2;disp 0;hide 1;") && !surfaces);
  calls[0] = 0; comes_at_up = 1; up();
  check("the camera comes right before the picture goes up: it does not go up", !comes_at_up && untouched() && the_mode == 7);
  the_mode = 2; up(); graph30_place(0, 0, 0, 0); until((volatile int *)&file_word, -1, 1000); graph30_close(); up(); calls[0] = 0; comes_at_back = 1; graph30_close();
  check("the camera comes just as the picture goes away: its surface is left alone", !comes_at_back && untouched() && the_mode == 7);
  the_mode = 2; graph30_tidy(); check("and hidden afterwards", strstr(calls, "hide 1;") && !surfaces);
  up(); check("and up again", graph30_state() == G30_PICTURE);

  the_mode = 7; until_state(G30_READY, 1000); until(&file_there, 0, 1000); calls[0] = 0; the_mode = 12; Sleep(150); graph30_tidy();
  check("the camera gives our own mode back: the display gets its old one all the same", !strcmp(calls, "set 2;disp 0;hide 1;") && the_mode == 2 && !graph30_covered());
  for (n = 0; n < 400 && !graph30_wants_key(); n++) Sleep(10);
  check("and the picture can begin anew", n < 400); graph30_close(); up(); check("which it does", graph30_state() == G30_PICTURE);
  the_mode = 7; until_state(G30_READY, 1000); until(&file_there, 0, 1000); graph30_close(); calls[0] = 0; W.made = 0;
  for (n = 0; n < 3; n++) { if (graph30_open(1280, 720, 320, 640, 748, 856) != -1) break; graph30_tidy(); graph30_anew(); Sleep(200); }
  check("asked to open while the camera is up: it waits however long that takes, and the camera's mode is not taken for the car's own", n == 3 && !W.made && untouched() && the_mode == 7 && graph30_covered());
  the_mode = 2; graph30_tidy(); up(); check("and opens after it", graph30_state() == G30_PICTURE && !graph30_covered());
  the_mode = 7; until_state(G30_READY, 1000); until(&file_there, 0, 1000); graph30_give(stream, (u32)settings_of(800, 480));
  check("a stream that does not fit comes meanwhile: failed", graph30_state() == G30_FAILED && graph30_covered());
  the_mode = 2; graph30_tidy(); check("and that is seen once the display is given back", !graph30_covered());
  graph30_close(); up(); graph30_close(); the_mode = 7; calls[0] = 0;
  check("closed in time, before the camera came: opening waits as well", graph30_open(1280, 720, 320, 640, 748, 856) == -1 && untouched());
  for (n = 0; n < 6 && graph30_open(1280, 720, 320, 640, 748, 856) == -1; n++) Sleep(150);
  check("and goes on waiting: that it takes long says nothing", n == 6 && untouched());
  graph30_anew(); check("only when CarPlay is asked for anew is that mode the car's own", graph30_open(1280, 720, 320, 640, 748, 856) == 1);
  graph30_close(); the_mode = 2; graph30_anew(); up();
  check("and all is as before", graph30_state() == G30_PICTURE && the_mode == 12);

  calls[0] = 0; graph30_place(0, 0, 0, 0);
  until((volatile int *)&file_word, -1, 1000);         /* the graph thread takes it away, so that Qt's is not held up; the file is its last step */
  check("no place: away, the old mode first", !strcmp(calls, "set 2;disp 0;hide 1;") && the_mode == 2 && file_word == -1);
  graph30_place(10, 56, 748, 856); picture(1);
  check("and back", until_state(G30_PICTURE, 2000));
  /* seen in a car: the phone was faster than the window, its first whole picture was thrown away, and the next one was refused */
  graph30_place(0, 0, 0, 0); until(&surfaces, 0, 1000); Sleep(100);     /* hide() empties the queue last */
  picture(1); picture(0); graph30_place(10, 56, 0, 0); Sleep(150);
  graph30_place(10, 56, 748, 856);
  check("a whole picture that came before the place is kept, and shown without asking for another", until_state(G30_PICTURE, 2000) && !graph30_wants_key());
  /* into the tile of the home screen, as in the car on 29 December 2026: the plane goes, the iPhone sends a whole picture for the new size, and the plane comes up in another place */
  graph30_place(0, 0, 0, 0); until(&surfaces, 0, 1000); Sleep(60); W.refused = 0; W.made = 0; calls[0] = 0; n = (int)W.last;
  graph30_place(8, 500, 748, 396); until((volatile int *)&I.renewed, 0, 1); Sleep(200);
  check("the filters are new, and wait for a whole picture before anything is shown", W.made == 3 && !strstr(calls, "show") && the_mode == 2 && !started && refs() && W.com == 1);
  picture(1); check("the tile: its picture is up", until_state(G30_PICTURE, 2000) && strstr(calls, "show 8,500,748,396,0000;"));
  for (int i = 0; i < 5; i++) { picture(0); Sleep(10); }
  check("and goes on: the renderer refuses none", until((volatile int *)&W.last, n + 6, 1000) && !W.refused && I.fed && !W.order_bad);
  W.made = 0; graph30_place(10, 56, 748, 856); until(&surfaces, 0, 1000); picture(1); until_state(G30_PICTURE, 2000); picture(0);
  check("straight to another place: new ones, too", until((volatile int *)&W.last, n + 8, 1000) && W.made == 3 && !W.refused && strstr(calls, "show 10,56,748,856"));
  W.made = 0; graph30_place(10, 56, 748, 856); picture(0); check("the same place again: nothing is made anew", until((volatile int *)&W.last, n + 9, 1000) && !W.made);
  n = (int)W.last; W.sour = 1; for (int i = 0; i < 8; i++) { picture(0); Sleep(15); }
  check("the renderer refuses all of a sudden: it gets new filters, and a whole picture is asked for", until(&W.made, 3, 1000) && graph30_state() == G30_READY && asks_whole() && strstr(said, "refuses all pictures"));
  picture(1); check("and with that the picture is back", until_state(G30_PICTURE, 2000) && (int)W.last > n && !W.sour);
  int made = W.made; W.sour = 1; picture(0); until((volatile int *)&I.fails, 1, 500); W.sour = 0; for (int i = 0; i < 6; i++) { picture(0); Sleep(5); }
  check("one that is refused is no reason", W.made == made && graph30_state() == G30_PICTURE && !I.fails);
  for (int k = 0; k < SPOILED_TIMES + 2; k++) {        /* I.drawn: the test does not wait for so many pictures */
    I.drawn += SPOILED_OVER; W.sour = 1; for (int j = 0; j < 45 && graph30_state() == G30_PICTURE; j++) { picture(0); Sleep(4); }
    until_state(G30_READY, 1000); picture(1); until_state(G30_PICTURE, 1000);
  }
  check("now and then on a long drive: each time it goes on", graph30_state() == G30_PICTURE && W.made == made + 3 * (SPOILED_TIMES + 2) && I.spoiled == 1);      /* each time a graph, a decoder and a renderer */
  left_behind = 1; graph30_place(0, 0, 0, 0); until(&surfaces, 0, 1000); graph30_place(10, 56, 748, 856); picture(1);
  check("what an earlier opening has left behind says nothing about these filters", until_state(G30_PICTURE, 2000)); left_behind = 0;
  for (int i = 0; i < SPOILED_TIMES + 1 && graph30_state() != G30_FAILED; i++) { until_state(G30_PICTURE, 1000); W.sour = 1; for (int j = 0; j < 45 && graph30_state() == G30_PICTURE; j++) { picture(0); Sleep(4); } picture(1); Sleep(120); }
  check("again and again: then it ends, as ever", graph30_state() == G30_FAILED && strstr(graph30_error(), "does not take the pictures"));
  graph30_close(); up(); check("the next opening begins as ever", graph30_state() == G30_PICTURE && !I.renewed);
  pm_held = CreateEventW(0, 0, 0, 0); pm_release = CreateEventW(0, 1, 0, 0);
  HANDLE holder = CreateThread(0, 0, hold_renderer_lock, 0, 0, 0);
  check("a second thread holds the renderer lock", holder && WaitForSingleObject(pm_held, 1000) == 0);
  calls[0] = 0;
  check("a busy renderer lock is not touched", !hide() && !strstr(calls, "hide 1;") && !strstr(calls, "disp 0;") && on);
  SetEvent(pm_release);
  if (holder) WaitForSingleObject(holder, INFINITE);
  CloseHandle(holder); CloseHandle(pm_held); CloseHandle(pm_release);
  check("hide retries after the renderer lock is released", hide() && the_mode == 2 && !on);
  calls[0] = 0;
  check("closes", graph30_close() && graph30_state() == G30_NONE);
  check("the display is as it was (hidden just before), the renderer was stopped before the decoder", the_mode == 2 && !strcmp(calls, "stop 3;stop 2;"));
  check("everything is given back: references, COM, memory, the file", !refs() && !W.com && !blocks && !file_there && !surfaces);

  /* 2: the car itself */
  fresh(); the_mode = 12;
  check("the car's own picture is up: nothing is made", graph30_open(1280, 720, 320, 640, 748, 856) == -1 && !W.made && the_mode == 12 && !calls[0]);
  the_mode = 2; file_there = 1;
  check("a program died with the decoder open: nothing is made", graph30_open(1280, 720, 320, 640, 748, 856) == -1 && !W.made);
  file_there = 0;
  fresh();

  /* 3: the decoder as it was after another program had been ended with its picture up */
  fresh(); W.offer_w = 640; W.join = (int)0x80004005;
  graph30_open(1280, 720, 320, 640, 748, 856);
  check("half the width and no joining: it fails", graph30_state() == G30_FAILED);
  graph30_close();
  check("and lets everything go in order, the display untouched", !refs() && !W.com && !blocks && !file_there && !strstr(calls, "show") && !strstr(calls, "set") && !strstr(calls, "run") && the_mode == 2);
  fresh(); W.offer_w = 640;
  check("another size alone is refused as well", graph30_open(1280, 720, 320, 640, 748, 856) == 0 && strstr(graph30_error(), "another size") && graph30_close() && !refs());

  /* 4: a phone that sends another size; a decoder that keeps its events */
  fresh(); W.leak_events = 1;
  check("opens again", graph30_open(1280, 720, 320, 640, 748, 856) == 1);
  n = settings_of(800, 480); graph30_give(stream, (u32)n);
  check("another size than agreed: failed, and said", graph30_state() == G30_FAILED && strstr(said, "the stream itself says 800x480"));
  graph30_close();
  check("events that our own filters left behind do not keep us out", graph30_open(1280, 720, 320, 640, 748, 856) == 1 && strstr(said, "stay behind"));
  graph30_close(); CloseHandle(W.events); W.events = 0;

  fresh(); up(); ADD(inside, 1);
  check("a picture is still on its way through the filters: they are not given back under it, and that is said", graph30_state() == G30_PICTURE && (graph30_close(), strstr(said, "still on its way")) && !strstr(calls, "drop"));
  check("and the file stays, as the decoder is still open", file_there);
  ADD(inside, -1); state = G30_NONE; blocks = 0; file_there = left_behind = 0; the_mode = 2;

}

/* ---- direct.c, which has a test of its own: here it only says how it was asked ---- */
volatile int direct_state;
static volatile int begins, ends;                      /* once each for each thread that draws, before the first picture and after the last */
static struct { volatile int checks, draws, seens, waits; int bad, says_on, refuses, scale_ms, seen_ms, fails, out_at_seen, on_way, stays; u32 rest, checked, drawn, came_at[200]; void *renderer; } Y;
void direct_begin(void) { if (begins != ends || drawing) Y.bad++; begins++; }
void direct_end(void) { if (begins != ends + 1 || drawing || Y.on_way) Y.bad++; ends++; }
static void until_gone(plane_ours ours) { Y.waits++; for (int i = 0; ours(0) && i < 1000; i++) Sleep(1); }
void direct_check(void *renderer, u32 at, int (*readable)(const u8 *, u32), plane_ours ours)
{
  if (W.in_renderer || !drawing || !inside || !readable || !samples_out() || Y.on_way || begins != ends + 1) Y.bad++;
  if (direct_state != DIRECT_SOON) return;
  if (gate && !ours(1)) Y.bad++;
  Y.renderer = renderer; Y.checked = at; Y.checks++; if (Y.says_on) direct_state = DIRECT_ON;
}
int direct_draw(void *renderer, u32 at, plane_ours ours)
{
  if (direct_state < DIRECT_ON) return 0;
  if (W.in_renderer || !drawing || !inside || !samples_out() || renderer != G.ren || Y.on_way) Y.bad++;
  if (Y.refuses) { Y.refuses--; return 0; }
  if (Y.stays == 1) { until_gone(ours); return ours(0) ? 0 : -1; }
  Y.drawn = at; if (Y.scale_ms) Sleep((u32)Y.scale_ms); Y.on_way = 1; Y.draws++;
  return 1;
}
u32 direct_rest(void) { return Y.rest; }
u32 direct_seen(plane_ours ours) { if (!Y.on_way) Y.bad++; if (Y.stays == 2) { until_gone(ours); Y.on_way = 0; Y.seens++; return 0; } Y.out_at_seen = samples_out(); if (Y.seen_ms) Sleep((u32)Y.seen_ms); Y.on_way = 0; u32 t = GetTickCount(); if (Y.seens < 200) Y.came_at[Y.seens] = t; Y.seens++; return Y.fails ? 0 : t; }
/* ---- which one is drawn next. Pictures of the decoder's, without the thread that draws ---- */
static void *decoded_one(int i, u32 no) { sample[i].t.vt = table; sample[i].t.kind = OUT_SAMPLE; sample[i].t.at = i; sample[i].t.refs = 1; number_is(&sample[i].t, no); return &sample[i].t; }
static int next_is(u32 want, int waits, int left)      /* its number, or 0; whether it says "not yet"; how many are still there after it */
{
  int wait, newer; void *x = next_picture(&wait, &newer);
  u32 no = x ? number_of(x) : 0;
  int now_left = (waiting != 0) + (older != 0), ok = no == want && wait == waits && now_left == left && newer == (x && waiting);
  if (!ok) printf("      number %u, waits %d, %d left, newer %d\n", no, wait, now_left, newer);
  if (x) { drawn_no = no; shown_at = GetTickCount(); M(x, 2)(x); }
  return ok;
}
#define LAID(o, w) (drop_waiting(), older = (o) ? decoded_one(0, o) : 0, waiting = (w) ? decoded_one(1, w) : 0)
#define NONE_LEFT() (drop_waiting(), !samples_out())
static void choosing(void)
{
  memset(sample, 0, sizeof sample); fresh(); cfg_refs = 4; loose = 0; drawn_no = 10; shown_at = GetTickCount();
  LAID(0, 14); check("as ever: the newest one", next_is(14, 0, 0) && NONE_LEFT());
  ways_change(WAY_SECOND); drawn_no = 10; shown_at = GetTickCount();
  LAID(11, 12); check("each second one: the one after the next is there, and the next is left out", next_is(12, 0, 0) && NONE_LEFT());
  LAID(14, 15); check("a newer one is there as well: it stays for later", next_is(14, 0, 1)); check("which is not yet its time", next_is(0, 1, 1) && NONE_LEFT());
  LAID(0, 15); shown_at = GetTickCount() - SECOND_MS; check("no further one has come: then it is", next_is(15, 0, 0) && NONE_LEFT());
  LAID(17, 18); check("many are late: the older one", next_is(17, 0, 1) && NONE_LEFT()); LAID(20, 21); check("and again, without a jump", next_is(20, 0, 1) && NONE_LEFT());
  LAID(0, 0); check("none is there", next_is(0, 0, 0)); drawn_no = 0; LAID(0, 1); shown_at = GetTickCount() - 1000; check("the first one of all is drawn", next_is(1, 0, 0) && NONE_LEFT());
  cfg_refs = 3; drawn_no = 10; LAID(12, 13); check("a stream that keeps only three pictures: its memory may be used again too soon, so the newest one", next_is(13, 0, 0) && NONE_LEFT());
  cfg_refs = 4; loose = 1; drawn_no = 10; LAID(12, 13); check("the same if there are pictures that no later one needs", next_is(13, 0, 0) && NONE_LEFT()); loose = 0;
  drawn_no = 10; LAID(12, 13); ways_change(WAY_NEWEST); check("the way changes while two wait: the newest one, and none is lost", next_is(13, 0, 0) && NONE_LEFT());
  ways_change(WAY_ORDER); drawn_no = 10; for (int i = 0; i < 60; i++) ways_out(GetTickCount()); shown_at = GetTickCount();
  LAID(11, 12); check("each one in its order, as many come: the next one", next_is(11, 0, 1)); check("and at once the one after it", next_is(12, 0, 0) && NONE_LEFT()); LAID(0, 13); check("a single one, too", next_is(13, 0, 0) && NONE_LEFT());
  LAID(16, 17); check("more than two were late: no waiting", next_is(16, 0, 1) && next_is(17, 0, 0) && NONE_LEFT());
  cfg_refs = 3; drawn_no = 20; LAID(21, 22); check("only three pictures are kept: the newest one", next_is(22, 0, 0) && NONE_LEFT()); cfg_refs = 4;
  ways_anew(); drawn_no = 30; LAID(0, 31); shown_at = GetTickCount(); check("few come, as with a map: a single one waits, so that it is not seen at the very next refresh", next_is(0, 1, 1) && NONE_LEFT());
  LAID(31, 32); check("but not if there are two", next_is(31, 0, 1) && NONE_LEFT()); Y.rest = 12; LAID(0, 33); drawn_no = 32; shown_at = GetTickCount() - 13; check("direct.c says how long that is", next_is(33, 0, 0) && NONE_LEFT());
  LAID(0, 34); shown_at = GetTickCount() - 5; check("and not sooner", next_is(0, 1, 1) && NONE_LEFT()); Y.rest = 0; drawn_no = 33; LAID(0, 34); shown_at = GetTickCount() - 13; check("else it is the time for the renderer", next_is(0, 1, 1) && NONE_LEFT());
  ways_change(WAY_NEWEST); cfg_refs = 0;
}
static void at_60(int pictures)                        /* as an iPhone sends them while something is scrolled */
{
  u32 t = GetTickCount();
  for (int i = 1; i <= pictures; i++) { u32 now = GetTickCount(); graph30_times(now, now + 17); picture(0); while ((int)(GetTickCount() - t) < i * 50 / 3) Sleep(1); }
}
static void in_each_way(void)
{
  int n;
  for (int w = 0; w < WAYS; w++) {
    fresh(); W.steps = 1; W.slow = 6; W.keeps_ms = w == WAY_ORDER ? 12 : 24; SHOWN(); Sleep(50); *path = 0; came_back = 0; ways_change(w); W.back = W.most_out = 0; int fed = (int)I.fed;
    at_60(90); until((volatile int *)&I.decoded, 91, 1000); Sleep(60);
    tally *t = &now_is[w][1]; int all_in = (int)I.fed - fed == 90 && I.decoded == 91; u32 even = t->on[1] * 100 / (t->steps ? t->steps : 1);
    printf("      %s: %u steps, on %u %u %u %u; %d samples out at most, none free %d times\n", names[w], t->steps, t->on[0], t->on[1], t->on[2], t->on[3], W.most_out, W.none_free);
    check("all go through the decoder, none back in time, and never two at once in the renderer", all_in && came_back == 90 && !W.back && !W.both && t->steps > 20);
    if (w == WAY_SECOND) check("each second one: nearly each step goes on by two pictures, and one sample is left for the decoder", even >= 85 && W.most_out <= 4 && W.none_free < 20);
    if (w == WAY_NEWEST) check("the older one is never drawn", !strchr(path, 'D'));
    if (w == WAY_ORDER) check("each one: nearly each step goes on by one picture, and one sample is left for the decoder", t->on[0] * 100 / (t->steps ? t->steps : 1) >= 85 && W.most_out <= 4 && W.none_free < 20);
    ways_change(WAY_NEWEST); *said = 0; ways_end(); check("the log tells of it", strstr(said, "in all") && strstr(said, names[w]) && !now_is[w][1].steps && !all[w][1].steps);
    graph30_close(); check("and all is given back", ALL_BACK() && !older);
  }
  fresh(); W.steps = 1; SHOWN(); W.keeps_ms = 300; ways_change(WAY_SECOND); *path = 0; for (int i = 0; i < 5; i++) { picture(0); Sleep(20); } check("a draw takes long: two wait", waiting && older && number_of(waiting) == number_of(older) + 1); W.keeps_ms = 10; Sleep(400); check("then the older one comes first, and the recorder knows", strchr(path, 'D') != 0); graph30_close(); ways_change(WAY_NEWEST);
  fresh(); W.steps = 1; SHOWN(); W.keeps_ms = 200; ways_change(WAY_SECOND); for (int i = 0; i < 5; i++) { picture(0); Sleep(20); } check("it ends while two wait", waiting && older); graph30_close(); check("both are given back", ALL_BACK() && !older && !W.read_late); ways_change(WAY_NEWEST);
  fresh(); W.steps = 1; SHOWN(); ways_change(WAY_SECOND); Sleep(100); *path = 0;
  for (int i = 0; i < 20; i++) { picture(0); Sleep(50); }
  check("as on a map, with time between them: each one is shown", (n = 0, 1) && ({ for (char *p = path; *p; p++) n += *p == 's'; n >= 19; })); graph30_close(); ways_change(WAY_NEWEST); ways_end();
}
/* ---- pictures that go into the display directly ---- */
static void wants_direct(int state_is) { memset(&Y, 0, sizeof Y); Y.says_on = 1; Y.scale_ms = 6; direct_state = state_is; }
static void directly(void)
{
  int n;
  fresh(); W.steps = 1; wants_direct(DIRECT_NOT); SHOWN(); for (int i = 0; i < 5; i++) { picture(0); Sleep(40); } check("not wanted: the renderer draws them all, and nothing is asked", W.last == 6 && !Y.checks && !Y.draws && !Y.seens); graph30_close();
  fresh(); W.steps = 1; wants_direct(DIRECT_SOON); SHOWN(); picture(0); until((volatile int *)&I.drawn, 2, 1000); Sleep(50);
  check("wanted: one that the renderer has drawn is compared, with the renderer that is in use", Y.checks == 1 && W.last == 2 && Y.checked == W.address && Y.checked == GIVEN(2) && Y.renderer == G.ren && !Y.draws);
  *path = 0; picture(0); until(&Y.seens, 1, 1000); Sleep(30); check("the next one goes there directly, and the renderer gets none", Y.draws == 1 && Y.drawn == GIVEN(3) && W.last == 2 && I.drawn == 3 && !Y.bad);
  check("the decoder has its sample back before that one is seen", Y.out_at_seen == 0); { char *d = strpbrk(path, "dD"), *e = strchr(path, 's'); check("it is noted as seen when it is", d && e && d < e && shown_at == Y.came_at[0] && last_at == GIVEN(3)); }
  Y.refuses = 1; picture(0); until((volatile int *)&I.drawn, 4, 1000); Sleep(30); check("one that cannot go there is drawn by the renderer", W.last == 3 && W.address == GIVEN(4) && Y.draws == 1 && Y.seens == 1 && !Y.bad);
  Y.fails = 1; { u32 was = shown_at; picture(0); until(&Y.seens, 2, 1000); Sleep(30); check("one that is never seen is not noted as seen", shown_at == was && Y.draws == 2); } Y.fails = 0;
  direct_state = DIRECT_REFUSED; picture(0); until((volatile int *)&W.last, 4, 1000); Sleep(30); check("given up: the renderer draws on", W.last == 4 && W.address == GIVEN(6) && Y.draws == 2 && Y.checks == 1);
  direct_state = DIRECT_SLOW; picture(0); until(&Y.draws, 3, 1000); Sleep(30); check("slow is still directly", Y.draws == 3 && W.last == 4);
  n = Y.draws; the_mode = 7; until((volatile int *)&gate, 0, 1000); for (int i = 0; i < 4; i++) { picture(0); Sleep(20); } check("the camera: nothing goes there any more", Y.draws == n && !gate && !Y.on_way);
  graph30_close(); the_mode = 2; graph30_tidy(); check("all is given back", ALL_BACK() && !older && !W.read_late && !W.order_bad && !graph30_covered() && !Y.bad);

  for (int how = 0; how < 4; how++) {                  /* the camera, or full view is left, while one is in the scaler, or on its way to the screen */
    int camera = how & 1, n; u32 t;
    fresh(); W.steps = 1; wants_direct(DIRECT_ON); SHOWN(); picture(0); until(&Y.seens, 1, 1000); Sleep(30); int last = W.last, drawn = (int)I.drawn; Y.stays = 1 + how / 2; *path = 0; picture(0); check(how / 2 ? "one is on its way to the screen" : "one is in the scaler", until(&Y.waits, 1, 1000)); Sleep(20);
    t = GetTickCount(); if (camera) the_mode = 7; else graph30_place(0, 0, 0, 0); until((volatile int *)&drawing, 0, 1000); t = GetTickCount() - t;
    check(camera ? "the camera comes: the picture is let go within its next look at the display" : "full view is left: at once", !gate && t < 260 && W.last == last && !samples_out() && !Y.on_way && !strchr(path, 's') && !Y.bad);
    if (!(how / 2)) check("it is not counted as drawn", (int)I.drawn == drawn);
    graph30_close(); the_mode = 2; graph30_tidy(); check("all is given back", ALL_BACK() && !older && !W.read_late && !W.order_bad && begins == ends && !Y.bad);
  }
  { int was = begins; fresh(); W.steps = 1; wants_direct(DIRECT_ON); SHOWN(); picture(0); until(&Y.seens, 1, 1000); check("each thread that draws begins once", begins == was + 1 && ends == was); graph30_close(); check("and ends once, after its last picture", ends == was + 1 && !Y.bad); }

  fresh(); W.steps = 1; wants_direct(DIRECT_SOON); up(); until_state(G30_PICTURE, 3000); picture(0); until(&Y.checks, 1, 1000); check("a picture of which only a part is shown: the place of that part is told", Y.checked == W.address && P.from && Y.checks == 1);
  picture(0); until(&Y.draws, 1, 1000); Sleep(30); { u32 there = Y.drawn; int back = 1; for (int i = 0; i < 4; i++) if (sample[i].t.refs) back = 0; check("directly as well, and what the decoder gave is as it was", there == last_at + (u32)P.from && back && !Y.bad); } graph30_close(); check("all is given back again", ALL_BACK());

  fresh(); W.steps = 1; W.slow = 6; wants_direct(DIRECT_SOON); Y.seen_ms = 8; SHOWN(); ways_change(WAY_ORDER); picture(0); until(&Y.checks, 1, 1000); at_60(90); until((volatile int *)&I.decoded, 92, 1000); Sleep(60);
  { tally *t = &now_is[WAY_ORDER][1]; printf("      directly: %d draws, on %u %u %u %u; %d samples out at most, none free %d times\n", Y.draws, t->on[0], t->on[1], t->on[2], t->on[3], W.most_out, W.none_free);
    check("60 a second, each one directly: nearly none is left out", Y.draws >= 80 && t->on[0] * 100 / (t->steps ? t->steps : 1) >= 85 && !W.back && !Y.bad && W.none_free < 20); }
  ways_change(WAY_NEWEST); ways_end(); Y.seen_ms = 300; for (int i = 0; i < 3; i++) picture(0); until(&Y.on_way, 1, 1000); { u32 t = GetTickCount(); graph30_close(); check("closed while one is on its way: that is waited for", !Y.on_way && GetTickCount() - t < 900 && ALL_BACK() && !W.read_late && !Y.bad); }

  keeps = 1; fresh(); W.steps = 1; wants_direct(DIRECT_SOON); SHOWN(); for (int i = 0; i < 5; i++) { picture(0); until((volatile int *)&whole, 0, 500); } Sleep(50); check("the decoder has to wait for each picture: the renderer draws them", !Y.checks && !Y.draws && W.last == 6); graph30_close(); keeps = 4;
  graph30_own_drawing = 0; fresh(); W.steps = 1; wants_direct(DIRECT_ON); SHOWN(); for (int i = 0; i < 5; i++) { picture(0); until((volatile int *)&whole, 0, 500); } Sleep(50); check("the decoder draws itself: the same", !Y.checks && !Y.draws && W.last == 6); graph30_close(); graph30_own_drawing = 1;
  wants_direct(DIRECT_NOT);
}
static void carplay(void)
{
  int n;
  /* 6: CarPlay, 748 wide, with the unit's own player loaded, as DiPO.exe does before each stream */
  fresh(); PLAYER();
  check("held is seen", graph30_held());
  check("the unit's own player is ended, then all of the picture joins", CARPLAY() == 1 && !W.player && W.stops == 2 && !graph30_capture() && strstr(calls, "player stop;player stop;mode"));
  check("the decoder is told 960, the renderer 748", W.in_w == 960 && W.in_h == 856 && W.told_w == 748 && P.wide == 748 && P.from == 0);
  check("nobody else takes anything from the stream then", graph30_alone());
  check("nothing has run, the display is untouched", !strstr(calls, "run") && !strstr(calls, "show") && the_mode == 2);
  graph30_place(10, 56, 748, 856); n = settings_of(748, 856); graph30_give(stream, (u32)n); picture(1);
  check("the picture is on the plane", until_state(G30_PICTURE, 3000) && the_mode == 12 && W.address == picture_address && !W.order_bad && W.dest[2] == 748 && W.dest[3] == 856);
  check("each step was on the disk before it was taken", !W.unsynced && strstr(said, "[step] ending the unit's own player") && strstr(said, "[step] the first picture goes into the decoder"));
  check("closes, and all is given back", graph30_close() && !refs() && !W.com && the_mode == 2 && !file_there && !graph30_alone());
  fresh(); memset(&K, 0, sizeof K); CARPLAY(); graph30_close(); check("no picture was up: none is kept, and an older one stays", !K.n && !K.drops);
  CARPLAY(); graph30_place(10, 56, 748, 856); n = settings_of(748, 856); graph30_give(stream, (u32)n); picture(1);
  for (int i = 0; i < TRIED_AFTER; i++) { picture(0); until((volatile int *)&I.drawn, i + 2, 500); }     /* not so fast that some are left out */
  check("while all is quiet it is tried once, and nothing stays from that", until(&K.drops, 1, 2000) && K.n == 1 && !K.bad && K.rows == 864 && strstr(said, "as a trial"));
  Sleep(100); check("no picture has come since: at the end the last one is kept all the same", graph30_close() && K.n == 2 && K.drops == 1 && K.at == (const u8 *)picture_address);
  fresh(); memset(&K, 0, sizeof K); unreadable = 2048 * 600; CARPLAY(); graph30_place(10, 56, 748, 856); graph30_give(stream, (u32)n); picture(1); until_state(G30_PICTURE, 3000); Sleep(50);
  check("memory of which a part cannot be read is not touched, and an older picture does not count any more", graph30_close() && K.n == 1 && !K.at && strstr(said, "cannot be read")); unreadable = 0;
  check("and it is not asked again in this run", video_keeps_none == 1); video_keeps_none = 0;
  unsigned most = 0, quick = 0, steps[G30_STEPS];
  fresh(); CARPLAY(); graph30_place(10, 56, 748, 856); graph30_give(stream, (u32)n); picture(1); until_state(G30_PICTURE, 3000); take(cm, 1000); up_at = GetTickCount() - SILENT_MS - 1000; up_fed = I.fed - SILENT_FED - 1;
  hide(); watch(GetTickCount()); check("the picture is just being taken away: that is no silent decoder", state == G30_READY && !tell_true); ReleaseMutex(cm); graph30_close();
  fresh(); CARPLAY(); graph30_place(10, 56, 748, 856); graph30_give(stream, (u32)n); picture(1); until_state(G30_PICTURE, 3000); Sleep(50); calls[0] = 0; graph30_place(10, 56, 748, 480); Sleep(150);
  check("another height only: the surface is told, and nothing else is touched", strstr(calls, "show 10,56,748,480,0000;") && !strstr(calls, "hide") && !strstr(calls, "set") && !strstr(calls, "stop") && the_mode == 12 && state == G30_PICTURE && !graph30_wants_key());
  { int was = (int)I.drawn; picture(0); check("the pictures go on, without a whole one", until((volatile int *)&I.drawn, was + 1, 1000) && state == G30_PICTURE); }
  calls[0] = 0; for (int i = 0; i < 40; i++) { graph30_place(10, 56, 748, i % 2 ? 856 : 480); Sleep(i % 7); } Sleep(200); check("many changes: the last one counts, and it was never taken away", up_h == 856 && on && gate && the_mode == 12 && !strstr(calls, "hide"));
  calls[0] = 0; graph30_place(10, 56, 748, 480); the_mode = 7; Sleep(250); check("the camera at that moment: its display is not touched any more", the_mode == 7 && !on); the_mode = 2; graph30_close(); graph30_tidy();
  fresh(); check("the renderer is told 30 a second, as by the unit's players", CARPLAY() == 1 && W.told_each == 333333 && v_in.time[0] == 333333 && graph30_close());
  fresh(); CARPLAY(); graph30_hold(&most, &quick, steps); W.keeps_ms = 30; graph30_place(10, 56, 748, 856); graph30_give(stream, (u32)n); picture(1); until_state(G30_PICTURE, 3000); Sleep(60);
  unsigned kept_ms = graph30_hold(&most, &quick, steps); check("how long it keeps a picture is measured, once", kept_ms >= 25 && kept_ms < 200 && most >= kept_ms && !quick && graph30_hold(&most, &quick, steps) == 0 && most == 0);
  W.keeps_ms = 2; picture(0); until((volatile int *)&I.drawn, 2, 1000); Sleep(30); kept_ms = graph30_hold(&most, &quick, steps); check("and how many it kept for one refresh only", quick == 1 && kept_ms <= QUICK_MS);
  { static const u32 gaps[] = { 1, 17, 24, 26, 33, 41, 43, 50, 58, 60, 5000 }; u32 at = 1000; stepped(at); graph30_hold(&most, &quick, steps); for (int i = 0; i < (int)(sizeof gaps / sizeof *gaps); i++) stepped(at += gaps[i]);
    graph30_hold(&most, &quick, steps); check("how many refreshes went by from one picture to the next is counted", steps[0] == 3 && steps[1] == 3 && steps[2] == 3 && steps[3] == 2); graph30_hold(&most, &quick, steps); check("and begins anew each time", !steps[0] && !steps[1] && !steps[2] && !steps[3]); }
  graph30_close();
  fresh(); CARPLAY(); graph30_hold(&most, &quick, steps); graph30_place(10, 56, 748, 856); graph30_give(stream, (u32)n); picture(1); until_state(G30_PICTURE, 3000); Sleep(30); graph30_hold(&most, &quick, steps); check("the first picture has none before it", I.drawn == 1 && steps[0] + steps[1] + steps[2] + steps[3] == 0);
  *path = 0; picture(0); until((volatile int *)&I.drawn, 2, 1000); Sleep(30); check("the way of a picture is told step by step", !strcmp(path, "iods")); graph30_hold(&most, &quick, steps); check("the second one has", steps[0] + steps[1] + steps[2] + steps[3] == 1); graph30_close();
  fresh(); PLAYER();
  check("the next stream loads that player again: it is ended again", CARPLAY() == 1 && !W.player && graph30_close());
  fresh(); PLAYER(); W.second = 7;
  check("what the second Stop says is in the log", CARPLAY() == 1 && strstr(said, "a second Stop says 7") && graph30_close());

  own_events = 0; fresh(); PLAYER(); W.stubborn = 1;
  check("the player does not go: the join fails, and nothing ever runs", CARPLAY() == 0 && strstr(graph30_error(), "another player") && !graph30_capture() && !strstr(calls, "run") && !strstr(calls, "pause") && !strstr(calls, "show") && !W.order_bad);
  graph30_close(); check("and all is given back", !refs() && !W.com && the_mode == 2);
  CloseHandle(W.player); W.player = 0;

  fresh(); PLAYER(); W.stubborn = 1;
  CARPLAY(); graph30_close(); CloseHandle(W.player); W.player = 0;
  check("events that were another's are not taken for our own later", !own_events);
  own_events = 1; fresh(); PLAYER(); W.stubborn = 1;
  check("the player does not go, after our own filters left events too: still nothing runs", CARPLAY() == 0 && !graph30_capture() && !strstr(calls, "run") && !strstr(calls, "pause") && !W.order_bad);
  graph30_close(); CloseHandle(W.player); W.player = 0; own_events = 0;

  fresh(); W.most = 1843200;
  check("a renderer that holds 1,843,200: the left 704 columns join", CARPLAY() == 1 && W.told_w == 704 && P.from == 0 && !graph30_capture());
  graph30_place(10, 56, 748, 856); n = settings_of(748, 856); graph30_give(stream, (u32)n); picture(1);
  check("point for point, so that fingers still fit, from the decoder's own address", until_state(G30_PICTURE, 3000) && W.address == picture_address && !W.order_bad && W.dest[2] == 704 && W.dest[3] == 856);
  graph30_close();
  fresh(); W.most_w = 640;
  check("a renderer that takes 640 at most", CARPLAY() == 1 && W.told_w == 640 && P.dw == 640 && P.dh == 856 && graph30_close());

  fresh(); W.lists = 1;
  check("the scan finds a type that only the renderer lists, at the full size, with the decoder told its own width", CARPLAY() == 1 && !graph30_capture() && strstr(said, "that subtype at 748x856 joins: 0"));
  check("but a picture of another type is not mistaken for ours", W.told_w == 748 && graph30_close() && !refs());

  fresh(); W.join = (int)0x80004005;
  check("no shape joins, but the decoder is free: its pictures are copied out", CARPLAY() == 1 && graph30_capture() && P.wide == 748 && P.from == 0);
  graph30_close(); check("capture gives all back", !refs() && !W.com && the_mode == 2);

  fresh(); W.only_true = 1;
  check("a decoder that does not take 960 is told 748", CARPLAY() == 1 && W.in_w == 748 && W.told_w == 748 && graph30_close());

  fresh(); W.leak_events = 1;
  check("our own filters leave their events behind", CARPLAY() == 1 && graph30_close() && own_events);
  W.join = (int)0x80004005; W.stops = 0;
  check("they cannot be told from another player's: without the renderer the decoder does not run", CARPLAY() == 0 && !graph30_capture() && !strstr(calls, "run") && !strstr(calls, "pause"));
  graph30_close(); W.join = 0;
  check("but the renderer may still be joined", CARPLAY() == 1 && !graph30_capture() && graph30_close());
  CloseHandle(W.events); W.events = 0; own_events = 0;

  fresh(); W.silent = 1;
  CARPLAY(); graph30_place(10, 56, 748, 856); n = settings_of(748, 856); graph30_give(stream, (u32)n); picture(1);
  check("one picture went in and the stream ends: that says nothing about the width", until(&W.got, 1, 3000) && graph30_close() && !tell_true);
  fresh(); W.silent = 1;
  CARPLAY(); graph30_place(10, 56, 748, 856); graph30_give(stream, (u32)n); picture(1);
  for (int i = 0; i < SILENT_FED + 2; i++) { Sleep(20); picture(0); }
  check("a decoder that is fed and stays silent: given up, and said", until_state(G30_FAILED, SILENT_MS + 2000) && strstr(graph30_error(), "none comes out"));
  check("the thread that draws has had nothing, so it is not to blame", apart && !graph30_apart());
  graph30_close(); fresh();
  check("the next try tells the true width", CARPLAY() == 1 && W.in_w == 748 && graph30_close());

}

/* the finer picture, 940 x 1080 in the same place */
#define FINER() graph30_open(940, 1080, 0, 940, 748, 856)
static void finer(void)
{
  int n;
  fresh(); check("the finer picture: the decoder is told 960 x 1080, the renderer 940 columns", FINER() == 1 && W.in_w == 960 && W.in_h == 1080 && W.told_w == 940 && P.wide == 940 && P.from == 0 && !graph30_capture());
  PLACE(); n = settings_of(940, 1080); graph30_give(stream, (u32)n); picture(1);
  check("it fills the place, though it is 0.4 % out of shape", until_state(G30_PICTURE, 3000) && W.address == picture_address && !W.order_bad && W.dest[0] == 0 && W.dest[1] == 0 && W.dest[2] == 748 && W.dest[3] == 856);
  check("closes, and all is given back", graph30_close() && !refs() && !W.com && the_mode == 2 && !file_there);
  fresh(); W.most_w = 704; check("a renderer that does not take it, but would take a part: none is shown instead", FINER() == 1 && graph30_capture() && P.wide == 940 && !strstr(said, "only a part"));
  graph30_close(); check("and that is over when it is closed", !graph30_capture());
  fresh(); W.silent = 1; FINER(); PLACE(); graph30_give(stream, (u32)n); picture(1); for (int i = 0; i < SILENT_FED + 2; i++) { Sleep(20); picture(0); }
  check("the decoder stays silent: given up, and another try is worth it", until_state(G30_FAILED, SILENT_MS + 2000) && graph30_other_width()); check("but only one", !graph30_other_width()); graph30_close();
  fresh(); check("the next try tells the true width", FINER() == 1 && W.in_w == 940 && !graph30_other_width() && graph30_close());
  fresh(); W.silent = 1; FINER(); PLACE(); graph30_give(stream, (u32)n); picture(1); for (int i = 0; i < SILENT_FED + 2; i++) { Sleep(20); picture(0); }
  check("silent with that as well: no third try", until_state(G30_FAILED, SILENT_MS + 2000) && !graph30_other_width() && !tell_true); graph30_close(); tell_true = HIGH_WIDTH;
  fresh(); check("which says nothing about the usual one", CARPLAY() == 1 && W.in_w == 960 && graph30_close()); tell_true = 0;
}

static void own_thread(void)
{
  int n;
  /* 7: drawing on a thread of its own */
  fresh(); W.steps = 1; check("the picture comes up", SHOWN() && drawers == 1 && !graph30_in_turn() && graph30_apart());
  until(&drawing, 0, 500); W.keeps_ms = 40;
  DWORD began = GetTickCount(); for (int i = 0; i < 20; i++) { picture(0); Sleep(4); } until((volatile int *)&I.decoded, 21, 3000); began = GetTickCount() - began;
  check("the decoder does not wait for the renderer", I.decoded == 21 && began < 20 * 40 / 2 && !W.none_free);
  until(&drawing, 0, 500); Sleep(120);
  check("a newer picture takes the place of the one that waits, and the last one is drawn for sure", I.drawn >= 3 && I.drawn < 14 && W.last == I.drawn && W.address == GIVEN(21) && !W.back);
  check("never two in the renderer at once, and one sample is always left for the decoder", !W.both && W.most_out <= 3 && !W.order_bad);
  check("closes: the thread has ended, all is given back", graph30_close() && ALL_BACK() && the_mode == 2);
  check("what was drawn is still known", graph30_apart()); check("an opening that fails at once has nothing to do with that", !graph30_open(8, 8, 0, 8, 748, 856) && graph30_state() == G30_FAILED && !graph30_apart()); state = G30_NONE;
  fresh(); W.steps = 1; late_drawer = 150; CARPLAY(); PLACE(); graph30_give(stream, (u32)n); picture(1); for (int i = 0; i < 4; i++) picture(0);
  check("the first picture is drawn, however late the thread is: it may carry a new type", until_state(G30_PICTURE, 3000) && W.first == GIVEN(1)); 
  graph30_place(0, 0, 0, 0); until(&surfaces, 0, 1000); until((volatile int *)&I.renewed, 1, 1000); PLACE(); u32 so_far = I.decoded; picture(1); for (int i = 0; i < 4; i++) picture(0);
  check("and so is the first one of new filters", until_state(G30_PICTURE, 3000) && W.first == GIVEN(so_far + 1)); late_drawer = 0; Sleep(60); check("and all is given back", graph30_close() && ALL_BACK());
  fresh(); W.steps = 1; SHOWN(); int both = one_waits(200), before = (int)W.last;
  began = GetTickCount(); check("closed while one is drawn and one waits: the first is waited for, the other is not drawn any more", both && graph30_close() && (int)W.last == before && !W.in_renderer && !W.order_bad && !W.read_late && GetTickCount() - began < 1000 && !strstr(said, "still on its way") && ALL_BACK());
  fresh(); W.steps = 1; SHOWN(); both = one_waits(200); calls[0] = 0; the_mode = 7;
  check("the camera comes while one is drawn and one waits: the filters are let go", both && until_state(G30_READY, 1000) && until(&file_there, 0, 1000) && !refs() && !samples_out() && !drawers && graph30_covered() && !W.read_late && !strcmp(calls, "stop 3;stop 2;") && !strstr(said, "still on its way"));
  the_mode = 2; graph30_tidy(); W.keeps_ms = 0; check("and afterwards it is there again, with a new thread", SHOWN() && drawers == 1 && graph30_close() && ALL_BACK());
  fresh(); W.steps = 1; SHOWN(); both = one_waits(200); before = (int)W.last; graph30_place(0, 0, 0, 0); until((volatile int *)&the_mode, 2, 1000); Sleep(250); PLACE(); Sleep(250);
  check("its place is gone while one is drawn and one waits, and comes back: that one is not drawn any more", both && (int)W.last == before && !waiting && !samples_out()); picture(1); check("it goes on with a whole picture", until_state(G30_PICTURE, 2000) && !W.order_bad && !W.both && graph30_close() && ALL_BACK());

  keeps = LEAST_REFS - 1; fresh(); W.steps = 1; SHOWN(); W.keeps_ms = 20; for (int i = 0; i < 6; i++) { picture(0); until((volatile int *)&whole, 0, 500); }
  check("a stream that keeps too few pictures: each one is waited for, as before", graph30_in_turn() && until((volatile int *)&I.drawn, 7, 1000) && I.decoded == 7 && !W.both && W.most_out == 1 && strstr(said, "that 2 pictures are kept") && graph30_close() && ALL_BACK()); keeps = 4;
  fresh(); W.steps = 1; SHOWN(); check("until one comes that no later one needs", !graph30_in_turn()); W.keeps_ms = 20; for (int i = 0; i < 6; i++) { picture_of(i & 1 ? 0x41 : 0x01); until((volatile int *)&whole, 0, 500); }
  check("from then on it is so, too", graph30_in_turn() && until((volatile int *)&I.drawn, 7, 1000) && I.decoded == 7 && !W.both && strstr(said, "no later one needs") && graph30_close() && ALL_BACK());
  fresh(); SHOWN(); check("the next stream is looked at anew", !graph30_in_turn() && graph30_close());
  graph30_own_drawing = 0; fresh(); W.steps = 1; check("not wanted: there is no such thread, and the decoder draws itself", SHOWN() && !drawers && graph30_in_turn() && !graph30_apart()); W.keeps_ms = 20; for (int i = 0; i < 5; i++) { picture(0); until((volatile int *)&whole, 0, 500); }
  check("each picture then", until((volatile int *)&I.drawn, 6, 1000) && W.most_out == 1 && !W.both && graph30_close() && ALL_BACK()); graph30_own_drawing = 1;
  no_drawer = 1; fresh(); check("the thread cannot be started: the same", SHOWN() && !drawers && graph30_in_turn() && strstr(said, "no thread for the drawing") && graph30_close() && ALL_BACK()); no_drawer = 0;

  fresh(); W.steps = 1; SHOWN(); calls[0] = 0; W.stuck = 1; picture(0); until(&W.in_renderer, 1, 1000);
  check("the renderer does not come back, while the decoder goes on: that is noticed", until_state(G30_HUNG, STUCK_MS + 1500) && strstr(graph30_error(), "does not answer"));
  graph30_close(); check("closing takes nothing away from under it, and says so", strstr(said, "still on its way") && !strstr(calls, "drop") && state != G30_PICTURE);
  check("nor is the decoder stopped, whose memory it may be reading", strstr(calls, "stop 3;") && !strstr(calls, "stop 2;") && !W.read_late);
  check("and nothing new is begun, which would wait for it without an end", CARPLAY() == 0 && strstr(said, "never come back") && graph30_state() >= G30_FAILED && !strstr(calls, "add"));
  check("the program ends like that: it hears of it", !graph30_end()); ended = 0;
  W.stuck = 0; check("when it does come back the thread ends", until((volatile int *)&drawers, 0, 2000) && !inside && !samples_out());
  state = G30_NONE; check("but the decoder was never closed: it is left alone until the unit has restarted", file_there && CARPLAY() == -1 && !strstr(calls, "add"));
  for (int i = 0; i < KINDS; i++) things[i].refs = 0;
  state = G30_NONE; blocks = 0; file_there = left_behind = 0; the_mode = 2; fresh(); W.steps = 1; SHOWN(); calls[0] = 0; W.stuck = 1; picture(0); until(&W.in_renderer, 1, 1000); the_mode = 7;
  check("the camera comes while the renderer does not come back: the picture steps aside, nothing is taken away from under it, and the file stays", until((volatile int *)&left_behind, 1, 3000) && !on && file_there && strstr(said, "still on its way") && !strstr(calls, "drop"));
  W.stuck = 0; until((volatile int *)&drawers, 0, 2000); graph30_close(); check("it comes back later: the decoder was never closed all the same, so the file still stays", !inside && file_there);
  for (int i = 0; i < KINDS; i++) things[i].refs = 0;
  graph30_tidy(); been_up = left_up = on = 0;
  state = G30_NONE; blocks = 0; file_there = left_behind = 0; the_mode = 2; fresh(); check("and the next one is as good as new", SHOWN() && graph30_state() == G30_PICTURE && drawers == 1 && graph30_close() && ALL_BACK());
}

static void slow_ones(void)
{
  int n = settings_of(748, 856);
  /* a slow opening leaves seconds of pictures waiting */
  graph30_own_drawing = 0; fresh(); W.slow = 35;
  CARPLAY(); n = settings_of(748, 856); graph30_give(stream, (u32)n); picture(1);
  for (int i = 0; i < 200; i++) picture(0);
  graph30_place(10, 56, 748, 856);
  check("far behind: the first picture is drawn at once", until_state(G30_PICTURE, 1000) && whole > 100 && !I.overflow);
  Sleep(1200);
  check("and some of those that follow, while it catches up", I.drawn >= 3 && I.drawn < I.decoded / 4 && whole > BEHIND && graph30_state() == G30_PICTURE);
  check("letting go is on the disk before it is done", graph30_close() && !W.unsynced && strstr(said, "[step] letting the filters go"));
  graph30_own_drawing = 1; fresh(); W.steps = 1; W.keeps_ms = 25; W.slow = 4; CARPLAY(); graph30_give(stream, (u32)n); picture(1); for (int i = 0; i < 200; i++) picture(0);
  PLACE(); check("the same with a thread that draws: nobody waits for the renderer, and the picture is up to date at once", until_state(G30_PICTURE, 1000) && until((volatile int *)&I.decoded, 201, 5000) && I.drawn > 18 && I.drawn < 100 && (Sleep(100), W.address == GIVEN(201)) && !W.back && graph30_close() && ALL_BACK());

  /* 5: a filter that never answers */
  fresh(); W.hang = REN;
  graph30_open(1280, 720, 320, 640, 748, 856); graph30_place(10, 56, 748, 856); n = settings_of(1280, 720); graph30_give(stream, (u32)n); picture(1);
  check("the plane comes up, the renderer hangs", until((volatile int *)&the_mode, 12, 2000));
  graph30_place(0, 0, 0, 0);                           /* the graph thread would take it away, and hangs: so closing does it */
  check("closing gives up after a while, and the file stays: the decoder may still be open", !graph30_close() && file_there && graph30_open(1280, 720, 320, 640, 748, 856) != 1);
  check("but the picture is away", the_mode == 2);

  graph30_place(0, 0, 0, 0); state = G30_NONE; thread = 0; on = 0; file_there = 0; the_mode = 2;     /* that thread hangs for good; the rest of this goes on without it */
  fresh(); PLAYER(); W.stop_hangs = 1;
  DWORD t = GetTickCount();
  check("a Stop that does not come back: given up in time, and nothing is made", CARPLAY() == 0 && GetTickCount() - t < STOP_MS + 1000 && !W.made && strstr(graph30_error(), "does not end"));
  t = GetTickCount();
  check("and it is not called again", CARPLAY() == 0 && GetTickCount() - t < 1000 && !W.made && W.stops == 0);

}

/* ---- a second video in the same decoder. Its pictures are heads of real ones with nothing behind them: turns.c reads them, and tests/turns_test.py shows that what it makes of them is right ---- */
enum { ROUND = 16 };
static u32 long_each;                                  /* 0: no picture is kept for long; else the first three, and then each so many a one, in three places in turns, as an iPhone does it */
static int long_place(u32 frame) { return long_each && (frame < 3 || frame % long_each == 0) ? (int)((frame < 3 ? frame : frame / long_each) % 3) : -1; }
static int head_of(int sets, int w, int h, int whole_, u32 frame)      /* in `stream`, with lengths in front */
{
  int n = 0;
  memset(stream, 0, sizeof stream);
  for (int i = sets ? 0 : 2; i < 3; i++) {
    bit_at = (n + 4) * 8;
    if (!i) { put(0x67, 8); put(100, 8); put(0, 8); put(31, 8); put_ue(0); put_ue(1); put_ue(0); put_ue(0); put(0, 2); put_ue(0); put_ue(2); put_ue(4); put(0, 1); put_ue((u32)(w + 15) / 16 - 1); put_ue((u32)(h + 15) / 16 - 1); put(3, 2); put(0, 1); put(0, 1); put(1, 1); }
    else if (i == 1) { put(0x68, 8); put_ue(0); put_ue(0); put(2, 2); put_ue(0); put_ue(0); put_ue(0); put(0, 3); put_ue(0); put_ue(0); put_ue(0); put(0, 3); put(1, 1); }
    else {
      put(whole_ ? 0x65 : 0x41, 8); put_ue(0); put_ue(whole_ ? 7 : 5); put_ue(0); put(frame % ROUND, 4);
      if (whole_) { put_ue(0); put(0, 1); put(long_each != 0, 1); }
      else {
        int before = long_place(frame - 1), is = long_place(frame);
        put(0, 1); put(before >= 0, 1); if (before >= 0) { put_ue(2); put_ue((u32)before); put_ue(3); }
        put(is >= 0, 1); if (is >= 0) { put_ue(4); put_ue(3); put_ue(6); put_ue((u32)is); put_ue(0); }
        put_ue(0);
      }
      put_ue(0); while (bit_at & 7) put(1, 1);
      for (int k = 0; k < 40; k++) put(0x5A, 8);
    }
    int l = (bit_at + 7) / 8 - n - 4;
    stream[n + 3] = (u8)l; n += 4 + l;
  }
  return n;
}
static void more_of(void) { printf("[state %d, gate %d, away %d; two: on %d broken %d breaks %d alone %d never %d; in %u out %u given %u came %u run %u proven %u held %u; fed %u decoded %u, late %d most %d, times %d]\n", state, gate, away, two.on, two.broken, two.breaks, two.alone, two.never, two.in, two.out, two.given, two.came, two.run, two.proven, two.held, I.fed, I.decoded, W.late, W.most_late, W.ntimes); }
static u32 car_frame, map_frame, map_number, map_run;
static void car_picture(int whole_)                    /* CarPlay's */
{
  if (whole_) car_frame = 0;
  int n = head_of(whole_, 748, 856, whole_, car_frame++);
  for (int at = 0, l; at < n; at += 4 + l) { l = stream[at + 3]; memcpy(stream + at, "\0\0\0\1", 4); }
  graph30_give(stream, (u32)n);
}
static int map_picture(int whole_, int w)              /* the second video's; 0: it is not taken */
{
  if (whole_) { map_frame = 0; map_run = graph30_second_run(); }
  int n = head_of(whole_, w, 856, whole_, map_frame++), sets = whole_ ? stream[3] + 4 + stream[stream[3] + 7] + 4 : 0;
  return graph30_second_give(map_run, stream, (u32)sets, stream + sets, (u32)(n - sets), ++map_number);
}
static int came_out(int n) { return until((volatile int *)&two.out, n, 1500); }
static int runs_for_two(void)                          /* CarPlay is up, and the second video may come */
{
  fresh(); W.steps = 1; if (CARPLAY() != 1) return 0;
  PLACE(); car_picture(1); if (!until_state(G30_PICTURE, 3000)) return 0;
  for (int i = 1; i < TWO_PROVEN; i++) { if (graph30_second_run()) return 0; car_picture(0); came_out(i + 1); }
  return until((volatile int *)&two.proven, TWO_PROVEN, 1000) && graph30_second_run();
}
static int use_it(void *renderer, int (*can)(const u8 *, u32), void *about) { (void)can; *(int *)about = renderer == (void *)&things[REN] && inside; return 7; }
static int none_waits(void) { for (int n = 0; n < 200; n++, Sleep(10)) if (!two.waits && !count && two.in == two.out) return 1; return 0; }
static HANDLE uses; static int stopped_meanwhile;
static int uses_long(void *renderer, int (*can)(const u8 *, u32), void *about) { (void)renderer; (void)can; (void)about; SetEvent(uses); Sleep(60); stopped_meanwhile = W.runs[0] != 2 || W.runs[1] != 2; return 1; }
static int uses_too_long(void *renderer, int (*can)(const u8 *, u32), void *about) { (void)renderer; (void)can; (void)about; SetEvent(uses); Sleep(INSIDE_MS + INSIDE_MS / 2); return 1; }
static DWORD WINAPI uses_it_long(void *unused) { (void)unused; graph30_with_renderer(uses_too_long, 0); return 0; }
static DWORD WINAPI uses_renderer(void *unused) { (void)unused; graph30_with_renderer(uses_long, 0); return 0; }
static void two_videos(void)
{
  unsigned at = 0; int about = 0, shown;
  graph30_two = 0; fresh(); W.steps = 1; CARPLAY(); PLACE(); car_picture(1); until_state(G30_PICTURE, 3000); for (int i = 0; i < 12; i++) car_picture(0);
  check("not wanted: nothing is different, and no second video is taken", until((volatile int *)&I.decoded, 13, 1000) && !two.on && !graph30_second_run() && !two.in && !W.timed && graph30_close() && ALL_BACK());
  graph30_two = 1; map_number = 100; HANDLE e = CreateEventW(0, 0, 0, 0); graph30_second_tell(e);
  check("no renderer yet: nobody can use it", graph30_with_renderer(use_it, &about) == -1 && !about);
  check("the second video has to wait until CarPlay's pictures have come back under their numbers", runs_for_two());
  shown = (int)W.last; check("it begins with a whole one", !graph30_second_done(0, &at) && map_picture(1, 748) && came_out(9) && !WaitForSingleObject(e, 1000));
  check("its address is known, and the renderer has not had it", graph30_second_done(0, &at) == 101 && at == GIVEN(9) && graph30_second_done(101, &at) == 101 && (Sleep(60), (int)W.last == shown));
  until(&drawing, 0, 500); for (int i = 0; i < 10; i++) { map_picture(0, 748); car_picture(0); came_out(11 + 2 * i); }
  check("both in turns: each is known again, and only the newest three can be had", came_out(29) && graph30_second_done(0, &at) == 111 && graph30_second_done(109, &at) == 109 && !graph30_second_done(108, &at) && two.came == 11 && I.decoded == 18);
  Sleep(80); check("the renderer has had CarPlay's only, and none with a time", (int)W.last > shown && !W.timed && !W.order_bad && !W.back && W.address == W.last * 0 + W.address && two.breaks == 0);
  check("the renderer can be used meanwhile, and is held for so long", graph30_with_renderer(use_it, &about) == 7 && about == 1 && !inside);
  check("a picture of the second one is missing: it has to begin anew, CarPlay goes on", (map_frame++, map_picture(0, 748)) && until((volatile int *)&map_run, (int)map_run, 1) && (Sleep(50), graph30_second_run() && graph30_second_run() != map_run) && !map_picture(0, 748) && graph30_state() == G30_PICTURE);
  int out = (int)two.out; car_picture(0); check("which it can", came_out(out + 1) && map_picture(1, 748) && came_out(out + 2) && graph30_second_done(0, &at) == (int)map_number);
  check("the places of those before a whole one are free: they cannot be had any more", map_number > 1 && !graph30_second_done(111, &at) && !graph30_second_done(110, &at));
  car_picture(1); check("a whole one of CarPlay's in between changes nothing", came_out(out + 3) && map_picture(0, 748) && came_out(out + 4) && graph30_second_done(0, &at) == (int)map_number);
  graph30_place(0, 0, 0, 0); until((volatile int *)&the_mode, 2, 1000); check("CarPlay has no place: the second one is not taken", !graph30_second_run() && !map_picture(0, 748)); PLACE(); check("the old filters are gone, and with them the places of their pictures", until((volatile int *)&I.renewed, 1, 2000) && !graph30_second_done(0, &at)); car_picture(1); until_state(G30_PICTURE, 2000);
  check("its place is back: only after some pictures again", !graph30_second_run()); for (int i = 0; i < TWO_PROVEN; i++) { car_picture(0); Sleep(5); }
  check("and then from a whole one", until((volatile int *)&two.proven, TWO_PROVEN + 1, 1000) && !graph30_second_give(map_run, stream, 0, stream, 40, 5) && map_picture(1, 748) && !W.order_bad);
  W.slow = 30; for (int i = 0; i < 12; i++) map_picture(0, 748); check("closed while some wait: all is given back", graph30_close() && ALL_BACK() && !two.head && (Sleep(20), blocks == 0)); W.slow = 0;

  check("another size", runs_for_two() && map_picture(1, 640) && (Sleep(60), !graph30_second_run()) && two.never && !map_picture(1, 640)); car_picture(0); check("CarPlay goes on, alone", came_out(TWO_PROVEN + 1) && graph30_state() == G30_PICTURE && strstr(said, "not the same size") && graph30_close()); two.never = 0;
  runs_for_two(); map_picture(1, 748); came_out(TWO_PROVEN + 1); W.slow = 20; int taken = 0; for (int i = 0; i < 60; i++) taken += map_picture(0, 748); check("too many wait: no more is taken", taken >= TWO_WAIT && taken <= TWO_WAIT + 3);
  car_picture(0); check("CarPlay's do not wait behind them", until((volatile int *)&I.fed, TWO_PROVEN + 1, 200) && two.waits > TWO_WAIT / 2); W.slow = 0; check("and all goes on", none_waits() && graph30_close() && ALL_BACK() && (Sleep(20), blocks == 0));
  runs_for_two(); map_picture(1, 748); came_out(TWO_PROVEN + 1); W.slow = 20; for (int i = 0; i < 3; i++) map_picture(0, 748);
  map_frame++; for (int i = 0; i < 6; i++) map_picture(0, 748); u32 was = two.run; W.slow = 0; check("what was given behind a missing one is thrown away, all of it, and that is said once", none_waits() && (Sleep(50), two.run == was + 1) && two.given == 4);
  uses = CreateEventW(0, 0, 0, 0); CreateThread(0, 0, uses_renderer, 0, 0, 0); WaitForSingleObject(uses, 1000);
  check("closed while the scaler reads the decoder's memory: nothing is stopped before it is done", graph30_close() && !stopped_meanwhile && !inside && !lent && ALL_BACK() && (Sleep(20), blocks == 0));
  runs_for_two(); map_picture(1, 748); calls[0] = 0; uses = CreateEventW(0, 0, 0, 0); CreateThread(0, 0, uses_it_long, 0, 0, 0); WaitForSingleObject(uses, 1000);
  check("the iPhone goes while the map is being drawn, and that takes longer than the first wait for it: the decoder is stopped all the same before it is given back", graph30_close() && strstr(calls, "stop 2;") && !W.runs[0] && !W.read_late && !inside && !lent && ALL_BACK());

  runs_for_two(); map_picture(1, 748); W.lags = 4; W.slow = 5; int right = 1; for (int i = 0; i < 3 * TWO_LEVEL / 2; i++) { car_picture(0); right &= map_picture(0, 748); Sleep(9); }
  check("a decoder that is always some pictures behind: each video goes on, and it is held up only now and then to see that none is missing", right && until((volatile int *)&I.fed, TWO_PROVEN + 3 * TWO_LEVEL / 2, 3000) && until((volatile int *)&two.given, 1 + 3 * TWO_LEVEL / 2, 2000) && came_out((int)two.in) && W.most_late > 1 && two.held > 0 && two.held <= 4 && !two.breaks && graph30_second_done(0, &at) == (int)map_number && !W.timed && graph30_state() == G30_PICTURE && graph30_close() && ALL_BACK()); W.lags = W.slow = 0;
  runs_for_two(); map_picture(1, 748); W.swallow = 3; for (int i = 0; i < TWO_LEVEL + 60 && !strstr(said, "has not given"); i++) { if (i & 1) map_picture(0, 748); else car_picture(0); until((volatile int *)&I.fed, (int)I.fed, 1); Sleep(2); }
  check("the decoder swallows a picture: nobody knows any more whose they are. It is noticed", until(&away, 1, 3000) && strstr(said, "has not given a picture back") && !graph30_second_run()); check("the picture is away as with the camera, and it is asked for anew", the_mode == 2 && !strstr(said, "still on its way") && asks_whole());
  check("the next try is for both again", graph30_close() && ALL_BACK() && runs_for_two() && two.breaks == 1 && graph30_close());
  fresh(); W.steps = 1; W.no_number = 1; CARPLAY(); PLACE(); car_picture(1); check("the numbers do not come back: CarPlay's picture is not lost, and it begins anew", until(&away, 1, 3000) && W.last + (I.decoded == 1) >= 1 && !I.fails && two.alone && graph30_close());
  fresh(); W.steps = 1; CARPLAY(); PLACE(); car_picture(1); check("the third time CarPlay is alone", until_state(G30_PICTURE, 2000) && !two.on && !graph30_second_run() && !two.in && graph30_close() && ALL_BACK());
  two.alone = 0; two.breaks = 0;
  for (long_each = 1; long_each <= 5; long_each += 4) {      /* the driver display was refused in the car for this, 29 December 2026 */
    check(long_each == 1 ? "pictures that are kept for long: both videos are taken" : "with others between them, too", runs_for_two() && map_picture(1, 748)); right = 1;
    for (int i = 0; i < 27; i++) { car_picture(0); right &= map_picture(0, 748); Sleep(3); }
    check("each one, and CarPlay goes on", right && none_waits() && two.came == 28 && !two.breaks && !two.never && !strstr(said, "that picture is"));
    check("as many of the newest can be had as are kept without a gap", graph30_second_done(0, &at) == (int)map_number && !!graph30_second_done(map_number - 1, &at) == (long_each == 1) && !!graph30_second_done(map_number - 2, &at) == (long_each == 1));
    check("the places in the decoder's memory are counted", graph30_close() && ALL_BACK() && strstr(said, "places for its pictures"));
  }
  long_each = 0;
  keeps = 4; fresh(); W.steps = 1; CARPLAY(); PLACE(); graph30_give(stream, (u32)settings_of(748, 856)); picture(1);
  check("a CarPlay stream that cannot be put in turns: alone from then on", until(&away, 1, 3000) && two.alone && strstr(said, "of another kind") && strstr(said, "that picture is of CarPlay's video") && graph30_close() && ALL_BACK()); two.alone = 0; two.breaks = 0;
  fresh(); W.most = 1000; W.steps = 1; CARPLAY(); check("no renderer joins: there is nothing for two", graph30_capture() && !two.on && graph30_close()); graph30_two = 0;
}

int main(int argc, char **argv)
{
  static void (*const part[])(void) = { the_display, carplay, own_thread, slow_ones, finer, choosing, in_each_way, directly, two_videos };
  unsigned which = argc > 1 ? (unsigned)atoi(argv[1]) : 0;
  setvbuf(stdout, 0, _IONBF, 0);                       /* what was checked is seen even if the rest hangs */
  if (which >= sizeof part / sizeof *part) return 1;
  part[which]();
  printf("%d checks, %d failed\n", checks, fails);
  if (fails) printf("%s\n%s\n", calls, said);
  return fails != 0;
}
