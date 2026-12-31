/* known.c - see known.h.
 *
 * A song that is skipped looks like a short one. So the longest that was heard counts, unless another length comes twice: then the first one was wrong, as after somebody went back within a song. A song that has been heard to its end twice is
 * sure. What comes next is what came the last time that the song was heard to its end. It is only said if the song that is on is itself the one that was expected (player.c): with songs in any order that is hardly ever so */
#include "known.h"

enum { NEAR_MS = 2500, SHORTEST_MS = 60000, LONGEST_MS = 3600000 };      /* two of the same length differ by this at most; a jingle or half a day of radio is no song */
static known_all all = { KNOWN_FORM, 0, 0, { { 0, 0, 0, 0, 0, 0, 0, 0, 0, { 0 } } } };
static u32 turns_n;
static int near(u32 a, u32 b) { return a > b ? a - b <= NEAR_MS : b - a <= NEAR_MS; }
static int usable(u32 ms) { return ms >= SHORTEST_MS && ms <= LONGEST_MS; }
u32 known_key(const u16 *title, const u16 *artist)     /* FNV-1a */
{
  u32 h = 2166136261u;
  for (const u16 *t = title; *t; t++) h = (h ^ *t) * 16777619u;
  h = (h ^ 0xFFFF) * 16777619u;
  for (const u16 *t = artist; *t; t++) h = (h ^ *t) * 16777619u;
  return h ? h : 1;
}
static known_song *find_song(u32 key) { for (u32 i = 0; i < all.count; i++) if (all.is[i].key == key) return &all.is[i]; return 0; }
static known_song *place(u32 key)                      /* a new one takes the place of the one that was used longest ago */
{
  known_song *s = find_song(key);
  if (s) return s;
  if (all.count < KNOWN_MOST) s = &all.is[all.count++];
  else { s = all.is; for (u32 i = 1; i < KNOWN_MOST; i++) if (all.is[i].used < s->used) s = &all.is[i]; }
  memset(s, 0, sizeof *s);
  s->key = key;
  return s;
}
int known_ended(u32 key, u32 ms, const u16 *next_title, u32 next_key)
{
  if (!key || key == next_key || !usable(ms)) return 0;
  known_song *s = place(key);
  s->used = ++all.clock; turns_n++;
  if (!s->ms) { s->ms = ms; s->heard = 1; }
  else if (near(ms, s->ms)) { s->ms = (s->ms + ms) / 2; s->heard = 2; s->other_ms = 0; }
  else if (s->heard < 2 && ms > s->ms) { s->ms = ms; s->follows = 0; }      /* it was skipped then */
  else if (s->other_ms && near(ms, s->other_ms)) { s->ms = (ms + s->other_ms) / 2; s->heard = 2; s->other_ms = 0; s->follows = 0; }
  else { s->other_ms = ms; return 0; }                   /* skipped, most likely: what came next says nothing */
  if (s->next_key == next_key && s->follows) { s->follows = 2; return 1; }
  s->next_key = next_key; s->follows = 1;
  int n = 0;
  for (; next_title[n] && n < NEXT_ROOM - 1; n++) s->next[n] = next_title[n];
  for (; n < NEXT_ROOM; n++) s->next[n] = 0;
  return 0;
}
u32 known_length(u32 key) { const known_song *s = find_song(key); return s ? s->ms : 0; }
const u16 *known_next(u32 key) { const known_song *s = find_song(key); return s && s->follows && s->next[0] ? s->next : 0; }
int known_least(u32 key) { const known_song *s = find_song(key); return s && s->follows == 2 ? 2 : 5; }
known_all *known_table(void) { return &all; }
u32 known_changes(void) { return turns_n; }
void known_forget(void) { memset(&all, 0, sizeof all); all.form = KNOWN_FORM; turns_n++; }
int known_take(const void *file, u32 bytes)
{
  const u32 *h = file;
  if (bytes < 12 || h[0] != KNOWN_FORM || h[1] > KNOWN_MOST || bytes != 12 + h[1] * sizeof(known_song)) return 0;
  const known_song *s = (const known_song *)(h + 3);
  for (u32 i = 0; i < h[1]; i++) if (!s[i].key || !usable(s[i].ms) || s[i].heard > 2 || s[i].follows > 2 || s[i].next[NEXT_ROOM - 1]) return 0;
  memset(&all, 0, sizeof all);
  memcpy(&all, file, bytes);
  return 1;
}
