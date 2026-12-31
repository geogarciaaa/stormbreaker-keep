/* choices.c - how the owner wants the map between the gauges to be is still so at the next start of the app: the view, the arrival time, the compass and the place of CarPlay's icon bar, whether it is light or dark, and how the page looks. A file of an earlier version is shorter: the rest is as at the first start.
 * The rest has marks of its own: "Start map with the car" and the speed in resize.c, "Large text" there as well. The file and its form are those of Stormbreaker 0.1.12 (view/keep.c there), without what turns the display on. */
#include "unit.h"

#define CHOICES L"choices"
enum { FORM = '1', ONES = 23, BYTES = 1 + ONES, PATH_ROOM = 300 };      /* FORM, and a digit for each of KEPT. Another version of it gets another first byte */
static const int KEPT[ONES] = { LOOK_VIEW, LOOK_ARRIVAL, LOOK_COMPASS, LOOK_DOCK, LOOK_NIGHT, LOOK_MENU, LOOK_ACCENT, LOOK_PLAYER, LOOK_PLACE, LOOK_TONE, LOOK_WIDE, LOOK_EVEN, LOOK_CALLS, LOOK_POPS, LOOK_BAR, LOOK_NEXT, LOOK_RATE, LOOK_BREAK, LOOK_LINE, LOOK_BRIEF, LOOK_MIRROR, LOOK_FIRST, LOOK_TRIP };

static const wchar_t *path(void) { static wchar_t is[PATH_ROOM]; if (!is[0]) wsprintfW(is, L"%s%s", g_data, CHOICES); return is; }
void choices_save(void)                                /* on the page's thread */
{
  char is[BYTES] = { FORM };
  DWORD put = 0;
  for (int i = 0; i < ONES; i++) is[1 + i] = (char)('0' + look_is(KEPT[i]));
  HANDLE h = CreateFileW(path(), GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE) { LOGE("[choices] they cannot be written, error %u", GetLastError()); return; }
  if (!WriteFile(h, is, BYTES, &put, 0) || put != BYTES || !FlushFileBuffers(h)) LOGE("[choices] they may be lost, error %u", GetLastError());
  CloseHandle(h);
}
void choices_load(void)                                /* before anything else runs */
{
  char is[BYTES + 1];
  DWORD got = 0;
  HANDLE h = CreateFileW(path(), GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, 0, 0);
  if (h == INVALID_HANDLE_VALUE) return;               /* the first start */
  int read = ReadFile(h, is, sizeof is, &got, 0) != 0;
  CloseHandle(h);
  if (!read || got < 2 || got > BYTES || is[0] != FORM) { LOGE("[choices] they cannot be read, %u bytes: all is as at the first start", got); return; }
  for (int i = 0; i < ONES && 1 + i < (int)got; i++) if (is[1 + i] != '0' + look_is(KEPT[i])) look_choose(KEPT[i], is[1 + i] - '0');      /* it refuses what is not one of the choices */
}
