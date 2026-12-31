/* car.h - what is different between the kinds of unit in dealing with DiPO.exe. Where a kind differs in what has to be done, that is a function in `car` (car32.c,
 * car30.c); where it differs in a number or a place, that is in car_places (dipo.h). So no other file asks which unit it is on. What is at the end is only for
 * having a connected iPhone connect once more (rejoin30.c). */
#pragma once
#include "dipo.h"

/* having a connected iPhone connect once more, without the cable. Asked for only where way->under, so that a round costs nothing elsewhere */
enum { DUE_NOT, DUE_NOW, DUE_LOST };
enum { ANSWER_NONE, ANSWER_NO, ANSWER_BACK, ANSWER_NEVER };
typedef struct {
  void (*found)(void);                                 /* DiPO.exe is there, and known */
  int (*due)(void);                                    /* after each carplay_look(), and right before the phone is asked: DUE_... LOST: the iPhone has no session any more, and has to be unplugged */
  int (*go)(void);                                     /* begins it. Gives carplay_live: LIVE_REJOIN if it has begun, which takes about ten seconds */
  int (*step)(void);                                   /* after that, in each round: LIVE_REJOIN until it is over, and then carplay_live after it */
  int (*answer)(u32 waited, int comes);                /* OURS and no picture yet: ANSWER_NO: the iPhone has refused, BACK: it has given the screen back before anything was seen, NEVER: it has to be unplugged. comes: a stream has begun */
  void (*closing)(void);                               /* the app ends, before the sizes are put back */
} rejoin_way;

enum { TAKE_FAILED, TAKE_DONE, TAKE_AGAIN, TAKE_HAS };       /* AGAIN: nothing was done, as the menu has said something else since the last look. HAS: from allow() only: the phone has taken the screen by itself */
struct car {
  const char *name;
  const picture_way *way;                              /* how its pictures are decoded and shown */
  int words;                                           /* 1: it has been read what is at input + 0x40: see turn_await_word() */
  int guides;                                          /* 1: where it keeps who guides is known, see carplay_look() */
  int told_late;                                       /* 1: what iPhones are told may be anything until the first one has connected */
  u32 (*told)(u32 client);                             /* where it has what the next iPhone is told; 0: nowhere yet */
  int (*told_forget)(int all);                         /* told() may have remembered it: it looks for it anew the next time. all: DiPO.exe has ended. Gives 1 if there was something to forget. 0: it never remembers */
  int (*allow)(u32 no_after, int back);                /* before the phone is asked: TAKE_... no_after: it has just said no, so many ms after it was asked; 0: it has not. back: that was ANSWER_BACK. 0: nothing has to be done */
  int (*taken)(u32 in);                                /* after that: TAKE_... in: what turn_wait_status() gave */
  void (*left_over)(void);                             /* at each look: the screen may still be noted as lent when the loan is over. 0: that does not happen */
  void (*wiped)(u32 ours, u32 menu);                   /* our word has come right after the menu's, and will wipe that out. 0: who has the screen tells it all the same */
  const rejoin_way *again;                             /* 0: not known */
};
extern const car car_32, car_30;
extern const rejoin_way rejoin_30;
extern const picture_way video_way;                    /* car32.c. plane_way: internal.h */
enum { LIBRARY_30 = 0xB810C };                         /* a 3.0's DiPO.exe: its pointer into DipoClient.dll */

/* ---- carplay.c, for these ---- */
extern volatile int carplay_ending;                    /* 1: the app is being closed, 2: all is put back */
extern volatile int carplay_rejoining;                 /* the program must not end now, see carplay_end() */
int carplay_look(void);                                /* 0: DiPO.exe is not there any more */
int carplay_wanted_full(void);                         /* the page wants CarPlay in full view */
void carplay_between_sessions(void);                   /* the settings get what the next session is told */
