/* boot.c - the switch "Open with the car", see boot.h */
#include "boot.h"

enum { ROOM = 320, MANIFEST_MOST = 32768, TRIES = 10, TRY_MS = 50 };
volatile int boot_state;

static wchar_t *in_data(wchar_t *to, const wchar_t *mark) { wsprintfW(to, L"%s%s", g_data, mark); return to; }
int boot_marked(const wchar_t *mark)
{
  wchar_t path[ROOM];
  HANDLE h = CreateFileW(in_data(path, mark), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE) return 0;
  int n = (int)GetFileSize(h, 0);
  CloseHandle(h);
  return n < 0 ? 1 : 1 + n;
}
int boot_mark(const wchar_t *mark, int bytes)
{
  static const char ones[] = "1111";
  wchar_t path[ROOM];
  DWORD put = 0;
  in_data(path, mark);
  if (!bytes) { DeleteFileW(path); return 1; }
  if (bytes > (int)sizeof ones - 1) bytes = sizeof ones - 1;
  HANDLE h = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE) return 0;
  int ok = WriteFile(h, ones, (DWORD)bytes, &put, 0) && put == (DWORD)bytes && FlushFileBuffers(h);
  CloseHandle(h);
  return ok;
}

static u8 all[MANIFEST_MOST];
static int find_line(u32 n)                            /* where its first letter is; 0: there is none. The manifest is UTF-16 */
{
  static const char line[] = "erviceProcessName1 = \"NordlysStart.exe\"";
  for (u32 at = 2; at + 2 * sizeof line <= n; at += 2) {
    u32 i = 0;
    if ((all[at] != 'S' && all[at] != ';') || all[at + 1] || all[at - 2] != '\n' || all[at - 1]) continue;
    while (line[i] && all[at + 2 + 2 * i] == (u8)line[i] && !all[at + 3 + 2 * i]) i++;
    if (!line[i]) return (int)at;
  }
  return 0;
}
int boot_line(int on)
{
  wchar_t path[ROOM];
  DWORD n = 0;
  wsprintfW(path, L"%sapp\\ManifestFile.ini", g_base);
  HANDLE h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  int read = h != INVALID_HANDLE_VALUE && ReadFile(h, all, sizeof all, &n, 0);
  if (h != INVALID_HANDLE_VALUE) CloseHandle(h);
  int at = read ? find_line(n) : 0, ok = 0;
  if (!at) { if (read && !on) return 1; LOGE("[start] the manifest has no line of ours"); return 0; }
  u8 now[2] = { on ? 'S' : ';', 0 };
  if (all[at] == now[0]) return 1;
  for (int i = 0; i < TRIES && !ok; i++) {             /* somebody may be reading it */
    if (i) Sleep(TRY_MS);
    h = CreateFileW(path, GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
    if (h == INVALID_HANDLE_VALUE) continue;
    ok = SetFilePointer(h, at, 0, FILE_BEGIN) == (DWORD)at && WriteFile(h, now, sizeof now, &n, 0) && n == sizeof now && FlushFileBuffers(h);
    CloseHandle(h);
  }
  LOG("[start] from its next start on the unit %s us by itself%s", on ? "starts" : "does not start", ok ? "" : ": NO, the manifest could not be changed");
  return ok;
}
int boot_set(int on)
{
  if (!on) {
    if (!boot_line(0)) return 0;
    boot_mark(BOOT_TRY, 0); boot_mark(BOOT_WELL, 0); boot_mark(BOOT_ON, 0);
    return !boot_marked(BOOT_ON);
  }
  boot_mark(BOOT_TRY, 0); boot_mark(BOOT_WELL, 0);
  if (boot_mark(BOOT_ON, 1) && boot_line(1)) return 1;
  boot_mark(BOOT_ON, 0);
  return 0;
}

#ifndef NORDLYS_START                                  /* ---- only in the app ---- */
static volatile int tapped_to = -1;                        /* the switch as it was tapped last, -1: that is done */
static DWORD boot_thread(void *unused)
{
  int to;
  (void)unused;
  while ((to = tapped_to) >= 0) {
    LOG("[start] the switch: %s", to ? "on" : "off");
    int ok = boot_set(to);
    if (!ok) LOGE("[start] it stays as it was");
    boot_state = ok ? to ? BOOT_IS_ON : BOOT_OFF : boot_marked(BOOT_ON) ? BOOT_IS_ON : BOOT_NOT;
    __sync_bool_compare_and_swap(&tapped_to, to, -1);      /* a tap meanwhile counts as well */
  }
  return 0;
}
void boot_turn(int on)
{
  int before = tapped_to;
  tapped_to = on != 0;
  if (before >= 0) return;                             /* the thread is still there */
  HANDLE th = thread_start("open with the car", boot_thread, 0, 0, 252);
  if (th) CloseHandle(th); else tapped_to = -1;
}
static HANDLE sign;                                    /* start/service.c looks for it. The unit takes it back when this program ends, however it does */
static DWORD open_thread(void *unused)
{
  (void)unused;
#ifdef STABLE
  if (boot_marked(BOOT_ON)) { boot_set(0); return 0; }      /* left on by another version, and the stable one has no switch for it on its page */
#endif
  if (!boot_marked(BOOT_ON)) { boot_line(0); return 0; }
  /* The app opens, and the last starts were bad: that program did not live to see it, or it was in the way */
  if (!boot_marked(BOOT_WELL) && boot_marked(BOOT_TRY) > BOOT_BAD_MOST) {
    LOGE("[start] the unit started us by itself %d times and it did not go well: that goes off", BOOT_BAD_MOST);
    boot_state = boot_set(0) ? BOOT_GAVE_UP : BOOT_IS_ON;
    return 0;
  }
  boot_state = boot_line(1) ? BOOT_IS_ON : BOOT_NOT;   /* an update brings a new manifest, with the line asleep */
  return 0;
}
void boot_open(void)
{
  if (sign) return;
  sign = CreateEventW(0, 1, 0, BOOT_EVENT);
  HANDLE th = thread_start("the switch", open_thread, 0, 0, 252);
  if (th) CloseHandle(th);
}
#endif
