/* boot_test.c - "Open with the car" on a PC: view/boot.c and start/service.c as they are, in a unit that is made up (tests/boot/ihu/ihu.h). tests/keep.py runs it.
 * A car is a clock that begins anew, files that stay, and a start of the program about 60 s after that, if the manifest names it. */
#include "../view/boot.h"
#include "../start/service.h"
void sign_goes(void);
static int fails, checks;
#define CHECK(what, ok) do { checks++; int is_ = (ok); if (!is_) fails++; printf("%s %s\n", is_ ? "ok    " : "FAILED", what); } while (0)

typedef struct { wchar_t name[128]; unsigned char data[8192]; int size, there; FILETIME time; } file;
static file disk[16]; static int locked;               /* locked: the manifest cannot be written */
typedef struct { file *f; int at, writes, kind, next; } opened;
static u32 now; static DWORD last_error; static int app, asked, works = 1, camera, busy, stick, dies;
const wchar_t *g_data = L"H\\data\\"; wchar_t g_base[260] = L"H\\";
static file *find(const wchar_t *n) { for (int i = 0; i < 16; i++) if (disk[i].there && !wcscmp(disk[i].name, n)) return &disk[i]; return 0; }
HANDLE CreateFileW(LPCWSTR n, DWORD a, DWORD s, void *x, DWORD how, DWORD fl, HANDLE t)
{
  file *f = find(n);
  if ((a & GENERIC_WRITE) && locked && wcsstr(n, L"Manifest")) return INVALID_HANDLE_VALUE;
  if (!f && how == OPEN_EXISTING) return INVALID_HANDLE_VALUE;
  if (!f) { for (f = disk; f->there; f++) { } f->there = 1; f->size = 0; wcscpy(f->name, n); }
  if (how == CREATE_ALWAYS) f->size = 0;
  opened *o = calloc(1, sizeof *o); o->f = f; o->writes = (a & GENERIC_WRITE) != 0; return o;
}
BOOL ReadFile(HANDLE h, void *to, DWORD n, DWORD *got, void *x) { opened *o = h; if ((int)n > o->f->size - o->at) n = o->f->size - o->at; memcpy(to, o->f->data + o->at, n); o->at += n; *got = n; return 1; }
BOOL WriteFile(HANDLE h, const void *p, DWORD n, DWORD *put, void *x) { opened *o = h; if (!o->writes) return 0; memcpy(o->f->data + o->at, p, n); o->at += n; if (o->at > o->f->size) o->f->size = o->at; *put = n; return 1; }
DWORD SetFilePointer(HANDLE h, LONG d, LONG *hi, DWORD m) { opened *o = h; return o->at = m == FILE_END ? o->f->size + d : d; }
DWORD GetFileSize(HANDLE h, DWORD *hi) { return ((opened *)h)->f->size; }
BOOL FlushFileBuffers(HANDLE h) { return 1; }
BOOL CloseHandle(HANDLE h) { if (h != (HANDLE)7) free(h); return 1; }
BOOL FindClose(HANDLE h) { free(h); return 1; }
BOOL DeleteFileW(LPCWSTR n) { file *f = find(n); if (f) f->there = 0; return f != 0; }
static int update_time;
HANDLE FindFirstFileW(LPCWSTR n, WIN32_FIND_DATAW *f)
{
  memset(f, 0, sizeof *f);
  if (!wcscmp(n, L"\\UH*")) { if (!stick) return INVALID_HANDLE_VALUE; f->dwFileAttributes = FILE_ATTRIBUTE_DIRECTORY; wcscpy(f->cFileName, L"UH2"); return calloc(1, 8); }
  if (!wcscmp(n, L"\\UH2\\Nordlys-off*")) return stick == 2 ? calloc(1, 8) : INVALID_HANDLE_VALUE;
  if (wcsstr(n, L"qta\\0x000000EC.zip")) { if (!update_time) return INVALID_HANDLE_VALUE; f->ftLastWriteTime.lo = update_time; return calloc(1, 8); }
  return INVALID_HANDLE_VALUE;
}
BOOL FindNextFileW(HANDLE h, WIN32_FIND_DATAW *f) { return 0; }
HANDLE CreateEventW(void *a, BOOL b, BOOL c, LPCWSTR n) { if (app) last_error = 183; return (HANDLE)7; }
void SetLastError(DWORD e) { last_error = e; } DWORD GetLastError(void) { return last_error; } DWORD GetTickCount(void) { return now; } void Sleep(DWORD ms) { now += ms; }
int wsprintfW(wchar_t *to, LPCWSTR f, ...) { wchar_t g[64]; int k = 0; for (; *f; f++) { g[k++] = *f; if (f[0] == '%' && f[1] == 's') g[k++] = 'l'; } g[k] = 0; va_list v; va_start(v, f); k = vswprintf(to, 320, g, v); va_end(v); return k; }
void log_line(int level, const char *f, ...) { }
HANDLE thread_start(const char *name, DWORD (*fn)(void *), void *arg, DWORD stack, int priority) { fn(arg); return (HANDLE)7; }
int camera_or_call(void) { return camera; }
int open_busy(void) { return busy; }
static u32 asked_at; static wchar_t asked_for[16];
int open_app(const wchar_t *id) { asked++; asked_at = now; wcscpy(asked_for, id); if (works) app = 2; return 1; }

static const char *shipped;
static void put_manifest(const char *s) { file *f = find(L"H\\app\\ManifestFile.ini"); DWORD n; HANDLE h; int was = locked; locked = 0; h = CreateFileW(L"H\\app\\ManifestFile.ini", GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0); WriteFile(h, "\xff\xfe", 2, &n, 0); for (; *s; s++) { char c[2] = { *s, 0 }; WriteFile(h, c, 2, &n, 0); } CloseHandle(h); locked = was; }
static int line_is(char c)                             /* that letter, and nothing else changed */
{
  file *f = find(L"H\\app\\ManifestFile.ini"); int n = (int)strlen(shipped), first = (int)(strstr(shipped, "erviceP") - shipped) - 1;
  if (f->size != 2 + 2 * n) return 0;
  for (int i = 0; i < n; i++) if (f->data[2 + 2 * i] != (i == first ? c : shipped[i]) || f->data[3 + 2 * i]) return 0;
  return 1;
}
static int runs;                                       /* the program is there */
void boot_open(void);
static void app_opens(void) { int was = app; app = 0; boot_state = 0; sign_goes(); boot_open(); app = 1; (void)was; }
static void second(void) { now += 1000; if (app == 2) app_opens(); if (runs) { service_look(); if (service_ends()) runs = 0; } }
static void seconds(int n) { while (n--) second(); }
static int unit_starts(int at)                         /* 1: it has started our program */
{
  app = 0; asked = 0; busy = 0; now = 1000u * at; runs = 0;
  if (!line_is('S')) return 0;
  if (!boot_marked(BOOT_WELL)) boot_line(0);           /* start/main.cpp */
  if (dies) return 1;
  runs = service_begin();
  return 1;
}
static void anew(void) { memset(disk, 0, sizeof disk); locked = camera = stick = dies = update_time = app = 0; works = 1; put_manifest(shipped); boot_state = 0; }

int main(void)
{
  shipped = "[Common]\nFormatVersion = 4\nLegacyName              = \"Nordlys\"\n;erviceProcessName1 = \"NordlysStart.exe\"\n\n[ApplicationNameARABIC]\nApplicationName = \"Nordlys\"\n";
  anew(); CHECK("as shipped the unit starts nothing", !unit_starts(60));
  app_opens(); CHECK("and the page says off", boot_state == BOOT_OFF && line_is(';'));
  boot_turn(1); CHECK("a tap: on, and the manifest names the program", boot_state == BOOT_IS_ON && line_is('S'));
  CHECK("the unit starts it", unit_starts(60) && runs); CHECK("the first thing is that the line sleeps", line_is(';'));
  seconds(14); CHECK("not before the home screen is up", !asked); seconds(3); CHECK("then the app is asked for, once, by its number", asked == 1 && asked_at >= 75000 && !wcscmp(asked_for, L"0x000000ec"));
  seconds(3); CHECK("it has opened: the line is there again", app == 1 && line_is('S') && boot_marked(BOOT_WELL)); seconds(30); CHECK("and that was a good start", !boot_marked(BOOT_TRY));
  app = 0; seconds(600); CHECK("one that is closed by the driver stays closed", asked == 1);
  CHECK("the next start", unit_starts(58) && runs && line_is('S')); seconds(40); CHECK("opens it again", asked == 1 && app == 1);

  unit_starts(60); camera = 1; seconds(60); CHECK("not over the reversing camera", !asked); camera = 0; seconds(3); CHECK("nor right after it", !asked); seconds(3); CHECK("then it is opened", asked == 1);
  unit_starts(60); camera = 1; seconds(700); camera = 0; seconds(60); CHECK("after ten minutes not any more", !asked && !app); seconds(1); CHECK("and that is no bad start", unit_starts(60) && runs);

  unit_starts(400); seconds(100); CHECK("a run that begins because somebody opens the app does not ask for it", runs && !asked); app_opens(); seconds(30); CHECK("and counts as a good one", !boot_marked(BOOT_TRY) && line_is('S'));
  unit_starts(60); app_opens(); seconds(60); CHECK("the unit has opened the app itself: it is not asked for", !asked && line_is('S'));

  works = 0; unit_starts(60); seconds(120); CHECK("an app that does not come is asked for twice", asked == 2); CHECK("and the next start goes without", line_is(';') && !boot_marked(BOOT_WELL) && !unit_starts(60));
  works = 1; app_opens(); CHECK("opened by hand it is on again", boot_state == BOOT_IS_ON && line_is('S'));
  busy = 0; unit_starts(60); busy = 1; seconds(60); CHECK("nothing is asked while an earlier request has not come back", !asked); busy = 0;

  anew(); app_opens(); boot_turn(1); dies = 1;
  CHECK("a program that dies at once: one start", unit_starts(60) && line_is(';')); CHECK("and the unit starts without it", !unit_starts(60));
  anew(); app_opens(); boot_turn(1); boot_mark(BOOT_TRY, 1); app_opens(); CHECK("after one bad start it stays on", boot_state == BOOT_IS_ON);
  boot_mark(BOOT_TRY, 2); app_opens(); CHECK("after two the page says that it has gone off", boot_state == BOOT_GAVE_UP && line_is(';') && !boot_marked(BOOT_ON) && !boot_marked(BOOT_TRY));

  anew(); app_opens(); boot_turn(1); unit_starts(60); seconds(60);
  for (int i = 0; i < 4; i++) CHECK("one that has worked: a short drive does no harm", unit_starts(60) && runs);
  CHECK("after four in a row it goes off", unit_starts(60) && !runs && line_is(';') && !boot_marked(BOOT_ON)); CHECK("for good", !unit_starts(60));

  anew(); app_opens(); boot_turn(1); stick = 1; CHECK("a stick changes nothing", unit_starts(60) && runs); seconds(60);
  stick = 2; CHECK("one with Nordlys-off turns it off", unit_starts(60) && !runs && line_is(';') && !boot_marked(BOOT_ON));

  anew(); app_opens(); boot_turn(1); boot_turn(0); CHECK("another tap: off, and the manifest is as shipped", boot_state == BOOT_OFF && line_is(';') && !boot_marked(BOOT_ON));
  boot_turn(1); put_manifest(shipped); app_opens(); CHECK("after an update it is on still", boot_state == BOOT_IS_ON && line_is('S'));
  boot_turn(0); locked = 1; boot_turn(1); CHECK("a manifest that cannot be changed: said, and off", boot_state == BOOT_NOT && !boot_marked(BOOT_ON)); locked = 0;
  put_manifest("[Common]\nFormatVersion = 4\n"); boot_turn(1); CHECK("one without our line: the same", boot_state == BOOT_NOT && !boot_marked(BOOT_ON));

  anew(); app_opens(); boot_turn(1); update_time = 5; unit_starts(60); seconds(60); CHECK("an old update that lies about is no reason to end", runs);
  update_time = 6; seconds(2); CHECK("a new one is", !runs);
  update_time = 0; unit_starts(60); seconds(5); update_time = 9; seconds(2); CHECK("also where there was none", !runs);
  printf("%d checks, %d failed\n", checks, fails);
  return fails != 0;
}
#define sign our_sign
#include "../view/boot.c"
void sign_goes(void) { our_sign = 0; }
#include "../start/service.c"
