/* turns.h - two H.264 videos in one stream, for the unit's one decoder: see turns.c */
#pragma once
#include "unit.h"
enum { TURNS_MAIN, TURNS_SECOND, TURNS_VIDEOS };       /* CarPlay's own; the driver display's */
enum { TURNS_KEPT = 16, TURNS_SETTINGS = 64, TURNS_MORE = 512 };      /* so many pictures one video may keep; bytes of one of its settings; so many bytes a picture may grow by */
enum { TURNS_SIZES = 2 };                              /* turns.never: only as one of the two has another size, which a new connection may change */
typedef struct { u32 w, h, eights, is_cut, cut[4], frame_bits, order, count_bits, keeps; } turns_first;      /* what the heads of the pictures depend on, of the first settings; w and h in blocks of 16 */
typedef struct { u32 refs, edges; } turns_second;      /* and of the second */
enum { TURNS_SHORT = -1 };
typedef struct { u32 frame, n, nth; int place; } turns_kept;      /* a picture that later ones may need: its number in its own stream, and in the common one; which one of its video it was; TURNS_SHORT, or the place under which it is kept for long, in its own stream */
typedef struct {
  turns_first first; turns_second second;
  u8 sets[2][TURNS_SETTINGS]; u32 nsets[2];            /* both as they came */
  turns_kept kept[TURNS_KEPT]; int nkept;              /* in the order in which they came */
  u32 last, came;                                      /* the number of its last picture in its own stream; how many there were */
  int recent;                                          /* so many of its newest pictures are kept, without a gap: the memory of any other one is free */
} turns_video;
typedef struct {
  turns_video video[TURNS_VIDEOS];
  u32 n;                                               /* the common stream's number for the next picture */
  turns_kept leaves[TURNS_KEPT]; int nleaves;          /* what the second video has left behind when it ended */
  const char *why;                                     /* what was wrong last */
  int never;                                           /* and that will not change: the two do not fit together */
} turns;

void turns_begin(turns *t);                            /* a new common stream, whose first picture has to be a whole one of the main video */
/* The next picture, whose: TURNS_MAIN or TURNS_SECOND. p: its units, each with its length in four bytes in front; a whole one has its settings in front. Gives how many bytes are in `out`, in the same shape.
 * 0: it cannot be put in, see t->why, and then nothing has changed. A whole picture of that video may help, if not t->never */
u32 turns_picture(turns *t, int whose, const u8 *p, u32 n, u8 *out, u32 room);
void turns_leave(turns *t);                            /* the second video ends, or has lost a picture: it can come back with a whole one */
