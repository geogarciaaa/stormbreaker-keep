/* marks.h - what one start leaves for the next: empty files in data. has_mark() and keep_mark() are in internal.h */
#pragma once
#include "internal.h"
void marks_map(void);                                  /* first of all: was the map on, and did the unit go down with it? */
/* The full size is set as soon as the unit has started the app, as the iPhone connects at about the same time. data\full-try is there for
 * the first minute of that: if a start finds it, the last one ended badly, and this one leaves the size alone. */
int marks_size_may(void);
extern u32 marks_trying;                               /* since when; 0: not */
void marks_settle(u32 now, int ends);                  /* while marks_trying: the minute is over, or the app ends in good order */
