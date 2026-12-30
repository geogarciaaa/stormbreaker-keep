/* player_test.c - the song's line below the driver map (view/player.c, view/song.c) on a PC. tests/keep.py runs it. With a name behind it, it draws some of them there, for a look */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../view/player.c"
#include "../view/util.c"
static int checks, fails;
static void check(const char *what, int ok) { checks++; fails += !ok; printf("%s %s\n", ok ? "ok   " : "FAIL ", what); }
static u16 *wide(u16 *to, const char *s) { int n = 0; const u8 *p = (const u8 *)s; while (*p && n < SONG_ROOM - 1) { u32 c = *p++; if (c >= 0xE0) { c = (c & 15) << 12 | (p[0] & 63) << 6 | (p[1] & 63); p += 2; } else if (c >= 0xC0) c = (c & 31) << 6 | (*p++ & 63); to[n++] = (u16)c; } to[n] = 0; return to; }
static song one(const char *title, const char *artist, int plays) { song s; memset(&s, 0, sizeof s); wide(s.title, title); wide(s.artist, artist); s.plays = plays; return s; }
static int lit(const u32 *p, int from, int to) { int n = 0; for (int y = 4; y < PLAYER_H; y++) for (int x = from; x < to; x++) n += p[y * PLAYER_W + x] != GROUND; return n; }
static FILE *out; static int drawn_n;
static void keep(void) { const u32 *p = player_strip(); if (out && p) { for (int i = 0; i < PLAYER_W * PLAYER_H; i++) { u8 c[3] = { p[i] >> 16, p[i] >> 8, p[i] }; fwrite(c, 1, 3, out); } drawn_n++; } }

/* ---- the car's CarPlay program: a manager, a store of five songs, and texts ---- */
#undef memcpy
static int is_logged, told_name;
#include "../tests/song_car.h"

/* ---- calls: records of 28 bytes, as DiPO.exe has them ---- */
enum { LIST_AT = 0x8000, WHO_AT = 0x9000 };
static void car_call(int which, int how, int state, const char *number, const char *name)
{
  u32 e = LIST_AT + 28 * which;
  w32(e, state); w32(e + 4, 7 + which); w32(e + 8, 0); text_at(e + 12, WHO_AT + 0x400 * which, how, number); text_at(e + 20, WHO_AT + 0x400 * which + 0x200, how, name);
}
static int colour_of(void) { return player_strip() ? (int)(player_strip()[PLAYER_W * 20 + 4] & 0xFFFFFF) : 0; }
static int named(const char *t) { u16 a[SONG_ROOM]; return call.is.state && same(call.is.name, wide(a, t)); }
static void looks(u32 *t, int n, int calls_n) { for (; n; n--) { call_look(*t += 250, calls_n ? BASE + LIST_AT : 0, BASE + LIST_AT + 28 * calls_n); song_look(*t, 1); } }
static void calls(void)
{
  u32 t = 90000000; int well = 0, bare = 0, none = 0;
  for (int how = 0; how < WAYS_ALL; how++) {
    way = NOT_YET; sure = 0; memset(mem, 0, sizeof mem); looks(&t, 3, 0);
    car_call(0, how, 3, "+1 (555) 010-0142", "Anna Berg"); looks(&t, 2, 1); well += named("Anna Berg") && call.is.state == CALL_COMES && colour_of() == (CALLS & 0xFFFFFF);
    looks(&t, 1, 0); none += !player_strip(); car_call(0, how, 3, "+15550100142", ""); looks(&t, 2, 1); bare += named("+15550100142"); looks(&t, 1, 0);
  }
  check("a call rings: who it is, with each way a text may lie, and before any song", well == WAYS_ALL); check("a number without a name: the number", bare == WAYS_ALL); check("it ends: the line goes at once", none == WAYS_ALL);
  memset(mem, 0, sizeof mem); way = NOT_YET; sure = 0; player_pops(1); car_song(0, 2, "Blinding Lights", "The Weeknd", 1); looks(&t, 8, 0); check("the first song does not stand out", colour_of() == (GROUND & 0xFFFFFF));
  car_song(1, 2, "As It Was", "Harry Styles", 1); looks(&t, 2, 0); check("a new song stands out", says("As It Was", "Harry Styles") && colour_of() == (EDGE & 0xFFFFFF)); keep(); looks(&t, 14, 0); check("still after 3 seconds", colour_of() == (EDGE & 0xFFFFFF)); looks(&t, 6, 0); check("and not after 5", colour_of() == (GROUND & 0xFFFFFF)); keep();
  car_call(0, 2, 3, "+15550100142", "Anna Berg"); looks(&t, 2, 1); check("a call comes while music plays: it has the place", named("Anna Berg") && colour_of() == (CALLS & 0xFFFFFF)); keep();
  car_call(0, 2, 1, "+15550100142", "Anna Berg"); looks(&t, 2, 1); u32 from = call.since; looks(&t, 260, 1); check("it is answered: and its time", call.is.state == CALL_ON && call.since == from && t - from == 65000 && colour_of() == (GROUND & 0xFFFFFF)); keep();
  car_call(1, 2, 3, "+15550100177", "Dr. Müller"); looks(&t, 2, 2); check("a second one rings: that one", named("Dr. Müller")); car_call(1, 2, 1, "+15550100177", "Dr. Müller"); car_call(0, 2, 2, "+15550100142", "Anna Berg"); looks(&t, 2, 2); check("the first one waits: the other", named("Dr. Müller") && call.is.state == CALL_ON);
  looks(&t, 1, 0); check("over: the song is there again, and does not stand out", says("As It Was", "Harry Styles") && player_strip() && colour_of() == (GROUND & 0xFFFFFF));
  car_call(0, 2, 4, "+15550100142", "A name that is much too long for this line, and goes on and on without any end"); looks(&t, 2, 1); check("we call somebody", call.is.state == CALL_GOES_OUT); keep(); looks(&t, 1, 0);
  car_call(0, 2, 3, "", ""); looks(&t, 2, 1); check("a call without a number: a phone call, no name", call.is.state == CALL_COMES && !call.is.name[0]); keep(); looks(&t, 1, 0);
  car_call(0, 2, 6, "+15550100142", "Anna Berg"); looks(&t, 3, 1); check("one that has ended and is still in the list", !call.is.state);
  car_call(0, 2, 3, "+15550100142", "Anna Berg"); looks(&t, 1, 1); check("read once only: not yet", !call.is.state); w32(LIST_AT + 24, 0x10); looks(&t, 1, 1); looks(&t, 1, 0);
  player_on = 0; car_call(0, 2, 3, "+15550100142", "Anna Berg"); looks(&t, 3, 1); check("turned off: nothing", !call.is.state && !player_strip()); player_on = 1; looks(&t, 3, 0);
  srand(12); int odd = 0; for (int i = 0; i < 20000; i++) { for (int k = 0; k < 0x400; k++) mem[LIST_AT + k] = rand(); u32 r = rand(); call_look(t += 250, i & 1 ? BASE + LIST_AT : r * 4u, i & 1 ? BASE + LIST_AT + 28 * (rand() % 9) : r * 4u + rand() % 300); odd += call.is.state && call.is.name[0]; }
  check("a list full of anything: read without harm, and no name out of it", !odd); looks(&t, 2, 0);
  is_logged = 0; check("neither a name nor a number is in the log", !told_name);
}

int main(int argc, char **argv)
{
  static u8 file[262144]; u16 gap[SONG_ROOM]; FILE *f = fopen("view/letters.bin", "rb"); u32 n = f ? fread(file, 1, sizeof file, f) : 0;
  if (argc > 1) { out = fopen(argv[1], "wb"); fprintf(out, "P6\n%d %d\n255\n", PLAYER_W, PLAYER_H * 13); }
  song s = one("Bohemian Rhapsody", "Queen", 1);
  player_song(&s, 0); check("without letters there is nothing", !player_strip());
  check("a file that is cut off is not taken", !player_letters(file, n / 2) && !player_letters(file, 5) && !player_letters("NL01", 4)); check("the letters are there", player_letters(file, n));
  u32 t = 1000, c = player_changes(); player_song(&s, t); const u32 *p = player_strip(); check("a song that was there already: its line", p && player_changes() == c + 1 && lit(p, 40, 300) > 500); check("and no time, as nobody knows it", !lit(p, PLAYER_W - 60, PLAYER_W)); keep();
  c = player_changes(); player_song(&s, t += 500); player_song(&s, t += 500); check("nothing is drawn while nothing changes", player_changes() == c);
  s = one("Hey Jude", "The Beatles", 1); player_song(&s, t += 500); p = player_strip(); check("the next one has its time", lit(p, PLAYER_W - 60, PLAYER_W) > 60 && now_on.begun && played(t) == SONG_LATE_MS);
  c = player_changes(); for (int i = 0; i < 120; i++) player_song(&s, t += 500); check("a minute later, and a new line each second", played(t) == 60000 + SONG_LATE_MS && player_changes() - c >= 60 && player_changes() - c <= 75); keep();
  s.plays = 0; player_song(&s, t += 500); u32 at = played(t); for (int i = 0; i < 40; i++) player_song(&s, t += 500); check("paused: the time stands still", played(t) == at && !now_on.is.plays); keep();
  s.plays = 1; player_song(&s, t += 500); for (int i = 0; i < 20; i++) player_song(&s, t += 500); check("and goes on from there", played(t) == at + 10000);
  song later = one("Dreams", "", 1); player_song(&later, t += 500); later = one("Dreams", "Fleetwood Mac", 1); player_song(&later, t += 1000); check("who it is by comes later: the same song still", played(t) == 1000 + SONG_LATE_MS && now_on.begun);
  s = one("Supercalifragilisticexpialidocious (From \"Mary Poppins\") - Soundtrack Version", "Julie Andrews, Dick Van Dyke & The Pearlies", 1); player_song(&s, t += 500); keep(); u32 a = 0; for (int i = 0; i < PLAYER_W * PLAYER_H; i++) a = a * 31 + player_strip()[i];
  for (int i = 0; i < 11; i++) player_song(&s, t += 500); u32 b = 0; for (int i = 0; i < PLAYER_W * PLAYER_H; i++) b = b * 31 + player_strip()[i]; check("two long names take turns", a != b && now_on.side); keep();
  int tw = width(wide(gap, "0:08")); check("nothing runs into the time", !lit(player_strip(), PLAYER_W - 12 - tw - 13, PLAYER_W - 12 - tw - 1));
  s = one("Dákiti – Señorita Ærø", "Bad Bunny & Jhay Cortez", 1); player_song(&s, t += 500); keep(); check("letters with signs", player_readable(s.title));
  s = one("夜に駆ける", "YOASOBI", 1); player_song(&s, t += 500); keep(); check("a script that is not there: who it is by", !player_readable(s.title) && lit(player_strip(), 40, 200) > 200); s = one("夜に駆ける", "米津玄師", 1); player_song(&s, t += 500); check("neither: Music", lit(player_strip(), 40, 200) > 100);
  int bad = 0; srand(3); for (int i = 0; i < 20000; i++) { for (int k = 0; k < SONG_ROOM - 1; k++) s.title[k] = rand() % 9 ? 32 + rand() % 400 : 0, s.artist[k] = 32 + rand() % 300; s.title[SONG_ROOM - 1] = s.artist[SONG_ROOM - 1] = 0; s.plays = rand() & 1; player_song(&s, t += rand() % 9000); const u32 *q = player_strip(); if (q) for (int k = 0; k < PLAYER_W * PLAYER_H; k += 97) bad += q[k] >> 24 != 255; } check("any text: it stays inside, and nothing can be seen through", !bad);
  c = player_changes(); player_song(0, t); check("no song: the line goes", !player_strip() && player_changes() == c + 1); player_song(0, t += 500); check("once", player_changes() == c + 1);
  in_the_car();
  calls();
  if (out) { while (drawn_n < 13) { static u8 black[PLAYER_W * PLAYER_H * 3]; fwrite(black, 1, sizeof black, out); drawn_n++; } fclose(out); }
  printf("%d checks, %d failed\n", checks, fails);
  return fails != 0;
}
