/* rate.c - see rate.h */
#include "rate.h"

int rate_known(int rate) { return rate == RATE_MORE || rate == RATE_MOST || rate == RATE_CHIPS || rate == RATE_FULL ? rate : RATE_USUAL; }
int rate_below(int rate) { return rate == RATE_FULL ? RATE_CHIPS : rate == RATE_MOST ? RATE_MORE : RATE_USUAL; }
int rate_too_many(int *strikes, int rate, const rate_look *l)
{
  if (l->ms < RATE_LOOK_MS) return 0;
  int bad = l->late || l->yields * 5 > l->ms * 2 || (l->chips ? l->shown * 2 < l->came : l->passed * 4 > l->came);      /* two fifths of the time CarPlay was behind; a quarter not drawn. By the chips half: the newest one is drawn, and those that wait for it cost nothing */
  if (!bad) { if (*strikes) --*strikes; return 0; }
  if (++*strikes < (rate >= RATE_CHIPS ? RATE_STRIKES_CHIPS : RATE_STRIKES)) return 0;
  *strikes = 0;
  return 1;
}
