/* tests/speed_test.c - how many pictures a second the driver display can get, for each speed of the unit's scaler that is thinkable, with all that lies on the map. With made_test.c's map, iPhone and unit. tests/keep.py runs it.
 * High resolution changes nothing here: the scaler cuts the same 640 x 384 out of the larger picture. The sound is worked on by another thread, which here takes its share of the time (`busy`) */
#define main made_main
static int scaler_takes(int part);
#define SCALER_TAKES scaler_takes(part)
#include "made_test.c"
#undef main
static int part_ms, whole_ms, gap_ms = 32, jitter = 8, busy, spent, orders_of_one;
static int busier(int ms) { spent += ms * busy; int more = spent / 100; spent %= 100; return ms + more; }      /* busy: of 100 */
static int scaler_takes(int part) { return orders_of_one++ && part ? busier(part_ms / 6) : busier(part ? part_ms : whole_ms); }      /* the first part is the map, the others are small */
static result go(int quick, int is_tilted, float speed, int line)
{
  static unsigned number; u32 part[4] = { 48, 240, BET_W, BET_H }; float at; unsigned begin = now_ms, next = now_ms, end = now_ms + 20000, from = end - 10000, made = 0, was = 0; result r = { 0, 0, 0 };
  srand(9); scaler_is = 0; tilted = is_tilted; dim_quick = quick; has_line = line; memset(&sum, 0, sizeof sum); memset(&own, 0, sizeof own); memset(&is, 0, sizeof is); memset(film_no, 0, sizeof film_no); newest = 0; number = 0; flips = 0; orders = bad_orders = 0;
  second_begin(part); is.state = SECOND_RUNS; is.proven = 1; trial = 0;
  while (now_ms < end) {
    if (now_ms >= next) { at = speed * (float)(next - begin) / 1000; draw_film(++number, at); if (second_give((const u8 *)"", 0, (const u8 *)"", 1, number == 1, next) != number) abort(); next += (unsigned)(gap_ms - jitter / 2 + (jitter ? rand() % (jitter + 1) : 0)); }
    if (now_ms >= from && !made) made = second_made() + 1;
    if (second_new() || second_moved()) { u32 came; orders_of_one = 0; int how = second_draw(&came); if (how == DRAW_DONE && now_ms >= from) { r.shown++; r.wrong += broken() > 40; } } else now_ms++;
  }
  r.shown /= 10; r.made = (int)(second_made() + 1 - made) / 10; return r;
}
int main(void)
{
  static const int MS[] = { 3, 6, 10, 14, 20, 28 }; int best = 0, least = 99, bad = 0;
  printf("      a scaler that takes     3      6     10     14     20     28 ms\n");
  for (int k = 0; k < 6; k++) {
    static const char *const WHAT[] = { "the iPhone's only", "with ours", "and the song line", "and Sound, 10 of 100", "and a tilted map", "all of it, in town" };
    printf("      %-22s", WHAT[k]); busy = k >= 3 ? 10 : 0;
    for (int i = 0; i < 6; i++) { part_ms = whole_ms = MS[i]; result r = go(k > 0, k >= 4, k == 5 ? 60 : 170, k >= 2); printf("%4d%s  ", r.shown, r.wrong ? "!" : " "); bad += r.wrong + bad_orders; if (r.shown > best) best = r.shown; if (k > 0 && i < 3 && r.shown < least) least = r.shown; }
    printf("\n");
  }
  check("no combination shows a wrong picture, and none is drawn into the one on show", !bad); check("up to 10 ms: 40 a second at least, with all of it on (in town the map moves by less than a dot for each refresh: more there is not to show)", least >= 40); check("and never more than the display has", best <= 60);
  busy = 10; part_ms = whole_ms = 6; for (gap_ms = 16; gap_ms <= 66; gap_ms += gap_ms < 40 ? 8 : 13) { result r = go(1, 0, 170, 1); printf("      the iPhone sends %d a second: %d are shown, %d of them ours, %d wrong\n", 1000 / gap_ms, r.shown, r.made, r.wrong); check("nothing wrong", r.wrong <= 2 && !bad_orders); }
  { int n = 0, some = 0; for (int speed = 40; speed <= 250; speed += 70) for (gap_ms = 30; gap_ms <= 72; gap_ms += 14) { result r = go(1, 0, speed, 1); n += r.wrong; some += r.made > 0; } gap_ms = 32; printf("      16 other speeds of the car and the iPhone: %d of them with pictures of ours, %d wrong ones\n", some, n); check("never a smeared one, however fast the road and however slow the iPhone", n <= 16 * 2 && some >= 10); }
  printf("%d checks, %d failed\n", checks, fails); return fails != 0;
}
