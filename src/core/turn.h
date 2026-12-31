/* turn.h - whose the screen is: the only place that decides and changes it, and the only one that asks the phone for it.
 *
 *   IDLE     not to be shown, or no iPhone
 *   REJOINING   to be shown, and the iPhone is made to connect once more: rejoin30.c goes through its own steps meanwhile
 *   CONNECTING  to be shown, and the iPhone's connection is not complete yet
 *   WAITING  to be shown, and the car has the screen: the phone is asked as soon as the menu says something that allows it
 *   OURS     the phone has the screen and its picture is here
 *   LENT     it was ours or about to be, and the car has it for the camera, a call or while the screen is dark. On a 3.0 also while the page is not in full view
 *
 * IDLE -> CONNECTING -> WAITING -> OURS -> LENT -> WAITING; WAITING -> LENT if the car needs the screen before the phone was asked; OURS -> WAITING where the menu takes the screen for good; from all to IDLE at the end. IDLE or CONNECTING -> REJOINING -> IDLE.
 * What leads from one to the next is what DiPO.exe has noted. That stays until the next word, so it does not matter when it is read. */
#pragma once
#include "car.h"
#include "menu.h"

enum { IDLE, REJOINING, CONNECTING, WAITING, OURS, LENT };
extern int turn_phase;                                 /* read only; turn_to() changes it */
void turn_to(int next, const char *why);

/* ---- an iPhone that has just connected ---- */
extern u32 turn_connected;                             /* since when; 0: it was when the app started, or it has been asked since */
void turn_await_word(void);                            /* at each look, whether or not the page wants the picture just then */
int turn_word_came(void);                              /* its first word, which is that the car has the screen */

/* ---- after a look ---- */
void turn_who_has(void);                               /* reads what the menu said last, and who has the screen */
int turn_is_lent(void);
int turn_news(u32 now);                                /* OURS and LENT: DiPO.exe has noted another word of the menu's */

/* ---- taking the screen for the phone, and giving it back ---- */
extern u32 turn_said;                                  /* what the menu had said when the phone was asked. Another word is news */
int turn_take(u32 no_after, int back);                 /* TAKE_..., see car.allow */
void turn_hold(u32 ms);                                /* on a 3.2, in each round after that until the phone's picture is there: what turn_take() has noted stays noted. ms: since then */
int turn_give_back(void);                              /* 1: the car has taken it from the phone */
int turn_pass_on(void);                                /* instead of that, when this page has gone and the car's own can show the picture. 1: that one may be what comes now, so the phone keeps the screen */

/* ---- one that takes the screen without being asked: see adapter.h ---- */
int turn_ahead(void);                                  /* in each round: the screen stays noted as the phone's before it has taken it. 1: it is noted so */
void turn_not_ahead(int there);                        /* that is taken back, unless its picture has come meanwhile. there 0: DiPO.exe has ended */
int turn_leave(void);                                  /* OURS, instead of turn_give_back(): the phone keeps the screen, and DiPO.exe goes on as it is. 0: it does not have it, or the menu has said something else */
int turn_anew(void);                                   /* WAITING: 1: its stream runs already, and has to begin anew: the car has taken the screen for that */

/* ---- lending it to the car. The states of a loan are in turn.c; carplay_lent tells the page of them ---- */
enum { PAST_MS = 3000 };                               /* so long carplay_lent is 2 */
void turn_lend(void);
void turn_lend_alone(void);                            /* the same, before the iPhone could be asked at all: see turn_was_alone() */
void turn_lent_look(void);                             /* LENT, after each look */
int turn_loan_stays(void);                             /* LENT, and the iPhone is away: turn_lent_look() finds out when the loan is over. 0: it could not */
int turn_was_alone(void);                              /* once: the iPhone was away during the loan, and it may be too soon to ask it now */
void turn_loan_past(u32 now);                          /* the page has been told for long enough that it is over */
void turn_loan_forget(void);                           /* it is not to be told */
void turn_lent_end(void);

/* ---- for car32.c and car30.c ---- */
extern const u8 turn_no;
#define NOT_TAKEN_IN 0xFFFFFFFFu
u32 turn_wait_status(u32 v, u32 from);
int turn_car_takes(void);
void turn_ours_comes(void);                            /* right after turn_lend(): our own "CarPlay" is still on its way to DiPO.exe, so the next mark is that one's */
