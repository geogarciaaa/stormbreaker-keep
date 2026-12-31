/* log.c - the log. A line goes into memory and a thread takes it to the disk five times a second, so writing one costs no time
 * where it is written. Every run has a file of its own in data\out, and only the last ones are kept. Nothing private belongs into a line.
 * Every line is also teed to the folder all apps share (\HDD3\homebrew\logs\Nordlys\view.log, applog.h), where the log collector
 * picks it up; if that folder is not there the app goes on with its own file only. From SensusMirror. */
#include "unit.h"
#include "chip.h"
#include "../ihu/thread.h"
#include "../ihu/applog.h"
#include "report.h"

#define ROOM (512 * 1024u)
#define FILE_MOST (1024u * 1024)                       /* then only what matters, and nothing after twice that. Until 0.7.0 it was six times as much, and three runs could take 36 MB */
#define RUNS 3
enum { LOG_PRIORITY = 245, SLOW_MS = 500 };            /* more urgent than our decoder's threads (246), which would hold the lines back */
const wchar_t *g_data;
wchar_t g_out[300];
static lock lk;
static char *mem;
static u32 put_at, got_at, lost, written;
static volatile u32 on_disk;                           /* up to where of put_at */
static wchar_t file[340];
static HANDLE out = INVALID_HANDLE_VALUE;
static int started;
static HANDLE wake;

int log_report(char *to, int room) { lock_in(&lk); int n = report_all(to, room); lock_out(&lk); return n; }
void log_line(int level, const char *f, ...)
{
  char t[1100];
  u32 now = GetTickCount();
  va_list ap;
  if (!started) return;
  int n = fmt(t, sizeof t, "%5d.%03d %s ", now / 1000, now % 1000, level == LOG_ERROR ? "ERROR" : level == LOG_INFO ? "     " : "    .");
  va_start(ap, f);
  n += fmt_v(t + n, (int)sizeof t - n - 2, f, ap);
  va_end(ap);
  t[n] = 0;
  lock_in(&lk);
  { int at = 0, words = 0; while (t[at] == ' ') at++; const char *when = t + at; while (t[at] && t[at] != '[') at++; (void)words; if (t[at]) report_take(t + at, when, level == LOG_ERROR); }
  if ((level != LOG_DETAIL || written < FILE_MOST) && written < 2 * FILE_MOST) {
    t[n++] = '\r'; t[n++] = '\n';
    if (ROOM - (put_at - got_at) < (u32)n) lost++;
    else for (int i = 0; i < n; i++) mem[(put_at + (u32)i) % ROOM] = t[i];
    if (ROOM - (put_at - got_at) >= (u32)n) put_at += (u32)n;
  }
  lock_out(&lk);
}

static void to_disk(void)
{
  static char piece[16384];
  for (;;) {
    u32 n, l;
    lock_in(&lk);
    n = put_at - got_at;
    if (n > sizeof piece) n = sizeof piece;
    for (u32 i = 0; i < n; i++) piece[i] = mem[(got_at + i) % ROOM];
    while (n && piece[n - 1] != '\n') n--;
    got_at += n;
    l = lost; lost = 0;
    lock_out(&lk);
    DWORD put;
    if (l) { char t[80]; int k = fmt(t, sizeof t, "ERROR [log] %u lines lost here: too many at once\r\n", l); WriteFile(out, t, (DWORD)k, &put, 0); applog_write(t, (unsigned)k); }
    if (!n) return;
    u32 t = GetTickCount();
    trace(PATH_DISK);
    if (out != INVALID_HANDLE_VALUE) { WriteFile(out, piece, n, &put, 0); FlushFileBuffers(out); }
    applog_write(piece, n);                             /* the same lines, where the collector looks */
    t = GetTickCount() - t;
    trace(PATH_DISK_DONE);
    if (t > SLOW_MS) LOGE("[log] the disk took %u ms for the lines before this one", t);
    written += n;
    on_disk = got_at;
  }
}

/* a crash: written straight to the file, as there may be no later. The addresses are counted from ihu_main, whose place is in the log. */
volatile int log_private;
static LONG on_crash(void **info)
{
  static int count;
  static char t[900];
  const DWORD *r = info[0], *c = info[1];              /* EXCEPTION_RECORD; CONTEXT: flags, r0 to r12, sp, lr, pc, psr */
  DWORD put;
  dim_crash();                                         /* before anything that can fail or take long: the driver looks at that display */
  chip_crash();
  if (count++ > 5 || out == INVALID_HANDLE_VALUE) return 0;
  int n = fmt(t, sizeof t, "\r\nERROR [crash] code %x at %x, address %x %x\r\n", r[0], r[3], r[4] ? r[5] : 0, r[4] > 1 ? r[6] : 0);
  if (log_private) n += fmt(t + n, (int)sizeof t - n, "while the unit told us about the movement of the car");
  else {
  for (int i = 1; i <= 17; i++) n += fmt(t + n, (int)sizeof t - n, "%s=%x ", i == 14 ? "sp" : i == 15 ? "lr" : i == 16 ? "pc" : i == 17 ? "psr" : i > 10 ? "r1+" : "r", c[i]);
  n += fmt(t + n, (int)sizeof t - n, "\r\nthis program's ihu_main is at %x; stack:", (u32)ihu_main);
  if (c[14] && !(c[14] & 3)) for (int i = 0; i < 24 && ((c[14] + 4u * (u32)i) & 0xFFF || !i); i++) n += fmt(t + n, (int)sizeof t - n, " %x", ((const DWORD *)c[14])[i]);
  }
  n += fmt(t + n, (int)sizeof t - n, "\r\n");
  WriteFile(out, t, (DWORD)n, &put, 0);
  FlushFileBuffers(out);
  applog_write(t, (unsigned)n);                         /* the crash reaches the collector too */
  return 0;                                            /* EXCEPTION_CONTINUE_SEARCH */
}

static DWORD log_thread(void *unused)
{
  (void)unused;
  touch_stack(6);
  for (;; WaitForSingleObject(wake, 200)) to_disk();
  return 0;
}

static int number_of(const wchar_t *name)              /* "view-0012.log" -> 12, anything else -1 */
{
  int n = 0;
  for (int i = 0; i < 5; i++) if (name[i] != L"view-"[i]) return -1;
  for (int i = 5; i < 9; i++) { if (name[i] < '0' || name[i] > '9') return -1; n = n * 10 + name[i] - '0'; }
  return n;
}

void log_start(void)
{
  WIN32_FIND_DATAW r;
  int last = 0;
  lock_init(&lk);
  mem = ihu_alloc(ROOM);
  wsprintfW(g_out, L"%sout", g_data);
  CreateDirectoryW(g_out, 0);
  wsprintfW(file, L"%s\\*", g_out);
  for (int pass = 0; pass < 2; pass++) {
    HANDLE h = FindFirstFileW(file, &r);
    if (h == INVALID_HANDLE_VALUE) break;
    do {
      int n = number_of(r.cFileName);
      if (n > last) last = n;
      if (pass && (n < 0 || n <= last - RUNS) && r.cFileName[0] != L's' &&      /* start.log is NordlysStart.exe's */
          !(r.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)) {      /* old logs */
        wsprintfW(file, L"%s\\%s", g_out, r.cFileName);
        DeleteFileW(file);
      }
    } while (FindNextFileW(h, &r));
    FindClose(h);
  }
  last = last % 9999 + 1;
  wsprintfW(file, L"%s\\view-%04d.log", g_out, last);
  out = CreateFileW(file, GENERIC_WRITE, FILE_SHARE_READ, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  started = mem != 0;
  HANDLE core = LoadLibraryW(L"coredll.dll");
  void *(*fast)(void *, const void *, size_t) = core ? GetProcAddressW(core, L"memcpy") : 0;
  void *(*handler)(DWORD, void *) = core ? GetProcAddressW(core, L"AddVectoredExceptionHandler") : 0;
  if (fast) copy_fast = fast;
  if (handler) handler(1, on_crash);
  WORD t[8] = { 0 };
  GetLocalTime(t);
  applog_start(L"\\HDD3", L"Nordlys", L"view");         /* the shared folder; nothing here if \\HDD3 is not there */
  LOG("[log] run %d, %04d-%02d-%02d %02d:%02d:%02d by the unit's clock; the numbers in front are seconds since the unit started", last, t[0], t[1], t[3], t[4], t[5], t[6]);
}
int log_is_open(const wchar_t *name)                   /* this run's own, here or in the shared folder */
{
  const wchar_t *end = file;
  for (const wchar_t *p = file; *p; p++) if (*p == L'\\') end = p + 1;
  int i = 0;
  while (name[i] && name[i] == end[i]) i++;
  if (!name[i] && !end[i]) return 1;
  for (i = 0; L"view.log"[i]; i++) if (name[i] != L"view.log"[i]) return 0;
  return !name[i];
}
void log_run(void) { wake = CreateEventW(0, 0, 0, 0); thread_start("log", log_thread, 0, 0, LOG_PRIORITY); }

void log_sync(void)
{
  u32 to = put_at, t = GetTickCount();
  if (wake) SetEvent(wake);
  while ((int)(on_disk - to) < 0 && GetTickCount() - t < 1000) Sleep(2);
  if ((int)(on_disk - to) < 0) LOGE("[log] the lines before this one were not on the disk after a second");
}

/* ---- small things that need the log ---- */
__attribute__((noinline)) void touch_stack(int pages)
{
  char page[3800];
  page[0] = page[3799] = (char)pages;
  __asm__ volatile("" : : "r"(page) : "memory");       /* or the compiler keeps only the two bytes */
  if (pages > 1) touch_stack(pages - 1);
  __asm__ volatile("" : : "r"(page) : "memory");       /* not a tail call */
}

void *(*copy_fast)(void *, const void *, size_t) = memcpy;

enum { NORMAL = 251, THIS_THREAD = 65 };               /* Windows CE's own number for the thread that asks */
static void *of_core(const wchar_t *name) { HANDLE core = LoadLibraryW(L"coredll.dll"); return core ? GetProcAddressW(core, name) : 0; }
static int set_urgency(HANDLE th, int priority)        /* 1: also if this Windows does not have it */
{
  static int (*set)(HANDLE, int);
  if (!set) set = of_core(L"CeSetThreadPriority");
  return !set || set(th, priority);
}
void thread_urgency(int priority) { set_urgency((HANDLE)THIS_THREAD, priority); }
int processors(void) { DWORD (*count)(void) = of_core(L"CeGetTotalProcessors"); return count ? (int)count() : 0; }
void processors_busy(char *to, int size)               /* how much of its time each core had something to do, since this was asked last. On one thread only */
{
  enum { CORES = 4, HUNDRED = 100 };
  static BOOL (*idle)(DWORD, DWORD *);
  static u32 was[CORES], at;
  static int looked;
  u32 now = GetTickCount(), ms = now - at;
  int o = 0;
  to[0] = 0;
  if (!looked) { looked = 1; idle = of_core(L"CeGetIdleTimeEx"); }
  for (u32 i = 0; i < CORES && idle; i++) {
    DWORD is = 0;
    if (!idle(i + 1, &is)) break;                      /* Windows counts them from 1 on */
    if (!is) { o += fmt(to + o, size - o, " ?"); continue; }      /* the unit's Windows does not count it: that is what the 3.0 in the car says of all four */
    u32 rest = is - was[i];
    was[i] = is;
    if (at && ms) o += fmt(to + o, size - o, " %u%%", rest >= ms ? 0 : HUNDRED - rest * HUNDRED / ms);
  }
  at = now;
}
HANDLE thread_start(const char *name, DWORD (*fn)(void *), void *arg, DWORD stack, int priority)
{
  DWORD id = 0;
  HANDLE th = ihu_thread(stack, fn, arg, stack ? 0x10000 /* STACK_SIZE_PARAM_IS_A_RESERVATION */ : 0, &id);
  if (!th) { LOGE("[thread] %s cannot be started, error %u", name, GetLastError()); return 0; }
  int ok = priority == NORMAL || set_urgency(th, priority);
  LOGD("[thread] %s: %x, priority %d%s", name, id, priority, ok ? "" : " refused");
  return th;
}

HANDLE dll_load(const char *name)
{
  wchar_t w[80];
  int i = 0;
  for (; name[i] && i < 79; i++) w[i] = (wchar_t)name[i];
  w[i] = 0;
  HANDLE h = LoadLibraryW(w);
  if (h) LOGD("[dll] %s loaded", name); else LOGE("[dll] %s cannot be loaded, error %u", name, GetLastError());
  return h;
}

void *dll_function(HANDLE dll, const char *name)
{
  wchar_t w[220];
  int i = 0;
  if (!dll) return 0;
  for (; name[i] && i < 219; i++) w[i] = (wchar_t)name[i];
  w[i] = 0;
  void *p = GetProcAddressW(dll, w);
  if (!p) LOGE("[dll] there is no %s", name);
  return p;
}
