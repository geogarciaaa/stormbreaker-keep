/* touch.h - fingers on the picture: where it is, for DiPO.exe, and which finger is meant for it */
#pragma once
#include "internal.h"
void touch_start(void);
void touch_press(void);                                /* the page was told of one */
void touch_area(const u32 *a);                         /* the picture's x, y, width, height. Writes only what is not so already */
void touch_put_back(void);                             /* the unit's own place again */
void touch_gone(void);                                 /* DiPO.exe has ended: there is nothing to put back */
extern volatile int carplay_where;                     /* PLACE_... of the page */
