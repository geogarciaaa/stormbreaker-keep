/* box.c - what the app did last, for after a restart of the unit.
 *
 * log.c hands its lines to a thread, and one run (0.1.4) lost the last ones that way: the unit restarted, and not even the tap on the button was
 * on the disk. Here the thread that is about to do something writes that down itself and goes on only when the disk has it. data\box.log always
 * has the same size and every record a sector of its own, so a record needs neither a longer file nor a new entry in the folder, and one that is
 * cut off harms no other. The next start tells in the usual log how the last run ended. */
#include "unit.h"

enum { RECORD = 512, BEATS = 2, STEPS = 62, RECORDS = BEATS + STEPS };         /* the beats take turns, so that one of them is always whole */
enum { BEAT_MS = 500, BEAT_IDLE_MS = 10000, BUSY_MS = 120000 };                /* often for two minutes after a step, then seldom */
enum { SLOW_MS = 250, TOLD_STEPS = 24, BEAT_PRIORITY = 240 };                  /* more urgent than our decoder's threads (246) */
#define BEGINS "run begins"
#define ENDS "run ends"

volatile u32 box_seen[SEEN_ALL];
static HANDLE steps = INVALID_HANDLE_VALUE, beats = INVALID_HANDLE_VALUE, busy;
static lock lk;
static u32 step_at;                                    /* the next step's record */
static volatile u32 number, last_step;
static volatile int over;

/* "00000042  1748.749 text", blanks, the end of the line */
static int put(HANDLE h, u32 record, const char *text)
{
  char t[RECORD];
  DWORD done = 0;
  u32 now = GetTickCount();
  int n = fmt(t, sizeof t - 2, "%08u %5d.%03d %s", __sync_add_and_fetch(&number, 1), now / 1000, now % 1000, text);
  for (; n < RECORD - 2; n++) t[n] = ' ';
  t[RECORD - 2] = '\r'; t[RECORD - 1] = '\n';
  return SetFilePointer(h, (LONG)(record * RECORD), 0, FILE_BEGIN) == record * RECORD && WriteFile(h, t, RECORD, &done, 0) && done == RECORD && FlushFileBuffers(h);
}

static int put_step(const char *text)
{
  if (steps == INVALID_HANDLE_VALUE) return 0;
  u32 t = GetTickCount();
  lock_in(&lk);
  int ok = put(steps, BEATS + step_at, text);
  step_at = (step_at + 1) % STEPS;
  lock_out(&lk);
  last_step = GetTickCount();
  if (last_step - t > SLOW_MS) LOGE("[box] the disk took %u ms for this step", last_step - t);
  if (busy) SetEvent(busy);
  return ok;
}

void box_step(const char *f, ...)
{
  static int told;
  char t[RECORD];
  va_list ap;
  va_start(ap, f);
  fmt_v(t, sizeof t, f, ap);
  va_end(ap);
  LOG("[step] %s", t);
  if (put_step(t)) return;
  if (!told++) LOGE("[box] a step cannot be written, error %u: the log has to do", GetLastError());
  log_sync();
}

/* ---- the last run ---- */
static u32 digits(const char *p, int n) { u32 v = 0; for (int i = 0; i < n; i++) { if (p[i] < '0' || p[i] > '9') return 0; v = v * 10 + (u32)(p[i] - '0'); } return v; }
static u32 number_at(const char *all, u32 i) { const char *p = all + i * RECORD; return p[8] == ' ' && p[RECORD - 1] == '\n' ? digits(p, 8) : 0; }
static const char *text_at(const char *all, u32 i)     /* without the number and the blanks */
{
  static char t[RECORD];
  int n = RECORD - 2;
  memcpy(t, all + i * RECORD, RECORD);
  while (n > 9 && t[n - 1] == ' ') n--;
  t[n] = 0;
  return t + 9;
}
static int says(const char *text, const char *what)    /* "  1748.749 run begins..." */
{
  while (*text == ' ') text++;
  while (*text && *text != ' ') text++;
  if (*text) text++;
  while (*what && *text == *what) text++, what++;
  return !*what;
}
static u32 seconds(const char *text) { u32 v = 0; while (*text == ' ') text++; for (; *text >= '0' && *text <= '9'; text++) v = v * 10 + (u32)(*text - '0'); return v; }

static void tell(const char *all)
{
  u32 first = 0, newest = 0, at = 0, beat = 0, beat_at = 0;
  int ended = 0;
  for (u32 i = BEATS; i < RECORDS; i++) {
    u32 n = number_at(all, i);
    if (n > newest) { newest = n; at = i; }
    if (n > first && says(text_at(all, i), BEGINS)) first = n;
  }
  for (u32 i = 0; i < BEATS; i++) { u32 n = number_at(all, i); if (n > beat) { beat = n; beat_at = i; } }
  number = newest > beat ? newest : beat;
  if (!newest) return;
  step_at = (at - BEATS + 1) % STEPS;
  ended = says(text_at(all, at), ENDS);
  if (ended) { LOG("[box] the last run ended properly"); return; }
  u32 last = seconds(text_at(all, at)), now = GetTickCount() / 1000;
  if (beat > newest && seconds(text_at(all, beat_at)) > last) last = seconds(text_at(all, beat_at));
  LOGE("[box] the last run did NOT end properly, and the unit %s since. Its last steps:", now < last ? "has restarted" : "has perhaps not restarted");
  for (u32 k = TOLD_STEPS; k; k--) {
    u32 i = BEATS + (at - BEATS + STEPS + 1 - k) % STEPS, n = number_at(all, i);
    if (n && n >= first) LOG("[box]   %s", text_at(all, i));
  }
  if (beat > first) LOG("[box] its last sign of life: %s", text_at(all, beat_at));
}

static HANDLE open_box(void)
{
  wchar_t w[320];
  wsprintfW(w, L"%sbox.log", g_data);
  return CreateFileW(w, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, 0, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL | WRITE_AT_ONCE, 0);
}

void box_start(void)
{
  static char all[RECORDS * RECORD];
  DWORD got = 0, done = 0;
  lock_init(&lk);
  HANDLE h = open_box();
  if (h == INVALID_HANDLE_VALUE) { LOGE("[box] data\\box.log cannot be opened, error %u", GetLastError()); return; }
  if (!ReadFile(h, all, sizeof all, &got, 0)) got = 0;
  if (got < sizeof all) {                              /* the first run, or a file that is cut off: its full size, once */
    for (u32 i = got; i < sizeof all; i++) all[i] = i % RECORD == RECORD - 2 ? '\r' : i % RECORD == RECORD - 1 ? '\n' : ' ';
    if (SetFilePointer(h, (LONG)got, 0, FILE_BEGIN) != got || !WriteFile(h, all + got, sizeof all - got, &done, 0) || done != sizeof all - got || !FlushFileBuffers(h)) {
      LOGE("[box] data\\box.log cannot be written, error %u", GetLastError());
      CloseHandle(h);
      return;
    }
  }
  tell(all);
  steps = h;
  box_step(BEGINS ": Stormbreaker " APP_VERSION);
}

/* ---- a sign of life, with how long ago each of the threads that matter went round ---- */
static DWORD beat_thread(void *unused)
{
  (void)unused;
  touch_stack(2);
  for (u32 i = 0; !over; i++) {
    char t[RECORD];
    int ago[SEEN_ALL];
    u32 now = GetTickCount();
    for (int k = 0; k < SEEN_ALL; k++) ago[k] = box_seen[k] ? (int)(now - box_seen[k]) : -1;
    fmt(t, sizeof t, "alive; ms since the window went round %d, CarPlay's thread %d, the decoder's %d, the graph's %d; live %d, opening %d, %u pictures", ago[SEEN_VIEW], ago[SEEN_CAR], ago[SEEN_DECODER], ago[SEEN_GRAPH],
        carplay_live, video_opening, video_pictures);
    if (!put(beats, i % BEATS, t)) { LOGE("[box] no sign of life can be written, error %u", GetLastError()); return 0; }
    now = GetTickCount() - now;
    if (now > SLOW_MS) LOGE("[box] the disk took %u ms for a sign of life", now);
    WaitForSingleObject(busy, GetTickCount() - last_step < BUSY_MS ? BEAT_MS : BEAT_IDLE_MS);
  }
  return 0;
}
void box_run(void)
{
  if (steps == INVALID_HANDLE_VALUE || (beats = open_box()) == INVALID_HANDLE_VALUE) return;       /* one of its own: a step never waits for it */
  busy = CreateEventW(0, 0, 0, 0);
  if (busy) thread_start("beat", beat_thread, 0, 64 * 1024, BEAT_PRIORITY);
}
void box_end(void) { over = 1; box_step(ENDS); }
