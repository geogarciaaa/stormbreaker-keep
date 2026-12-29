/* second.c - the iPhone's map between the gauges by the unit's own chips: the decoder that has CarPlay's picture (graph30.c puts both videos into it in turns) and the scaler (scaler.c), which draws the part
 * that counts straight to the driver display's memory. The processor then has next to nothing to do with it.
 *
 * Whether that works in this car is not taken for granted, and nobody has to look for it. At first gauge.c goes on as ever: the processor decodes and draws. Beside that the chips get the same pictures, and
 * one in EACH is drawn by them, too, where nobody sees it, and compared with ours. After RIGHT_MOST of them were right, the processor stops. So there is no gap, and nothing wrong is ever on the display.
 *
 * The way back: if the chips draw something else, or refuse, that is noted on the disk (REFUSED, for this version of the app), the processor goes on, and from its next connection on the iPhone is told of the
 * small map again. If the decoder has let go of the video (CarPlay was closed, the camera came), the processor goes on with the next whole picture, and the chips are tried again as soon as they are there. If the
 * app or the unit dies while this is new, TRIED stays on the disk: after two such starts it counts as refused, too (after one it may have been the ignition). */
#include "second.h"
#include "graph30.h"
#include "scaler.h"

#define REFUSED L"two-no-" APP_VERSION
#define PROVEN L"two-ok-" APP_VERSION
#define TRIED L"two-try"
#define TRIED_AGAIN L"two-try-2"
enum { EACH = 8, RIGHT_MOST = 5, RIGHT_AGAIN = 2 };    /* one picture in so many is compared; so many have to be right: at first, and once it has been so in this version */
enum { WRONG_MOST = 2, FAILS_MOST = 5, MISSING_MOST = 25, UNDRAWN_MOST = 45 };      /* pictures one after the other: that are wrong, for each order of the bytes; that the scaler refuses; that do not come out in time; that went in without one being drawn */
enum { LIVELY_LEAST = 20, COLOURED_LEAST = 3, WRONG_OF_100 = 5, LIVELY_OF_100 = 20, HUNDRED = 100 };      /* squares, see dim_live_try(): with less in it a picture says nothing; more than so many of all, or of those kinds, and it is wrong */
enum { COMES_MS = 150, LOOK_MS = 2, DULL_SAID = 25 };  /* so long a picture may take through the decoder; how often the log says that a picture had too little in it */
enum { TRIAL_MS = 20000, SCALER_PRIORITY = 249 };      /* after so long without trouble a start is not a trial any more. The scaler's guard is held for a moment, for which the renderer waits: so nobody comes in between */
enum { TIMES = 64 };
static const u32 ORDERS[] = { 0xC, 0xF };              /* of the bytes: the renderer's own for the screen (Mjolnir saw it in this car), and the other one that would make sense */

static volatile int wanted, refused, trial, looked;    /* trial: a mark is on the disk */
static volatile u32 trial_since;
static u32 cut[4];
static HANDLE tell;
static struct {
  int state, feeding, solid, proven;
  unsigned run, number, seen, check_at;                /* number: of the last picture that went in; seen: of the last one that was drawn */
  u32 order, right, wrong, fails, missing, dull, since, undrawn;
  struct { u32 number, came; } came[TIMES];
} is;
static struct { u32 drawn, ms, most, not_now, replaced, given; } sum;

static int is_there(const wchar_t *name) { wchar_t path[300]; wsprintfW(path, L"%s%s", g_data, name); return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES; }
static void forget_trial(void)
{
  if (!trial) return;
  trial = 0;
  carplay_mark(TRIED, 0); carplay_mark(TRIED_AGAIN, 0);
}
static void refuse_for(int good, const char *why)
{
  LOGE("[second] the unit's chips do not draw the driver display: %s. The processor does it%s", why, good ? ", also after the next start of this version" : " until the app is opened anew");
  refused = 1; graph30_two = 0; is.state = SECOND_OFF; is.feeding = 0;
  if (good) carplay_mark(REFUSED, 1);
  forget_trial();
}
static void refuse(const char *why) { refuse_for(1, why); }
static void look(void)                                 /* once: what earlier starts have left */
{
  if (looked) return;
  looked = 1;
  if (is_there(REFUSED)) { refused = 1; LOG("[second] this version has found that the unit's chips do not draw the driver display"); }
  else if (is_there(TRIED_AGAIN)) { trial = 1; refuse("two starts have ended while it was new"); }
  is.proven = !refused && is_there(PROVEN);
}
int second_may(void) { look(); return !refused && look_is(LOOK_SMOOTH); }
static int begin_trial(void)                           /* 0: it cannot be noted, so it is not tried */
{
  if (is.proven || trial) return 1;
  trial_since = GetTickCount();
  if (!carplay_mark(is_there(TRIED) ? TRIED_AGAIN : TRIED, 1)) return 0;
  return trial = 1;
}
void second_begin(const u32 part[4])
{
  look();
  memcpy(cut, part, sizeof cut);
  wanted = !refused; graph30_two = wanted;
}
void second_end(void) { wanted = 0; graph30_two = 0; }
void second_opens(void) { if (graph30_two && !begin_trial()) graph30_two = 0; }
void second_closed(void) { forget_trial(); }

int second_state(void) { return is.state; }
void second_here(void *event) { tell = event; }
void second_missed(void) { is.feeding = 0; }
void second_lost(void)
{
  if (is.state == SECOND_RUNS) LOG("[second] the processor draws the driver display again");
  is.state = SECOND_OFF; is.feeding = 0; is.right = 0;
}
static unsigned run_now(void) { return wanted && !refused ? graph30_second_run() : 0; }
int second_alive(void) { return is.feeding && run_now() == is.run; }
int second_closed_for_all(void) { return !graph30_second_run(); }
int second_wants_whole(void) { return !is.feeding && run_now() != 0; }
unsigned second_give(const u8 *sets, u32 nsets, const u8 *p, u32 n, int is_whole, u32 came)
{
  if (wanted && !refused && graph30_second_never()) refuse_for(!is.proven, "the decoder does not take two videos");      /* it has gone well before: then only until the next start */
  unsigned run = run_now();
  if (run != is.run) { is.run = run; is.feeding = 0; is.missing = 0; }
  if (!run || (!is.feeding && !is_whole)) return 0;
  if (!is.feeding) {
    is.undrawn = 0;
    if (!begin_trial()) { refuse("the disk does not take the mark for it"); return 0; }
    graph30_second_tell(tell);
    is.check_at = is.number + 1;
    if (is.state == SECOND_OFF) { is.state = SECOND_TRIES; LOG("[second] the unit's decoder gets the driver display's video, from picture %u on", is.number + 1); }
  }
  if (!++is.number) is.number = 1;
  is.came[is.number % TIMES].number = is.number; is.came[is.number % TIMES].came = came;
  is.feeding = graph30_second_give(run, sets, is_whole ? nsets : 0, p, n, is.number);
  sum.given += (u32)is.feeding; is.undrawn += (u32)is.feeding;
  return is.feeding ? is.number : 0;
}

typedef struct { unsigned number; int result, was; scaler_job j; } drawing;      /* number: 0 is the newest one; result: of the scaler, -1 that there is none now; was: and which one was drawn */
static int draws(u32 to, void *about)                  /* a dim_writer */
{
  drawing *d = about;
  unsigned at = 0, again = 0;
  d->was = graph30_second_done(d->number, &at);
  if (!d->was) return 0;
  d->j = (scaler_job){ .from = at, .x = cut[0], .y = cut[1], .w = cut[2], .h = cut[3], .to = to, .to_w = GAUGE_W, .to_h = GAUGE_H, .order = ORDERS[is.order] };
  thread_urgency(SCALER_PRIORITY);
  d->result = graph30_with_renderer(scaler_draw, &d->j);
  thread_urgency(gauge_urgency());
  if (d->result != SCALER_DONE) { sum.not_now++; return 0; }
  sum.ms += d->j.ms;
  if (d->j.ms > sum.most) sum.most = d->j.ms;
  if (second_alive() && graph30_second_done((unsigned)d->was, &again) == d->was && again == at) return 1;
  sum.replaced++;                                      /* the decoder may have used its place for a newer one meanwhile, or was closed */
  return 0;
}
static int refuses(const drawing *d)                   /* the scaler, or what we know of it */
{
  if (d->result == SCALER_DONE) is.fails = 0;
  if (d->result != SCALER_REFUSED && d->result != SCALER_OTHER) return 0;
  if (!is.fails++) LOGE("[second] the unit's scaler: %s, error %d", d->result == SCALER_OTHER ? "the renderer is not the known one" : "refused", d->j.error);
  if (is.fails < FAILS_MOST) return 0;
  refuse("the scaler does not take our orders");
  return 1;
}
static int too_many(int wrong, int all, int of_100) { return wrong * HUNDRED > all * of_100; }
static void chips_draw(void)
{
  is.since = GetTickCount(); is.seen = is.undrawn = 0; is.state = SECOND_RUNS;
  if (!begin_trial()) { refuse("the disk does not take the mark for it"); return; }      /* the last one may be over: a picture without much in it says nothing for a long time */
  LOG("[second] THE UNIT'S CHIPS DRAW THE DRIVER DISPLAY from now on: %u pictures were compared, and all were right%s", is.right, is.solid ? "; the fourth bytes are set by the processor" : "");
}
static void judge(const dim_check *c)
{
  int wrong = c->untouched || too_many(c->wrong, c->squares, WRONG_OF_100) || too_many(c->lively_wrong, c->lively, LIVELY_OF_100) || too_many(c->coloured_wrong, c->coloured, LIVELY_OF_100);
  int dull = c->lively < LIVELY_LEAST || c->coloured < COLOURED_LEAST;
  if (wrong || !dull || !(is.dull++ % DULL_SAID))
    LOG("[second] a picture by the chips beside ours: %s; of %d squares %d differ; %d are lively, %d of them differ; %d are coloured, %d of them differ; brighter by %d, %d, %d in blue, green, red; %d dots can be seen through, %d were not drawn; %u ms, bytes %x", wrong ? "WRONG" : dull ? "too little in it" : "right",
        c->squares, c->wrong, c->lively, c->lively_wrong, c->coloured, c->coloured_wrong, c->off[0], c->off[1], c->off[2], c->clear, c->untouched, sum.most, ORDERS[is.order]);
  if (wrong) {
    is.right = 0;
    if (++is.wrong < WRONG_MOST) return;
    is.wrong = 0;
    if (++is.order < sizeof ORDERS / sizeof *ORDERS) return;
    is.order = 0;
    refuse("their pictures are not like ours");
    graph30_second_bad();                              /* CarPlay's own pictures went the same way */
    return;
  }
  if (dull) return;
  if (c->clear) is.solid = 1;
  is.right++; is.wrong = 0;
  if (is.right >= (is.proven ? RIGHT_AGAIN : RIGHT_MOST)) chips_draw();
}
void second_check(const soft_picture *p, unsigned number)
{
  unsigned at;
  if (is.state != SECOND_TRIES || !number || !is.feeding || (int)(number - is.check_at) < 0) return;
  is.check_at = number + EACH;
  for (u32 t = GetTickCount(); !graph30_second_done(number, &at); Sleep(LOOK_MS)) {
    if (GetTickCount() - t < COMES_MS && second_alive()) continue;
    if (second_alive() && ++is.missing >= MISSING_MOST) refuse("its pictures do not come out of the decoder in time");
    return;
  }
  is.missing = 0;
  drawing d = { .number = number, .result = -1 };
  dim_check c;
  int was = dim_live_try(draws, &d, p->y, p->u, p->v, p->row, p->uv_row, p->all_values, &c);
  if (!refuses(&d) && was) judge(&c);
}
int second_new(void)
{
  unsigned at, newest = is.state == SECOND_RUNS ? (unsigned)graph30_second_done(0, &at) : 0;
  return newest && newest != is.seen;
}
int second_draw(u32 *came)
{
  drawing d = { .result = -1 };
  int how = dim_live_scaled(draws, &d, is.solid);
  if (refuses(&d) || how != DRAW_DONE) return how;
  is.seen = (unsigned)d.was; is.undrawn = 0; sum.drawn++;
  *came = is.came[is.seen % TIMES].number == is.seen ? is.came[is.seen % TIMES].came : GetTickCount();
  return how;
}
int second_stalls(void) { return is.state == SECOND_RUNS && is.undrawn >= UNDRAWN_MOST; }
void second_tick(u32 t)
{
  int runs = is.state == SECOND_RUNS, well = runs && t - is.since > TRIAL_MS;
  if (well && !is.proven && carplay_mark(PROVEN, 1)) is.proven = 1;
  if (trial && t - trial_since > TRIAL_MS && (!runs || well)) forget_trial();
}
void second_log(void)
{
  if (sum.given || sum.drawn) LOG("[second] %u pictures went into the unit's decoder, %u were drawn by its scaler, %u ms each, at most %u; %u times it could not be had, %u pictures were replaced meanwhile", sum.given, sum.drawn, sum.drawn ? sum.ms / sum.drawn : 0, sum.most, sum.not_now, sum.replaced);
  memset(&sum, 0, sizeof sum);
}
