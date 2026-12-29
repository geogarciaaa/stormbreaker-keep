/* tests/box_test.c - view/box.c on the PC, with a disk that forgets everything not flushed when the power goes. Built and run by tests/graph30.py. */
#include <ihu/ihu.h>
#include <stdio.h>
#include <stdarg.h>
#define GENERIC_READ 0x80000000u
#define FILE_SHARE_READ 1
#define FILE_SHARE_WRITE 2
#define OPEN_ALWAYS 4
#define FILE_BEGIN 0
static DWORD the_time;
static DWORD clock_now(void) { return the_time; }
#define GetTickCount clock_now
static int clock_is = 1000000;                         /* seconds of the month, when the_time is 0 */
static void fake_local(void *st) { unsigned short *t = st; int s = (clock_is + (int)(the_time / 1000)) % (31 * 86400); t[3] = (unsigned short)(s / 86400); t[4] = (unsigned short)(s / 3600 % 24); t[5] = (unsigned short)(s / 60 % 60); t[6] = (unsigned short)(s % 60); }
#define GetLocalTime fake_local
#define SetFilePointer fake_seek
#define FlushFileBuffers fake_flush
#define ReadFile fake_read
#define wsprintfW(w, ...) ((void)(w)[0])
#define InitializeCriticalSection(l) ((void)(l))
#define EnterCriticalSection(l) ((void)(l))
#define LeaveCriticalSection(l) ((void)(l))
static DWORD fake_seek(HANDLE h, LONG to, LONG *hi, DWORD how);
static BOOL fake_flush(HANDLE h), fake_read(HANDLE h, void *p, DWORD n, DWORD *got, void *o);
#include "../view/box.c"
#include "../view/util.c"

enum { DISK = 32768, HANDLES = 4 };
static char cache[DISK * 2], disk[DISK * 2], said[1 << 16];
static u32 size, disk_size, at[HANDLES + 1];
static int opened, refuse, slow, syncs, fails, checks;
static void check(const char *what, int ok) { checks++; printf("%s %s\n", ok ? "ok   " : "FAIL ", what); if (!ok) fails++; }
HANDLE fake_create(const wchar_t *n, DWORD a, DWORD b, void *c, DWORD d, DWORD e, HANDLE f) { (void)n; (void)a; (void)b; (void)c; (void)d; (void)e; (void)f; at[++opened] = 0; return (HANDLE)(uintptr_t)opened; }
BOOL fake_close(HANDLE h) { (void)h; return 1; }
static DWORD fake_seek(HANDLE h, LONG to, LONG *hi, DWORD how) { (void)hi; (void)how; return at[(uintptr_t)h] = (u32)to; }
BOOL fake_write(HANDLE h, const void *p, DWORD n, DWORD *put, void *o)
{
  u32 *a = &at[(uintptr_t)h]; (void)o;
  *put = 0;
  if (refuse) return 0;
  the_time += (u32)slow;
  memcpy(cache + *a, p, n); *a += n; if (*a > size) size = *a; *put = n;
  return 1;
}
static BOOL fake_flush(HANDLE h) { (void)h; memcpy(disk, cache, sizeof disk); disk_size = size; return 1; }
static BOOL fake_read(HANDLE h, void *p, DWORD n, DWORD *got, void *o) { u32 *a = &at[(uintptr_t)h]; (void)o; if (n > size - *a) n = size - *a; memcpy(p, cache + *a, n); *a += n; *got = n; return 1; }

const wchar_t *g_data = L"";
volatile int carplay_live, video_opening;
volatile unsigned video_pictures;
void log_line(int level, const char *f, ...) { char t[1100]; va_list a; (void)level; va_start(a, f); fmt_v(t, sizeof t, f, a); va_end(a); strcat(said, t); strcat(said, "\n"); }
void log_sync(void) { syncs++; }
HANDLE thread_start(const char *n, DWORD (*fn)(void *), void *a, DWORD s, int p) { (void)n; (void)fn; (void)a; (void)s; (void)p; return 0; }
void touch_stack(int n) { (void)n; }

/* the program is gone; `power`: and what was not flushed with it, and the unit's clock begins anew */
static void gone(int power)
{
  if (power) { memcpy(cache, disk, sizeof cache); size = disk_size; clock_is += (int)(the_time / 1000); the_time = 5000; }      /* the unit's own clock goes on */
  steps = beats = INVALID_HANDLE_VALUE; step_at = number = last_step = 0; over = closed = 0; opened = 0; said[0] = 0; syncs = 0;
}
static int count(const char *what) { int n = 0; for (const char *p = said; (p = strstr(p, what)); p++) n++; return n; }
static int on_disk(const char *what) { static char t[sizeof disk + 1]; memcpy(t, disk, sizeof disk); return strstr(t, what) != 0; }
static void alive(u32 i, int live, int opening);
static int ended(int off_s, int live, int opening, const char *after)      /* a run that breaks off, and what the next one makes of it. off_s: below 0 the unit runs on */
{
  gone(1); box_start(); box_step(STEP_SHOWS "; size 2"); alive(0, live, opening);
  if (after) box_step("%s", after);
  if (off_s < 0) the_time += (DWORD)-off_s * 1000;
  gone(off_s >= 0);
  if (off_s >= 0) clock_is += off_s;
  box_end_was = 77; box_start();
  return box_end_was;
}
static int back(int s)                                 /* the unit restarts, and by its clock `s` seconds have gone by, which may be below 0 */
{
  gone(1); box_start(); box_step(STEP_SHOWS "; size 2"); the_time += 900000; alive(0, LIVE_YES, 0); gone(1); clock_is += s;
  box_end_was = 77; box_start();
  return box_end_was;
}
static void beat(u32 i, const char *text) { if (beats == INVALID_HANDLE_VALUE) beats = open_box(); put(beats, i % BEATS, text); }

static void alive(u32 i, int live, int opening)       /* as beat_thread() writes it */
{
  char t[300];
  fmt(t, sizeof t, "alive; ms since the window went round 4, CarPlay's thread 2, the decoder's 1, the graph's 5; live %d, opening %d, 12 pictures" CLOCK "%u", live, opening, clock_s());
  beat(i, t);
}
static int sleeps(DWORD ticks, int clock) { unsigned n = box_slept; the_time += ticks; clock_is += clock; look_for_sleep(); return (int)(box_slept - n); }

int main(void)
{
  the_time = 1742000;
  box_start();
  check("the first run: nothing to tell, the file has its full size at once", !count("[box]") && disk_size == DISK && on_disk("run begins: Nordlys"));
  the_time += 6000; box_step("the button for CarPlay: %d", 1);
  check("a step is on the disk when box_step returns", on_disk("the button for CarPlay: 1") && !syncs && count("[step] the button for CarPlay: 1") == 1 && disk_size == DISK);
  box_step("the renderer runs"); the_time += 400; beat(0, "alive; one"); the_time += 500; beat(1, "alive; two");
  gone(1); box_start();
  check("the unit restarts: the next start says so", count("did NOT end properly, and the unit has restarted since") == 1);
  check("with the last steps in their order", strstr(said, "run begins") < strstr(said, "the button for CarPlay") && strstr(said, "the button for CarPlay") < strstr(said, "the renderer runs") && strstr(said, "1748.000 the button for CarPlay: 1"));
  check("and the last sign of life", strstr(said, "its last sign of life:  1748.900 alive; two") && !strstr(said, "alive; one"));
  box_end(); gone(0); box_start();
  check("a proper end is told as one, and nothing of the run before it", count("[box] the last run ended properly") == 1 && !count("NOT") && !count("button"));

  for (int i = 0; i < 150; i++) box_step("step %d", i);
  gone(0); box_start();
  check("many steps: the last 24, in order, and no more", count("[box]   ") == TOLD_STEPS && strstr(said, "step 126\n") < strstr(said, "step 149\n") && strstr(said, "step 126\n") && !strstr(said, "step 125\n"));
  check("the program ended, but not the unit", count("has perhaps not restarted") == 1);
  box_step("whole"); box_step("torn"); 
  for (u32 i = BEATS; i < RECORDS; i++) if (strstr(text_at(disk, i), " torn")) memset(disk + i * RECORD + 100, 0xFF, RECORD - 100), memcpy(cache, disk, sizeof cache);
  gone(1); box_start();
  check("a record that is cut off is left out, the one before it is not", strstr(said, " whole\n") && !strstr(said, " torn"));
  u32 before = number; box_step("next");
  check("the numbers go on", number == before + 1 && on_disk("next"));

  char big[900]; memset(big, 'x', sizeof big); big[899] = 0; box_step("%s", big);
  int shape = 1; for (u32 i = 0; i < RECORDS; i++) if (disk[i * RECORD + RECORD - 2] != '\r' || disk[i * RECORD + RECORD - 1] != '\n') shape = 0;
  check("a long text is cut, and every record keeps its place", shape && disk_size == DISK);
  slow = 400; box_step("on a slow disk"); slow = 0;
  check("a slow disk is noted", count("[box] the disk took 400 ms for this step") == 1);
  refuse = 1; syncs = 0; box_step("nowhere to write"); box_step("again"); refuse = 0;
  check("a disk that refuses: the log has to do, and that is said once", syncs == 2 && count("a step cannot be written") == 1 && count("[step] nowhere to write") == 1);

  gone(1); size = disk_size = 700; memset(cache + 700, 0, sizeof cache - 700); memset(disk + 700, 0, sizeof disk - 700); box_start();
  check("a file that is cut off gets its full size back", disk_size == DISK && on_disk("run begins"));
  gone(1); memset(cache, 'z', sizeof cache); memcpy(disk, cache, sizeof disk); size = disk_size = DISK; box_start(); box_step("still works");
  check("a file of rubbish does no harm", on_disk("still works") && !count("NOT end"));

  check("broken off with the picture up, and the unit is there again at once", ended(20, LIVE_YES, 0, 0) == BOX_IN_PICTURE && strstr(said, "was up, or on its way; the unit was there again at once"));
  check("while it was asked for", ended(20, LIVE_ASKED, 0, 0) == BOX_IN_PICTURE);
  check("while the decoder was opened", ended(20, LIVE_NO, 1, 0) == BOX_IN_PICTURE);
  check("while the iPhone was to connect once more: that has a mark of its own", ended(20, LIVE_REJOIN, 0, 0) == BOX_BROKE_OFF);
  check("with no picture up", ended(20, LIVE_NO, 0, 0) == BOX_BROKE_OFF && strstr(said, "was not up"));
  check("after an error, which is a number below 0", ended(20, LIVE_NOT_BACK, 0, 0) == BOX_BROKE_OFF);
  check("a step after the last sign of life", ended(20, LIVE_NO, 0, STEP_SHOWS "; size 2") == BOX_IN_PICTURE && ended(20, LIVE_NO, 0, "something else") == BOX_BROKE_OFF);
  check("the unit was off for a minute and more: the power may have gone", ended(59, LIVE_YES, 0, 0) == BOX_IN_PICTURE && ended(61, LIVE_YES, 0, 0) == BOX_BROKE_OFF && ended(7200, LIVE_YES, 0, 0) == BOX_BROKE_OFF && strstr(said, "was off for longer"));
  check("the unit has run on: the app alone has ended, and it does not matter when", ended(-2, LIVE_YES, 0, 0) == BOX_IN_PICTURE && ended(-9000, LIVE_YES, 0, 0) == BOX_IN_PICTURE && strstr(said, "has run on since"));
  check("the unit was off for long, and its clock is an hour back: that is not told from a power cut", ended(2400 - 3600, LIVE_YES, 0, 0) == BOX_IN_PICTURE && back(2400 - 3600) == BOX_BROKE_OFF && !strstr(said, "run on") && back(20 - 3600) == BOX_BROKE_OFF && back(20 - 30) == BOX_IN_PICTURE && strstr(said, "there again at once"));
  gone(1); clock_is = 31 * 86400 - 15; check("a month begins in between: that is not told from a long time", ended(20, LIVE_YES, 0, 0) == BOX_BROKE_OFF && ended(20, LIVE_YES, 0, 0) == BOX_IN_PICTURE); clock_is = 1000000;
  gone(1); box_start(); box_step(STEP_SHOWS); beat(0, "alive; ms since the window went round 4; live 2, opening 0, 12 pictures"); gone(1); box_end_was = 77; box_start();
  check("a sign of life without the time, as until 0.1.27: nothing is made of it", box_end_was == BOX_BROKE_OFF && strstr(said, "says nothing of the time"));
  box_end(); gone(0); box_end_was = BOX_WELL; box_start(); check("a proper end", box_end_was == BOX_WELL);
  box_step(STEP_SHOWS); alive(0, LIVE_YES, 0); box_end(); box_step("the logs: 4"); gone(0); box_end_was = 77; box_start(); check("a thread that finishes something after the end does not write behind it", box_end_was == BOX_WELL || box_end_was == 77);
  gone(1); size = disk_size = 0; memset(cache, 0, sizeof cache); memset(disk, 0, sizeof disk); box_end_was = BOX_WELL; box_start(); check("no run before this one: nothing has gone wrong", box_end_was == BOX_WELL);
  check("numbers in a text", value("a; live -5, b", "; live ", 9) == -5 && value("a; live 2", "; live ", 9) == 2 && value("a; live x", "; live ", 9) == 9 && value("; liv", "; live ", 9) == 9);

  said[0] = 0; check("awake: a look each ten seconds at most", !sleeps(0, 0) && !sleeps(500, 0) && !sleeps(10000, 0) && !sleeps(29000, 0) && !said[0]);
  check("the ticks have jumped", sleeps(30000, 0) == 1 && strstr(said, "to have slept: 30 s by the ticks and 30 s by the clock"));
  check("the clock is set in the first three minutes: that is no sleep", !sleeps(10000, 3600));
  for (int i = 0; i < 20; i++) sleeps(10000, 0);
  check("later it is one", !sleeps(10000, 59) && sleeps(10000, 61) == 1);
  check("the clock is set back", !sleeps(10000, -3600) && !sleeps(10000, 0));

  printf("%d checks, %d failed\n", checks, fails);
  return fails != 0;
}
