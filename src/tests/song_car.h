/* song_car.h - for player_test.c: DiPO.exe's memory as view/song.c expects it, with each of the ways in which a text may begin */
#include <ihu/ihu.h>
static u8 mem[65536]; enum { BASE = 0x300000, GLOBAL = 0, MANAGER = 0x100, STORE_AT = 0x400, TEXTS = 0x1000 };
int carplay_read(u32 at, void *to, u32 n) { if (at < BASE || at + n > BASE + sizeof mem) return 0; memmove(to, mem + at - BASE, n); return 1; }
u32 carplay_manager(void) { return BASE + GLOBAL; }
static int player_on = 1; int look_is(int what) { return player_on; }
const wchar_t *g_data = L""; wchar_t g_base[260];
#undef ReadFile
#undef CreateFileW
#undef CloseHandle
#undef wsprintfW
static int read_letters_file(void *to, unsigned n, DWORD *got) { FILE *f = fopen("view/letters.bin", "rb"); *got = fread(to, 1, n, f); fclose(f); return 1; }
#define CreateFileW(...) ((HANDLE)(intptr_t)5)
#define ReadFile(h, to, n, got, o) read_letters_file(to, n, got)
#define CloseHandle(h) 1
#define wsprintfW(...) 0
void *ihu_alloc(size_t n) { return calloc(1, n); }
#include <stdarg.h>
void log_line(int level, const char *f, ...) { char t[600]; va_list a; va_start(a, f); vsnprintf(t, sizeof t, f, a); va_end(a); told_name += strstr(t, "555") || strstr(t, "Anna") || strstr(t, "Weeknd"); (void)is_logged; }
#include "../view/song.c"
static void w32(u32 at, u32 v) { memmove(mem + at, &v, 4); }
static void text_at(u32 field, u32 room, int how, const char *t)      /* a text of eight bytes at `field`, whose letters are at `room` */
{
  u16 w[SONG_ROOM]; wide(w, t); u32 n = 0; while (w[n]) n++;
  memset(mem + room, 0, 512); w32(field, BASE + 0xF000); w32(field + 4, BASE + room);
  u32 at = room;
  if (how < FAR) { for (int i = 0; i < how; i++) w32(room + 4 * i, i == 0 ? 1 : n); at = room + 4 * how; }      /* how often it is used, how long it is */
  else { for (int i = 0; i < 3; i++) w32(room + 4 * i, 3 + i); w32(room + 4 * (how - FAR), BASE + room + 0x40); at = room + 0x40; }
  memmove(mem + at, w, 2 * n + 2);
}
static void car_song(int which, int how, const char *title, const char *artist, int plays)
{
  u32 e = STORE_AT + ENTRIES + EACH * which;
  w32(GLOBAL, BASE + MANAGER); w32(MANAGER, BASE + STORE_AT); w32(MANAGER + WHICH, which); w32(MANAGER + PLAYS, plays); mem[MANAGER + FROM_PHONE] = 1;
  w32(e + KIND, 1); text_at(e + TITLE, TEXTS + 0x400 * which, how, title); text_at(e + ARTIST, TEXTS + 0x400 * which + 0x200, how, artist);
}
static int says(const char *title, const char *artist) { u16 a[SONG_ROOM], b[SONG_ROOM]; return player_strip() && same(now_on.is.title, wide(a, title)) && same(now_on.is.artist, wide(b, artist)); }
static void in_the_car(void)
{
  u32 t = 5000000; int well = 0, goes = 0;
  for (int how = 0; how < WAYS_ALL; how++) {
    way = NOT_YET; sure = 0; memset(mem, 0, sizeof mem); song_look(t += 500, 1);
    car_song(0, how, "Blinding Lights", "The Weeknd", 1); for (int i = 0; i < 4; i++) song_look(t += 500, 1);
    well += says("Blinding Lights", "The Weeknd"); car_song(1, how, "As It Was", "Harry Styles", 1); song_look(t += 500, 1); song_look(t += 500, 1); goes += says("As It Was", "Harry Styles") && now_on.begun;
  }
  check("in the car: each way in which a name may begin is found out", well == WAYS_ALL); check("and the next song is read by it", goes == WAYS_ALL);
  w32(MANAGER + PLAYS, 2); song_look(t += 500, 1); check("paused", !now_on.is.plays && player_strip()); mem[MANAGER + FROM_PHONE] = 0; song_look(t += 500, 1); for (int i = 0; i < 20; i++) song_look(t += 500, 1); check("the radio plays: no line", !player_strip()); mem[MANAGER + FROM_PHONE] = 1; song_look(t += 500, 1); check("and back", player_strip() != 0);
  { u32 e = STORE_AT + ENTRIES + EACH * 1, ms; w32(MANAGER + PLAYS, 1); song_look(t += 500, 1); ms = played(t); w32(e + KIND, 0); mem[MANAGER + FROM_PHONE] = 0; memset(mem + TEXTS + 0x400, 0, 0x400);
    int there = 1; for (int i = 0; i < 400; i++) { song_look(t += 500, 1); there &= says("As It Was", "Harry Styles"); } check("the car empties the song's place while it plays: the line stays, and its time goes on", there && played(t) == ms + 200000);
    w32(MANAGER + PLAYS, 4); song_look(t += 500, 1); check("it is wound: still there, and no pause", player_strip() && now_on.is.plays);
    car_song(2, way, "Next One", "Somebody", 1); song_look(t += 500, 1); song_look(t += 500, 1); check("the next song takes its place", says("Next One", "Somebody") && now_on.begun);
    w32(STORE_AT + ENTRIES + EACH * 2 + KIND, 0); w32(MANAGER + PLAYS, 0); song_look(t += 500, 1); check("it is stopped: a little longer", player_strip() != 0); for (int i = 0; i < 20; i++) song_look(t += 500, 1); check("and then no line", !player_strip());
    car_song(3, way, "As It Was", "Harry Styles", 1); song_look(t += 500, 1); song_look(t += 500, 1); check("until there is one again", says("As It Was", "Harry Styles")); }
  { /* forty hours of songs: the five places again and again, names that are caught half written, places that are emptied, and texts that lie another way when they are written over */
    static const char *const T[] = { "Halo", "Blinding Lights", "As It Was", "One", "Hello", "Good 4 U", "Somebody That I Used To Know", "Levitating", "Stay", "Heat Waves", "Creepin'" }, *const A[] = { "Beyonce", "The Weeknd", "Harry Styles", "U2", "Adele", "Olivia Rodrigo", "Gotye", "Dua Lipa", "The Kid LAROI", "Glass Animals", "Metro Boomin" };
    int wrong = 0, late = 0, off = 0, which = 3, how = way; srand(21);
    for (int n = 0; n < 700; n++) {
      int k = n % 11, secs = 150 + rand() % 90, use = n > 5 && rand() % 3 == 0 ? rand() % FAR : how; which = (which + 1) % 5; const char *was = T[(n + 10) % 11], *was_by = A[(n + 10) % 11];
      car_song(which, use, was, A[k], 1); song_look(t += 250, 1); if (n) wrong += !says(was, was_by);      /* caught between the two */
      u32 e = STORE_AT + ENTRIES + EACH * which; w32(e + KIND, 0); song_look(t += 250, 1); if (n) wrong += !says(was, was_by); car_song(which, use, T[k], A[k], 1);
      u32 from = t; for (int i = 0; i < secs * 4; i++) { song_look(t += 250, 1); if (i > 1) late += !says(T[k], A[k]); if (i == secs * 2 && rand() % 4 == 0) { w32(e + KIND, 0); memset(mem + TEXTS + 0x400 * which, 0, 0x400); } }
      int d = (int)(played(t) - (t - from)) - SONG_LATE_MS; off += d < -1500 || d > 1500;
    }
    printf("      700 songs: %d times a wrong name, %d times not the right one, %d times a wrong time\n", wrong, late, off); check("700 songs one after the other: always the right name and time", !wrong && !late && !off); }
  song_look(t += 500, 0); check("the iPhone is gone: no line", !player_strip()); song_look(t += 500, 1); player_on = 0; song_look(t += 500, 1); check("turned off: no line", !player_strip()); player_on = 1;
  srand(9); int odd = 0; for (int i = 0; i < 3000; i++) { way = NOT_YET; sure = 0; for (u32 k = 0; k < sizeof mem; k++) mem[k] = rand(); if (i & 1) { w32(GLOBAL, BASE + MANAGER); w32(MANAGER, BASE + STORE_AT); w32(MANAGER + WHICH, rand() % 6); mem[MANAGER + FROM_PHONE] = 1; w32(STORE_AT + ENTRIES + KIND + EACH * (rand() % 5), 1); } for (int k = 0; k < 3; k++) song_look(t += 500, 1); odd += player_strip() != 0; }
  check("memory full of anything: it is read without harm, and nothing is shown of it", odd < 30); printf("      %d of 3000\n", odd);
}
