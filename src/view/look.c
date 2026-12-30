/* look.c - how the owner wants the iPhone's map between the gauges to be: what is on it, and how large. The page says it, resize.c tells the iPhone.
 *
 * What an iPhone shows on a driver display is named by an address, and what is behind the "?" of it says more. The words were found by others: the three views by DiPlay (docs/BYD_NAVIGATION.md, seen in a
 * BYD), the rest by mib2q-carplay-rgi (docs/cluster-and-rgi/THIRD_PARTY_NAV_APPS.md, read in iOS 26.6 and 27). There, Apple Maps went on showing the arrival time beside the map with the next turn after "no". */
#include "unit.h"

static volatile int is[LOOK_CHOICES] = { [LOOK_ARRIVAL] = 1 };      /* SMOOTH goes with the speed that is chosen, see resize.c */
static volatile u32 changes;

void look_choose(int what, int value)
{
  static const int MOST[LOOK_CHOICES] = { [LOOK_VIEW] = VIEWS - 1, [LOOK_ARRIVAL] = 1, [LOOK_COMPASS] = 1, [LOOK_LARGE] = 1, [LOOK_DOCK] = 2, [LOOK_FINGERS] = 1, [LOOK_SMOOTH] = 1, [LOOK_NIGHT] = 2, [LOOK_MENU] = 1, [LOOK_ACCENT] = 3, [LOOK_PLAYER] = 1 };
  if (what < 0 || what >= LOOK_CHOICES || value < 0 || value > MOST[what]) { LOGE("[look] there is no choice %d with %d", what, value); return; }
  is[what] = value;
  if (what < LOOK_NIGHT) changes++;                    /* the others are not in the address */
  LOG("[look] view %d, arrival time %d, compass %d, large %d; CarPlay's dock %d, two fingers %d; smooth %d; night %d", is[LOOK_VIEW], is[LOOK_ARRIVAL], is[LOOK_COMPASS], is[LOOK_LARGE], is[LOOK_DOCK], is[LOOK_FINGERS], is[LOOK_SMOOTH], is[LOOK_NIGHT]);
}
int look_is(int what) { return is[what]; }
u32 look_changes(void) { return changes; }
void look_text(char *to, int room)
{
  static const char *const WHERE[VIEWS] = { [VIEW_BOTH] = "", [VIEW_MAP] = "/map", [VIEW_TURN] = "/instructioncard" };
  fmt(to, room, "maps:/car/instrumentcluster%s?showETA=%s&maneuverLayout=topAligned%s", WHERE[is[LOOK_VIEW]], is[LOOK_ARRIVAL] ? "yes" : "no", is[LOOK_COMPASS] ? "&showCompass=yes" : "");
}
