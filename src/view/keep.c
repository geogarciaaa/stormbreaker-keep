/* keep.c - see keep.h */
#include "keep.h"

void keep_begin(keeping *k) { k->row = k->all = k->waits = 0; k->since = k->pause = k->good = k->spared = 0; }

int keep_failed(keeping *k, int what, unsigned now)
{
  k->good = 0;
  if (what == KEEP_NO_PLACE) k->pause = KEEP_PLACE_MS;
  else {
    if (++k->row > KEEP_IN_A_ROW || ++k->all > KEEP_IN_ALL) { k->waits = 0; return KEEP_ENDS; }
    k->pause = KEEP_FIRST_MS;
    for (int i = 1; i < k->row && k->pause < KEEP_LONGEST_MS; i++) k->pause *= 2;
    if (k->pause > KEEP_LONGEST_MS) k->pause = KEEP_LONGEST_MS;
  }
  k->waits = 1; k->since = now;
  return KEEP_WAITS;
}

int keep_due(keeping *k, unsigned now)
{
  if (!k->waits || now - k->since < k->pause) return 0;
  k->waits = 0;
  return 1;
}

void keep_seen(keeping *k, int shows, unsigned now)
{
  if (!shows) { k->good = 0; return; }
  if (!k->good) k->good = k->spared = now | 1;
  if (k->row && (int)(now - k->good) >= KEEP_GOOD_MS) k->row = 0;
  if ((int)(now - k->spared) >= KEEP_SPARES_MS) { k->spared = now; if (k->all) k->all--; }
}
