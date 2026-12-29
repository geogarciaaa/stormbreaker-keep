/* install30.h - puts inside30.c into the car's DiPO.exe, from an app. The app gives the few things that need Windows. */
#pragma once
#include "inside30.h"
typedef struct {
  int (*peek)(u32 at, void *to, u32 bytes);            /* reads and writes DiPO.exe's memory; 0: it did not work */
  int (*poke)(u32 at, const void *from, u32 bytes);
  u32 (*room)(u32 bytes);                              /* new memory there that code may run in, all 0; 0: none */
  void (*give_back)(u32 at);                           /* such memory, as nothing points to it */
  int (*flush)(u32 at, u32 bytes);                     /* the code there is new: the processor has to look at the memory again; 0: it did not work */
} outside;
typedef struct { u32 small[4], map_width, map_height, map_wide_mm, map_high_mm, map_fps, map_area[4], map_safe[4], resize_on, map_on, button_on, icon_on, dock, fingers_on; struct { const u8 *from; u32 bytes, side; } icon[ICONS]; } wishes;      /* small, map_safe: x, y, width, height; icon: PNG pictures. They count when the code is put in place, and stay as they are then */
enum { IN_NOT_YET = 0, IN_PLACE = 1, IN_OTHER_LIBRARY = -1, IN_SOMEONE_ELSE = -2, IN_NO_ROOM = -3, IN_NOT_WHOLE = -4, IN_NO_ACCESS = -5, IN_BAD_WISH = -6, IN_OLD_ONE = -7, IN_CROOKED = -8 };
/* Called again and again: the car makes a new server whenever the iPhone was unplugged. lib: where DipoClient.dll is; there: 0 at first, then where the code is (an app may keep it for
 * its next start: it is looked at before it is used, and given back as 0 or as another place if DiPO.exe has started anew); work: WORK_BYTES of the
 * app's own memory. What is put in place, and new wishes, count from the iPhone's next connection on. IN_OTHER_LIBRARY, IN_SOMEONE_ELSE, IN_BAD_WISH, IN_CROOKED (this program was put together wrongly): nothing has been written.
 * IN_OLD_ONE: another version of this code is there already, and stays until DiPO.exe starts anew. */
enum { WORK_BYTES = 32768 };
int install30(const outside *o, u32 lib, const wishes *w, u32 *there, u8 *work);
int still30(const outside *o, u32 lib, u32 there);     /* a quick look between two calls of install30. 1: all is in place; 0: the car has no server now, so there is nothing to do; -1: install30 is needed */
u32 find30(const outside *o, u32 lib);                 /* the place of our code, if the server still leads to it, as after an app that ended without remove30; 0: it does not. It only reads */
int same30(const outside *o, u32 lib, u32 there);      /* 1: the code there is of this version, so its notes and wishes can be read and written */
int remove30(const outside *o, u32 lib, u32 there);    /* the server's pointers are the car's own again; 1: done */
