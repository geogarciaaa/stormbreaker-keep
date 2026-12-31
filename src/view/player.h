/* player.h - a line below the iPhone's map between the gauges: the song, who it is by, and how long it has been playing. Only drawing and counting, nothing of the unit: tests/player_test.c runs it on a PC */
#pragma once
#include "util.h"
#ifdef __cplusplus
extern "C" {
#endif
/* In dots of the map. The gauges cover what is left and right of it, and what is below. The iPhone is told not to put anything there that has to be read, see size_map() */
enum { PLAYER_X = 96, PLAYER_Y = 346, PLAYER_W = 448, PLAYER_H = 34 };      /* seen in a car, 29 December 2026: the map can be seen down to row 380 or so. At 324 to 364 it lay where Apple Maps has the arrival time */
enum { PLAYER_TOP = 8 };                               /* where it is if the owner wants it above the map: what the iPhone may use begins below it then */
extern volatile int player_y;                          /* PLAYER_Y or PLAYER_TOP. It changes only while no map is on, see size_map() */
enum { SONG_ROOM = 96, SONG_LATE_MS = 3250 };          /* LATE: so long a song has played when the car hears of it. From a car, 29 December 2026: the time was 3 or 4 seconds behind the iPhone's */
enum { CALL_NONE, CALL_COMES, CALL_GOES_OUT, CALL_ON, CALL_WAITS };
typedef struct { u16 name[SONG_ROOM]; int state; } call_is;      /* name: or the number; empty: neither is known */
typedef struct { u16 title[SONG_ROOM], artist[SONG_ROOM]; int plays, wound; } song;      /* plays: 1 it does, 0 it is paused; wound: somebody winds it, so its time is not known any more */

int player_letters(const void *file, u32 bytes);       /* view/letters.bin; 1: it is one. It stays where it is */
void player_song(const song *s, u32 now);              /* what the car knows now; 0: there is none. On one thread, about twice a second */
void player_call(const call_is *c, u32 now);           /* a call takes the song's place for as long as it is there; 0: there is none. On the same thread */
void player_tick(u32 now);                             /* as often as can be, on the same thread: what is on its way fades over. Without it all comes at once */
void player_shows(int bar, int next, int rate);        /* how far the song is, what comes next, and how many pictures a second the map has, below 0: that is not wanted */
enum { LINE_DARK, LINE_LIGHT, LINE_FULL, LINE_NIGHT };      /* NIGHT: dark, and its letters are, too */
void player_looks(int colour, int style);              /* one of the page's colours, and LINE_ */
void player_brief(int on);                             /* the song goes after some seconds, until something changes */
void player_info(const char *text);                    /* what is there while there is no song; 0: nothing */
void player_note(const char *text);                    /* takes the song's place while it is there; 0: nothing to say. With '!' in front it stands out */
void player_pops(int on);                              /* a new song stands out for a moment */
const u32 *player_strip(void);                         /* PLAYER_W x PLAYER_H dots, blue first; 0: nothing is to be there. Any thread; good for a second */
u32 player_changes(void);                              /* another number: the strip is another one */
#ifdef __cplusplus
}
#endif
int player_readable(const u16 *t);                     /* 1: most of it can be written with our letters */
