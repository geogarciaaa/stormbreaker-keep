/* load.c - which programs have the processor? For the log only: nothing of another program is changed or stopped.
 *
 * In the car all four cores were busy while the iPhone's map was between the gauges, and the car goes on drawing its own map under it (28 December 2026). How much of the time that takes, and in
 * which program, nobody knew. Windows CE counts for each thread how long it has run. What has been added since the last look is put together for each program.
 *
 * The first such report (0.1.8, the same day): Navi.exe has 9 to 23 hundredths of one core, so the car's own map costs little. NEventWatcher.exe has 167 to 289 of 400, in four equal threads, and
 * whatever the others do, all of them together come to about 395. So these four seem to run only when nobody else wants to, to measure that: then the cores are not busy at all. Their priority says so, or not. */
#include "unit.h"

enum { SNAP_PROGRAMS = 2, SNAP_THREADS = 4, NO_HEAPS = 0x40000000, ALL_ACCESS = 0x1F03FF };      /* Windows' own numbers */
enum { PROGRAMS = 128, THREADS = 2048, NAME = 24, SHOWN_PROGRAMS = 8, SHOWN_THREADS = 6, TEXT = 400, HUNDRED = 100, LONG_MS = 60000 };
enum { SHIFT = 10, UP = 64, DOWN = 625 };              /* Windows counts in tenths of a microsecond, in 64 bits. Shifted, they are units of 0.1024 ms in 32 bits, and UP / DOWN makes ms of those */
typedef struct { u32 size, usage, id, owner; int base, delta; u32 flags, key, now_in; } thread_entry;
typedef struct { u32 id, owner, ran, seen, added; int priority; } one_thread;      /* priority: 255 runs only when nobody else wants to; ran: its time up to the last look, in those units; seen: the number of the look at which it was last there; added: ms since the look before */
static one_thread thread[THREADS];
static struct { u32 id, added; char name[NAME]; } program[PROGRAMS];
static u32 threads, programs, looks, looked_at;

static struct {
  HANDLE (*snapshot)(DWORD, DWORD); BOOL (*done)(HANDLE), (*first_program)(HANDLE, void *), (*next_program)(HANDLE, void *), (*first_thread)(HANDLE, void *), (*next_thread)(HANDLE, void *);
  HANDLE (*open)(DWORD, BOOL, DWORD); BOOL (*times)(HANDLE, u64 *, u64 *, u64 *, u64 *);
} windows;
static int find_windows(void)                          /* 0: this Windows does not have all of them. That is logged once */
{
  static int is;                                       /* 1: there, -1: not */
  if (is) return is > 0;
  HANDLE t = dll_load("toolhelp.dll"), core = dll_load("coredll.dll");
  windows.snapshot = dll_function(t, "CreateToolhelp32Snapshot"); windows.done = dll_function(t, "CloseToolhelp32Snapshot");
  windows.first_program = dll_function(t, "Process32First"); windows.next_program = dll_function(t, "Process32Next");
  windows.first_thread = dll_function(t, "Thread32First"); windows.next_thread = dll_function(t, "Thread32Next");
  windows.open = dll_function(core, "OpenThread"); windows.times = dll_function(core, "GetThreadTimes");
  is = windows.snapshot && windows.done && windows.first_program && windows.next_program && windows.first_thread && windows.next_thread && windows.open && windows.times ? 1 : -1;
  if (is < 0) LOGE("[load] this Windows does not say how long a thread has run");
  return is > 0;
}
static int ran(u32 id, u32 *units)
{
  u64 begun, ended, inside, own;
  HANDLE h = windows.open(ALL_ACCESS, 0, id);
  if (!h) h = windows.open(0, 0, id);
  if (!h) return 0;
  int ok = windows.times(h, &begun, &ended, &inside, &own);
  CloseHandle(h);
  if (ok) *units = (u32)((inside + own) >> SHIFT);
  return ok;
}
static void list_programs(HANDLE h)
{
  static process_entry p;
  programs = 0;
  p.size = sizeof p;
  for (int ok = windows.first_program(h, &p); ok && programs < PROGRAMS; ok = windows.next_program(h, &p), programs++) {
    int k = 0;
    for (; k < NAME - 1 && p.exe[k]; k++) program[programs].name[k] = p.exe[k] < 0x7F && p.exe[k] > ' ' ? (char)p.exe[k] : '?';
    program[programs].name[k] = 0; program[programs].id = p.id; program[programs].added = 0;
  }
}
static u32 in_ms(u32 units) { return units > ~0u / UP ? units / DOWN * UP : units * UP / DOWN; }      /* two hours of one thread, times UP, are too many for 32 bits */
static u32 list_threads(HANDLE h)                      /* gives how many have not said their time */
{
  static thread_entry t;
  u32 mute = 0;
  t.size = sizeof t;
  for (int ok = windows.first_thread(h, &t); ok; ok = windows.next_thread(h, &t)) {
    u32 i = 0, units = 0;
    while (i < threads && thread[i].id != t.id) i++;
    if (i == THREADS || !ran(t.id, &units)) { mute++; continue; }
    int is_new = i == threads || thread[i].owner != t.owner || units < thread[i].ran;      /* its number may have been another one's */
    if (i == threads) threads++;
    thread[i] = (one_thread){ t.id, t.owner, units, looks, !is_new ? in_ms(units - thread[i].ran) : looks == 1 ? in_ms(units) : 0, t.base };      /* at the first look: all that it ever had */
  }
  for (u32 i = 0; i < threads;) if (thread[i].seen == looks) i++; else thread[i] = thread[--threads];
  return mute;
}
static u32 share(u32 added, u32 ms) { return ms > LONG_MS ? added / (ms / HUNDRED) : added * HUNDRED / ms; }      /* in hundredths of one core. Hours of ms times HUNDRED are too many for 32 bits */
static u32 program_of(u32 id) { u32 k = 0; while (k < programs && program[k].id != id) k++; return k; }
void log_programs(void)
{
  char text[TEXT];
  int o = 0;
  if (!find_windows()) return;
  HANDLE h = windows.snapshot(SNAP_PROGRAMS | SNAP_THREADS | NO_HEAPS, 0);
  if (h == INVALID_HANDLE_VALUE) { LOGE("[load] the programs cannot be listed, error %u", GetLastError()); return; }
  u32 now = GetTickCount(), ms = now - looked_at, all = 0;      /* looked_at is 0 at first, and so is the clock when the unit starts */
  looks++;
  list_programs(h);
  u32 mute = list_threads(h);
  windows.done(h);
  looked_at = now;
  LOG("[load] %u programs, %u threads, %u of them do not say their time; this look took %u ms", programs, threads, mute, GetTickCount() - now);
  if (!ms) return;
  for (u32 i = 0; i < threads; i++) { u32 k = program_of(thread[i].owner); all += thread[i].added; if (k < programs) program[k].added += thread[i].added; }
  text[0] = 0;
  for (int n = 0; n < SHOWN_PROGRAMS; n++) {
    u32 best = 0;
    for (u32 k = 1; k < programs; k++) if (program[k].added > program[best].added) best = k;
    if (!programs || !program[best].added) break;
    o += fmt(text + o, (int)sizeof text - o, "%s %s %u", n ? "," : "", program[best].name, share(program[best].added, ms));
    program[best].added = 0;
  }
  LOG("[load] %s %u ms, in hundredths of one core (four cores are 400): all %u;%s", looks == 1 ? "since the unit started," : "in", ms, share(all, ms), text);
  text[0] = 0; o = 0;
  for (int n = 0; n < SHOWN_THREADS; n++) {
    u32 best = 0;
    for (u32 i = 1; i < threads; i++) if (thread[i].added > thread[best].added) best = i;
    if (!threads || !thread[best].added) break;
    u32 k = program_of(thread[best].owner);
    o += fmt(text + o, (int)sizeof text - o, "%s %s/%x %u (%d)", n ? "," : "", k < programs ? program[k].name : "?", thread[best].id, share(thread[best].added, ms), thread[best].priority);
    thread[best].added = 0;
  }
  LOG("[load] the busiest threads, and in brackets the priority each began with (0 is the most urgent, 255 the least):%s", text);
}
