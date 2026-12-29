/* install30.c - see install30.h. Nothing is written before the library in the car is found to be, word for word, the one that all offsets are for. */
#include "install30.h"
#include "known30.h"                                   /* made by known30.py from the library itself: KNOWN[] = { place, words }, KNOWN_SUM */

enum { CLIENT_AT = 0x5A0D4, CLIENT_SETTINGS = 0x34, SETTINGS_SIZE = 0x60, SERVER_INFO = 0x1C, SERVER_SESSION = 0x24, OWN_INFO = 0x3C8E0, OWN_SESSION = 0x3F704, LDR_IP = (int)0xE59FC000, LDR_PC = (int)0xE59FF000, PAGE = 4096, PIECE = 64 };
enum { SUM_START = (int)0x811C9DC5, SUM_BY = 0x01000193 };     /* FNV-1a, a word at a time */
#define AT(there, what) ((there) + (u32)__builtin_offsetof(inside, what))
static const char TEXTS[WORDS][TEXT] __attribute__((aligned(4))) = { "viewAreas", "initialViewArea", "originXPixels", "originYPixels", "safeArea", "adjacentViewAreas", "viewAreaTransitionControl", "initialURL", "extendedFeatures",
  "enabledFeatures", "altScreen", "updateViewArea", "viewAreaIndex", "animationDurationMillis", "showUI", "drawUIOutsideSafeArea", "requestViewArea", "viewArea", "changeMapZoomLevel", "zoomDirection", "stopUI",
  "viewAreaStatusBarEdge", "oemIcons", "imageData", "prerendered", "Nordlys" };
static const char MAP_ID[] = "b8000000-3030-4d41-8000-0000000000b8", MAP_URL[] = "maps:/car/instrumentcluster?showETA=yes&maneuverLayout=topAligned";      /* the map with the next turn above it */

/* The car's own description of its screen, with two fingers instead of one. The iPhone keeps them apart by their numbers (as DiPlay and LIVI tell it; without the number it takes both for the same one: mib2q-carplay-rgi) */
#define ONE_FINGER 0x05, 0x0D, 0x09, 0x22, 0xA1, 0x02,      /* a finger: */ \
  0x09, 0x38, 0x15, 0x00, 0x25, FINGERS - 1, 0x75, 0x08, 0x95, 0x01, 0x81, 0x02,      /* its number, a byte */ \
  0x09, 0x33, 0x15, 0x00, 0x25, 0x01, 0x75, 0x01, 0x95, 0x01, 0x81, 0x02, 0x75, 0x07, 0x95, 0x01, 0x81, 0x01,      /* whether it touches, a bit, and seven that say nothing */ \
  0x05, 0x01, 0x09, 0x30, 0x15, 0x00, 0x26, 0xFF, 0x7F, 0x75, 0x10, 0x95, 0x01, 0x81, 0x02, 0x09, 0x31, 0x81, 0x02, 0xC0      /* x and y, 0 to 32767 */
static const u8 SCREEN[SCREEN_BYTES] = { 0x05, 0x0D, 0x09, 0x04, 0xA1, 0x01, ONE_FINGER, ONE_FINGER, 0xC0 };
_Static_assert(sizeof (const u8[]){ 0x05, 0x0D, 0x09, 0x04, 0xA1, 0x01, ONE_FINGER, ONE_FINGER, 0xC0 } == SCREEN_BYTES, "SCREEN_BYTES");

static void copy(void *to, const void *from, u32 n) { for (u32 i = 0; i < n; i++) ((volatile u8 *)to)[i] = ((const u8 *)from)[i]; }

static u32 sum_of(u32 sum, const u32 *w, u32 n) { for (u32 i = 0; i < n; i++) sum = (sum ^ w[i]) * SUM_BY; return sum; }
static int known(const outside *o, u32 lib)            /* 1, 0: another library, -1: it cannot be read */
{
  u32 sum = (u32)SUM_START, w[PIECE];
  for (u32 i = 0; i < sizeof KNOWN / sizeof *KNOWN; i++)
    for (u32 at = KNOWN[i].at, left = KNOWN[i].words; left;) {
      u32 n = left < PIECE ? left : PIECE;
      if (!o->peek(lib + at, w, n * 4)) return -1;
      sum = sum_of(sum, w, n); at += n * 4; left -= n;
    }
  return sum == KNOWN_SUM;
}
static u32 code_at(void) { return (u32)inside_begin & ~1u; }
static u32 code_bytes(void) { return ((u32)inside_end & ~1u) - code_at(); }
static u32 own_build(void) { return sum_of(sum_of((u32)SUM_START ^ sizeof(inside), (const u32 *)code_at(), code_bytes() / 4), (const u32 *)TEXTS, sizeof TEXTS / 4); }      /* of the code that this app brings, and its words: the name under the icon tells two apps with the same code apart */
static int fits(const u32 *r, u32 w, u32 h) { return r[2] && r[3] && r[0] < w && r[1] < h && r[2] <= w - r[0] && r[3] <= h - r[1]; }
static int good(const outside *o, u32 client, const wishes *w)      /* 1, 0: something does not fit, -1: it cannot be read */
{
  u32 settings = 0, size[2] = { 0 };
  if (w->map_on && !(w->map_wide_mm && w->map_high_mm && w->map_fps && fits(w->map_area, w->map_width, w->map_height) && fits(w->map_safe, w->map_width, w->map_height))) return 0;
  if (!w->resize_on) return 1;
  if (!o->peek(client + CLIENT_SETTINGS, &settings, 4) || !o->peek(settings + SETTINGS_SIZE, size, sizeof size)) return -1;
  return fits(w->small, size[0], size[1]);
}
static int attach(const outside *o, u32 lib, u32 server, u32 there)
{
  u32 info = 0, session = 0, my_info = AT(there, thunk[HOOK_INFO]), my_session = AT(there, thunk[HOOK_SESSION]);
  if (!o->peek(server + SERVER_INFO, &info, 4) || !o->peek(server + SERVER_SESSION, &session, 4)) return IN_NO_ACCESS;
  if (info == my_info && session == my_session) return IN_PLACE;
  if (!info || !session) return IN_NOT_YET;            /* the car is still setting it up */
  if ((info != lib + OWN_INFO && info != my_info) || (session != lib + OWN_SESSION && session != my_session)) return IN_SOMEONE_ELSE;
  return o->poke(server + SERVER_SESSION, &my_session, 4) && o->poke(server + SERVER_INFO, &my_info, 4) ? IN_PLACE : IN_NO_ACCESS;
}
static int server_now(const outside *o, u32 lib, u32 *client, u32 *server)
{
  *client = *server = 0;
  if (!o->peek(lib + CLIENT_AT, client, 4)) return IN_NO_ACCESS;
  if (*client && !o->peek(*client, server, 4)) return IN_NO_ACCESS;
  return *server ? IN_PLACE : IN_NOT_YET;
}
static void take(inside *p, const wishes *w)
{
  for (int i = 0; i < 4; i++) { p->small[i] = w->small[i]; p->map_area[i] = w->map_area[i]; p->map_safe[i] = w->map_safe[i]; }
  p->map_width = w->map_width; p->map_height = w->map_height; p->map_wide_mm = w->map_wide_mm; p->map_high_mm = w->map_high_mm; p->map_fps = w->map_fps;
  p->resize_on = w->resize_on; p->map_on = w->map_on; p->button_on = w->button_on; p->icon_on = w->icon_on; p->dock = w->dock; p->fingers_on = w->fingers_on;
}
/* 1: our code is at that place, in this DiPO.exe, for this library. `there` may be from before DiPO.exe started anew, so nothing is written before this is known. */
static int ours(const outside *o, u32 lib, u32 there, u32 *build)
{
  u32 head[3] = { 0 };
  if (!there || !(o->peek(there, head, sizeof head) || o->peek(there, head, sizeof head)) || head[0] != INSIDE_MAGIC || head[2] != lib) return 0;
  *build = head[1];
  return 1;
}
/* what one of the server's two pointers leads to: the car's own function (gives 1, there = 0), ours (1, there), something else (0); -1: it cannot be read */
static int leads(const outside *o, u32 lib, u32 to, u32 own, int hook, u32 *there)
{
  u32 thunk[4] = { 0 }, build;
  *there = 0;
  if (to == own) return 1;
  if (!o->peek(to, thunk, sizeof thunk)) return -1;
  if (thunk[0] != (u32)LDR_IP || thunk[1] != (u32)LDR_PC || AT(thunk[2], thunk[hook]) != to || !ours(o, lib, thunk[2], &build)) return 0;
  *there = thunk[2];
  return 1;
}
/* The code is there: from before in this start of the app, or from an earlier one. The wishes may be new. */
static int again(const outside *o, u32 lib, u32 server, const wishes *w, u32 there, inside *p)
{
  u32 first = AT(0, small), bytes = AT(0, word) - first, room = 0;
  if (w->map_on && !o->peek(AT(there, room), &room, 4)) return IN_NO_ACCESS;
  if (w->map_on && !room) return IN_OLD_ONE;           /* put there by Stormbreaker 0.1.1, which had no room for the map's pictures: they would be written to address 0 */
  take(p, w);
  if (!o->poke(there + first, (u8 *)p + first, bytes) || !o->poke(AT(there, resize_on), (const void *)&p->resize_on, 4) || !o->poke(AT(there, map_on), (const void *)&p->map_on, 4) || !o->poke(AT(there, button_on), (const void *)&p->button_on, 4)
      || !o->poke(AT(there, icon_on), (const void *)&p->icon_on, 4) || !o->poke(AT(there, dock), (const void *)&p->dock, 4) || !o->poke(AT(there, fingers_on), (const void *)&p->fingers_on, 4)) return IN_NO_ACCESS;
  return attach(o, lib, server, there);
}

/* one that does not fit, or cannot be written, is left out: the tests go without it */
static void bring_icons(const outside *o, const wishes *w, inside *p, u32 at)
{
  for (u32 i = 0, left = ICON_ROOM; i < ICONS; i++) {
    u32 n = w->icon[i].bytes, all = (n + INSIDE_ALIGN - 1) & ~(u32)(INSIDE_ALIGN - 1);
    if (!n || n > left || all > left || !w->icon[i].from || !w->icon[i].side || !o->poke(at, w->icon[i].from, n)) continue;
    p->icon[i].at = at; p->icon[i].bytes = n; p->icon[i].side = w->icon[i].side;
    at += all; left -= all;
  }
}

int install30(const outside *o, u32 lib, const wishes *w, u32 *there, u8 *work)
{
  u32 client = 0, server = 0, info = 0, session = 0, by_info = 0, by_session = 0, theirs = 0;
  int is = lib && !(lib & (PAGE - 1)) ? known(o, lib) : 0;
  if (is < 0) return IN_NO_ACCESS;
  if (!is) return IN_OTHER_LIBRARY;
  if ((is = server_now(o, lib, &client, &server)) != IN_PLACE) return is;
  if ((is = good(o, client, w)) != 1) return is ? IN_NO_ACCESS : IN_BAD_WISH;

  void (*const hook[HOOKS])(void) = { [HOOK_INFO] = inside_info, [HOOK_SESSION] = inside_session, [HOOK_SETUP] = inside_setup, [HOOK_END] = inside_over, [HOOK_TELL] = inside_tell, [HOOK_ANSWER] = inside_answer, [HOOK_CONTROL] = inside_control, [HOOK_UI] = inside_ui,
    [HOOK_REPORT] = inside_report, [HOOK_READER] = (void (*)(void))inside_reader, [HOOK_TELLER] = (void (*)(void))inside_teller };
  u32 from = code_at(), code = code_bytes(), data = (sizeof(inside) + INSIDE_ALIGN - 1) & ~(u32)(INSIDE_ALIGN - 1), front = (data + code + PAGE - 1) & ~(u32)(PAGE - 1);
  if (front > WORK_BYTES / 2) return IN_NO_ROOM;
  if (from & (INSIDE_ALIGN - 1)) return IN_CROOKED;
  u8 *back = work + WORK_BYTES / 2;
  inside *p = (inside *)(void *)work;
  for (u32 i = 0; i < WORK_BYTES; i++) ((volatile u8 *)work)[i] = 0;
  copy(work + data, (const void *)from, code);
  u32 build = own_build();

  if (!o->peek(server + SERVER_INFO, &info, 4) || !o->peek(server + SERVER_SESSION, &session, 4)) return IN_NO_ACCESS;
  if (!info || !session) return IN_NOT_YET;
  /* An earlier start of the app may have been here. It may even have ended between the two pointers. */
  if ((is = leads(o, lib, info, lib + OWN_INFO, HOOK_INFO, &by_info)) == 1) is = leads(o, lib, session, lib + OWN_SESSION, HOOK_SESSION, &by_session);
  if (is != 1) return is ? IN_NO_ACCESS : IN_SOMEONE_ELSE;
  u32 is_there = by_info ? by_info : by_session ? by_session : *there;
  if (is_there && ours(o, lib, is_there, &theirs)) {
    if (theirs != build) return IN_OLD_ONE;
    if ((is = again(o, lib, server, w, is_there, p)) == IN_PLACE) *there = is_there;
    return is;
  }
  *there = 0;
  for (int i = 0; i < DOES; i++) if (!o->peek(lib + USES[i], &p->does[i], 4)) return IN_NO_ACCESS;
  for (int i = 0; i < DOES; i++) if (!p->does[i]) return IN_NOT_YET;
  u32 at = o->room(front + INSIDE_ROOM + INSIDE_RING + ICON_ROOM);      /* with room for the map in any case: it may be asked for later */
  if (!at) return IN_NO_ROOM;
  p->magic = INSIDE_MAGIC; p->build = build; p->lib = lib;
  for (int i = 0; i < HOOKS; i++) { p->thunk[i][0] = (u32)LDR_IP; p->thunk[i][1] = (u32)LDR_PC; p->thunk[i][2] = at; p->thunk[i][3] = at + data + ((u32)hook[i] - from); }
  p->reader = AT(at, thunk[HOOK_READER]); p->teller = AT(at, thunk[HOOK_TELLER]);
  p->room = (u8 *)(at + front); p->ring = p->room + INSIDE_ROOM;
  p->listener = p->conn = ~0u;
  p->switch_ms = SWITCH_MS;
  bring_icons(o, w, p, (u32)p->ring + INSIDE_RING);
  take(p, w);
  copy(p->word, TEXTS, sizeof TEXTS); copy(p->screen, SCREEN, sizeof SCREEN); copy(p->map_id, MAP_ID, sizeof MAP_ID); copy(p->map_url[0], MAP_URL, sizeof MAP_URL);
  is = o->poke(at, work, front) && o->peek(at, back, front) ? IN_PLACE : IN_NO_ACCESS;
  for (u32 i = 0; i < front && is == IN_PLACE; i++) if (work[i] != back[i]) is = IN_NOT_WHOLE;
  if (is != IN_PLACE) { o->give_back(at); return is; }
  if (!o->flush(at, front)) { o->give_back(at); return IN_NO_ACCESS; }      /* nothing leads there yet */
  *there = at;
  if ((is = server_now(o, lib, &client, &server)) != IN_PLACE) return is;      /* all of this took a while */
  return attach(o, lib, server, at);
}

static int server_leads(const outside *o, u32 lib, u32 *info, u32 *session)      /* where the server's two pointers lead now */
{
  u32 client = 0, server = 0;
  int is = server_now(o, lib, &client, &server);
  if (is != IN_PLACE) return is;
  if (!o->peek(server + SERVER_INFO, info, 4) || !o->peek(server + SERVER_SESSION, session, 4)) return IN_NO_ACCESS;
  return *info && *session ? IN_PLACE : IN_NOT_YET;
}
int still30(const outside *o, u32 lib, u32 there)
{
  u32 info = 0, session = 0;
  int is = server_leads(o, lib, &info, &session);
  if (is == IN_NOT_YET) return 0;
  return is == IN_PLACE && there && info == AT(there, thunk[HOOK_INFO]) && session == AT(there, thunk[HOOK_SESSION]) ? 1 : -1;
}
u32 find30(const outside *o, u32 lib)
{
  u32 info = 0, session = 0, there = 0;
  if (!lib || server_leads(o, lib, &info, &session) != IN_PLACE) return 0;
  if (leads(o, lib, info, lib + OWN_INFO, HOOK_INFO, &there) == 1 && there) return there;
  return leads(o, lib, session, lib + OWN_SESSION, HOOK_SESSION, &there) == 1 ? there : 0;
}

int same30(const outside *o, u32 lib, u32 there) { u32 build; return ours(o, lib, there, &build) && build == own_build(); }
int remove30(const outside *o, u32 lib, u32 there)     /* a session that is running keeps what it has until it ends */
{
  static const u32 none = 0;
  u32 client = 0, server = 0, info = 0, session = 0, own_info = lib + OWN_INFO, own_session = lib + OWN_SESSION;
  u32 build;
  if (!ours(o, lib, there, &build)) return 0;
  if (build == own_build() && (!o->poke(AT(there, resize_on), &none, 4) || !o->poke(AT(there, map_on), &none, 4) || !o->poke(AT(there, icon_on), &none, 4) || !o->poke(AT(there, fingers_on), &none, 4))) return 0;      /* another version has its wishes somewhere else: only the pointers are put back then */
  int is = server_now(o, lib, &client, &server);
  if (is != IN_PLACE) return is == IN_NOT_YET;
  if (!o->peek(server + SERVER_INFO, &info, 4) || !o->peek(server + SERVER_SESSION, &session, 4)) return 0;
  if (info == AT(there, thunk[HOOK_INFO]) && !o->poke(server + SERVER_INFO, &own_info, 4)) return 0;
  return session != AT(there, thunk[HOOK_SESSION]) || o->poke(server + SERVER_SESSION, &own_session, 4);
}
