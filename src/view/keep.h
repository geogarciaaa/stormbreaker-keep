/* keep.h - "Keep driver display on": when the iPhone's map between the gauges may come back by itself after it has ended. Only counting, nothing of the unit: tests/keep_test.c runs it on a PC. */
#pragma once

enum { KEEP_ENDS, KEEP_WAITS };
enum { KEEP_PLAIN, KEEP_NO_PLACE };                    /* what went wrong. A slow processor and missing pictures are not here: gauge.c goes on with those by itself */
enum { KEEP_FIRST_MS = 5000, KEEP_LONGEST_MS = 60000 };       /* the first pause; each one after that is twice as long, up to this */
enum { KEEP_PLACE_MS = 15000 };                        /* the car does not show its map between the gauges: that is no failure, and nothing was changed */
enum { KEEP_GOOD_MS = 60000 };                         /* the map has been there for so long without a break: what was before is forgotten */
enum { KEEP_IN_A_ROW = 5, KEEP_IN_ALL = 30 };          /* failures after which it stays off: the car wants its display */
enum { KEEP_SPARES_MS = 120000 };                      /* of those in all, one is forgotten for each so long that the map has been there: a long drive may have many, but not many in a short time */

typedef struct { int row, all, waits; unsigned since, pause, good, spared; } keeping;      /* waits: a pause is on, since `since`; good: since when the map is there, 0: it is not; spared: when one was last forgotten */

void keep_begin(keeping *k);                           /* a new test: nothing has failed yet */
int keep_failed(keeping *k, int what, unsigned now);   /* KEEP_WAITS: once more after a pause; KEEP_ENDS: that was enough */
int keep_due(keeping *k, unsigned now);                /* 1, once: the pause is over */
void keep_seen(keeping *k, int shows, unsigned now);   /* at each look: is the map there? */
