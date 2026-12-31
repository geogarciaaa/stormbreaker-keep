/* unit.c - see unit.h */
#include "unit.h"

void *unit_shared(const wchar_t *name)
{
  HANDLE h = CreateFileMappingW(INVALID_HANDLE_VALUE, 0, PAGE_READWRITE, 0, 0x100, name);
  if (h && GetLastError() != 183) { CloseHandle(h); h = 0; }
  void *p = h ? MapViewOfFile(h, 2, 0, 0, 0) : 0;
  if (!p) LOGE("[car] there is no shared memory %S", name);
  return p;
}

u32 unit_free_memory(void)
{
  static void (*status)(u32 *);
  u32 m[8] = { sizeof m };
  if (!status) status = dll_function(dll_load("coredll.dll"), "GlobalMemoryStatus");
  if (status) status(m);
  return m[3] >> 20;
}
