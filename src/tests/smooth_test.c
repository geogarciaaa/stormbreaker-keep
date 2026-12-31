/* smooth_test.c - view/smooth.c on the PC: a map of each size becomes one as large as the driver display has, with nothing moved and nothing read outside. tests/keep.py runs it */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "../view/smooth.h"
void *ihu_alloc(size_t n) { return calloc(1, n); }
void log_line(int level, const char *f, ...) { (void)level; (void)f; }
const u8 *dim_live_last(void) { return 0; }
/* convert.c needs the processor of the car: the same in plain C */
void *(*copy_fast)(void *, const void *, size_t) = memcpy;
void mix(u8 *to, const u8 *a, const u8 *b, int share, u32 k) { (void)to; (void)a; (void)b; (void)share; (void)k; }
void larger_row(u8 *to, const u8 *a, const u8 *b, int q, int k) { for (int x = 0; x < k * 4 / 3; x++) { int i = x * 3 / 4, p = x * 3 % 4, j = i + 1 < k ? i + 1 : i; to[x] = (u8)(((a[i] * (4 - p) + a[j] * p) * (4 - q) + (b[i] * (4 - p) + b[j] * p) * q + 8) / 16); } }
#include "../view/smooth.c"
static int bad, n; static void check(const char *what, int ok) { printf("%s  size: %s\n", ok ? "ok  " : "FAIL", what); n++; bad += !ok; }
static double f(double x, double y, int k) { return 128 + 90 * sin(x * (k ? 9 : 14)) * cos(y * (k ? 7 : 11)); }      /* x, y from 0 to 1 */
int main(void)
{
  check("there is memory", smooth_open() != 0);
  for (int e = 5; e <= 9; e++) {
    int w = GAUGE_W * e / 8, h = GAUGE_H * e / 8, row = w + 32; double worst = 0;
    u8 *y = malloc((size_t)row * h), *u = malloc((size_t)row / 2 * (h / 2)), *v = malloc((size_t)row / 2 * (h / 2));
    memset(y, 255, (size_t)row * h); memset(u, 255, (size_t)row / 2 * (h / 2)); memset(v, 255, (size_t)row / 2 * (h / 2));      /* beside the picture: seen if it is read */
    for (int r = 0; r < h; r++) for (int c = 0; c < w; c++) { y[r * row + c] = (u8)lrint(f((double)c / w, (double)r / h, 0)); if (!(r & 1) && !(c & 1)) u[r / 2 * (row / 2) + c / 2] = (u8)lrint(f((double)c / w, (double)r / h, 1)), v[r / 2 * (row / 2) + c / 2] = 77; }
    soft_picture p = { y, u, v, row, row / 2, w, h, 1 }, out;
    check("it is taken", smooth_takes(w, h)); smooth_put(&p, 0, 5, &out);
    for (int r = 0; r < GAUGE_H - 2; r++) for (int c = 0; c < GAUGE_W - 2; c++) { double d = fabs(out.y[r * out.row + c] - f((double)c / GAUGE_W, (double)r / GAUGE_H, 0)); if (d > worst) worst = d; if (!(r & 1) && !(c & 1)) { d = fabs(out.u[r / 2 * out.uv_row + c / 2] - f((double)c / GAUGE_W, (double)r / GAUGE_H, 1)); if (d > worst) worst = d; if (out.v[r / 2 * out.uv_row + c / 2] != 77) worst = 999; } }
    int edge = 0; for (int r = 0; r < GAUGE_H; r++) edge |= out.y[r * out.row + GAUGE_W - 1] == 255; for (int c = 0; c < GAUGE_W; c++) edge |= out.y[(GAUGE_H - 1) * out.row + c] == 255;
    printf("      %d x %d: %.1f of 255 beside it at most\n", w, h, worst); char t[80]; snprintf(t, sizeof t, "%d eighths: each dot is where it belongs", e); check(t, worst < 3.5 && !edge && out.w == GAUGE_W && out.h == GAUGE_H); free(y); free(u); free(v);
  }
  check("other sizes are not taken", !smooth_takes(800, 480) && !smooth_takes(640, 480) && !smooth_takes(320, 192) && !smooth_takes(720, 431) && !smooth_takes(0, 0));
  printf("%d checks, %d failed\n", n, bad); return bad != 0;
}
