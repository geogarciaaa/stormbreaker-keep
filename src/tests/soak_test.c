/* tests/soak_test.c - all settings, in any order, for hundreds of hours: a driver who taps anything at any time, calls, the reversing camera, a cable that comes loose, a CarPlay program that ends, chips that refuse, an iPhone that sends no map beside High resolution.
 * With keep_test.c's stand-ins. After each quarter of an hour of that comes a quiet minute or two, and then the map has to be there. tests/keep.py runs it. SOAK=hours, SEED=number */
#define main keep_main
#include "keep_test.c"
#undef main
static u32 dice = 1; static u32 roll(u32 n) { dice ^= dice << 13; dice ^= dice >> 17; dice ^= dice << 5; return dice % n; }
static int both_fail, apart_fails, there_now;
static void phone_in(void) { tells_fps = want[MAP_TEST].map_fps; plug(); there_now = 1; if (carplay_high == HIGH_ON && (map_wide() ? both_fail : apart_fails)) sending = 0; }
static void phone_out(void) { unplug(); there_now = 0; }
static int looks_ok(void) { return (phase == ON || phase == OFF || phase == LEAVING) && map_rate >= RATE_USUAL && map_rate <= RATE_FULL && want[MAP_TEST].map_width <= HIGH_W && !(phase == ON && mode == MAP_TEST && is_wide() && want[MAP_TEST].map_fps < RATE_CHIPS); }
int main(void)
{
  const char *h = getenv("SOAK"), *s = getenv("SEED"); int hours = h ? atoi(h) : 300, quarters = 0, back = 0, high_on = 0, taps = 0, bad = 0, lost = 0; dice = s ? (u32)atoi(s) : 20261230;
  static const int RATES[] = { 15, 20, 25, 30, 60 };
  app(1, 0, 0); map_choose_rate(RATE_FULL); keeps_rate = 1; run(400); phone_in();
  for (int q = 0; q < hours * 4; q++) {
    if (q % 8 == 0) { both_fail = roll(3) == 0; apart_fails = both_fail && roll(3) == 0; map_choose_rate(RATE_FULL); map_turn(0); run(5000); phone_out(); map_turn(1); run(1000); phone_in(); }      /* another car */
    for (int n = 0; n < 40; n++) {
      taps++;
      switch (roll(16)) {
        case 0: map_choose_rate(RATES[roll(5)]); break;
        case 1: if (carplay_high != HIGH_ON) carplay_high = HIGH_ON; else carplay_high = HIGH_OFF; break;
        case 2: look_choose(LOOK_PLAYER, !player_is); break;
        case 3: map_large(!large); break;
        case 4: { static const char *const U[] = { "maps:/car/instrumentcluster?showETA=yes", "maps:/car/instrumentcluster/map?showETA=yes", "maps:/car/instrumentcluster/instructioncard?showETA=no", "maps:/car/instrumentcluster?showETA=yes&maneuverLayout=leftAligned&showCompass=yes" }; url_is = U[roll(4)]; url_changes++; break; }
        case 5: night_is = (int)roll(3); break;
        case 6: phone_out(); break;
        case 7: if (!there_now) phone_in(); break;
        case 8: the_car.covered = 1; gauge_hidden = 1; run(roll(9000)); the_car.covered = 0; gauge_hidden = 0; break;      /* the camera, or a call */
        case 9: map_turn(0); run(roll(3000)); map_turn(1); break;
        case 10: chips_refused = 1; run(roll(4000)); chips_refused = 0; break;
        case 11: fail_with = GAUGE_NO_DISPLAY; run(roll(4000)); fail_with = 0; break;
        case 12: decoder_bad = 1; run(roll(4000)); decoder_bad = 0; break;
        case 13: map_zoom((int)roll(2)); break;
        case 14: { rate_look l = { .came = 300, .shown = roll(300), .passed = roll(200), .late = roll(90), .ms = RATE_LOOK_MS }; map_load(&l); break; }
        case 15: if (!roll(6)) { resize_gone(); phone_out(); } break;
      }
      run(roll(4) ? roll(3000) : roll(40000));
      if (!looks_ok()) { if (!bad++) printf("      quarter %d, tap %d: phase %d, begun %d, ended %d, %u x %u at %u, speed %d\n", q, n, phase, begins, ends, want[MAP_TEST].map_width, want[MAP_TEST].map_height, want[MAP_TEST].map_fps, map_rate); }
    }
    /* quiet: the iPhone is connected. If it is to connect anew, the driver does that, three times at most */
    fail_with = decoder_bad = chips_refused = 0; the_car.covered = gauge_hidden = 0; if (wanted != MAP_TEST) map_turn(1); run(8000); quarters++;
    int is = 0;
    for (int i = 0; i < 4 && !is; i++) { phone_out(); run(3000); phone_in(); run(3000); for (int k = 0; k < 30 && !(is = map_state == MAP_SHOWS); k++) run(3000); if (wanted != MAP_TEST) map_turn(1); }
    if (is) { int n = begins; run(60000); is = map_state == MAP_SHOWS && begins == n; }
    back += is; if (!is && !lost++) printf("      quarter %d: no map: state %d, phase %d, high %d, %u wide, both_fail %d, apart_fails %d, keeps %d, waits %d\n", q, map_state, phase, carplay_high, want[MAP_TEST].map_width, both_fail, apart_fails, map_keeps, keeps.waits);
    high_on += is && carplay_high == HIGH_ON;
  }
  printf("      %d hours, %d taps and mishaps, the map began %d times; after %d of %d quarters it was there, %d of them with High resolution\n", hours, taps, begins, back, quarters, high_on);
  check("never in a state that does not exist", !bad); check("the map is there again each time", back == quarters); check("with High resolution, too", high_on > quarters / 8);
  printf("%d checks, %d failed\n", checks, fails); return fails != 0;
}
