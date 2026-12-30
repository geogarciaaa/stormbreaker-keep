/* gauge.c - the iPhone's own map between the gauges: from resize.c, which takes the stream out of DiPO.exe, to dim.c, which puts each picture on the driver display.
 *
 *   resize.c, on the thread of carplay.c -> a queue here -> [one thread] -> FFmpeg's decoder (h264/, third_party/ffmpeg), on the processor -> dim_live_draw
 *
 * On the processor, as the unit's own decoder has CarPlay's large picture. That one goes first: this thread is less urgent than any of its threads, and waits while pictures wait there.
 * Since 0.1.12 the processor only begins: the same pictures go into the unit's decoder as well, in turns with CarPlay's, and once second.c has seen that the unit's chips draw them right, they do it alone.
 *
 * An iPhone sends one whole picture by itself, the first. All others need the one before. So each is decoded; what is late is only not drawn. If one is missing, nothing is shown until a
 * whole one comes, which resize.c asks the iPhone for (gauge_needs_whole). The car's own map is back whenever ours would stand still for long: a map that stands still looks as if it were true.
 * If the processor falls behind, an iPhone is asked for a whole picture, too. Meanwhile the map goes on, a little late, and when the whole one is there, what waits in front of it is left out. So the map
 * neither stops nor goes black. (Until 0.1.7 the test ended then. That it is better to go on was found in cars by mib2q-carplay-rgi, December 2026: its driver display went black for more than a second
 * each time as long as it threw away what was late.) Only a map that is far too late is not shown any more. */
#include "unit.h"
#include "graph30.h"
#include "smooth.h"
#include "second.h"

enum { ROOM = 2 << 20, ITEMS = 256, ROW = 64 };        /* bytes and pictures that can wait; each begins at a multiple of ROW */
enum { MIDDLE_WAITS = 6, YIELD_MS = 5, YIELD_MOST = 4 };      /* so many pictures may wait for the unit's decoder before this thread steps aside; for how long at most, before each picture */
enum { HURRY_MS = 250, CALM_MS = 100, HURRIED = 251 };  /* a picture that has waited so long: from then on this thread is as urgent as those of CarPlay, and does not step aside, until one has waited for less than CALM_MS */
enum { PASS_MOST = 3 };                                /* so many may be left undrawn in a row while others wait */
enum { LATE_MS = 1000, TOO_LATE_MS = 4000 };           /* a picture has waited so long: a whole one is asked for; what waits is thrown away, and nothing as old is shown */
enum { PROGRAMS_EACH = 2 };                            /* with every so manieth line about the map the log says which programs had the processor */
enum { STILL_MS = 3000 };                              /* so long the last picture stays after the stream broke */
enum { BUSY_TEXT = 40 };
enum { COLOURS_EACH = 150, ACROSS = 4, DOWN = 3, COLOUR_TEXT = 8 };      /* after so many pictures the log says what colours the iPhone sent at 4 x 3 places; how long the text for one is */
enum { SOON_MS = 3 };                                  /* while pictures of our own are made: so often it is looked whether the next one is due */
enum { AGAIN_MS = 2000 };                              /* the display is busy with the test picture: until it is asked for again */
enum { SAY_MS = 5000, IDLE_MS = 250, CLOSE_MS = 3000, PRIORITY = 252, STACK_BYTES = 256 << 10, STACK_PAGES = 40 };
enum { SETS = 1024, FIRST_SET = 5, SET_COUNT = 31, HEAD = 4 };      /* the stream's settings: bytes at most; where the number of the first kind is, and its bits; a start code */

volatile int gauge_state, gauge_shown, gauge_needs_whole, gauge_ask_now, gauge_hidden;
static lock lk;
static HANDLE work;
static u8 *room;
static struct { u32 at, n, came, stream; int settings, gap, whole; } item[ITEMS];      /* gap: one is missing in front of it; whole: it needs none before it */
static u32 in, out, end, whole_at;                     /* counted on, `out` by the thread only; end: where the next one goes; whole_at: the number of the newest whole one */
static volatile int on, closed = 1;                    /* on: from gauge_begin to gauge_end; closed: the thread has nothing open, and will open nothing before the next gauge_begin */
static volatile u32 stream;                            /* counts the streams, so that nothing of the last one is taken for the new one's */
static int gap, ended;                                 /* for the next item; the app ends */
static u32 part[4];                                    /* see gauge_part(); of the thread of carplay.c until the first stream begins */
static volatile int rests, expects;                    /* the iPhone is gone or sends nothing more: the car's map comes back; the iPhone was told to go on after a pause */

/* ---- from the thread of carplay.c ---- */
static DWORD gauge_thread(void *unused);
int gauge_begin(void)
{
  if (ended) return 0;
  if (!work) {
    lock_init(&lk);
    room = ihu_alloc(ROOM); work = CreateEventW(0, 0, 0, 0);
    HANDLE th = room && work && smooth_open() ? thread_start("map between the gauges", gauge_thread, 0, STACK_BYTES, PRIORITY) : 0;
    if (!th) { LOGE("[gauge] no thread or no memory, error %u", GetLastError()); if (work) CloseHandle(work); if (room) ihu_free(room); work = 0; room = 0; gauge_state = GAUGE_NO_DECODER; return 0; }
    CloseHandle(th);
    LOG("[gauge] Windows uses %d processor cores", processors());
  }
  lock_in(&lk); stream++; rests = expects = 0; gauge_state = GAUGE_OFF; gauge_shown = 0; gauge_needs_whole = 0; gap = 0; closed = 0; on = 1; lock_out(&lk);
  return 1;
}
void gauge_part(const u32 is[4]) { memcpy(part, is, sizeof part); }
void gauge_stream(void)                                /* a new one begins */
{
  if (!on) return;
  lock_in(&lk); stream++; rests = 0; gauge_needs_whole = 0; gap = 0; lock_out(&lk);
}
void gauge_rest(void) { if (on && !rests) { rests = 1; SetEvent(work); } }
u8 *gauge_room(u32 n)                                  /* room for the next picture, in one piece; 0: there is none */
{
  u32 need = (n + SOFT_PADDING + ROW - 1) & ~(u32)(ROW - 1);
  u8 *to = 0;
  if (!on || n > ROOM - SOFT_PADDING - ROW) return 0;
  lock_in(&lk);
  if (in == out) end = 0;
  u32 oldest = item[out % ITEMS].at;
  if (in - out < ITEMS) {
    if (in == out || end > oldest) {
      if (need <= ROOM - end) to = room + end;
      else if (in != out && need < oldest) { end = 0; to = room; }
    } else if (need < oldest - end) to = room + end;
  }
  lock_out(&lk);
  return to;
}
static int whole(const u8 *p, u32 n)                   /* the length of each unit in front of it: is one of them of the kind that needs nothing before it? */
{
  enum { KIND = 31, WHOLE = 5 };
  for (u32 o = 0; o + HEAD < n;) {
    u32 l = (u32)p[o] << 24 | (u32)p[o + 1] << 16 | (u32)p[o + 2] << 8 | p[o + 3];
    if ((p[o + HEAD] & KIND) == WHOLE) return 1;
    if (l > n - o - HEAD) return 0;
    o += HEAD + l;
  }
  return 0;
}
void gauge_put(u32 n, int settings)                    /* what was written to gauge_room() counts */
{
  if (!on) return;
  memset(room + end + n, 0, SOFT_PADDING);
  int is_whole = !settings && whole(room + end, n);
  lock_in(&lk);
  if (is_whole) whole_at = in;
  item[in % ITEMS].at = end; item[in % ITEMS].n = n; item[in % ITEMS].settings = settings; item[in % ITEMS].gap = gap; item[in % ITEMS].whole = is_whole; item[in % ITEMS].stream = stream; item[in % ITEMS].came = GetTickCount();
  gap = 0;
  in++; end += (n + SOFT_PADDING + ROW - 1) & ~(u32)(ROW - 1);
  lock_out(&lk);
  SetEvent(work);
}
void gauge_expect(void) { if (on) { expects = 1; SetEvent(work); } }
void gauge_lost(void) { gap = 1; }
void gauge_end(void) { if (on) { on = 0; SetEvent(work); } }
void gauge_close(void)                                 /* before the app ends: until the display is the car's again */
{
  ended = 1;
  gauge_end();
  for (u32 t = GetTickCount(); !closed && GetTickCount() - t < CLOSE_MS;) Sleep(YIELD_MS);
  if (!closed) LOGE("[gauge] the display driver has not answered yet");
}

/* ---- the thread ---- */
static u8 sets[SETS + SOFT_PADDING], lengths[SETS];    /* the newest settings, with start codes: also for a decoder that has to be opened again; and with their lengths in front, for the unit's decoder */
static u32 sets_n, seen_stream, still_since, asked_at, lines;
static int decoder, display, blind, late, passed, hurried;      /* blind: only a whole picture helps; late: until the thread has caught up again */
enum { GAP_45 = 25, GAP_30 = 38, GAP_20 = 55, GAPS = 4 };     /* ms between two pictures on the display: as with 45 a second or more, 30, 20, fewer */
static struct { u32 since, came, drawn, same, passed, yields, hurries, late, thrown, left_out, bytes, decode, decode_most, draw, draw_most, late_most, gap_most, gaps[GAPS]; } sum;
static u32 drawn_at;                                   /* when the last picture was led to the display; 0: none yet, or a pause was between */

/* An "avcC" record: some bytes, then how many settings of the first kind, each with its length in two bytes, then how many of the second kind */
static int settings(const u8 *a, u32 n)
{
  u32 o = 0, k = FIRST_SET;
  for (int kind = 0; kind < 2; kind++) {
    if (k >= n) return 0;
    for (int c = kind ? a[k++] : a[k++] & SET_COUNT; c > 0; c--) {
      if (k + 2 > n) return 0;
      u32 l = (u32)a[k] << 8 | a[k + 1];
      k += 2;
      if (l > n - k || o + HEAD + l > SETS) return 0;
      lengths[o] = lengths[o + 1] = 0; lengths[o + 2] = (u8)(l >> 8); lengths[o + 3] = (u8)l;
      memcpy(lengths + o + HEAD, a + k, l);
      o += HEAD + l; k += l;
    }
  }
  memcpy(sets, lengths, o); set_start_codes(sets, o);
  memset(sets + o, 0, SOFT_PADDING);
  sets_n = o;
  return o != 0;
}
static int open_decoder(void)
{
  soft_picture none;
  if (!decoder && !(decoder = soft_open())) { LOGE("[gauge] the decoder cannot begin: %s", soft_said()); return 0; }
  if (sets_n) soft_decode(sets, (int)sets_n, &none);   /* no picture is in it */
  return 1;
}
static void log_sums(u32 t)
{
  static u32 made_then;
  int chips = second_state() == SECOND_RUNS;
  u32 made = second_made() - made_then;
  made_then += made;
  rate_look look = { t - sum.since, sum.came, sum.passed, sum.late, sum.yields, chips ? sum.drawn : sum.came > sum.passed ? sum.came - sum.passed : 0, chips, made };
  if (sum.came || sum.thrown || sum.left_out) {
    u32 ms[TOOK_ALL], shown = sum.drawn + sum.same;
    char busy[BUSY_TEXT];
    u32 changes, led;
    dim_live_took(ms); dim_live_car(&changes, &led);
    processors_busy(busy, sizeof busy);
    LOG("[gauge] in %u ms: %u pictures came, %u kB, %u drawn, %u had nothing new, %u passed over; decoding took %u ms each, at most %u; drawing %u, at most %u; the latest was %u ms old; between two on the display %u ms at most; %u of 100 dots were new", t - sum.since, sum.came, sum.bytes >> 10,
        sum.drawn, sum.same, sum.passed, sum.came ? sum.decode / sum.came : 0, sum.decode_most, shown ? sum.draw / shown : 0, sum.draw_most, sum.late_most, sum.gap_most, dim_live_share());
    LOG("[gauge] of %u ms: decoding %u, comparing %u, writing %u, the driver %u, waiting for the display %u, for CarPlay %u; hurried %u times; late %u times, %u pictures left out as a whole one was there, %u thrown away; the car has shown its other picture %u times and set its addresses %u times, at least; the cores were busy (?: not known):%s", t - sum.since, sum.decode, ms[TOOK_COMPARE], ms[TOOK_WRITE], ms[TOOK_DRIVER], ms[TOOK_REST], sum.yields, sum.hurries, sum.late, sum.left_out, sum.thrown, changes, led, busy);
    LOG("[gauge] SPEED: %u a second came and %u were shown, %u of them our own, drawn by %s, of %d asked for; between two on the display: %u times up to 25 ms, %u up to 38, %u up to 55, %u more", t - sum.since ? sum.came * 1000 / (t - sum.since) : 0, t - sum.since ? look.shown * 1000 / (t - sum.since) : 0, t - sum.since ? made * 1000 / (t - sum.since) : 0, chips ? "the video chips" : "the processor", map_told, sum.gaps[0], sum.gaps[1], sum.gaps[2], sum.gaps[3]);
    second_log();
    if (!(++lines % PROGRAMS_EACH)) log_programs();
    map_load(&look);
  }
  map_live(&look);
  memset(&sum, 0, sizeof sum);
  sum.since = t;
}
static void sums_anew(void)                            /* and what is counted elsewhere for them */
{
  u32 ms[TOOK_ALL];
  char busy[BUSY_TEXT];
  dim_live_took(ms); processors_busy(busy, sizeof busy);
  log_programs();                                      /* without our map, for comparison */
  lines = 0;
  memset(&sum, 0, sizeof sum);
  sum.since = GetTickCount();
}
static int urgency = PRIORITY;
int gauge_urgency(void) { return urgency; }
static void hurry(u32 waited)
{
  int now = waited > HURRY_MS ? 1 : waited < CALM_MS ? 0 : hurried;
  if (now == hurried) return;
  hurried = now; sum.hurries += (u32)now;
  thread_urgency(urgency = now ? HURRIED : PRIORITY);
}
static void give_display_back(void)
{
  if (!display) return;
  log_sums(GetTickCount());
  display = 0; gauge_hidden = 0; drawn_at = 0;
  smooth_stop();
  if (!dim_live_close()) gauge_state = GAUGE_LEFT;
  else if (gauge_state == GAUGE_SHOWS) gauge_state = GAUGE_OFF;
}
static void shut(void)
{
  give_display_back();
  hurry(0); second_lost();
  if (decoder) { soft_close(); decoder = 0; }
  sets_n = 0; seen_stream = 0;
  lock_in(&lk); if (!on) closed = 1; lock_out(&lk);    /* it may have begun again meanwhile */
}
static void fail(int why) { LOGE("[gauge] no map any more in this test: %d", why); gauge_state = why; on = 0; shut(); }      /* a display that cannot be given back says so itself */

static void log_colours(const soft_picture *p)         /* a photo of the driver display does not tell them: the camera has its own idea of colours */
{
  char text[ACROSS * DOWN * COLOUR_TEXT + 1];
  int n = 0;
  for (int i = 0; i < ACROSS * DOWN; i++) {
    int x = p->w * (2 * (i % ACROSS) + 1) / (2 * ACROSS), y = p->h * (2 * (i / ACROSS) + 1) / (2 * DOWN), at = y / 2 * p->uv_row + x / 2;
    n += fmt(text + n, (int)sizeof text - n, " %02x%02x%02x", p->y[y * p->row + x], p->u[at], p->v[at]);
  }
  LOG("[gauge] y, u and v at %d x %d places, from the top left:%s", ACROSS, DOWN, text);
}
static void drawn(int is, u32 t)                       /* DRAW_, and since when this one has been worked on */
{
  if (is == DRAW_OVER) { fail(GAUGE_NO_DISPLAY); return; }
  u32 took = GetTickCount() - t;
  if (is == DRAW_SAME) sum.same++;
  else {
    u32 now = GetTickCount() | 1;
    u32 gap = now - drawn_at;
    if (drawn_at) { if (gap > sum.gap_most) sum.gap_most = gap; sum.gaps[gap <= GAP_45 ? 0 : gap <= GAP_30 ? 1 : gap <= GAP_20 ? 2 : 3]++; }
    drawn_at = now; sum.drawn++;
  }
  sum.draw += took;
  if (took > sum.draw_most) sum.draw_most = took;
}
static void log_rest(const soft_picture *p)            /* does the iPhone draw outside of the part that it was told? */
{
  enum { STEP = 8, MOST = 255 };
  int least = MOST, most = 0;
  for (int y = 0; y < p->h; y += STEP) for (int x = 0; x < p->w; x += STEP) {
    if ((u32)x - part[0] < part[2] && (u32)y - part[1] < part[3]) continue;
    int is = p->y[y * p->row + x];
    if (is < least) least = is;
    if (is > most) most = is;
  }
  LOG("[gauge] around the part %u,%u %ux%u of %d x %d the brightness is between %d and %d", part[0], part[1], part[2], part[3], p->w, p->h, least, most);
}
static void show(const soft_picture *p, u32 t) { drawn(dim_live_draw(p->y, p->u, p->v, p->row, p->uv_row, p->all_values), t); }
static int has_display(void)
{
  u32 t = GetTickCount();
  if (display) return 1;
  if (asked_at && t - asked_at < AGAIN_MS) return 0;
  int is = dim_live_open();
  if (is == DIM_BUSY) { asked_at = t | 1; return 0; }
  if (is != DIM_OFF) { fail(is == DIM_NO_PLACE ? GAUGE_NO_PLACE : is == DIM_LEFT ? GAUGE_LEFT : GAUGE_NO_DISPLAY); return 0; }
  display = 1; asked_at = 0;
  return 1;
}
static void draw(const soft_picture *p, u32 came, unsigned number)      /* number: which one it is for the unit's decoder, 0: it does not have it */
{
  soft_picture now;
  if (!has_display()) return;
  u32 t = GetTickCount();
  smooth_put(p, !hurried && !late, t, &now);
  if (!smooth_fades()) second_check(&now, number);     /* it is drawn beside this one, where nobody sees it */
  show(&now, t);
  if (!display) return;
  if (!gauge_shown++) box_step("the first picture of the iPhone's map is between the gauges, %u ms after it came, %d x %d; its brightness goes from %s", GetTickCount() - came, p->w, p->h, p->all_values ? "0 to 255" : "16 to 235");
  if (!(gauge_shown % COLOURS_EACH)) log_colours(p);
  gauge_state = GAUGE_SHOWS;
}
static void go_blind(void)                             /* what is on the display will not change before a whole one comes: that must not last */
{
  blind = 1;
  if (display && !still_since) still_since = GetTickCount() | 1;
}
static void broken(const char *why)
{
  if (!blind) LOG("[gauge] %s: a whole picture is needed", why);
  go_blind(); gauge_needs_whole = 1;
}
static void unit_has_let_go(void)                      /* of the video: what is on the display stays for a moment, and the processor needs a whole picture to go on with */
{
  second_lost();
  hurry(0);
  gauge_ask_now = second_closed_for_all();             /* before it is said that one is needed */
  broken("the unit's decoder does not have the video any more");
}
static int draw_by_chip(void)                          /* 0: there is a picture, but it cannot be drawn just now */
{
  u32 came = 0, t = GetTickCount();
  if (!second_new() && !second_moved()) return 1;
  if (!has_display()) return 0;
  int is = second_draw(&came);
  if (second_state() != SECOND_RUNS) { unit_has_let_go(); if (is != DRAW_OVER) return 1; }
  if (is == DRAW_SAME) return 0;                       /* the scaler was not to be had: with the next one */
  drawn(is, t);
  if (!display) return 1;
  u32 old = GetTickCount() - came;
  if (old > sum.late_most) sum.late_most = old;
  gauge_shown++; gauge_state = GAUGE_SHOWS;
  return 1;
}
static void step_aside(void)                           /* CarPlay's large picture first */
{
  if (hurried) { Sleep(0); return; }                   /* the others of the same urgency have a turn between two pictures */
  u32 t = GetTickCount();
  for (int i = 0; graph30_waiting() > MIDDLE_WAITS && i < YIELD_MOST; i++) Sleep(YIELD_MS);
  sum.yields += GetTickCount() - t;
}
static void take_part(soft_picture *p)                 /* of a picture as large as CarPlay's */
{
  if (!gauge_shown || !(gauge_shown % COLOURS_EACH)) log_rest(p);
  p->y += part[1] * (u32)p->row + part[0]; p->u += part[1] / 2 * (u32)p->uv_row + part[0] / 2; p->v += part[1] / 2 * (u32)p->uv_row + part[0] / 2;
  p->w = (int)part[2]; p->h = (int)part[3];
}
static int is_late(u32 waited)                         /* 1: too late for the display */
{
  if (waited > LATE_MS && !late) { late = 1; sum.late++; LOG("[gauge] the map is %u ms late: a whole picture is asked for", waited); }
  if (late && waited < HURRY_MS) late = 0;
  if (waited > TOO_LATE_MS && !blind) broken("the map is too late");
  return waited > TOO_LATE_MS;
}
static void one(u8 *p, u32 n, u32 came, int is_settings, int missing, int is_whole, int more, int newer)      /* newer: a whole one waits behind it */
{
  soft_picture pic;
  if (missing) { second_missed(); broken("a picture is missing"); }
  if (is_settings) {
    if (!settings(p, n)) { LOGE("[gauge] settings that cannot be read, %u bytes", n); return; }
    go_blind();                                        /* a whole one comes next */
    if (second_state() != SECOND_RUNS && !open_decoder()) fail(GAUGE_NO_DECODER);
    return;
  }
  if (!sets_n) return;
  if (newer) { sum.left_out++; second_missed(); return; }      /* all of them, however young: each needs the one before */
  int ran = second_state() == SECOND_RUNS;             /* it may be given up in the next line */
  unsigned number = second_give(lengths, sets_n, p, n, is_whole, came);
  if (ran) {
    if (number) { blind = 0; still_since = 0; gauge_needs_whole = 0; late = 0; sum.came++; sum.bytes += n; return; }      /* it is drawn when it comes out, see draw_by_chip() */
    unit_has_let_go();
  }
  if (!decoder && !open_decoder()) { fail(GAUGE_NO_DECODER); return; }
  u32 waited = GetTickCount() - came;
  int too_late = is_late(waited);
  if (blind && (too_late || !is_whole)) { sum.thrown++; gauge_needs_whole = 1; return; }      /* a whole one that is as old is of no use: those after it are too late as well */
  set_start_codes(p, n);
  hurry(waited);
  step_aside();
  u32 t = GetTickCount();
  int is = soft_decode(p, (int)n, &pic);
  if (!is) return;                                     /* there was no picture in it */
  if (is < 0) {
    broken(soft_said());
    decoder = soft_open();                             /* it may have given up; what it knew is of no use any more */
    if (!open_decoder()) fail(GAUGE_NO_DECODER);
    return;
  }
  u32 now = GetTickCount(), old = now - came;
  if (part[2] && pic.w >= (int)(part[0] + part[2]) && pic.h >= (int)(part[1] + part[3]) && pic.w > (int)part[2]) take_part(&pic);
  if (!smooth_takes(pic.w, pic.h)) { LOGE("[gauge] the iPhone's map is %d x %d, and that size was not asked for", pic.w, pic.h); fail(GAUGE_NO_DECODER); return; }
  blind = 0; still_since = 0; gauge_ask_now = 0; gauge_needs_whole = late || second_wants_whole();
  sum.came++; sum.bytes += n; sum.decode += now - t;
  if (now - t > sum.decode_most) sum.decode_most = now - t;
  if (old > sum.late_most) sum.late_most = old;
  if (old > TOO_LATE_MS || (more && passed < PASS_MOST)) { passed++; sum.passed++; return; }
  passed = 0;
  draw(&pic, came, number);
}
/* The page has a label over CarPlay's picture for a moment, see qml/main.qml. Once it has been there for a while the log says whether the display has it, once each time */
enum { LABEL_MS = 3000 };
static volatile u32 label_since;                       /* 0: it is not there */
void gauge_label(int is) { label_since = is ? GetTickCount() | 1 : 0; }
static void look_for_label(u32 t)
{
  static u32 done;
  u32 since = label_since;
  if (!since || since == done || (int)(t - since) < LABEL_MS) return;
  done = since;
  dim_live_over();
}
static DWORD gauge_thread(void *unused)
{
  (void)unused;
  touch_stack(STACK_PAGES);
  second_here(work);
  for (;;) {
    WaitForSingleObject(work, smooth_fades() || dim_live_fades() ? FADE_STEP_MS : display && second_soon() ? SOON_MS : IDLE_MS);
    for (;;) {
      lock_in(&lk);
      u32 i = out % ITEMS, waiting = in - out, which = stream;
      int run = on, rest = rests, newer = (int)(whole_at - out) > 0 && whole_at - out < waiting;
      lock_out(&lk);
      if (!run) {
        if (!closed || display || decoder) shut();
        lock_in(&lk); if (!on) out = in; lock_out(&lk);
        break;
      }
      if (which != seen_stream) { seen_stream = which; sets_n = 0; soft_close(); decoder = 0; go_blind(); passed = 0; late = 0; asked_at = 0; sums_anew(); }
      if (waiting) {
        if (item[i].stream == which) one(room + item[i].at, item[i].n, item[i].came, item[i].settings, item[i].gap, item[i].whole, waiting > 1, newer);
        lock_in(&lk); out++; lock_out(&lk);
        if ((blind && waiting > 1) || newer) continue;      /* what is not shown goes at once, without a look at the display in between */
      } else if (rest) give_display_back();
      second_test_tick();
      soft_picture step;
      u32 t = GetTickCount();
      int drawn_all = 1;
      if (second_state() == SECOND_RUNS) {
        if (decoder) { smooth_stop(); soft_close(); decoder = 0; hurry(HURRY_MS + 1); }      /* its work is over */
        if (second_alive()) drawn_all = !dim_live_fades() && draw_by_chip(); else unit_has_let_go();
        if (display && second_stalls()) { LOGE("[gauge] the unit's chips do not draw any more"); unit_has_let_go(); }
      }
      if (!waiting && display && smooth_next(t, &step)) show(&step, t);
      if (display && dim_live_fades()) {               /* also if the decoder has gone meanwhile: what is needed for it is in our own memory */
        int is = dim_live_fade();
        if (is != DRAW_SAME) drawn(is, t);
        drawn_all = !dim_live_fades();
      }
      if (display && !dim_live_look()) fail(GAUGE_NO_DISPLAY);
      gauge_hidden = display && dim_live_hidden();
      t = GetTickCount();
      if (display) { dim_live_player(); look_for_label(t); }
      if (expects) { expects = 0; drawn_at = 0; if (display && !still_since) still_since = t | 1; }
      if (still_since && (int)(t - still_since) > STILL_MS) { still_since = 0; give_display_back(); }
      if (t - sum.since >= SAY_MS) log_sums(t);
      if (!waiting && !(drawn_all && (second_new() || second_moved()))) break;      /* else with the next one, or after IDLE_MS */
    }
  }
  return 0;
}
