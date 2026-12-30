/* main.cpp - NordlysStart.exe, which the unit starts by itself if "Open with the car" is on: see service.c and view/boot.h.
 *
 * The unit waits for such a program to report, and opens no window of the app before that (seen on a 3.2 with SensusCarPlay 1.0.0). Its Qt does it when a QCoreApplication is made from the
 * command line that the unit has given, and when that one's loop runs: as in SPAppstore, view/svc_qt.cpp, by aaayd. So the first thread is Qt's, and the work is on another one. */
#include "../view/unit.h"
#include "../view/args.h"
#include "../view/boot.h"
#include "service.h"

class QCoreApplication {
public:
  QCoreApplication(int &argc, char **argv, int flags);
  static int exec();
};
inline void *operator new(unsigned int, void *p) { return p; }

extern "C" { wchar_t g_base[260]; const wchar_t *g_data; }

/* ---- its log: data\out\start.log, a line at a time. Few are written ---- */
enum { LOG_MOST = 65536, LINE_ROOM = 400 };
static HANDLE log_file = INVALID_HANDLE_VALUE;
extern "C" void log_line(int level, const char *f, ...)
{
  char line[LINE_ROOM];
  DWORD put;
  if (log_file == INVALID_HANDLE_VALUE) return;
  int n = fmt(line, sizeof line, "%u %s", GetTickCount(), level == LOG_ERROR ? "ERROR " : "");
  va_list ap;
  va_start(ap, f);
  n += fmt_v(line + n, (int)sizeof line - n - 2, f, ap);
  va_end(ap);
  line[n++] = '\r'; line[n++] = '\n';
  WriteFile(log_file, line, (DWORD)n, &put, 0);
  FlushFileBuffers(log_file);
}
static void log_open(void)
{
  wchar_t path[320];
  wsprintfW(path, L"%sout", g_data);
  CreateDirectoryW(path, 0);
  wsprintfW(path, L"%sout\\start.log", g_data);
  for (int how = OPEN_ALWAYS;; how = CREATE_ALWAYS) {
    log_file = CreateFileW(path, GENERIC_WRITE, FILE_SHARE_READ, 0, how, FILE_ATTRIBUTE_NORMAL, 0);
    if (log_file == INVALID_HANDLE_VALUE) return;
    if (how == CREATE_ALWAYS || GetFileSize(log_file, 0) < LOG_MOST) break;
    CloseHandle(log_file);
  }
  SetFilePointer(log_file, 0, 0, FILE_END);
}

static DWORD work(void *unused)
{
  enum { EACH_MS = 1000 };
  (void)unused;
  for (;; Sleep(EACH_MS)) {
    service_look();
    if (service_ends()) { LOG("[start] an update of the app waits: this program makes room"); TerminateProcess((HANDLE)66, 0); }      /* CE's number for this process */
  }
}

extern "C" int ihu_main(void)
{
  static prog_args args;
  static wchar_t data[300];
  int n = (int)GetModuleFileNameW(0, g_base, 260);     /* ...\0x000000EC\app\NordlysStart.exe */
  for (int slashes = 0; n > 0; n--) if (g_base[n - 1] == L'\\' && ++slashes == 2) break;
  g_base[n] = 0;
  wsprintfW(data, L"%sdata\\", g_base);
  g_data = data;
  if (!boot_marked(BOOT_WELL)) boot_line(0);           /* before anything else, also before the log: see boot.h */
  log_open();
  args_get(&args);
  LOG("[start] ==== Nordlys " APP_VERSION ", started by the unit, %d arguments", args.argc - 1);
  int does = service_begin();
  if (does) { HANDLE th = work_thread(work); if (th) CloseHandle(th); else LOGE("[start] no thread, error %u", GetLastError()); }
  alignas(8) static unsigned char app[1024];           /* a QCoreApplication, with more room than it takes */
  new (app) QCoreApplication(args.argc, args.argv, 0x050100);
  int rc = QCoreApplication::exec();                   /* if there is nothing to do as well: the unit expects a program that it has started to stay */
  LOG("[start] the unit has ended us: %d", rc);
  return rc;
}
