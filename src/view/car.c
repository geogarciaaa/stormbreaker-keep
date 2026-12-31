/* car.c - what the car says about itself, for the line on the driver display: how far the fuel goes, and how much it uses. It is only read.
 *
 * The unit has this ready for each app. Its QtVictoriaIF.dll, which Qt's part of the unit loads into every app anyway, keeps the last values in memory that all programs share, and gives a copy of them. The call, the places, the units and
 * what is no value are from Stormbreaker 0.3.1 (view/car.c there, by mazzarin), which found them in the files of an IHU 3.0 and saw them in a car. Of its page only these are here: neither the GPS receiver nor the climate is asked.
 *
 * Nothing of it is touched before the owner turns it on. A mark is on the disk while the unit is asked for the first time: if the app dies there, it asks nothing the next time. */
#include "unit.h"

#define TRIED L"car-try"
typedef struct { int light; u8 night, tire[4]; int fuel_unit, speed_unit, way_unit, fuel, speed, fuel_now, way; } values;      /* a copy of the unit's own structure */
typedef char sizes[sizeof(values) == 0x28 && __builtin_offsetof(values, fuel_unit) == 0xC ? 1 : -1];
enum { LITERS_100, KM_LITER, MPG_UK, MPG_US, FUEL_UNITS };
static const int FUEL_MOST[FUEL_UNITS] = { 1000, 1000, 2825, 2352 };      /* in tenths; what is above is no value */
enum { WAY_MOST = 3000, CAR_LOOK_MS = 1000 };
static void *self, *(*get)(void *self, values *);
static int state;                                      /* 0: not asked yet, 1: it answers, -1: it does not */
static char words_now[64];
volatile char car_says[64];

static int car_text(char *to, u32 room, const values *v)      /* 0: there is nothing that can be right */
{
  static const char *const UNIT[FUEL_UNITS] = { "L/100 km", "km/L", "mpg", "mpg" };
  int most = v->fuel_unit >= 0 && v->fuel_unit < FUEL_UNITS ? FUEL_MOST[v->fuel_unit] : 0, fuel = v->fuel > 0 && v->fuel <= most ? v->fuel : 0, way = (v->way_unit == 0 || v->way_unit == 1) && v->way > 0 && v->way <= WAY_MOST ? v->way : 0;
  const char *far = v->way_unit == 1 ? "mi" : "km";
  to[0] = 0;
  if (way && fuel) fmt(to, room, "Range %d %s    %d.%d %s", way, far, fuel / 10, fuel % 10, UNIT[v->fuel_unit]);
  else if (way) fmt(to, room, "Range %d %s", way, far);
  else if (fuel) fmt(to, room, "%d.%d %s", fuel / 10, fuel % 10, UNIT[v->fuel_unit]);
  return to[0] != 0;
}
static int begins(void)
{
  if (carplay_marked(TRIED)) { LOGE("[vehicle] an earlier run ended while it asked the unit for the car's values: not this time"); carplay_mark(TRIED, 0); return -1; }
  if (!carplay_mark(TRIED, 1)) return -1;
  box_step("the unit is asked what the car says about itself");
  HANDLE dll = dll_load("QtVictoriaIF.dll");
  void *(*instance)(void) = dll_function(dll, "?GetInstance@QVICIFCarSignal@@SAPAV1@XZ");
  void (*init)(void *) = dll_function(dll, "?Initialize@QVICIFCarSignal@@QAAXXZ");      /* does nothing if it was done before */
  get = dll_function(dll, "?GetInfo@QVICIFCarSignal@@QBA?AUQVICIF_CarSignal_Info@@XZ");
  int can = instance && init && get && (self = instance()) != 0;
  if (can) { values v; memset(&v, 0, sizeof v); init(self); get(self, &v); LOG("[vehicle] it answers: units %d %d, average %d, now %d, to empty %d", v.fuel_unit, v.way_unit, v.fuel, v.fuel_now, v.way); }
  else LOGE("[vehicle] this unit has no such values for us");
  carplay_mark(TRIED, 0);
  return can ? 1 : -1;
}
void car_tick(u32 now)                                 /* the page's thread, often */
{
  static u32 looked;
  if (!look_is(LOOK_TRIP) || state < 0) { if (car_says[0]) car_says[0] = 0; return; }
  if (looked && now - looked < CAR_LOOK_MS) return;
  looked = now | 1;
  if (!state && (state = begins()) < 0) return;
  values v;
  memset(&v, 0, sizeof v);
  get(self, &v);
  car_text(words_now, sizeof words_now, &v);
  if (memcmp(words_now, (const char *)car_says, sizeof words_now)) { car_says[0] = 0; __sync_synchronize(); memcpy((char *)car_says + 1, words_now + 1, sizeof words_now - 1); __sync_synchronize(); car_says[0] = words_now[0]; }      /* another thread reads it: it is empty while it changes */
}
