/* stick.c - the logs of the last runs, saved on a USB stick after a tap. The stick's folder in the root is called UH and a number while it is there (Stormbreaker 0.1.13, view/report.c). Nothing is sent anywhere, and nothing leaves the
 * car but on that stick. The logs have times and technical data, no pictures and no places. */
#include "unit.h"

enum { RUNS = 4, PIECE = 65536, PATH_ROOM = 400, NAME_ROOM = 64 };
volatile int stick_state;                              /* STICK_ */

static int copy_one(const wchar_t *from, const wchar_t *to, u8 *room)
{
  DWORD got = 0, put = 0;
  HANDLE a = CreateFileW(from, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, 0, OPEN_EXISTING, 0, 0), b;
  if (a == INVALID_HANDLE_VALUE) { LOGE("[stick] a log cannot be read, error %u", GetLastError()); return 0; }
  b = CreateFileW(to, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  int ok = b != INVALID_HANDLE_VALUE;
  if (!ok) LOGE("[stick] a file cannot be made on the stick, error %u", GetLastError());
  while (ok && ReadFile(a, room, PIECE, &got, 0) && got) ok = WriteFile(b, room, got, &put, 0) && put == got;
  if (b != INVALID_HANDLE_VALUE) { ok = ok && FlushFileBuffers(b); CloseHandle(b); }
  CloseHandle(a);
  return ok;
}
static int newer(const wchar_t *a, const wchar_t *b) { while (*a && *a == *b) a++, b++; return *a > *b; }      /* view-0012.log: the number has always four digits */
static int find_stick(wchar_t *to)
{
  WIN32_FIND_DATAW f;
  int found = 0;
  HANDLE h = FindFirstFileW(L"\\*", &f);
  if (h == INVALID_HANDLE_VALUE) return 0;
  do {
    const wchar_t *s = f.cFileName;
    if ((f.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) && s[0] == 'U' && s[1] == 'H' && s[2] >= '0' && s[2] <= '9') { wsprintfW(to, L"\\%s\\Nordlys-logs", s); found = 1; }
  } while (!found && FindNextFileW(h, &f));
  FindClose(h);
  return found;
}
static DWORD stick_thread(void *unused)
{
  static wchar_t run[RUNS][NAME_ROOM];
  wchar_t folder[PATH_ROOM], from[PATH_ROOM], to[PATH_ROOM];
  WIN32_FIND_DATAW f;
  int n = 0, well = 0;
  (void)unused;
  box_step("the logs are to be saved on a stick");
  wireless_look();
  log_sync();
  if (!find_stick(folder)) { stick_state = STICK_NONE; return 0; }
  u8 *room = ihu_alloc(PIECE);
  if (!room) { stick_state = STICK_FAILED; return 0; }
  CreateDirectoryW(folder, 0);                         /* fails if it is there already */
  memset(run, 0, sizeof run);
  wsprintfW(from, L"%sout\\view-*", g_data);
  HANDLE h = FindFirstFileW(from, &f);
  if (h != INVALID_HANDLE_VALUE) {
    do {
      int at = 0;
      while (at < RUNS && newer(run[at], f.cFileName)) at++;
      for (int i = RUNS - 1; i > at; i--) memcpy(run[i], run[i - 1], sizeof run[i]);
      if (at < RUNS) { int k = 0; for (; k < NAME_ROOM - 1 && f.cFileName[k]; k++) run[at][k] = f.cFileName[k]; run[at][k] = 0; }
    } while (FindNextFileW(h, &f));
    FindClose(h);
  }
  for (int i = 0; i < RUNS && run[i][0]; i++) {
    n++;
    wsprintfW(from, L"%sout\\%s", g_data, run[i]); wsprintfW(to, L"%s\\%s", folder, run[i]);
    well += copy_one(from, to, room);
  }
  wsprintfW(from, L"%sbox.log", g_data); wsprintfW(to, L"%s\\box.log", folder);
  if (GetFileAttributesW(from) != INVALID_FILE_ATTRIBUTES) copy_one(from, to, room);
  wsprintfW(from, L"%sout\\start.log", g_data); wsprintfW(to, L"%s\\start.log", folder);
  if (GetFileAttributesW(from) != INVALID_FILE_ATTRIBUTES) copy_one(from, to, room);
  LocalFree(room);
  LOG("[stick] %d of %d logs are on the stick", well, n);
  stick_state = n && well == n ? STICK_SAVED : STICK_FAILED;
  return 0;
}
void stick_save(void)                                  /* on the page's thread */
{
  if (stick_state == STICK_SAVING) return;
  stick_state = STICK_SAVING;
  HANDLE th = thread_start("logs to a stick", stick_thread, 0, 0, 252);
  if (th) CloseHandle(th); else stick_state = STICK_FAILED;
}
