/* known.h - what this app has learned about songs by listening: how long one is, and which one comes after it. The car is told neither by the iPhone. Only counting, nothing of the unit: tests/known_test.c runs it on a PC */
#pragma once
#include "player.h"
#ifdef __cplusplus
extern "C" {
#endif
enum { KNOWN_MOST = 300, NEXT_ROOM = 48 };
typedef struct { u32 key, ms, other_ms, next_key, used; u8 heard, follows, no, no2; u16 next[NEXT_ROOM]; } known_song;      /* heard: 1 once, 2 twice as long; other_ms: another length that was heard last; follows: so often the same one came after it, up to 2 */
typedef struct { u32 form, count, clock; known_song is[KNOWN_MOST]; } known_all;
enum { KNOWN_FORM = 0x31304C4E };                      /* "NL01" */
u32 known_key(const u16 *title, const u16 *artist);    /* never 0 */
int known_ended(u32 key, u32 ms, const u16 *next_title, u32 next_key);      /* it was heard from its beginning, for so long, and then this one began. 1: the one that was expected, so a list is played in its order */
u32 known_length(u32 key);                             /* 0: not known */
const u16 *known_next(u32 key);                        /* what came after it the last time; 0: not known */
int known_least(u32 key);                              /* so many songs in a row have to be the expected ones before that is worth saying: fewer if it was the same twice */
known_all *known_table(void);                          /* to be kept */
int known_take(const void *file, u32 bytes);           /* 1: it is such a table, and it counts now */
void known_forget(void);
u32 known_changes(void);
#ifdef __cplusplus
}
#endif
