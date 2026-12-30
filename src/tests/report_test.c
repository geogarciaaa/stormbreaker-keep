/* tests/report_test.c - what the report page shows (view/report.h). tests/keep.py runs it. */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "../view/report.h"
static int checks, fails; static void check(const char *what, int ok) { checks++; if (!ok) fails++; printf("%s %s\n", ok ? "ok   " : "FAIL ", what); }
int main(void)
{
  static char all[5200]; char t[400];
  for (int i = 0; i < 500; i++) { snprintf(t, sizeof t, "[map] %d pictures came, %d shown", i, i * 2); report_take(t, "12.345 ", 0); snprintf(t, sizeof t, "[view] %d", i); report_take(t, "12.345 ", 0); }
  report_take("[car] the connection has ended", "13.001 ERROR", 1); report_all(all, sizeof all);
  check("the newest of each kind, the newest first", !strcmp(all, "!13 [car] the connection has ended\n12 [map] 499 pictures came, 998 shown\n"));
  for (int i = 0; i < 100; i++) { memset(t, 'a' + i % 26, 300); t[300] = 0; t[0] = 'A' + i / 26; report_take(t, "99999999999999.1", 1); } int n = report_all(all, sizeof all), lines = 0; for (int i = 0; i < n; i++) lines += all[i] == '\n';
  check("no more than there is room for", lines == REPORT_KINDS && n < (int)sizeof all); check("a small room", report_all(all, 400) < 400 && strlen(all) < 400);
  srand(4); for (int i = 0; i < 200000; i++) { int k = rand() % 390; for (int c = 0; c < k; c++) t[c] = (char)(1 + rand() % 255); t[k] = 0; report_take(t, i & 1 ? "" : "7", rand() & 1); } n = report_all(all, sizeof all); int odd = 0; for (int i = 0; i < n; i++) odd += all[i] != '\n' && (all[i] < 32 || all[i] > 126);
  check("anything at all", !odd); printf("%d checks, %d failed\n", checks, fails); return fails != 0;
}
