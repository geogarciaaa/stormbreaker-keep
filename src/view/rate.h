/* rate.h - how many pictures of its map the iPhone is asked for in a second, and when that was too many for the unit. Only counting, nothing of the unit: tests/keep_test.c runs it on a PC. */
#pragma once

enum { RATE_USUAL = 15, RATE_MORE = 20, RATE_MOST = 25 };      /* 15 went well in a car. With 30 it could not keep up. The two between have not been in a car (29 December 2026) */
enum { RATE_LOOK_MS = 4000 };                          /* a line of gauge.c about less time says nothing */
enum { RATE_STRIKES = 3 };                             /* so many bad ones, of which each good one takes one away */
typedef struct { unsigned ms, came, passed, late, yields; } rate_look;      /* over ms: pictures decoded; not drawn, as others waited; how often a second late; ms that CarPlay's own picture was waited for */

int rate_known(int rate);                              /* one of the three, else RATE_USUAL */
int rate_below(int rate);                              /* the next lower one */
int rate_too_many(int *strikes, const rate_look *l);   /* 1, once: that was one bad look too many */
