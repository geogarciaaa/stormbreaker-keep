/* chip.h - the unit's own video decoder, asked directly (chip.c), and the test whether it takes two videos at the same time (chip_test.c) */
#pragma once
#include "unit.h"
#ifdef __cplusplus
extern "C" {
#endif

/* ---- the test: for the page, main.cpp and log.c ---- */
enum {                                                 /* what chip_says() gives */
  CHIP_OURS = -9,                                      /* this app has had CarPlay's picture, and the unit's filter has left something behind that looks like another program: the app has to be opened anew */
  CHIP_LEFT,                                      /* the app ended in the middle of an earlier test, and the unit has not been restarted since: no test, no CarPlay before that */
  CHIP_RESTART,                                        /* the decoder did not answer, was slow, or is not as it was: the same */
  CHIP_NO_FILES,                                       /* the clips are not in the app, or nothing can be written down */
  CHIP_NO_RESULT,                                      /* not even one video alone came out right, or it took too long: nothing is known about two */
  CHIP_NO_DRIVER,                                      /* the decoder's drivers refuse */
  CHIP_BUSY,                                           /* another program has the decoder, or CarPlay's picture is still open */
  CHIP_PHONE,                                          /* an iPhone is connected: the unit may want the decoder for it at any time */
  CHIP_NOT_NOW,                                        /* CarPlay is on show, or the camera or a call has the screen */
  CHIP_OFF,
  CHIP_RUNS,
  CHIP_YES,                                            /* two at the same time, and each picture of both was right */
  CHIP_NO,                                             /* each alone is right; a second one beside the first was refused, or not every picture was right */
  CHIP_NO_ROOM,                                        /* each alone is right with all of the memory, but not with a part of it: so a second one was not tried */
  CHIP_TURNS,                                          /* two videos in one, a picture of each in turns, and each picture of both was right */
};
void chip_turn(int on);                                /* the button on the page: 1 begins, 0 ends it. Qt's thread */
int chip_says(void);                                   /* Qt's thread; the first time it looks whether an earlier test was cut off */
void chip_end(void);                                   /* before the app ends; takes up to three seconds */
void chip_crash(void);                                 /* for log.c: the app is about to end, on any thread */

/* ---- the decoder. All of this on one thread ---- */
enum { CHIP_PICTURES = 33, CHIP_SLOTS = 4, CHIP_ROW = 2048 };      /* the most pictures it keeps for a video; pieces of input that may wait; bytes from one row to the next */
typedef struct { u32 from, bytes; } chip_part;         /* of the decoder's memory, by the addresses that the decoder uses */
typedef struct {
  const char *name;                                    /* for the log */
  int is_open, first, slots;                           /* which of the pieces of input are its own */
  chip_part part, list, ring;                          /* what it was given; in there: a list of where each unit of its input is, and the input itself */
  u32 handle, pictures, at[CHIP_PICTURES], rows;       /* where its pictures are; rows of brightness before the colours begin */
  u32 next_entry, next_byte;
  int came;                                            /* how many pictures chip_decode has brought, and which */
  u32 out[CHIP_PICTURES];
  u32 took;                                            /* ms, until the decoder answered */
  int result;                                          /* the last one of DECODE */
  u32 lost, told;                                      /* so often it has said LOST (chip.c); so many answers are in the log */
} chip_stream;
enum { CHIP_FINE, CHIP_NOT_TAKEN, CHIP_TOO_SLOW, CHIP_UNSURE };      /* NOT_TAKEN: a driver has refused a message, which says nothing about the decoder; until chip_disconnect. UNSURE: a message has no answer, or a video is not closed. Then nothing more is asked */
int chip_trust(void);
int chip_stuck(void);                                  /* 1: a call into a driver has not come back for seconds. Any thread */
int chip_connect(chip_part *all);                      /* 1: the decoder is ours, with this memory; 0: its drivers refuse; -1: another program has it */
int chip_open(chip_stream *s, const char *name, chip_part part, u32 w, u32 h, int first, int slots);      /* 1: a new video; 0: refused; -1: open, but not in the part that it was given, so it can only be closed */
u32 chip_takes(const chip_stream *s);                  /* bytes, from the beginning of its part to the end of its last place */
int chip_clash(const chip_stream *a, const chip_stream *b);      /* 1: a place of one is also the other's */
int chip_decode(chip_stream *s, const u32 *units, u32 n);        /* n units, each as its bytes and then the unit, filled up to a whole word; n 0: nothing new, only what it still has. 1, 0: it refuses */
volatile u32 *chip_memory(u32 at);                     /* where that is for us. Whole words only: it is not like other memory */
int chip_ends(chip_stream *s);                         /* the input is over, as the unit's filter says it: what the decoder still has comes as after chip_decode */
int chip_close(chip_stream *s);                        /* 0: it may still be open */
void chip_doors(void);                                 /* while it is ours: writes into the log whether each driver would let somebody else in as well */
void chip_disconnect(void);                            /* closes what is open, and lets go of all. Any number of times */
void chip_hurry(void);                                 /* from now on no answer is waited for long: the app is about to end */

#ifdef __cplusplus
}
#endif
