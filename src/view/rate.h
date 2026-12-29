/* rate.h - how many pictures of its map the iPhone is asked for in a second, and when that was too many for the unit. Only counting, nothing of the unit: tests/keep_test.c runs it on a PC. */
#pragma once

enum { RATE_USUAL = 15, RATE_MORE = 20, RATE_MOST = 25 };      /* by the processor. 15 went well in a car. With 30 it could not keep up. The two between have not been in a car (29 December 2026) */
enum { RATE_CHIPS = 30, RATE_FULL = 60 };              /* by the unit's video chips, see second.c. FULL: a trial. Apple Maps is not known to draw more than 30 for a driver display in any car */
enum { RATE_LOOK_MS = 4000 };                          /* a line of gauge.c about less time says nothing */
enum { RATE_STRIKES = 3, RATE_STRIKES_CHIPS = 12 };    /* so many bad ones, of which each good one takes one away. The chips begin only after some of their pictures were compared, and one with little in it does not count for that */
typedef struct { unsigned ms, came, passed, late, yields, shown; int chips; unsigned made; } rate_look;      /* over ms: pictures that came; not drawn by the processor, as others waited; how often a second late; ms that CarPlay's own picture was waited for; put on the display; chips: they draw; made: of those shown, our own, see between.c */

int rate_known(int rate);                              /* one of the five, else RATE_USUAL */
int rate_below(int rate);                              /* the next lower one. Below those for the chips there is only the usual one: the processor had its hands full */
int rate_too_many(int *strikes, int rate, const rate_look *l);      /* 1, once: that was one bad look too many */
