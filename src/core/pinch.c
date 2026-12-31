/* pinch.c - two fingers on the iPhone's picture: zoom. Off until the page asks for it.
 *
 * inside.c does all of it in the unit's DiPO.exe, on the way of each touch; here is only what turns it on and tells how it stands. Nothing of this
 * file costs anything while it is off. */
#include "internal.h"
#include "inside.h"

volatile int pinch_state, pinch_wakes;
static volatile int on, changed;                       /* from the page */
static volatile u32 where;                             /* our memory in DiPO.exe once it has our wishes; 0: not yet */
#define AT(what) (where + (u32)__builtin_offsetof(inside, what))
enum { SAID_BY = 5000 };                               /* an iPhone that is connected for so long has asked for all that it wants to know */

static int tell(void)
{
  u32 wish = (u32)on;
  return dipo_poke(AT(pinch), &wish, 4);
}
/* Where the picture is, for the second finger. It is read here, where a place in DiPO.exe that is gone is only an error, and noted for our code there, which so follows none of DiPO.exe's pointers for it */
static u32 before[5];                                  /* what was noted, and in which memory of ours; there 0: nothing */
static void tell_place(void)
{
  u32 p[4], of[6];
  if (!where || !touch_place(p) || !p[2] || !p[3] || p[2] > 4096 || p[3] > 4096) return;
  if (before[4] == where && !memcmp(before, p, sizeof p)) return;
  static const u32 no = 0, yes = 1;
  memcpy(of, p, sizeof p); of[4] = (32767u << 16) / p[2]; of[5] = (32767u << 16) / p[3];
  before[4] = 0;
  if (!dipo_poke(AT(placed), &no, 4) || !dipo_poke(AT(area), of, sizeof of) || !dipo_poke(AT(placed), &yes, 4)) return;
  memcpy(before, p, sizeof p); before[4] = where;
}
void pinch_end(void) { if (on) tell_place(); }         /* the car has its own size again, and the code stays there */
void pinch_beat(u32 now, int session)                  /* on carplay.c's thread. session: 4: an iPhone is connected with CarPlay */
{
  static u32 looked, since, told, missed;
  if (!on && !changed) { pinch_wakes = 0; if (on || changed) pinch_wakes = 1; return; }      /* the page may have asked for it just then */
  int is = into_ready(now), news = changed;
  if (is < 0) { if (changed) LOGE("[pinch] not on this unit: %d", is); changed = 0; pinch_state = on ? PINCH_OTHER : PINCH_OFF; return; }
  if (!is) { if (on) pinch_state = PINCH_WAITS; else { changed = 0; pinch_state = PINCH_OFF; } return; }
  if (where != into_at || news) {
    changed = 0; where = into_at; told = ~0u;
    if (!tell()) { where = 0; return; }
    if (!on) { static const u32 no = 0; before[4] = 0; dipo_poke(AT(placed), &no, 4); }      /* an iPhone that knows of two fingers hears of one only from now on: nobody notes the place any more */
    LOG("[pinch] %s", on ? "on: from the iPhone's next connection on" : "off, from the iPhone's next connection on");
  }
  if (!on) { pinch_state = PINCH_OFF; return; }
  if (now - looked < 200) return;
  looked = now;
  tell_place();
  if (session != 4) since = 0; else if (!since) since = now | 1;
  u32 v, m;
  if (!dipo_peek(AT(fingers), &v, 4)) return;
  if (v != told) { told = v; LOG("[pinch] what this iPhone knows of: %s", v == TOLD_TWO ? "two fingers" : v == TOLD_ONE ? "one, as the library was not as expected" : v == TOLD_OWN ? "one, as it had connected before" : "nothing yet"); }
  if (v == TOLD_NOTHING && dipo_peek(AT(missed), &m, 4) && m != missed) {
    static const char *const WHY[] = { "nothing", "its connection was not seen", "another caller", "another connection's question", "the library has no touch screen", "the touch screen is not tied to this connection" };
    missed = m; if (m) LOG("[pinch] it asked what the car has, and could not be told of two: %s", m < sizeof WHY / sizeof *WHY ? WHY[m] : "?");
  }
  pinch_state = v == TOLD_TWO ? PINCH_TWO : v == TOLD_ONE && since ? PINCH_ONE : since && now - since > SAID_BY ? PINCH_REPLUG : PINCH_WAITS;
}
void pinch_gone(void) { where = 0; if (on) pinch_state = PINCH_WAITS; }

void carplay_fingers(int fingers)
{
  on = fingers > 1; keep_mark(L"two-fingers", on);
  pinch_state = on ? PINCH_WAITS : PINCH_OFF;
  changed = 1; pinch_wakes = 1;
}
void pinch_remembered(void) { if (has_mark(L"two-fingers")) { on = 1; pinch_state = PINCH_WAITS; changed = 1; pinch_wakes = 1; } }
