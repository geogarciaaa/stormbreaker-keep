/* rate.c - see rate.h */
#include "rate.h"

int rate_known(int rate) { return rate == RATE_MORE || rate == RATE_MOST ? rate : RATE_USUAL; }
int rate_below(int rate) { return rate == RATE_MOST ? RATE_MORE : RATE_USUAL; }
int rate_too_many(int *strikes, const rate_look *l)
{
  if (l->ms < RATE_LOOK_MS) return 0;
  int bad = l->late || l->passed * 4 > l->came || l->yields * 5 > l->ms * 2;      /* a quarter not drawn; two fifths of the time CarPlay was behind */
  if (!bad) { if (*strikes) --*strikes; return 0; }
  if (++*strikes < RATE_STRIKES) return 0;
  *strikes = 0;
  return 1;
}
