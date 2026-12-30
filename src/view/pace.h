/* pace.h - when the driver display takes the next picture. It shows 60 a second, which is one each 16 2/3 ms. A rest of 17 ms after each picture gives 58.8 at most, and 57 when a sleep ends late. So the moments are counted from one another and
 * not from when the last picture really came: one that came 1 ms late does not make all others late. Only counting: tests/speed_test.c runs it on a PC. */
#pragma once
enum { PACE_THIRDS = 50, PACE_LEAST_MS = 14, PACE_LATE_MS = 6 };      /* 50 thirds of a ms; never sooner after the last one; later than that: counted anew from there */
typedef struct { unsigned due, thirds, last, before; } pace;      /* before: the one before the last */
static inline unsigned pace_due(const pace *p) { return (int)(p->due - p->last) < PACE_LEAST_MS ? p->last + PACE_LEAST_MS : p->due; }
static inline void pace_shown(pace *p, unsigned t)     /* one is shown at t */
{
  unsigned from = p->due, thirds = p->thirds;
  if ((int)(t - from) > PACE_LATE_MS || (int)(t - from) < -PACE_LATE_MS) { from = t; thirds = 0; }
  thirds += PACE_THIRDS; p->due = from + thirds / 3; p->thirds = thirds % 3; p->before = p->last; p->last = t;
}
/* Two pictures can fall into one refresh of the display, which shows the one from before them until its end. That one is where the next is to be drawn: so not before a whole refresh is over since it was replaced. Gives how many ms are left */
enum { PACE_REFRESH_MS = 17 };
static inline int pace_seen(const pace *p, unsigned t) { int left = (int)(p->before + PACE_REFRESH_MS - t); return left > 0 && left <= PACE_REFRESH_MS ? left : 0; }
