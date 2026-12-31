/* ring.h - the H.264 that DiPO.exe puts into shared memory for the unit's player: read along here, and given to our own decoder.
 * Pictures that the unit's player cannot decode are kept from it. */
#pragma once
#include "car.h"

int ring_open(void);                                   /* also again: from here on. 0: there is none */
void ring_read(const picture_way *way, u32 now);       /* all that has come goes to the decoder */
void ring_rest(u32 ms);                                /* sleeps, but not longer than until a picture has come */
void ring_look(void);                                  /* after each look: a stream that is over makes the next one new to the unit's player */
void ring_gone(void);                                  /* DiPO.exe has ended */
void ring_end(void);                                   /* the picture has ended: the log, and all counts from the beginning */
u32 ring_used(void);
extern struct ring_counts { u32 pictures, bytes, keys, most, freed, hidden; } ring_count;      /* since ring_end(). hidden: kept from the unit's player */
extern int ring_need_key;                              /* 1: nothing is given to the decoder before the stream's settings have come */
extern int ring_lost;                                  /* a piece is missing: the stream has to begin anew */
extern u32 ring_came;                                  /* when the last picture did */
