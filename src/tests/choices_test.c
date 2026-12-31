/* choices_test.c - view/choices.c on the PC: the owner's choices are there after the car went off at any moment of the writing. tests/keep.py runs it */
#include <stdio.h>
#include <string.h>
#include "../view/unit.h"
#ifndef GENERIC_READ
#define GENERIC_READ 0x80000000
#endif
#undef CreateFileW
#undef ReadFile
#undef WriteFile
#undef FlushFileBuffers
#undef CloseHandle
#undef DeleteFileW
#undef MoveFileW
#undef GetLastError
#undef wsprintfW
static char disk[2][64]; static u32 size[2]; static int there[2], at, left = 1000, full;      /* left: so many steps until the car goes off */
static int off(void) { return left-- <= 0; }
static HANDLE open_it(int k, u32 how) { at = k; if (how & 0x40000000) { if (off()) return INVALID_HANDLE_VALUE; there[k] = 1; size[k] = 0; } return there[k] ? (HANDLE)(intptr_t)(k + 5) : INVALID_HANDLE_VALUE; }
static int read_it(void *to, u32 n, DWORD *got) { *got = size[at] < n ? size[at] : n; memcpy(to, disk[at], *got); return 1; }
static int write_it(const void *from, u32 n, DWORD *put) { if (full) return 0; u32 k = off() ? n / 2 : n; memcpy(disk[at], from, k); size[at] = k; *put = k; return k == n; }
static int drop(int k) { if (off()) return 0; there[k] = 0; return 1; }
static int move(void) { if (off() || !there[1]) return 0; memcpy(disk[0], disk[1], 64); size[0] = size[1]; there[0] = 1; there[1] = 0; return 1; }
static int is_new(const wchar_t *p) { return p[0] == '1'; }
#define CreateFileW(p, how, ...) open_it(is_new(p), how)
#define ReadFile(h, to, n, got, o) read_it(to, n, got)
#define WriteFile(h, p, n, put, o) write_it(p, n, put)
#define FlushFileBuffers(h) 1
#define CloseHandle(h) 1
#define DeleteFileW(p) drop(is_new(p))
#define MoveFileW(a, b) move()
#define GetLastError() 0
#define wsprintfW(to, f, a, b, c) ((to)[0] = (c)[0] ? '1' : '0', (to)[1] = 0)
const wchar_t *g_data = L"";
static int is[LOOK_CHOICES]; int look_is(int w) { return is[w]; } void look_choose(int w, int v) { is[w] = v; }
void log_line(int level, const char *f, ...) { (void)level; (void)f; }
#include "../view/choices.c"
static int bad, n; static void check(const char *what, int ok) { printf("%s  choices: %s\n", ok ? "ok  " : "FAIL", what); n++; bad += !ok; }
static void all(int v) { for (int i = 0; i < ONES; i++) is[KEPT[i]] = v; }
static int are(int v) { for (int i = 0; i < ONES; i++) if (is[KEPT[i]] != v) return 0; return 1; }
int main(void)
{
  int well = 1, told = 1;
  all(1); choices_load(); check("the first start: as they are", are(1));
  check("they are saved, and it says so", choices_save() == 1); all(0); choices_load(); check("and there at the next start", are(1));
  for (int k = 0; k < 6; k++) {      /* the car goes off after k steps */
    left = 1000; all(1); choices_save(); all(2); left = k; int said = choices_save(); left = 1000; all(0); choices_load(); well &= are(1) || are(2); told &= !said || are(2);
  }
  check("the car goes off at any moment: the old ones or the new ones, never half", well); check("and it says saved only if they are", told);
  all(1); choices_save(); all(2); full = 1; check("the disk is full: it says that they are not saved", choices_save() == 0); full = 0; all(0); choices_load(); check("and the old ones are there", are(1));
  disk[0][0] = 'x'; there[1] = 0; all(0); choices_load(); check("another's file: as at the first start", are(0));
  size[0] = 9; disk[0][0] = '1'; memset(disk[0] + 1, '1', 8); all(0); choices_load(); check("a file of an earlier version is shorter: what it has", is[KEPT[0]] == 1 && is[KEPT[7]] == 1 && is[KEPT[8]] == 0);
  printf("%d checks, %d failed\n", n, bad); return bad != 0;
}
