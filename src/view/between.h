/* between.h - pictures of the map between those of the iPhone: how the map moves, and where it has to be now. Only counting, nothing of the unit: tests/between_test.c runs it on a PC. See between.c */
#pragma once
enum { BET_W = 640, BET_H = 384 };                     /* the map on the driver display */
enum { BET_STILL_MOST = 4 };
typedef struct { int x, y, w, h; } bet_box;
enum { BET_BANDS = 8, BET_PARTS = BET_BANDS + BET_STILL_MOST };
/* How far the map has moved: flat, by x and y everywhere. Tilted, away from the horizon, so many rows down: near things move more than far ones; y is then how much it is in the row BET_ROW */
enum { BET_ROW = 250 };
typedef struct { int tilt, x, y16; } bet_move;         /* tilt: 0 flat, else which horizon; y16: in sixteenths of a dot */
typedef struct { int from_x, from_y, w, h, to_x, to_y, to_w; } bet_part;      /* a part of the iPhone's picture, and where it goes, as high as it is: from_x, from_y even, w, h and to_w multiples of 4 */
typedef struct { unsigned seen, moved, lost, wide; } bet_sums;      /* pictures looked at; with a movement that is sure; without one, a turn for one; not tried, as too much stands still */

void between_cover(bet_box b);                         /* something of our own lies there over the pictures that are looked at: it says nothing about the map. h 0: nothing does */
void between_anew(void);                               /* another stream, another size: nothing is known */
/* A new picture of the iPhone is on the display: dots, BET_W to a row, four bytes each, green in the second. was: how far it was moved when it was drawn; came: when it came, ms */
void between_saw(const volatile unsigned *dots, bet_move was, unsigned came);
void between_lean(int on);                              /* 1: half of the strips are looked at, for a processor that takes too long with all of them */
/* why there is no movement to go by, for the page: 0 there is one */
enum { BET_MOVES, BET_STILL, BET_LEARNS, BET_WIDE, BET_TURNS };
int between_says(void);
int between_moves(void);                               /* 1: the movement is known, and what stands still, too */
bet_move between_shift(unsigned age);                   /* so far the map has moved since a picture came, `age` ms ago */
int between_none(bet_move m);                          /* 1: that is no movement */
int between_parts(bet_move m, bet_part to[BET_PARTS], int *map);      /* how to draw it moved so far. Gives how many parts; the first *map are the map, the others stand still */
bet_sums between_sums(void);                           /* since this was asked last */
