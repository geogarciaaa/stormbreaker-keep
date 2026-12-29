/* scaler.c - gives the unit's scaler an order of our own: a part of a picture that the decoder has made, in the right colours and the right size, straight to where it is to be seen.
 *
 * The way is that of Mjolnir's view/direct.c (Odinforce), where it has drawn CarPlay in this car: 4201 pictures in one run, none refused, 4 ms each (28 December 2026). The scaler belongs to the unit's
 * renderer, which runs in our program. So its handle is taken from there, and its guard is held for each order, as the renderer does it itself: it has two threads that give orders.
 * READ in DTDVideoRenderer.dll of an IHU 3.0: an order has 41 words. Ours is the renderer's first step, which turns the decoder's picture into dots of four bytes, with another place to put it and another
 * part to take. Nothing in the renderer is changed. That what comes out is right is not taken for granted: dim_live_try() compares it with our own drawing before it is shown. */
#include "scaler.h"

enum { SCALE = 0x1509 };
enum { OBJECT = 0x8D0, FILTER = 0xC, DRAWS = 0x3A0 };  /* the renderer's object, the part of it that others know as a filter, and the part that draws */
enum { BROKEN = 0x894, GUARD = 0x8B4 };                /* in the object: a picture could not be shown, and it takes none from then on; one at a time */
enum { SCALER = 0x3C, WIDE = 0x148, HIGH = 0x14C, CHROMA_ORDER = 0x298 };      /* in the part that draws: the scaler's handle; the decoder's picture */
enum { FILTER_TABLE = 0x620, OBJECT_TABLE = 0x540, DRAWS_TABLE = 0x820, PAGE = 0xFFF };      /* from the start of the file in memory */
static const u16 drawing[30] = {                       /* the functions of the part that draws */
  0x92B0, 0xB310, 0xB2EC, 0x9F80, 0x92B8, 0x7230, 0x7278, 0x7254, 0x729C, 0x72D8, 0x72E0, 0x72EC, 0x72C0, 0xB988, 0x72C8,
  0x9428, 0x9448, 0x93A4, 0x9300, 0xA18C, 0xBC38, 0x90F4, 0x91D4, 0xA260, 0xA2E4, 0xA318, 0xA51C, 0x93A0, 0xA6C0, 0x931C };
enum { FUNCTIONS = sizeof drawing / sizeof *drawing };
/* the order, in words */
enum { O_LUMA, O_CHROMA, O_CHROMA_ORDER = 3, O_LUMA_ORDER, O_ROWS, O_COLUMNS, O_LINE, O_KIND, O_TO, O_TO_ORDER = 13, O_TO_ROWS, O_TO_COLUMNS, O_TO_LINE, O_TO_KIND, O_IS_CUT = 21, O_CUT = 36, O_CUT_H, O_CUT_W, O_CUT_X, O_CUT_Y, WORDS };
enum { NV12 = 0x42, FOUR_BYTES = 0x13, LINE = 0x800, ALL_BYTES = 0xF, ROWS_OF = 32, WAIT_MS = 100 };      /* the decoder's pictures: the kind, the line length, the rows are filled up to a multiple of this */
#define WORD(p, at) (*(const volatile u32 *)((const u8 *)(p) + (at)))

static BOOL (*device)(HANDLE, DWORD, const void *, DWORD, void *, DWORD, DWORD *, void *);
static BOOL (*release)(HANDLE, LONG, LONG *);
static const u8 *known(void *renderer, int (*readable)(const u8 *, u32))
{
  const u8 *o = (const u8 *)renderer - FILTER;
  if (!readable(o, OBJECT)) return 0;
  u32 file = WORD(renderer, 0) - FILTER_TABLE;
  if ((file & PAGE) || WORD(o, 0) != file + OBJECT_TABLE || WORD(o, DRAWS) != file + DRAWS_TABLE) return 0;
  const u8 *f = (const u8 *)file + DRAWS_TABLE;
  if (!readable(f, FUNCTIONS * sizeof(u32))) return 0;
  for (u32 i = 0; i < FUNCTIONS; i++) if (WORD(f, i * sizeof(u32)) != file + drawing[i]) return 0;
  return o;
}
static int functions(void)
{
  if (!device) {
    HANDLE c = dll_load("coredll.dll");
    release = dll_function(c, "ReleaseSemaphore"); device = dll_function(c, "DeviceIoControl");
  }
  return device && release;
}
int scaler_draw(void *renderer, int (*readable)(const u8 *, u32), void *about)
{
  scaler_job *j = about;
  const u8 *o = known(renderer, readable), *d = o + DRAWS;
  u32 order[WORDS] = { 0 }, answer = 0, t = GetTickCount();
  DWORD got = 0;
  j->ms = 0; j->error = 0;
  if (!o || !functions()) return SCALER_OTHER;
  HANDLE scaler = (HANDLE)WORD(d, SCALER), guard = (HANDLE)WORD(o, GUARD);
  u32 wide = WORD(d, WIDE), high = WORD(d, HIGH);
  if (WORD(o, BROKEN) || !scaler || scaler == INVALID_HANDLE_VALUE) return SCALER_BUSY;
  if (wide > LINE || high > LINE || j->x + j->w > wide || j->y + j->h > high) return SCALER_OTHER;
  /* the part begins at an address of its own, as the scaler's users do it elsewhere: so the words for a place in the picture, which the renderer leaves at 0, stay at 0 here, too */
  order[O_LUMA] = j->from + j->y * LINE + j->x; order[O_CHROMA] = j->from + ((high + ROWS_OF - 1) & ~(u32)(ROWS_OF - 1)) * LINE + j->y / 2 * LINE + j->x;
  order[O_CHROMA_ORDER] = WORD(d, CHROMA_ORDER); order[O_LUMA_ORDER] = ALL_BYTES;
  order[O_ROWS] = j->h; order[O_COLUMNS] = j->w; order[O_LINE] = LINE; order[O_KIND] = NV12;
  order[O_TO] = j->to; order[O_TO_ORDER] = j->order; order[O_TO_ROWS] = j->to_h; order[O_TO_COLUMNS] = j->to_w; order[O_TO_LINE] = j->to_line ? j->to_line : j->to_w; order[O_TO_KIND] = FOUR_BYTES;
  order[O_IS_CUT] = order[O_CUT] = 1; order[O_CUT_H] = j->h; order[O_CUT_W] = j->w;
  if (WaitForSingleObject(guard, WAIT_MS)) return SCALER_BUSY;
  int ok = device(scaler, SCALE, order, sizeof order, &answer, sizeof answer, &got, 0);
  if (!ok) j->error = (int)GetLastError();
  release(guard, 1, 0);
  j->ms = GetTickCount() - t;
  return ok ? SCALER_DONE : SCALER_REFUSED;
}
