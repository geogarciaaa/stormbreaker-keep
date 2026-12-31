/* page.h - which page the next iPhone is for. The car's own CarPlay page cannot show the large picture, an iPhone keeps the size it was told as it connected, and this app may go on running behind that page.
 *
 *   PAGE_OURS     this app was the last one to show CarPlay, or nothing else is known: the next iPhone gets the large size
 *   PAGE_THEIRS   the car's own page has been opened since: the next one gets the car's size. data\theirs keeps that for the app's next start
 *   PAGE_CLOSED   this app is closed and its iPhone is unplugged, so the next one comes up on the car's own page by itself, and gets that size too. Not kept for the next start
 *
 * OURS -> THEIRS or CLOSED; CLOSED -> THEIRS; from both to OURS as soon as this app is in full view or opened, or the page asks for the large size. */
#pragma once
#include "internal.h"

void page_remembered(void);                            /* the app starts, and may have wished for the large size: not in PAGE_THEIRS */
void page_look(int place);                             /* at each look, before size_keep(), which does what is wished for here. place: PLACE_... of this app */
