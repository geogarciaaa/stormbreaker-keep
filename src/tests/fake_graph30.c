/* fake_graph30.c - the test stand-in for graph30.c in the emulator runs (tests/test_unit.py).
 *
 * The real graph30 drives the unit's COM filters and the video plane; in the emulator those are
 * Python-side, so the app-level stories run against this: it records what carplay.c (through the
 * video.c seam) asked for, at TEST_GRAPH_AT, where the test reads it back. Same API, same rules
 * where they matter to the caller: open returns 1 (or -1 when the test says the car has a picture
 * up), give never waits, state says PICTURE once a picture has gone in, shown counts. */
#include "../view/unit.h"
#include "../view/graph30.h"

#define TEST_GRAPH_AT 0x71000000u

struct test_graph {
  unsigned open_n, close_n, give_n, shown, state, wants_key, idle, place_n, end_n, check_n;
  int w, h, from, wide, pw, ph;
  int placed_x, placed_y, placed_w, placed_h, rows;
  int car_has_picture;                 /* the test sets this to make open return -1 */
  unsigned char first64[64];           /* the first picture's first bytes, for size assertions */
  int covered;                         /* the test sets it: something else has the display */
  unsigned tidy_n;
  int alone;                           /* the test sets it: the unit's own player has been ended */
  unsigned keep_at;                    /* the test sets it: where the last picture lies, 1: it cannot be read; 0: none is offered */
  unsigned kept, anew_n;
  int waiting;                         /* the test sets it: so many pictures pile up */
  int slow;                            /* the test sets it: one picture of so many is not shown; 1: all are */
  int fails;                           /* the test sets it. 1: the filters end up in no good state, 2: they cannot be joined, 3: they run and nothing comes out of the decoder. With 2 and 3 nothing has been drawn */
  int in_turn;                         /* the test sets it: the decoder has to wait for each picture */
  int own;                             /* graph30_own_drawing when it was opened last */
  unsigned came;
  int stuck;                           /* the test sets it: they do not go when the program ends */
  int apart;
  int open_ms, give_ms;                /* the test sets them: how long the opening takes, and how long a picture is read */
  int torn;                            /* so many pictures have changed while they were read */
  int capture;                         /* the test sets it: there is no renderer, the app copies the pictures */
  int held, left;                      /* the test sets them: the decoder's events are there; and this app may have left them */
  int other_width;                     /* the test sets it. 1: it fails because of the width, and the next opening goes well, 3: that one fails as well */
  unsigned way, since_way[3], times_n, ahead, direct_is, direct_says;  /* how the last picture is drawn, how many in each way; how often times came, and the last one's due time minus its coming; direct.c's state, and what the test wants it to become once it is wanted */
  int need_key;                        /* after the opening, and after a time without a place, nothing is drawn before a whole picture */
  unsigned holds;                      /* the test sets it: so many pictures stay in the decoder before the first one comes out of it */
};

static struct test_graph *const tg = (struct test_graph *)TEST_GRAPH_AT;

/* The second video, for tests/second_stories.py. Its pictures are not decoded here: what went in is noted, and the test knows by it which one it was. */
#define TEST_SECOND_AT (TEST_GRAPH_AT + 0x800)
enum { PLACES = 16, TAIL = 8, FIRST_PLACE = 0x60000000, NEXT_PLACE = 0x200000 };
struct test_second {
  unsigned run;                        /* the test sets it: the decoder takes a second video; another number: it has begun anew. 0: it does not */
  unsigned two;                        /* graph30_two at the last opening */
  unsigned given, whole;               /* pictures; of them with their settings */
  unsigned lag;                        /* the test sets it: the decoder is so many pictures behind */
  unsigned bad;                        /* the app has said that the pictures are not right */
  void *renderer;                      /* the test sets it. 0: there is none */
  unsigned used;                       /* how often it was used */
  unsigned stalls;                     /* the test sets it: nothing comes out */
  unsigned refuses;                    /* the test sets it: so many are not taken */
  unsigned never;                      /* the test sets it: the decoder does not take two, and that will not change */
  unsigned asked;                      /* for the renderer */
  void *event;                         /* what the app wants to have set when a picture is there */
  struct { unsigned number, n; unsigned char tail[TAIL]; } place[PLACES];
};
static struct test_second *const ts = (struct test_second *)TEST_SECOND_AT;
volatile int graph30_two;
static void *second_event;
int graph30_second_never(void) { return ts->never != 0; }
unsigned graph30_second_run(void) { return !ts->never && ts->two && tg->state == G30_PICTURE && tg->placed_w > 0 ? ts->run : 0; }
void graph30_second_tell(void *event) { ts->event = second_event = event; }
void graph30_second_bad(void) { ts->bad++; ts->run = 0; }
int graph30_second_give(unsigned run, const unsigned char *sets, unsigned nsets, const unsigned char *p, unsigned n, unsigned number)
{
  (void)sets;
  if (!run || run != graph30_second_run()) return 0;
  if (ts->refuses) { ts->refuses--; return 0; }
  unsigned k = ts->given % PLACES;
  ts->place[k].number = number; ts->place[k].n = n; memcpy(ts->place[k].tail, p + n - TAIL, TAIL);
  ts->given++; ts->whole += nsets != 0;
  if (second_event) SetEvent(second_event);
  return 1;
}
volatile int graph30_mirrors; int graph30_first_done(unsigned number, unsigned *at) { (void)number; *at = 0; return 0; }
int graph30_second_done(unsigned number, unsigned *at)
{
  unsigned came = ts->stalls || ts->given < ts->lag ? 0 : ts->given - ts->lag;
  for (unsigned back = 0; back < SECOND_STAYS && back < came; back++) {
    unsigned k = (came - 1 - back) % PLACES;
    if (number && ts->place[k].number != number) continue;
    *at = FIRST_PLACE + k * NEXT_PLACE;
    return (int)ts->place[k].number;
  }
  return 0;
}
static int readable(const unsigned char *p, unsigned n) { return p && n; }
int graph30_with_renderer(renderer_use *use, void *about)
{
  ts->asked++;
  if (!ts->renderer || !graph30_second_run()) return -1;
  ts->used++;
  return use(ts->renderer, readable, about);
}

int graph30_held(void) { return tg->held; }
int graph30_left_events(void) { return tg->left; }
int graph30_mode(void) { return -1; }
void graph30_times(unsigned came, unsigned due) { tg->times_n++; tg->ahead = due - came; }
unsigned graph30_hold(unsigned *most, unsigned *quick, unsigned steps[G30_STEPS]) { *most = *quick = steps[0] = steps[2] = steps[3] = 0; steps[1] = 1; return 0; }
volatile int graph30_own_drawing = 1;
int graph30_apart(void) { return tg->apart; }
int graph30_other_width(void) { int r = tg->other_width & 1; tg->other_width = tg->other_width == 1 ? 2 : 0; return r; }
int graph30_in_turn(void) { return tg->in_turn; }

/* Configuration NALs are not decoded pictures. The real graph counts only pictures accepted by
 * its renderer; the fake does the same for the slice NALs used by the emulator stream. */
static int picture_data(const unsigned char *p, unsigned n)      /* 0: none, else the kind: 5 is a whole one */
{
  unsigned i;
  for (i = 0; i + 3 < n; i++) {
    unsigned at, type;
    if (p[i] || p[i + 1]) continue;
    if (p[i + 2] == 1) at = i + 3;
    else if (p[i + 2] == 0 && p[i + 3] == 1) at = i + 4;
    else continue;
    if (at >= n) continue;
    type = p[at] & 31;
    if (type >= 1 && type <= 5) return (int)type;
  }
  return 0;
}

int graph30_open(int w, int h, int from, int wide, int pw, int ph)
{
  if (tg->open_ms) Sleep((DWORD)tg->open_ms);
  if (tg->car_has_picture) return -1;   /* the test says the car itself has a picture up */
  tg->open_n++;
  if (tg->other_width == 2) tg->other_width = tg->fails = 0;
  tg->w = w; tg->h = h; tg->from = from; tg->wide = wide; tg->pw = pw; tg->ph = ph;
  tg->shown = 0;                       /* graph30_open resets the real renderer's counters */
  tg->state = tg->fails ? G30_FAILED : G30_READY;
  tg->own = graph30_own_drawing; tg->came = 0; tg->need_key = 1;
  tg->apart = 0; ts->two = (unsigned)graph30_two;
  return tg->fails != 2;
}

static unsigned sum_of(const unsigned char *p, unsigned n) { unsigned s = n; while (n--) s = s * 31 + *p++; return s; }
void graph30_give(const unsigned char *p, unsigned n)
{
  tg->give_n++;
  tg->way = (unsigned)ways_now(); tg->since_way[tg->way]++;
  if (tg->give_ms) { unsigned s = sum_of(p, n); Sleep((DWORD)tg->give_ms); tg->torn += s != sum_of(p, n); }
  int kind = picture_data(p, n);
  if (!kind) return;                   /* SPS/PPS and other configuration are not pictures */
  if (kind == 5) tg->need_key = 0;
  if (!tg->shown && n <= sizeof tg->first64) memcpy(tg->first64, p, n);
  if (++tg->came <= tg->holds) return;
  if (tg->fails < 2 && !tg->capture) tg->apart = tg->own;
  if (!tg->capture && (tg->placed_w <= 0 || tg->need_key)) return;      /* as in the real one: without a place on the screen nothing is decoded, and nothing is drawn */
  if (tg->slow < 2 || tg->came % tg->slow) tg->shown++;
  if (!tg->fails) tg->state = G30_PICTURE;
}

int graph30_close(void)
{
  if (tg->keep_at && tg->state == G30_PICTURE && video_keep_may()) tg->kept += video_keep(tg->keep_at == 1 ? 0 : (const unsigned char *)tg->keep_at, 2048, ((unsigned)tg->h + 31) & ~31u);
  tg->close_n++; tg->state = G30_NONE; return 1;
}
void graph30_anew(void) { tg->anew_n++; }
int graph30_state(void) { if (tg->direct_says && tg->shown && direct_state >= DIRECT_SOON) direct_state = (int)tg->direct_says; tg->direct_is = (unsigned)direct_state; return tg->fails && tg->state != G30_NONE ? G30_FAILED : tg->state; }
const char *graph30_error(void) { return ""; }
unsigned graph30_shown(void) { return tg->shown; }
int graph30_capture(void) { return tg->capture && (tg->state == G30_READY || tg->state == G30_PICTURE); }
int graph30_alone(void) { return tg->alone; }
int graph30_waiting(void) { return tg->waiting; }
int graph30_room(void) { return 120; }
int graph30_wants_key(void) { return tg->wants_key; }   /* the test sets it: the renderer waits for a whole picture */
int graph30_idle(void) { return tg->state == G30_PICTURE; }

void graph30_place(int x, int y, int w, int h)
{
  tg->place_n++;
  if (w <= 0 && tg->placed_w > 0) tg->need_key = 1;
  tg->placed_x = x; tg->placed_y = y; tg->placed_w = w; tg->placed_h = h;
  tg->rows = h;
}

int graph30_covered(void) { return tg->covered; }
void graph30_tidy(void) { tg->tidy_n++; }
int graph30_rows(void) { return tg->rows; }
void graph30_check(void) { tg->check_n++; }
int graph30_end(void) { tg->end_n++; tg->state = G30_NONE; return !tg->stuck; }
