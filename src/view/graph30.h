/* graph30.h - the phone's picture on an IHU 3.0, on the unit's own video plane: see graph30.c */
#pragma once
#ifdef __cplusplus
extern "C" {
#endif

enum { G30_NONE, G30_OPENING, G30_READY, G30_PICTURE, G30_FAILED, G30_HUNG };     /* READY: joined, nothing started, the display untouched */

/* The stream is w x h; of each row the columns from `from`, `wide` of them, are shown, as large as fits a place of pw x ph.
 * 1: the filters are joined, 0: they are not, see graph30_error, -1: the car itself has a picture up. Waits for it, ten seconds at most. */
int graph30_open(int w, int h, int from, int wide, int pw, int ph);
void graph30_give(const unsigned char *p, unsigned n);  /* the stream's settings, or a picture, with start codes. Copies; never waits for the filters */
void graph30_times(unsigned came, unsigned due);        /* right before graph30_give, by the same thread: when that picture came, and when it is to be seen (the same: not known) */
int graph30_close(void);                               /* the picture away, the display as it was, the filters let go. 0: one of them hangs */
int graph30_held(void);                                /* 1: some program has the unit's decoder open, or has left its events behind */
int graph30_mode(void);                                /* for the log: what the display shows; the picture's mode without our picture is the car's own player. -1: it cannot be read, or was not needed yet */
int graph30_left_events(void);                         /* 1: that was this program, for CarPlay's picture: until it ends nobody can tell whether another one has the decoder */
int graph30_state(void);
const char *graph30_error(void);                       /* "": none */
unsigned graph30_shown(void);                          /* pictures the renderer has taken */
enum { G30_STEPS = 4 };
/* How long the renderer has kept each picture since this was asked last, on average and at most, in ms; and how many it kept for one refresh only. steps: how many refreshes of the
 * screen went by from one picture to the next, how often: one, two, three, more */
unsigned graph30_hold(unsigned *most, unsigned *quick, unsigned steps[G30_STEPS]);
extern volatile int graph30_own_drawing;               /* 0: as up to 0.1.13, the decoder draws each picture itself. For the next graph30_open */
int graph30_apart(void);                               /* 1: since the last graph30_open a picture has been given to the thread that only draws. Before that nothing can be its fault */
int graph30_other_width(void);                         /* 1: nothing came out of the decoder with the width it was told last, and the next graph30_open tells it the true one. Says so only once */
int graph30_in_turn(void);                             /* 1: a picture is up, and the decoder has to wait for the renderer each time */
int graph30_capture(void);                             /* 1: no renderer - the decoder's pictures are copied out (video_from_graph) and drawn by the app */
int graph30_alone(void);                               /* 1: the unit's own player has been ended for this picture: nobody else takes anything from the phone's stream */
int graph30_waiting(void);                             /* how many whole pictures wait for the decoder */
int graph30_room(void);                                /* frames the graph queue can still accept */
int graph30_wants_key(void);                           /* 1, now and then: it could show, and waits for a whole picture */
int graph30_idle(void);                                /* 1: the filters have run, and nothing is asked of them now */

/* ---- a second video in the same decoder: the one for the driver display ----
 * It has to have the size of the first one. One thread gives its pictures and asks for them. */
enum { SECOND_STAYS = 3 };                             /* a decoded picture stays where it is until at most so many newer ones of its video have come: an iPhone's video keeps four. When it keeps fewer of the newest ones, graph30_second_done() knows */
extern volatile int graph30_two;                       /* 1: the next graph30_open makes ready for it */
unsigned graph30_second_run(void);                     /* 0: it cannot be taken now. Else a number: with another one than before it has to begin with a whole picture again */
int graph30_second_give(unsigned run, const unsigned char *sets, unsigned nsets, const unsigned char *p, unsigned n, unsigned number);      /* a picture, its units with their lengths in front; before a whole one its settings, in the same shape. Copies. number: not 0. 0: it is not taken */
void graph30_second_tell(void *event);                 /* set whenever one has been decoded */
int graph30_second_done(unsigned number, unsigned *at);      /* where the decoded picture with this number lies, 0: the newest one. Gives its number; 0: it is not there yet, or not any more */
extern volatile int graph30_mirrors;                   /* 1: each new picture of CarPlay itself sets that event as well */
int graph30_first_done(unsigned number, unsigned *at); /* the same for CarPlay's own newest picture: it stays while at most one newer one has come. Only while the second video runs */
enum { TWO_SIZES = 2 };                                /* the two videos have not the same size, and that is all */
int graph30_second_never(void);                        /* 1: it does not take a second video, and that does not change until the app is opened anew, or CarPlay's video */
void graph30_second_bad(void);                         /* what is decoded is not the video: CarPlay begins anew, and is alone until the app is opened anew */
typedef int renderer_use(void *renderer, int (*readable)(const unsigned char *, unsigned), void *about);
int graph30_with_renderer(renderer_use *use, void *about);      /* calls `use` with the renderer, which stays for so long; -1: there is none now */

/* Where on the screen the picture may be; w 0: nowhere, and it is away when this comes back. Any thread.
 * It comes up by itself when a whole picture is there, and steps aside for anything else that takes the display. */
void graph30_place(int x, int y, int w, int h);
void graph30_tidy(void);                               /* now and then: hides what had to be left up while the camera had the display. Not Qt's thread */
void graph30_anew(void);                               /* CarPlay is asked for anew: whatever mode the display is in now, nobody has taken it from us */
int graph30_covered(void);                             /* 1: something else has taken the display from the picture, the camera for one. Until graph30_tidy sees it given back */
int graph30_rows(void);                                /* how many rows of the place the picture fills, from its top; 0: none is open */
void graph30_check(void);                              /* at the start: a run that died with its picture up left the display in its mode */
int graph30_end(void);                                 /* the program ends; 0: a filter did not close */

#ifdef __cplusplus
}
#endif
