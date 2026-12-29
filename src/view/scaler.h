/* scaler.h - a part of one of the decoder's pictures, drawn by the unit's scaler: see scaler.c */
#pragma once
#include "unit.h"
typedef struct {
  u32 from;                                            /* where the decoder's picture lies */
  u32 x, y, w, h;                                      /* the part of it that is drawn: x and y even, w and h multiples of 4 */
  u32 to, to_w, to_h, to_line, order;                           /* where the new one lies, four bytes a dot, to_line dots from one row to the next (0: to_w); the order of the bytes */
  u32 ms; int error;                                   /* what it took, and why not */
} scaler_job;
enum { SCALER_DONE, SCALER_OTHER, SCALER_REFUSED, SCALER_BUSY };      /* OTHER: the renderer is not the known one, or its picture is not; REFUSED: the driver has said no; BUSY: not now */
int scaler_draw(void *renderer, int (*readable)(const u8 *, u32), void *job);      /* for graph30_with_renderer. The new picture is there when it returns */
