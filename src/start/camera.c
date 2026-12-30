/* camera.c - does the reversing camera or a call have the screen? The menu tells the car's CarPlay program, DiPO.exe, what is on show, and that notes it at a place that view/carplay.c knows, for an IHU 3.0.
 * As shipped it notes 4, nothing yet. It is only read, and only if it is the very program that was looked at. */
#include "../view/unit.h"
#include "service.h"

enum { CODE = 0x1E000, CODE_BYTES = 0x1A000, STATUS_AT = 0xBBA60, SAID_CALL = 1 };      /* as in view/carplay.c. 0: the camera, 1: a call */
#define KNOWN_SUM 0xD9E75D0Du
static HANDLE dipo;
static BOOL (*read_memory)(HANDLE, const void *, void *, DWORD, DWORD *);

static int peek(u32 at, void *to, u32 n) { DWORD got = 0; return read_memory(dipo, (const void *)at, to, n, &got) && got == n; }
static int is_known(void)
{
  static u32 part[1024];
  u32 sum = 0x811C9DC5u;
  for (u32 at = CODE; at < CODE + CODE_BYTES; at += sizeof part) {
    u32 n = CODE + CODE_BYTES - at < sizeof part ? CODE + CODE_BYTES - at : sizeof part;
    if (!peek(at, part, n)) return 0;
    for (u32 i = 0; i < n / 4; i++) sum = (sum ^ part[i]) * 0x01000193u;
  }
  return sum == KNOWN_SUM;
}
static int find(void)                                  /* 1: `dipo` is it */
{
  static process_entry p;
  static int tried;
  if (dipo) return 1;
  if (tried >= 20) return 0;                           /* it is another one, or cannot be read */
  tried++;
  HANDLE t = LoadLibraryW(L"toolhelp.dll"), core = LoadLibraryW(L"coredll.dll");
  if (!t || !core) return 0;
  HANDLE (*snapshot)(DWORD, DWORD) = (HANDLE (*)(DWORD, DWORD))GetProcAddressW(t, L"CreateToolhelp32Snapshot");
  BOOL (*done)(HANDLE) = (BOOL (*)(HANDLE))GetProcAddressW(t, L"CloseToolhelp32Snapshot");
  BOOL (*first)(HANDLE, void *) = (BOOL (*)(HANDLE, void *))GetProcAddressW(t, L"Process32First");
  BOOL (*next)(HANDLE, void *) = (BOOL (*)(HANDLE, void *))GetProcAddressW(t, L"Process32Next");
  HANDLE (*open)(DWORD, BOOL, DWORD) = (HANDLE (*)(DWORD, BOOL, DWORD))GetProcAddressW(core, L"OpenProcess");
  read_memory = (BOOL (*)(HANDLE, const void *, void *, DWORD, DWORD *))GetProcAddressW(core, L"ReadProcessMemory");
  if (!snapshot || !done || !first || !next || !open || !read_memory) return 0;
  HANDLE h = snapshot(2 | 0x40000000, 0);              /* programs, without their heaps */
  if (h == INVALID_HANDLE_VALUE) return 0;
  u32 id = 0;
  p.size = sizeof p;
  for (int ok = first(h, &p); ok; ok = next(h, &p)) {
    const wchar_t *a = p.exe, *b = L"dipo.exe";
    for (; *b && (*a | 32) == *b; a++, b++) { }
    if (!*a && !*b) id = p.id;
  }
  done(h);
  if (!id) return 0;
  dipo = open(0, 0, id);
  if (!dipo) dipo = open(0x1F0FFF, 0, id);
  if (dipo && !is_known()) { LOG("[start] this DiPO.exe is another one: the camera is not known"); CloseHandle(dipo); dipo = 0; tried = 20; }
  return dipo != 0;
}
int camera_or_call(void)
{
  u32 says;
  if (!find()) return 0;
  if (!peek(STATUS_AT, &says, sizeof says)) { CloseHandle(dipo); dipo = 0; return 0; }      /* it has ended, and is looked for anew */
  return says <= SAID_CALL;
}
