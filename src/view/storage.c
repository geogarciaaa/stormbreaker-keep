/* storage.c - how much this app's logs take in the car, and all but this run's go after a tap. Its own ones only: data\out, and its folder in the one that all apps share */
#include "unit.h"

enum { ROOM = 400, TENTH = 104858 };
volatile int logs_size = -1;
static volatile int at_work, clears;
static u32 folder(const wchar_t *path, int clear)      /* gives how many bytes are left. What is open cannot be deleted: so this run's stays */
{
  WIN32_FIND_DATAW f;
  wchar_t w[ROOM];
  u32 all = 0;
  wsprintfW(w, L"%s\\*", path);
  HANDLE h = FindFirstFileW(w, &f);
  if (h == INVALID_HANDLE_VALUE) return 0;
  do {
    if (f.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
    wsprintfW(w, L"%s\\%s", path, f.cFileName);
    if (!clear || log_is_open(f.cFileName) || !DeleteFileW(w)) all += f.nFileSizeLow;
  } while (FindNextFileW(h, &f));
  FindClose(h);
  return all;
}
static DWORD storage_thread(void *unused)
{
  wchar_t out[ROOM];
  (void)unused;
  int clear = clears;
  clears = 0;
  wsprintfW(out, L"%sout", g_data);
  u32 all = folder(out, clear) + folder(L"\\HDD3\\homebrew\\logs\\Nordlys", clear);
  logs_size = (int)((all + TENTH / 2) / TENTH);
  if (clear) LOG("[storage] old logs are gone; %u kB are left", all >> 10);
  at_work = 0;
  return 0;
}
void logs_look(int clear)
{
  if (clear) clears = 1;
  if (__sync_lock_test_and_set(&at_work, 1)) return;
  HANDLE th = thread_start("storage", storage_thread, 0, 0, 252);
  if (th) CloseHandle(th); else at_work = 0;
}
