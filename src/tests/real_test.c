/* tests/real_test.c - pictures of our own on a map that looks like the iPhone's and has gone through a video encoder (tests/real_map.py makes both): how many a second there are, why there are none, and how far what is shown is from
 * where the map is by then, beside the iPhone's pictures alone.   real_test folder name...   Not shown: Apple's own map and encoder. */
#define main made_main
#include "made_test.c"
#undef main
static u8 *sent, *is_true; static int nsent, ntrue;
static u8 *load(const char *dir, const char *name, const char *end, int *n)
{
  char p[300]; snprintf(p, sizeof p, "%s/%s.%s", dir, name, end); FILE *f = fopen(p, "rb"); if (!f) { printf("no %s\n", p); exit(2); }
  fseek(f, 0, SEEK_END); long all = ftell(f); rewind(f); u8 *d = malloc(all); if (fread(d, 1, all, f) != (size_t)all) exit(2); fclose(f); *n = (int)(all / (BET_W * BET_H * 3)); return d;
}
static void film_real(unsigned no, int which)
{
  int k = no % FILMS; const u8 *p = sent + (long)which * BET_W * BET_H * 3; film_no[k] = no; newest = no;
  for (int y = 0; y < BET_H; y++) for (int x = 0; x < BET_W; x++, p += 3) film[k][(240 + y) * FULL_W + 48 + x] = 0xFF000000u | (u32)p[2] << 16 | (u32)p[1] << 8 | p[0];
}
static double off(unsigned t)                          /* how different the picture on show is from the true one of this moment */
{
  int w = (int)(t * 60 / 1000); if (w >= ntrue) w = ntrue - 1;
  const u8 *p = is_true + (long)w * BET_W * BET_H * 3; long d = 0, n = 0;
  for (int y = 6; y < BET_H - 6; y += 3) for (int x = 100; x < 540; x += 3) { d += abs((int)(screen[shown][y * BET_W + x] >> 8 & 255) - p[(y * BET_W + x) * 3 + 1]); n++; }
  return (double)d / (double)n;
}
static int why[8], nticks;
static result real(int quick, double *mean)
{
  u32 part[4] = { 48, 240, BET_W, BET_H }; unsigned begin = now_ms, end = begin + (unsigned)nsent * 100 / 3 - 200, from = begin + 4000, next = begin, tick = from, made = 0; int n = 0, k = 0; double all = 0; result r = { 0, 0, 0 };
  srand(9); scaler_is = 0; dim_quick = quick; has_line = 0; memset(why, 0, sizeof why); memset(&sum, 0, sizeof sum); memset(&own, 0, sizeof own); memset(&is, 0, sizeof is); memset(film_no, 0, sizeof film_no); newest = 0; flips = 0; orders = bad_orders = 0; memset(screen, 0, sizeof screen);
  second_begin(part); is.state = SECOND_RUNS; is.proven = 1; trial = 0;
  while (now_ms < end) {
    for (; now_ms >= tick; tick += 17) { all += off(tick - begin); n++; why[quick ? between_says() : 0]++; }
    if (now_ms >= next && k < nsent) { film_real((unsigned)k + 1, k); second_give((const u8 *)"", 0, (const u8 *)"", 1, k == 0, begin + (unsigned)k * 100 / 3); k++; next = begin + (unsigned)k * 100 / 3 + (unsigned)(rand() % 9); }
    if (now_ms >= from && !made) made = second_made() + 1;
    if (second_new() || second_moved()) { u32 came; if (second_draw(&came) == DRAW_DONE && now_ms >= from) r.shown++; } else now_ms++;
  }
  r.made = (int)((second_made() + 1 - made) * 1000 / (end - from)); r.shown = (int)((unsigned)r.shown * 1000 / (end - from)); *mean = all / n; nticks = n; return r;
}
int main(int argc, char **argv)
{
  for (int i = 2; i < argc; i++) {
    double with, alone; sent = load(argv[1], argv[i], "sent", &nsent); is_true = load(argv[1], argv[i], "true", &ntrue);
    result b = real(1, &with); int s = own.state, p = own.proofs, w[8]; memcpy(w, why, sizeof w); result a = real(0, &alone);
    printf("%-10s %2d a second, %2d ours (iPhone's alone %2d); off by %.2f, alone %.2f; state %d proofs %d; of 100 refreshes: moves %d still %d learns %d wide %d turns %d\n", argv[i], b.shown, b.made, a.shown, with, alone, s, p, w[BET_MOVES] * 100 / nticks, w[BET_STILL] * 100 / nticks, w[BET_LEARNS] * 100 / nticks, w[BET_WIDE] * 100 / nticks, w[BET_TURNS] * 100 / nticks);
    free(sent); free(is_true);
  }
  return 0;
}
