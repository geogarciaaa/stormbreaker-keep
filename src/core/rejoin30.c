/* rejoin30.c - an iPhone that was connected before the app was opened gets the full size without being unplugged. Only for an IHU 3.0, and only if the app
 * asks for it: carplay_rejoin().
 *
 * It is told the size only when it connects, so it has to do that once more. DipoClient.dll has a stop and a start for a session, but they have to run in
 * DiPO.exe. When a key of the car is let go, DiPO.exe calls DipoClient.dll through a pointer, with the session in front. For a moment that pointer leads to
 * the stop, later to the start, and each time a key that means nothing to the phone is let go. Both only look at the session, and do nothing if there is
 * nothing for them to do: so a real key just then does no harm. This is what happens when the cable goes and comes, only without the cable.
 *
 * Between the two there has to be a pause, see PAUSE_MS. All runs on carplay.c's thread, one step in each of its rounds: see `state`. */
#include "menu.h"
#include "size.h"
#include "car.h"

/* DiPO.exe's pointer to dipo_notify_ui_button_state; and -> -> +0x120, +0x124: where the list of the phone's calls begins and ends */
enum { KEY = 0xB8120, INFO = 0xC9280, CALLS = 0x120 };
/* The places in DipoClient.dll count from where that is loaded. LIBRARY_30 leads to UI, KEY to BUTTON. STOP and START are what DiPO.exe has it use when the cable
 * goes and comes, with the size and the checksum of their code; no address is in there that changes when it is loaded. BUSY: whose session runs, 0: none */
enum { UI = 0x3B644, BUTTON = 0x3B480, STOP = 0x3E950, STOP_BYTES = 0x32C, START = 0x40254, START_BYTES = 0x2EC, BUSY = 0x5A0D4 };
#define STOP_SUM 0xE0D2F859u
#define START_SUM 0x72482408u
enum { SESSION_STATE = 0x5C };                         /* in the client */
enum { NO_SESSION, STARTING, RUNS, STOPPING, UNREADABLE = 99 };
enum { NO_PHONE = 1, AWAITED = 2, STARTED = 4, FAILED };      /* DiPO.exe's note, dipo.session. AWAITED: it waits for the phone's network connection */

/* Seen in a car: with 0.04 s and with 2.5 s between the two sessions the iPhone was back, took part in everything, and never sent a picture until it was
 * unplugged. 3, 3.5, 4 and 6 s were enough. */
enum { PAUSE_MS = 3500 };

static volatile int may;                               /* from the page: carplay_rejoin() */
static int times = 1;                                  /* how often it may still be done */
static int unproven;                                   /* 1: the iPhone is back, and has not sent anything yet */
static int lost;                                       /* 1: its session was ended, and there is no next one */
volatile int carplay_rejoining;                                /* the program must not end now, see carplay_end() */
void carplay_rejoin(int on) { may = on; }

static u32 session_state(void) { u32 v; return dipo.client && dipo_peek(dipo.client + SESSION_STATE, &v, 4) ? v : UNREADABLE; }
static u32 library(void) { u32 ui = dipo_word(LIBRARY_30); return ui ? ui - UI : 0; }

static int in_a_call(void)                             /* what cannot be read counts as a call */
{
  u32 v[2], info = dipo_word(INFO), lists = info ? dipo_word(info) : 0;
  return dipo.status == SAID_CALL || !lists || !dipo_peek(lists + CALLS, v, sizeof v) || v[0] != v[1];
}

static int known(void)                                 /* everything is where it was in the programs that were read */
{
  u32 dll = library(), stop, start;
  if (dll && dipo_word(KEY) == dll + BUTTON && dipo_checksum(dll + STOP, STOP_BYTES, &stop) && dipo_checksum(dll + START, START_BYTES, &start) && stop == STOP_SUM && start == START_SUM) return 1;
  LOG("[car] this DipoClient.dll is another one: the iPhone has to be unplugged for the full size");
  return 0;
}

/* The app puts the unit's size back when it is closed, but an iPhone that has ours keeps it. Which one that was is kept in a file: DiPO.exe's number, and the
 * object that DipoClient.dll has made for this connection. */
static const wchar_t *full_phone(wchar_t *w) { wsprintfW(w, L"%sfull-phone", core->data); return w; }
static int phone_now(u32 *v) { v[0] = dipo_number(); v[1] = dipo.client ? dipo_word(dipo.client + dipo_at->told) : 0; return v[1] != 0; }
static void closing(void)
{
  wchar_t w[300];
  u32 v[2];
  DWORD put = 0;
  if (unproven || carplay_link != LINK_PHONE || carplay_size < 2 || !phone_now(v)) return;
  HANDLE h = CreateFileW(full_phone(w), GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE || !WriteFile(h, v, sizeof v, &put, 0) || put != sizeof v) LOGE("[car] full-phone cannot be written, error %u", GetLastError());
  if (h != INVALID_HANDLE_VALUE) CloseHandle(h);
}
static int still_full(void)                            /* 1: an earlier start of the app has given this iPhone our size. Asked once: its picture shows if it is wrong */
{
  wchar_t w[300];
  u32 v[2];
  DWORD n = 0;
  u32 *old = has_mark(L"full-phone") ? ihu_read_file(full_phone(w), &n) : 0;
  int same = old && n == sizeof v && phone_now(v) && !memcmp(v, old, sizeof v);
  if (old) ihu_free(old);
  keep_mark(L"full-phone", 0);
  return same;
}

/* Where the key is to lead, and from which state of the session. Done by menu_menu_call() when the queue is ours, as the car's own keys take the same way: until then all is
 * as it was. `begins`: DiPO.exe takes keys only while an iPhone is there, so its note says "started" meanwhile. */
static struct { u32 to, before; int begins, led, given, ever; } aim;      /* led: the pointer was changed for this key. given: this key was handed over; ever: any was, since rejoin() began */
static int aim_key(void)
{
  u32 note = dipo_word(dipo_at->session), on_screen = dipo_word(dipo_at->status);
  if (menu_unheard(on_screen)) return SAY_NOT;              /* the key would take the place of the menu's word */
  if (!aim.begins && (on_screen <= SAID_CALL || dipo_at->kind->way->covered())) { LOG("[car] the camera or a call has just come: not now"); return SAY_NOT; }      /* once a session has ended, the next one has to begin all the same */
  if (dipo_word(dipo_at->client) != dipo.client || note < AWAITED || note > STARTED || session_state() != aim.before) { LOG("[car] not any more: iPhone %u, session %u", note, session_state()); return SAY_NOT; }
  aim.led = 1;
  return dipo_poke_word(KEY, aim.to) && (!aim.begins || dipo_poke_word(dipo_at->session, STARTED)) ? SAY_DONE : SAY_FAILED;
}
static u32 key_since;
static void key_say(u32 to, u32 before, int begins)     /* has DiPO.exe call `to`. key_taken() tells what came of it, and has to be asked until it does */
{
  enum { F_KEY = 2, WHICH = 2, LET_GO = 2 };
  static const u32 words[] = { F_KEY, WHICH, LET_GO };
  u32 dll = library();
  aim.to = dll + to; aim.before = before; aim.begins = begins; aim.led = aim.given = 0;
  if (dll) aim.given = menu_call(words, 3, aim_key, "said that a key is let go") != SAY_NOT && aim.led; aim.ever |= aim.given;
  key_since = GetTickCount();
}
enum { KEY_WAITS = -1, KEY_VAIN, KEY_DONE };
static int key_taken(void)                             /* DONE: the session is not in the state `before` any more. After DONE and VAIN the keys lead where they did */
{
  enum { TAKEN_MS = 3000 };
  u32 state = session_state(), t = GetTickCount() - key_since;
  if (state == aim.before && aim.given && t < TAKEN_MS) return KEY_WAITS;
  if (aim.begins && aim.led && dipo_word(dipo_at->session) == STARTED) dipo_poke_word(dipo_at->session, AWAITED);      /* the iPhone is only accepted while DiPO.exe waits for it. Before the pointer: see found() */
  if (aim.led) for (int i = 0; !dipo_poke_word(KEY, library() + BUTTON) && i < 5; i++) Sleep(20);
  LOG("[car] the iPhone's session went from %u to %u in %u ms", aim.before, state, t);
  return state != aim.before && state != UNREADABLE ? KEY_DONE : KEY_VAIN;
}

static int gone(void)
{
  if (carplay_look() && dipo.session > NO_PHONE) return 0;
  LOG("[car] DiPO.exe or the iPhone has gone meanwhile");
  return 1;
}

/* ---- the way from one session to the next ----
 *   NOT_NOW
 *   END         the stop goes out, as soon as the queue is ours -> END_TAKEN
 *   END_TAKEN   DiPO.exe comes to it -> ENDS; nothing was changed -> LEFT
 *   ENDS        the session ends -> PAUSE
 *   PAUSE       what the iPhone needs between two -> BEGIN; -> COMES, if the car has begun the next one by itself
 *   BEGIN       the start goes out -> BEGIN_TAKEN
 *   BEGIN_TAKEN -> COMES; -> BEGIN once more, if it was in vain
 *   COMES       the iPhone connects -> NOT_NOW
 *   LEFT        the menu had said something just then, perhaps "camera": DiPO.exe notes it first -> NOT_NOW
 * From each of them -> NOT_NOW when DiPO.exe or the iPhone has gone. */
enum { NOT_NOW, END, END_TAKEN, ENDS, PAUSE, BEGIN, BEGIN_TAKEN, COMES, LEFT };
static struct {
  int state;
  u32 since;                                           /* in this state. BEGIN, BEGIN_TAKEN: since the first of them */
  u32 looked;                                          /* DiPO.exe was looked at */
  int tries;                                           /* BEGIN */
} way;
static int way_to(int state) { way.state = state; way.since = way.looked = GetTickCount(); return LIVE_REJOIN; }

/* back: 1: the iPhone is; 0: it has to be unplugged and connected, unless nothing has been changed */
static int way_over(int back)
{
  enum { VAIN_MOST = 4 };
  static int vain;
  unproven = back;
  way.state = NOT_NOW;
  carplay_rejoining = 0;
  keep_mark(L"rejoin-try", 0);
  if (back) return LIVE_ASKED;
  if (aim.ever) { lost = 1; return LIVE_NOT_BACK; }
  LOG("[car] nothing has been changed: that try does not count");
  if (++vain < VAIN_MOST) times++;
  return way_to(LEFT);
}

/* Without a next session the cable has to go and come. So a queue that the menu has does not count as a try for a while.
 * These steps are gone through when the app is being closed, too: without a next session the unit's own CarPlay would stay dead. */
static int step(void)
{
  enum { STOP_MS = 25000, BACK_MS = 20000, TRIES = 3, JAM_MS = 10000 };      /* the stop gives a phone that does not answer 20 seconds */
  u32 now = GetTickCount(), t = now - way.since, busy = 0, state;
  int taken;
  switch (way.state) {
  case END:
    key_say(STOP, RUNS, 0);
    return way_to(END_TAKEN);
  case END_TAKEN:
    if ((taken = key_taken()) == KEY_WAITS) return LIVE_REJOIN;
    if (taken == KEY_DONE) return way_to(ENDS);
    if (aim.given) LOGE("[car] the iPhone's session does not end");
    return way_over(0);
  case ENDS: case PAUSE: case COMES:
    if (now - way.looked < (way.state == COMES ? 50u : 20u)) return LIVE_REJOIN;
    way.looked = now;
    if (way.state == COMES && !carplay_wanted_full()) return way_over(1);      /* nobody waits for it any more */
    if (gone()) return way_over(0);
    break;
  case BEGIN:
    if (gone()) return way_over(0);
    if (session_state() != NO_SESSION) return way_to(COMES);      /* the last try was only late */
    key_say(START, NO_SESSION, 1); way.state = BEGIN_TAKEN;
    return LIVE_REJOIN;
  case BEGIN_TAKEN:
    if ((taken = key_taken()) == KEY_WAITS) return LIVE_REJOIN;
    if (taken == KEY_DONE) return way_to(COMES);
    if (aim.given || t > JAM_MS) way.tries++;
    way.state = BEGIN;
    if (way.tries < TRIES) return LIVE_REJOIN;
    LOGE("[car] the next session does not begin");
    return way_over(0);
  case LEFT:
    if (t < NOTED_MS && !carplay_ending) return LIVE_REJOIN;
    /* fall through */
  default:
    way.state = NOT_NOW;
    return LIVE_ASKED;
  }
  state = session_state();
  if (way.state == ENDS) {
    int ended = state == NO_SESSION && dipo_peek(library() + BUSY, &busy, 4) && !busy;
    if (ended || state == STARTING || state == RUNS) { /* or the car has begun the next one by itself */
      LOG("[car] the iPhone's session has ended after %u ms; state %u, iPhone %u", t, state, dipo.session);
      return way_to(PAUSE);
    }
    if (t <= STOP_MS) return LIVE_REJOIN;
    LOGE("[car] the iPhone's session has not ended: state %u, busy %x, iPhone %u", state, busy, dipo.session);
    return way_over(0);
  }
  if (way.state == PAUSE) {
    if (state == NO_SESSION && t < PAUSE_MS) return LIVE_REJOIN;
    carplay_between_sessions();
    if (session_state() != NO_SESSION) return way_to(COMES);
    LOG("[car] the iPhone's next session is to begin"); log_sync();
    way.tries = 0;
    return way_to(BEGIN);
  }
  if (dipo.session != FAILED && t < BACK_MS) {         /* COMES */
    if (carplay_link != LINK_PHONE) return LIVE_REJOIN;
    LOG("[car] the iPhone is back after %u ms", t);
    return way_over(1);
  }
  LOGE("[car] the iPhone has not come back: iPhone %u after %u ms", dipo.session, t);      /* DiPO.exe gives it ten seconds. A cable that goes and comes mends that */
  return way_over(0);
}

/* data\rejoin-try is there meanwhile: if a start finds it, the app has ended in the middle, and this one leaves the iPhone as it is */
static int rejoin(void)
{
  if (still_full()) { LOG("[car] this iPhone still has the full size"); size_settings(1); return LIVE_ASKED; }
  times--;
  if (!known()) return LIVE_ASKED;
  keep_mark(L"rejoin-try", 1);
  if (!has_mark(L"rejoin-try")) return LIVE_ASKED;
  carplay_rejoining = 1; aim.ever = 0;
  LOG("[car] the iPhone's session is to end, so that it connects once more"); log_sync();
  return way_to(END);
}

static int due(void)                                   /* NOW: the iPhone has the unit's size, the next one would get ours, and nothing important is going on */
{
  int runs = session_state() == RUNS;
  if (dipo.session <= NO_PHONE) unproven = 0;            /* unplugged: the next connection is a real one */
  if (dipo.session <= NO_PHONE || runs) lost = 0;
  if (lost) return DUE_LOST;
  return may && times > 0 && carplay_size == 1 && carplay_wanted_full() && dipo.status != SAID_CAMERA && dipo.owner != OWNER_LENT && !dipo_at->kind->way->covered() && runs && !in_a_call() ? DUE_NOW : DUE_NOT;
}

static void found(void)                                /* DiPO.exe is there, and is the one that was read */
{
  u32 dll = library(), to = dll ? dipo_word(KEY) : 0;
  if (to && (to == dll + STOP || to == dll + START)) {
    LOGE("[car] an app has ended while DiPO.exe's pointer for keys led to %x: put right", to);
    if (to == dll + START && dipo_word(dipo_at->session) == STARTED) dipo_poke_word(dipo_at->session, AWAITED);      /* that was our note, see aim_key() */
    dipo_poke_word(KEY, dll + BUTTON);
  }
  unproven = lost = 0;
  if (!has_mark(L"rejoin-try")) return;
  LOG("[car] the app has ended while the iPhone was to connect once more, so that is not done this time");
  keep_mark(L"rejoin-try", 0);
  times = 0;
}

/* It begins several sessions within some seconds then, and says no if it is asked right before the next one (seen in a car). So it is asked again, at once: see phone_took_it() in car30.c, which writes that into the log. */
static int answer(u32 waited, int comes)
{
  enum { REFUSALS = 6, QUIET_MS = 6000 };              /* an iPhone that answers begins its stream within half a second */
  static int refusals;
  if (dipo.stream) { unproven = refusals = 0; return ANSWER_NONE; }
  if (dipo.owner == OWNER_CAR && !comes && refusals < REFUSALS) {
    refusals++;
    return ANSWER_NO;
  }
  if (dipo.owner == OWNER_CAR && comes) return ANSWER_BACK;
  if (!unproven || waited <= QUIET_MS) return ANSWER_NONE;
  LOGE("[car] the iPhone is back, but does not answer");
  return ANSWER_NEVER;
}

const rejoin_way rejoin_30 = { found, due, rejoin, step, answer, closing };
