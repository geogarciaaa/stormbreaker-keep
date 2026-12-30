/* report.h - what matters of the log, for a page that somebody can take a photo of: no stick, no network. The last line of each kind about the driver map, the decoder and the song's line, and everything that went wrong. Only counting: tests/report_test.c
 * runs it on a PC. What the log keeps out is not here either: no names of songs, no places. */
#pragma once
enum { REPORT_KINDS = 24, REPORT_WIDTH = 176, REPORT_KEY = 22 };
typedef struct { char key[REPORT_KEY], text[REPORT_WIDTH]; unsigned no; } report_line;
static report_line report[REPORT_KINDS];
static unsigned report_no;
static int report_wants(const char *t, int is_error)
{
  static const char *const TAGS[] = { "[map]", "[second]", "[two]", "[made]", "[gauge]", "[song]", "[direct]" };
  if (is_error) return 1;
  for (unsigned i = 0; i < sizeof TAGS / sizeof *TAGS; i++) { const char *a = TAGS[i], *b = t; while (*a && *a == *b) a++, b++; if (!*a) return 1; }
  return 0;
}
static void report_take(const char *t, const char *when, int is_error)      /* t: the line without its time; when: that, up to a blank */
{
  char key[REPORT_KEY]; int n = 0, at = 0;
  if (!report_wants(t, is_error)) return;
  for (int i = 0; t[i] && n < REPORT_KEY - 1; i++) if (t[i] < '0' || t[i] > '9') key[n++] = t[i];      /* a line with other numbers is of the same kind */
  key[n] = 0;
  for (int i = 0; i < REPORT_KINDS; i++) {
    const char *a = key, *b = report[i].key; while (*a && *a == *b) a++, b++;
    if (*a == *b) { at = i; break; }
    if (report[i].no < report[at].no) at = i;          /* else in the place of the oldest */
  }
  report_line *l = &report[at];
  for (n = 0; key[n]; n++) l->key[n] = key[n];
  l->key[n] = 0; n = 0;
  if (is_error) l->text[n++] = '!';
  while (*when == ' ') when++;
  while (*when && *when != '.' && *when != ' ' && n < 10) l->text[n++] = *when++;
  l->text[n++] = ' ';
  for (; *t && n < REPORT_WIDTH - 1; t++) l->text[n++] = *t >= 32 && *t < 127 ? *t : '?';
  l->text[n] = 0; l->no = ++report_no;
}
static int report_all(char *to, int room)              /* the newest first */
{
  unsigned below = report_no + 1; int n = 0;
  for (;;) {
    int best = -1;
    for (int i = 0; i < REPORT_KINDS; i++) if (report[i].no && report[i].no < below && (best < 0 || report[i].no > report[best].no)) best = i;
    if (best < 0) break;
    below = report[best].no;
    const char *t = report[best].text; int long_is = 0; while (t[long_is]) long_is++;
    if (n + long_is + 2 > room) break;
    for (int i = 0; i < long_is; i++) to[n++] = t[i];
    to[n++] = '\n';
  }
  to[n] = 0;
  return n;
}
