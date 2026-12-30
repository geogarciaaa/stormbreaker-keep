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
#include "../tests/song_car.h"

int main(int argc, char **argv)
{
  static u8 file[262144]; u16 gap[SONG_ROOM]; FILE *f = fopen("view/letters.bin", "rb"); u32 n = f ? fread(file, 1, sizeof file, f) : 0;
  if (argc > 1) { out = fopen(argv[1], "wb"); fprintf(out, "P6\n%d %d\n255\n", PLAYER_W, PLAYER_H * 7); }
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
  if (out) { while (drawn_n < 7) { static u8 black[PLAYER_W * PLAYER_H * 3]; fwrite(black, 1, sizeof black, out); drawn_n++; } fclose(out); }
  printf("%d checks, %d failed\n", checks, fails);
  return fails != 0;
}
