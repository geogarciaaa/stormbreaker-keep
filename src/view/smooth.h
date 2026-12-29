/* smooth.h - see smooth.c. For the thread of gauge.c only */
#pragma once
#include "unit.h"
#include "../h264/decoder.h"
int smooth_open(void);                                 /* 0: there is no memory */
int smooth_takes(int w, int h);                        /* a picture of this size can be shown */
void smooth_put(const soft_picture *p, int may_fade, u32 t, soft_picture *out);      /* out: what is to be shown for it now, GAUGE_W x GAUGE_H */
int smooth_next(u32 t, soft_picture *out);             /* 1: a soft change is not through yet, and this is its next step */
int smooth_fades(void);
void smooth_stop(void);                                /* the display is not ours any more */
