/* adapter.c - see adapter.h */
#include "adapter.h"
#include "ring.h"
#include "turn.h"

/* What may come next. In CONNECTS and AGAIN the screen is noted as the phone's: turn_ahead()
 *   NOTHING
 *   CONNECTS  one is connecting or has just connected, and the page waits for its picture
 *   AGAIN     it does not have the screen any more, and may take it again by itself
 * and from both back to NOTHING: its picture comes, or it has not come in time, or the phone is asked for it, or the menu shows something that needs the screen, or it is unplugged. */
enum { NOTHING, CONNECTS, AGAIN };
static int state;
static u32 since;                                      /* in this state */
static u32 comes;                                      /* since when its picture comes, which nobody has asked for yet; 0: it does not */
static int ran;                                        /* AGAIN: the stream that it had before has not ended yet */
static int unasked;                                    /* AGAIN: it has let go by itself, so it is not asked meanwhile */
static int is;                                         /* the one that is connected: 1 an adapter, as it has taken the screen by itself; -1 an iPhone, as it has waited; 0 not known: it was there before this app */
static int sent;                                       /* it has sent pictures since it connected */
int adapter_wakes;

static int calm(void) { return dipo.status == SAID_MEDIA || dipo.status == SAID_OTHER; }      /* neither the camera nor a call, and not the car's own CarPlay page */
static void to(int next, u32 now) { state = next; since = now; comes = 0; unasked = 0; ran = dipo.stream != 0; adapter_wakes = next ? 2 : 0; }
static void known(const char *how)
{
  LOG("[car] it has taken the screen by itself, %s%s", how, is > 0 ? "" : ": this is no iPhone but an adapter");
  is = 1;
}
static void take_back(void) { to(NOTHING, 0); turn_not_ahead(1); }

int adapter_has_it(void) { return state && !ran && dipo.session == 4 && dipo.stream; }
int adapter_comes(void) { return state == AGAIN && unasked; }
void adapter_waited(void) { if (!is && !sent) is = -1; }
void adapter_asked(int had) { if (had) known("and is not asked"); to(NOTHING, 0); }
void adapter_gone(int ends) { to(NOTHING, 0); turn_not_ahead(ends); if (!ends) is = 0; }

static void again(u32 now, const char *why)
{
  LOG("[car] %s: the screen stays noted as the phone's, as an adapter may take it again by itself", why);
  to(AGAIN, now);
  turn_ahead();
}
int adapter_lets_go(u32 now, int seen)
{
  if (is < 0 || (!is && !seen) || dipo.session != 4 || !calm()) return 0;
  again(now, "it has let go of the screen");
  return unasked = 1;
}
/* As this app is gone then, nobody would be there to note the screen as its once more */
int adapter_stays(void)
{
  if (is <= 0 || dipo.session != 4 || !dipo.stream || !turn_leave()) return 0;
  LOG("[car] the adapter keeps the screen: given back, it would take that again by itself, and call up the car's own CarPlay page");
  return 1;
}
void adapter_returns(u32 now) { if (is >= 0 && dipo.session == 4 && calm()) again(now, "the car has taken the screen"); }

void adapter_beat(u32 now, int fresh, int here)
{
  enum { FIRST_MS = 5000, AGAIN_MS = 5000, PERHAPS_MS = 1200, UNSEEN_MS = 3000 };      /* PERHAPS: while it is not known to be an adapter. A new stream has begun within 1.2 seconds in cars, each time */
  if (dipo.session < 3) is = sent = 0;
  if (dipo.stream) sent = 1; else ran = 0;
  if (turn_phase >= OURS) { if (state) to(NOTHING, now); return; }      /* what is noted there is for turn.c */
  if (!state) {
    adapter_wakes = dipo.session == 2 && here;
    if (dipo.session < 3 || !calm()) return;
    int connects = dipo.session == 3 || (turn_connected && (int)(now - turn_connected) < FIRST_MS);
    if (turn_phase == WAITING) { if (is < 0 || dipo.session != 4) return; again(now, "the phone is to be asked"); }
    else {
      if (is || !here || !connects || dipo.stream || dipo.owner != OWNER_CAR || !ring_open()) return;      /* the ring: a stream begins with its only whole picture */
      LOG("[car] one connects while this app is on the screen: that is noted as the phone's, as an adapter takes it without being asked");
      to(CONNECTS, now);
    }
  }
  if (dipo.session < 3 || !calm()) { take_back(); return; }
  if (adapter_has_it()) {                              /* carplay.c goes on from here as soon as the page asks. If it does not, the note is right all the same */
    if (!comes) comes = now | 1;
    if (!here || (int)(now - comes) > UNSEEN_MS) { known("and nobody here shows it"); to(NOTHING, now); }
    return;
  }
  if (fresh && now - since > (state == CONNECTS ? FIRST_MS : is > 0 ? AGAIN_MS : PERHAPS_MS)) {      /* fresh: it may have taken the screen since the last look */
    if (state == CONNECTS) adapter_waited();
    take_back();
  } else turn_ahead();
}
