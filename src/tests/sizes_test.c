/* tests/sizes_test.c - what an iPhone is told in each combination of High resolution, the driver map and its three ways, and when it has to connect once more: sizes() of view/carplay.c as it is there (tests/keep.py cuts it out).
 * Not shown: the iPhone, and how it is made to connect (test_unit.py, the rejoin stories). */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
typedef unsigned u32; typedef unsigned char u8; typedef unsigned short u16;
typedef struct { int width, height; } h264_sps;
enum { FULL_X = 10, FULL_Y = 56, FULL_W = 748, FULL_H = 856, HIGH_W = 940, HIGH_H = 1080, MID_W = 880, MID_H = 1008 };
enum { DIPO_ALONE = 1, DIPO_WAITS, DIPO_STARTED = 4 };
enum { TOLD_SIZE = 0x18, TOLD_FPS = 0x10, TOLD_WORDS = 4, LOOK_SMOOTH = 1, SETTINGS = 0x100, TOLD = 0x200 };
static u32 mem[0x100];
static struct { u32 settings, told, session, client; } is = { SETTINGS, TOLD, DIPO_ALONE, 0 };
static int new_size, rejoins, resize_both, between, smooth, wide, middle;
static int peek(u32 at, void *to, u32 n) { memcpy(to, (u8 *)mem + at, n); return 1; }
static int poke(u32 at, const void *from, u32 n) { memcpy((u8 *)mem + at, from, n); return 1; }
static u32 word(u32 at) { return mem[at / 4]; }
static int poke_word(u32 at, u32 v) { mem[at / 4] = v; return 1; }
static int look_is(int what) { return what == LOOK_SMOOTH && smooth; }
static int map_wide(void) { return wide; }
static int map_middle(void) { return wide && middle; }
#define box_step(...) ((void)0)
#define LOG(...) ((void)0)
#define LOGE(...) (errors++)
static int errors;
#include "sizes.inc"
static int checks, fails;
static void check(const char *what, int ok) { checks++; if (!ok) fails++; printf("%s %s\n", ok ? "ok   " : "FAIL ", what); }
static int told(int w, int fps) { return mem[(TOLD + TOLD_SIZE) / 4] == (u32)w && mem[(TOLD + TOLD_FPS) / 4] == (u32)fps && mem[(TOLD + TOLD_SIZE) / 4 + 1] == (u32)(w == 748 ? 856 : w == 880 ? 1008 : 1080); }
static void phone(int there) { is.session = there ? DIPO_STARTED : DIPO_ALONE; if (there) { stream_is.width = (int)mem[(TOLD + TOLD_SIZE) / 4]; stream_is.height = (int)mem[(TOLD + TOLD_SIZE) / 4 + 1]; } else memset(&stream_is, 0, sizeof stream_is); }

int main(void)
{
  memcpy((u8 *)mem + SETTINGS, unit_size, sizeof unit_size); memcpy((u8 *)mem + TOLD + TOLD_SIZE, unit_size, 16); mem[(TOLD + TOLD_FPS) / 4] = 60; usual_size[FPS] = 60;
  /* each combination after each other one: what the next iPhone is told is right, whatever was there before */
  int bad = 0, n = 0; static const struct { int high, wide, middle, w, fps; } C[] = { { 0, 0, 0, 748, 60 }, { 0, 1, 0, 748, 60 }, { 0, 1, 1, 748, 60 }, { 1, 0, 0, 940, 60 }, { 1, 0, 1, 940, 60 }, { 1, 1, 0, 940, 30 }, { 1, 1, 1, 880, 30 } };
  for (int a = 0; a < 7; a++) for (int b = 0; b < 7; b++) for (int k = 0; k < 2; k++) {
    int i = k ? b : a; smooth = wide = C[i].wide; middle = C[i].middle; chosen_as = C[i].high ? AS_HIGH : AS_USUAL; new_size = 1; phone(0); int r = sizes(); r = sizes(); phone(1); r = sizes();
    n++; bad += !told(C[i].w, C[i].fps) || r != 2 || stream_is.width != C[i].w || phone_as != chosen_as;
  }
  printf("      %d connections\n", n); check("the next iPhone is told what belongs to the combination, after each other one", !bad && !errors);
  check("while its picture is there the settings are the place's, for the touches", mem[SETTINGS / 4] == 748 && mem[SETTINGS / 4 + 1] == 856);
  /* the steps of High resolution with the driver map, the iPhone connected all the time */
  phone(0); smooth = wide = 1; middle = 0; chosen_as = AS_HIGH; new_size = 1; sizes(); phone(1); check("High resolution with the map: both are of the largest size", sizes() == 2 && stream_is.width == 940);
  middle = 1; new_size = 1; sizes(); check("the size in between: the next connection is told it", told(880, 30)); check("that alone does not say that the iPhone has to connect", sizes() == 2);
  (anew = 1); check("but it is said that it has to", sizes() == 1 && sizes() == 1);
  is.session = DIPO_WAITS; between = 1; sizes(); between = 0; phone(1); check("it has connected: 880, and all is well", sizes() == 2 && stream_is.width == 880 && sizes() == 2);
  wide = middle = 0; new_size = 1; sizes(); (anew = 1); check("the map by the processor: CarPlay's largest size with 60 again", told(940, 60) && sizes() == 1); phone(0); sizes(); phone(1); check("and after the cable it is right as well", sizes() == 2 && stream_is.width == 940);
  chosen_as = AS_USUAL; new_size = 1; check("High resolution off: it has to connect, by its size alone", (sizes(), sizes()) == 1 && told(748, 60)); phone(0); sizes(); phone(1); check("and that is the usual one", sizes() == 2 && stream_is.width == 748);
  /* what another version has left */
  phone(0); u32 left[4] = { 940, 1080, 134, 153 }; memcpy((u8 *)mem + TOLD + TOLD_SIZE, left, 16); new_size = 1; int e = errors; sizes(); check("a size that is not one of ours is left alone, and said", errors == e + 1 && mem[(TOLD + TOLD_SIZE) / 4 + 2] == 134);
  printf("%d checks, %d failed\n", checks, fails); return fails != 0;
}
