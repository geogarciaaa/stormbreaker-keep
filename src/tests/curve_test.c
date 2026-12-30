/* tests/curve_test.c - curves: the map turns around the car as well as it moves. How many pictures a second are shown, and how far they are from where the map is by then, beside the iPhone's pictures alone. With made_test.c's map, iPhone and
 * unit. tests/keep.py runs it. Not shown: a real map, which has more on it, and names that turn with it. */
#define main made_main
#include "made_test.c"
#undef main
static float off_all; static int off_n;
static void how_far(float at, float head)              /* of 1000 dots so many have another colour than the map at this moment */
{
  float was = heading; heading = head; int n = 0, all = 0;
  for (int y = 90; y < BET_H - 8; y += 5) for (int x = 100; x < 540; x += 5) { all++; n += screen[shown][y * BET_W + x] != colour(x, y, at); }
  heading = was; off_all += 1000.f * (float)n / (float)all; off_n++;
}
static int why[8], gap_ms = 32;
static result curve(int quick, int is_tilted, float speed, float degrees, int swing)      /* swing: the curve goes one way and the other, every so many seconds */
{
  static unsigned number; u32 part[4] = { 48, 240, BET_W, BET_H }; unsigned begin = now_ms, next = now_ms, end = now_ms + 18000, from = end - 10000, made = 0; result r = { 0, 0, 0 };
#define HEAD(t) (swing ? degrees * 0.0174533f * (float)swing / 6.2832f * sinf(6.2832f * (float)((t) - begin) / 1000 / (float)swing) : degrees * 0.0174533f * (float)((t) - begin) / 1000)
  srand(9); scaler_is = 0; tilted = is_tilted; dim_quick = quick; has_line = 0; off_all = 0; off_n = 0; memset(why, 0, sizeof why); memset(&sum, 0, sizeof sum); memset(&own, 0, sizeof own); memset(&is, 0, sizeof is); memset(film_no, 0, sizeof film_no); newest = 0; number = 0; flips = 0; orders = bad_orders = 0;
  second_begin(part); is.state = SECOND_RUNS; is.proven = 1; trial = 0;
  unsigned tick = from;
  while (now_ms < end) {
    for (; now_ms >= tick; tick += 17) how_far(speed * (float)(tick - begin) / 1000, HEAD(tick));      /* what the eye gets, at each refresh of the display */
    if (now_ms >= next) { heading = HEAD(next); draw_film(++number, speed * (float)(next - begin) / 1000); second_give((const u8 *)"", 0, (const u8 *)"", 1, number == 1, next); next += (unsigned)(gap_ms - 4 + rand() % 9); }
    if (now_ms >= from && !made) made = second_made() + 1;
    if (second_new() || second_moved()) { u32 came; if (second_draw(&came) == DRAW_DONE && now_ms >= from) { r.shown++; r.wrong += broken() > 40; why[between_says()]++; } } else now_ms++;
  }
  heading = 0; r.shown /= 10; r.made = (int)(second_made() + 1 - made) / 10; return r;
}
int main(int argc, char **argv)
{
  if (argc > 1) {                                      /* all of them, which takes minutes: curve_test 0 115 for a flat map with 115 dots a second, 1 for a tilted one */
    static const float D[] = { 0, 2, 5, 8, 12, 20, 35 };
    for (int t = argc > 1 ? atoi(argv[1]) : 0; t < (argc > 1 ? atoi(argv[1]) + 1 : 2); t++) for (int s = argc > 2 ? atoi(argv[2]) : 60; s <= (argc > 2 ? atoi(argv[2]) : 170); s += 55) for (int d = 0; d < 7; d++) for (int swing = 0; swing <= (d ? 8 : 0); swing += 8) {
      result a = curve(0, t, (float)s, D[d], swing); float off = off_all / (float)off_n; result b = curve(1, t, (float)s, D[d], swing);
      printf("      %s, %3d dots a second, %2.0f degrees%s: %d a second, %d ours, %d wrong; off by %3.0f of 1000, the iPhone's alone %d a second and %3.0f; moves %d still %d learns %d wide %d turns %d\n", t ? "tilted" : "flat  ", s, D[d], swing ? " to and fro" : "          ", b.shown, b.made, b.wrong, off_all / (float)off_n, a.shown, off, why[0], why[1], why[2], why[3], why[4]);
    }
    return 0;
  }
  static const struct { int tilt; float speed, degrees; int swing, least; } C[] = { { 0, 170, 0, 0, 55 }, { 0, 170, 8, 8, 55 }, { 0, 115, 12, 8, 52 }, { 0, 115, 20, 0, 48 }, { 1, 115, 5, 8, 50 }, { 1, 115, 20, 0, 40 } };
  for (int k = 0; k < 6; k++) {
    result b = curve(1, C[k].tilt, C[k].speed, C[k].degrees, C[k].swing); float off = off_all / (float)off_n; result a = curve(0, C[k].tilt, C[k].speed, C[k].degrees, C[k].swing); float alone = off_all / (float)off_n;
    printf("      %s, %.0f dots and %.0f degrees a second: %d shown, off by %.0f of 1000; the iPhone's alone %d and %.0f\n", C[k].tilt ? "tilted" : "flat", C[k].speed, C[k].degrees, b.shown, off, a.shown, alone);
    check("a curve: enough of them, none wrong, and nearer to where the map is than without ours", b.shown >= C[k].least && b.wrong <= 2 && !bad_orders && off < alone);
  }
  printf("%d checks, %d failed\n", checks, fails); return fails != 0;
}
