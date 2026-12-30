/* open.c - asks QtArbiter to open an app: IPI_QtArbiter::RequestActivateQtApplication(NString id, int), which takes the text apart itself. How is from SPAppstore, core/platform/unit_ihu.c, by aaayd */
#include "../view/unit.h"
#include "../ihu/thread.h"
#include "service.h"

static volatile int busy;
static int (*activate)(void *, int);
static u32 text_of_theirs[16];                         /* an NString, with more room than it takes */
static DWORD ask(void *unused)                         /* the call waits for the other side, however long that takes */
{
  (void)unused;
  int e = activate(text_of_theirs, 0);
  LOG("[start] the unit's answer: %d (0 is good)", e);
  busy = 0;
  return 0;
}
int open_busy(void) { return busy; }
HANDLE work_thread(DWORD (*fn)(void *)) { return ihu_thread(64 * 1024, fn, 0, 0x10000 /* STACK_SIZE_PARAM_IS_A_RESERVATION */, 0); }
int open_app(const wchar_t *id)
{
  static u32 interface_of_theirs[512];                 /* 0x600 bytes are enough for it */
  static void *(*text)(void *, const wchar_t *);
  if (busy) return 0;
  if (!activate) {
    HANDLE s = LoadLibraryW(L"NStandardLib.dll"), i = LoadLibraryW(L"IPILib.dll");
    if (!s || !i) { LOGE("[start] the unit's libraries cannot be loaded, error %u", GetLastError()); return 0; }
    void *(*instance)(void) = (void *(*)(void))GetProcAddressW(i, L"?GetInstance@IPI_ExternalInterface@@KAPAV1@XZ");
    void (*make)(void *) = (void (*)(void *))GetProcAddressW(i, L"??_FIPI_ExternalInterface@@QAAXXZ");
    text = (void *(*)(void *, const wchar_t *))GetProcAddressW(s, L"??0NString@@QAA@PB_W@Z");
    int (*fn)(void *, int) = (int (*)(void *, int))GetProcAddressW(i, L"?RequestActivateQtApplication@IPI_QtArbiter@@SA?AW4IPI_RESULT@@VNString@@H@Z");
    if (!instance || !make || !text || !fn) { LOGE("[start] the unit's libraries lack a function"); return 0; }
    if (!instance()) make(interface_of_theirs);        /* without it the call would end this program */
    if (!instance()) { LOGE("[start] the unit's libraries do not get ready"); return 0; }
    activate = fn;
  }
  text(text_of_theirs, id);
  busy = 1;
  HANDLE th = ihu_thread(0, ask, 0, 0, 0);
  if (!th) { busy = 0; return 0; }
  CloseHandle(th);
  return 1;
}
