/* page.c - see page.h */
#include "car.h"
#include "marks.h"
#include "menu.h"
#include "page.h"
#include "size.h"
#include "turn.h"

enum { PAGE_OURS, PAGE_THEIRS, PAGE_CLOSED };
static int page = PAGE_OURS;
static int large;                                      /* THEIRS, CLOSED: the large size is to come again after it */

void page_remembered(void)
{
  if (!has_mark(L"theirs")) return;
  LOG("[car] the car's own CarPlay was used last: the large size waits until this app is on the screen");
  page = PAGE_THEIRS; large = size_wish > 0; size_wish = 0;      /* not large if the last start went down with that */
  if (marks_trying) marks_settle(GetTickCount(), 1);
}

static void page_to(int next, const char *why)
{
  int was = page;
  page = next;
  if (next == PAGE_THEIRS || was == PAGE_THEIRS) keep_mark(L"theirs", next == PAGE_THEIRS);
  if (was == PAGE_OURS) large = carplay_size == 1 || carplay_size == 2;
  if (size_wish > 0) large = 1;                        /* not done yet, or asked for just now */
  LOG("[car] %s: the next iPhone gets the %s size", why, next == PAGE_OURS && large ? "large" : "car's");
  if (large && next == PAGE_OURS && (size_wish > 0 || marks_size_may())) size_wish = 1;      /* as at the app's start: if the unit goes down with that, the next start leaves the size alone */
  if (large && was == PAGE_OURS) size_wish = -1;
  if (marks_trying && was == PAGE_OURS) marks_settle(GetTickCount(), 1);      /* nothing can go down with the large size any more */
}

/* The menu's own word. "CarPlay" is noted by this app too, while the screen is lent, and when it gives the screen back until DiPO.exe has come to the word for that: see turn_car_takes() */
static int menu_says_carplay(void)
{
  if (dipo.status != SAID_CARPLAY || turn_phase == LENT) return 0;
  int last = menu_word();
  return last < 0 || last == SAID_CARPLAY;
}

void page_look(int place)
{
  enum { LEAVES_MS = 1000, CLOSED_MS = 1000 };
  static int full;                                     /* it was in full view at the last look */
  static u32 left;                                     /* full view was left then, and the menu's word for what comes instead may be a little late. 0: that is over */
  static int counted;                                  /* that this app is on the screen. Its tile counts only as it comes: it may stay open behind the car's own page */
  static int heard;                                    /* a "CarPlay" that was there when the app started is out of date, until the menu says something else or this app is in full view */
  static int had;                                      /* an iPhone was there while this app was open. The first one may come late after the unit's start, when the app has not been opened yet */
  static u32 closed;                                   /* PAGE_OURS: since when this app is closed, and no iPhone there. 0: that is not so */
  if (place && dipo.session == 4) had = 1;
  if (place == PLACE_FULL) {
    full = counted = heard = 1; closed = 0;
    if (page != PAGE_OURS) page_to(PAGE_OURS, "this app is in full view");
    return;
  }
  if (full) { full = 0; left = GetTickCount() | 1; }
  else if (left && (int)(GetTickCount() - left) >= LEAVES_MS) left = 0;
  int says = menu_says_carplay(), comes = place && !counted && !says;
  counted = place && (counted || comes);
  if (!says) heard = 1;
  if (page != PAGE_OURS && (comes || size_wish > 0)) { page_to(PAGE_OURS, comes ? "this app is opened" : "it is asked for"); return; }
  if (page != PAGE_THEIRS && says && heard && !left) { page_to(PAGE_THEIRS, "the car's own CarPlay has been opened"); return; }
  int none = page == PAGE_OURS && !place && had && dipo.session <= 1 && (dipo.status == SAID_MEDIA || dipo.status == SAID_OTHER);      /* the camera or a call covers this app, and is no page */
  if (!none) closed = 0;
  else if (!closed) closed = GetTickCount() | 1;
  else if ((int)(GetTickCount() - closed) >= CLOSED_MS) page_to(PAGE_CLOSED, "this app is closed and the iPhone unplugged");
}
