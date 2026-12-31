/* inside30.c - what the car's own CarPlay library lacks: a main screen with two areas to switch between, and a second screen for the driver display.
 *
 * This code does not run in the app: install30.c copies it into DiPO.exe's memory. No code of the car is changed. The library calls a few functions through
 * pointers in its server and in each session; six of these pointers, and one in its touch screen, lead here first, and from here on to where they led before:
 *
 *   info      the library asks for "nightMode" while it puts the answer to /info together: the areas and the second screen are added to it
 *   session   an iPhone has connected: the session's own pointers, up to four, are set
 *   setup     just before a SETUP is answered: `enabledFeatures`, or the answer for a stream of type 111, is added
 *   over      the session ends: our two threads end first
 *   ui        the icon in CarPlay that leads back to the car was tapped: it is noted for the app
 *   report    a finger is about to be told to the iPhone: the second one is added to it
 *   control   the iPhone has a command that the library does not know: if it is the one of its button for the size, it is noted for the app
 *
 * Commands to the iPhone are not sent from a thread of ours: the library shuts its line for events when it likes, on the queue that its requests come in on ("AirTunesServerQueue"), and
 * looks at nothing while it does so. So what we have to say is put into that same queue, where one thing is done after the other.
 *
 * Rules: no variable, no text and no function from outside of this file, as nothing of the app is there. All that is needed is in `inside`. */
#include "inside30.h"

#define HERE __attribute__((section(".text$in_m"), used, noinline))
#define LIB(at) (p->lib + (at))
#define MEM(at) (*(volatile u32 *)(at))
#define FN(type, at) ((type)(at))
#define SYNC() __asm__ volatile("dmb ish" ::: "memory")
typedef u32 (*f0)(void); typedef u32 (*f1)(u32); typedef u32 (*f2)(u32, u32); typedef u32 (*f3)(u32, u32, u32); typedef u32 (*f4)(u32, u32, u32, u32);
typedef u64 (*g3)(u32, u32, u32); typedef u32 (*f5)(u32, u32, u32, u32, u32); typedef u32 (*f6)(u32, u32, u32, u32, u32, u32); typedef u32 (*f7)(u32, u32, u32, u32, u32, u32, u32);

/* the library's words, as it keeps them */
enum { K_TYPE = 0x440D0, K_UUID = 0x44200, K_DISPLAYS = 0x442C4, K_STREAMS = 0x4470C, K_FEATURES = 0x44984, K_NIGHT = 0x44D6C, K_FORCE_KEY = 0x45A38, K_PARAMS = 0x45A6C, K_URL = 0x45AB8, K_SET_NIGHT = 0x45AC4,
  K_PORT = 0x45C18, K_ID = 0x461A8, K_HEIGHT = 0x46518, K_WIDTH = 0x46530, K_HIGH = 0x46544, K_WIDE = 0x4655C, K_FPS = 0x46574, K_ICON_LABEL = 0x44D30, K_ICON_SHOWN = 0x44D18, K_HID = 0x442B0, K_SCREEN = 0x441E8 };
/* its functions; *_TYPE give the number of a kind of thing */
enum { DICT_NEW = 0x123D4, DICT_KEYS = 0x471A0, DICT_VALUES = 0x471B8, DICT_GET = 0x12420, DICT_SET = 0x14868, DICT_TYPE = 0x13790, DICT_NUMBER = 0x1A564, DICT_TEXT = 0x1A320,
  DICT_TYPED = 0x1A5E4, DICT_SET_NUMBER = 0x1A59C, LIST_NEW = 0x1210C, LIST_VALUES = 0x47178, LIST_ADD = 0x12F34, LIST_COUNT = 0x12134, LIST_TYPE = 0x17CC0, LIST_TYPED = 0x1A2BC,
  TEXT_NEW = 0x125A4, NUMBER_NEW = 0x192FC, RELEASE = 0x12B5C, ADD_STREAM = 0x7214, LISTEN = 0x29FC0, LET_GO = 0x1C0C0, STREAM_KEY = 0xE278, AES_BEGIN = 0x1E5A4, AES_RUN = 0x1E138, AES_END = 0x1E34C,
  SEND_COMMAND = 0x82E0, KEEP = 0x12AF8, SAME = 0x12BF0, TYPE_OF = 0x1208C, PLIST_NEW = 0x1281C, DATA_AT = 0x12240, DATA_BYTES = 0x12218, DATA_NEW = 0x121C8, ASYNC = 0x1D188, REQUESTS_AT = 0x59CC4 };
/* where the six pointers led before, and from where they are called */
enum { OLD_INFO = 0x3C8E0, OLD_SESSION = 0x3F704, OLD_SETUP = 0x3D534, OLD_OVER = 0x3CCEC, OLD_CONTROL = 0x3CEC0, OLD_UI = 0x3D440, ASKS_CLIENT = 0x12B8, ASKS_NIGHT = 0x4ED0, BEFORE_ANSWER = 0xBFEC, SETUP_DONE = 0x11510, ANSWER_CAME = 0x5B00, OLD_REPORT = 0x1910 };
/* its touch screen: the client, the place there where the device is, and in the device who sends its reports, for which session; OWN_SCREEN: how it is described */
enum { CLIENT = 0x5A0D4, C_TOUCH = 0x28, D_REPORT = 0x14, D_SESSION = 0x18, EVENT_REPORT = 2, OWN_SCREEN = 0x58308, OWN_SCREEN_BYTES = 62 };
enum { S_OVER = 0x20, S_CONTROL = 0x24, S_UI = 0x34, S_SETUP = 0x40, S_FAMILY = 0x50, S_KEY = 0xD4, S_EVENTS = 0x1D0, REQUESTS_QUEUE = 4, QUEUE_KEPT = 4, M_STATUS = 0x2074, M_LINE = 0x9DD0, ALL_WELL = 200, TRUE_AT = 0x595C0, FALSE_AT = 0x595C4 };
enum { MAIN_STREAM = 110, MAP_STREAM = 111, UTF8 = 0x08000100, OP_PICTURE = 0, OP_SETTINGS = 1, HEAD = 128, KEY_BYTES = 16, STREAM_BUFFER = 176 * 1024,
  LOOK_EVERY_MS = 50, LOOK_EVERY_US = 200000, PLIST_BINARY = 200, END_WITHIN_MS = 2000, CHANGE_WITHIN_MS = 4 * END_WITHIN_MS, WOULD_BLOCK = 10035, WHAT_BITS = 8 };
#define NO_SOCKET 0xFFFFFFFFu

/* Where the library calls: r0 to r11 and lr are kept, the C function gets them (r[0] to r[12]; what was on the stack is from r[13] on) and says where to go on.
 * 0: back to the library, with r[0] as the answer. ip is `inside`, from the thunk. */
#define HOOK(name, does) \
  __attribute__((naked, section(".text$in_m"), used)) void name(void) { \
    __asm__("push {r0-r11, lr}\n mov r4, sp\n bic r5, r4, #7\n mov sp, r5\n mov r1, r4\n mov r0, r12\n bl " #does "\n mov sp, r4\n mov r12, r0\n cbz r0, 1f\n pop {r0-r11, lr}\n bx r12\n 1: pop {r0-r11, pc}\n"); }

/* The code reads its constants at multiples of 4, counted from address 0. So it has to begin at the same remainder here and where it is copied to. */
__attribute__((naked, aligned(INSIDE_ALIGN), section(".text$in_a"), used)) void inside_begin(void) { __asm__("bx lr\n"); }      /* the linker sorts by what is behind the $ */
__attribute__((naked, section(".text$in_z"), used)) void inside_end(void) { __asm__("bx lr\n"); }

/* ---- the library's things ---- */
HERE static u32 dictionary(inside *p) { return FN(f4, LIB(DICT_NEW))(0, 0, LIB(DICT_KEYS), LIB(DICT_VALUES)); }
HERE static u32 list_new(inside *p) { return FN(f3, LIB(LIST_NEW))(0, 0, LIB(LIST_VALUES)); }
HERE static u32 text(inside *p, const char *s) { return FN(f3, LIB(TEXT_NEW))(0, (u32)s, UTF8); }
HERE static void drop(inside *p, u32 thing) { if (thing) FN(f1, LIB(RELEASE))(thing); }
HERE static u32 number_new(inside *p, u32 v) { return FN(f4, LIB(NUMBER_NEW))(v, 0, 0, 0); }
HERE static u32 number_of(inside *p, u32 dict, u32 key) { int e = 0; u32 v = (u32)FN(g3, LIB(DICT_NUMBER))(dict, LIB(key), (u32)&e); return e ? 0 : v; }

/* All that is added is put together first. If a part of it is missing, nothing is added: `ok` stays 0 from there on. The library says nothing when it has no memory left for a new
 * place in a dictionary or a list, so it is looked at. */
HERE static void set(inside *p, u32 dict, u32 key, u32 thing, int *ok)
{
  if (*ok && dict && key && thing) FN(f3, LIB(DICT_SET))(dict, key, thing); else { *ok = 0; return; }
  if (FN(f2, LIB(DICT_GET))(dict, key) != thing) *ok = 0;
}
HERE static void add(inside *p, u32 list, u32 thing, int *ok)
{
  if (!*ok || !list || !thing) { *ok = 0; return; }
  u32 n = FN(f1, LIB(LIST_COUNT))(list);
  FN(f2, LIB(LIST_ADD))(list, thing);
  if (FN(f1, LIB(LIST_COUNT))(list) != n + 1) *ok = 0;
}
/* thing: a new one, which is then the dictionary's or the list's */
HERE static void set_new(inside *p, u32 dict, u32 key, u32 thing, int *ok) { set(p, dict, key, thing, ok); drop(p, thing); }
HERE static void add_new(inside *p, u32 list, u32 thing, int *ok) { add(p, list, thing, ok); drop(p, thing); }
HERE static void set_named(inside *p, u32 dict, int word, u32 thing, int *ok) { u32 key = text(p, p->word[word]); set_new(p, dict, key, thing, ok); drop(p, key); }
HERE static void number(inside *p, u32 dict, u32 key, u32 v, int *ok) { set_new(p, dict, LIB(key), number_new(p, v), ok); }
HERE static void number_named(inside *p, u32 dict, int word, u32 v, int *ok) { set_named(p, dict, word, number_new(p, v), ok); }
HERE static u32 a_list(inside *p, u32 dict, u32 key)
{
  int e = 0;
  u32 list = dict ? FN(f4, LIB(DICT_TYPED))(dict, LIB(key), FN(f0, LIB(LIST_TYPE))(), (u32)&e) : 0;
  return e ? 0 : list;
}
HERE static u32 a_dictionary(inside *p, u32 list, u32 i)
{
  int e = 0;
  u32 dict = FN(f4, LIB(LIST_TYPED))(list, i, FN(f0, LIB(DICT_TYPE))(), (u32)&e);
  return e ? 0 : dict;
}
HERE static u32 rectangle(inside *p, u32 x, u32 y, u32 w, u32 h, int *ok)
{
  u32 d = dictionary(p);
  number_named(p, d, W_X, x, ok); number_named(p, d, W_Y, y, ok); number(p, d, K_WIDTH, w, ok); number(p, d, K_HEIGHT, h, ok);
  return d;
}
HERE static u32 is_true(inside *p) { return FN(f1, LIB(KEEP))(MEM(LIB(TRUE_AT))); }
enum { OUTSIDE = 1, BUTTON = 2 };                      /* for area() */
HERE static u32 area(inside *p, const u32 *a, const u32 *seen, int with, int *ok)      /* a: x, y, width, height; seen: what of it can be seen, both from the picture's corner. OUTSIDE: the iPhone may draw outside of that, too; BUTTON: it shows its button for the size there */
{
  u32 d = rectangle(p, a[0], a[1], a[2], a[3], ok), safe = rectangle(p, seen[0], seen[1], seen[2], seen[3], ok);
  if (with & OUTSIDE) set_named(p, safe, W_OUTSIDE, is_true(p), ok);
  set_named(p, d, W_SAFE, safe, ok);
  if (with & BUTTON) set_named(p, d, W_CONTROL, is_true(p), ok);      /* an iPhone looks for it in each area (read in iOS 27, see the Audi project mib2q-carplay-rgi, THIRD_PARTY_NAV_APPS.md) */
  return d;
}
HERE static u32 one_number(inside *p, u32 v, int *ok)       /* the list [v] */
{
  u32 l = list_new(p);
  add_new(p, l, number_new(p, v), ok);
  return l;
}
HERE static u32 features(inside *p, int map, int *ok)       /* An iPhone wants two screens or more with "altScreen", and one without it: it is only named together with the second one */
{
  u32 l = list_new(p);
  if (map) add_new(p, l, text(p, p->word[W_ALT]), ok);
  add_new(p, l, text(p, p->word[W_AREAS]), ok);
  return l;
}

/* ---- the answer to /info ---- */
/* The full picture and the small one. Both are named from the start; which of them is used, is said by initialViewArea now and by updateViewArea later. All four or nothing. */
enum { MAIN_ADDS = 4 };
enum { ICONS_WANTED = 1, ICONS_TOLD };                 /* p->icons: they belong to this session; they are in the answer to /info */
HERE static int main_areas(inside *p, u32 screen)
{
  u32 w = number_of(p, screen, K_WIDTH), h = number_of(p, screen, K_HEIGHT), all_of_it[4], s[4], now = p->screen_up ? p->area_sent : p->area_wanted, first = now == AREA_SMALL ? AREA_SMALL : AREA_FULL;
  int ok = 1, e = 0, in_small = p->button ? OUTSIDE | BUTTON : OUTSIDE, in_full = p->button == BUTTON_IN_SMALL ? OUTSIDE : in_small;
  for (int i = 0; i < 4; i++) s[i] = ((volatile u32 *)p->small)[i];
  if (!s[2] || !s[3] || s[0] >= w || s[1] >= h || s[2] > w - s[0] || s[3] > h - s[1]) { p->error = BAD_AREA; return 0; }
  p->main_id[0] = 0;
  FN(f5, LIB(DICT_TEXT))(screen, LIB(K_UUID), (u32)p->main_id, sizeof p->main_id, (u32)&e);
  if (e || !p->main_id[0]) { p->error = BAD_NO_NAME; return 0; }      /* without its name it could never be switched */
  u32 l = list_new(p), key[MAIN_ADDS], thing[MAIN_ADDS];
  all_of_it[0] = all_of_it[1] = 0; all_of_it[2] = w; all_of_it[3] = h;
  add_new(p, l, area(p, all_of_it, all_of_it, in_full, &ok), &ok);      /* "outside", as DiPlay and xcertplay have it, whose iPhones do switch */
  add_new(p, l, area(p, s, s, in_small, &ok), &ok);
  u32 dock = p->dock < DOCKS ? p->dock : DOCK_BY_IPHONE;
  if (dock && ok) for (int i = 0; i < AREAS; i++) { u32 d = a_dictionary(p, l, (u32)i); if (d) number_named(p, d, W_EDGE, dock, &ok); else ok = 0; }
  key[0] = text(p, p->word[W_NEXT]); thing[0] = one_number(p, AREAS - 1 - first, &ok);
  key[1] = text(p, p->word[W_FIRST]); thing[1] = number_new(p, first);
  key[2] = text(p, p->word[W_CONTROL]); thing[2] = is_true(p);
  key[3] = text(p, p->word[W_AREAS]); thing[3] = l;
  for (int i = 0; i < MAIN_ADDS; i++) if (!key[i] || !thing[i]) ok = 0;      /* before the first one is put in */
  for (int i = 0; i < MAIN_ADDS; i++) { set(p, screen, key[i], thing[i], &ok); drop(p, thing[i]); drop(p, key[i]); }      /* the areas come last: without them the others say nothing */
  if (!ok) { p->error = BAD_NO_MEMORY; return 0; }
  p->told_dock = dock;
  if (!p->screen_up) p->area_sent = p->area_now = first;      /* asked again later, it says what is shown: a switch is only ever done by a command */
  return 1;
}
HERE static const char *url(inside *p) { return p->map_url[p->url_now % URLS]; }
HERE static u32 map_screen(inside *p)
{
  u32 d = dictionary(p), l = list_new(p);
  int ok = 1;
  number(p, d, K_FEATURES, 0, &ok); number(p, d, K_FPS, p->map_fps, &ok); number(p, d, K_WIDTH, p->map_width, &ok); number(p, d, K_HEIGHT, p->map_height, &ok);
  number(p, d, K_WIDE, p->map_wide_mm, &ok); number(p, d, K_HIGH, p->map_high_mm, &ok);
  set_new(p, d, LIB(K_UUID), text(p, p->map_id), &ok);
  number(p, d, K_TYPE, MAP_STREAM, &ok);               /* an iPhone tells the two screens apart by their uuid. A wireless adapter may go by the type: without it an Ottocast U2-Air did not get past its own page on an IHU 3.0, and with it
                                                        * CarPlay and the map came (BlazingUFO, a 2018 S90, 30 December 2026; proposals 11 and 12 for CarPlay Core). A Carlinkit Mini Ultra 3 needed it, too, on a 3.2 (ppftt) */
  set_named(p, d, W_URL, text(p, url(p)), &ok);
  add_new(p, l, area(p, p->map_area, p->map_safe, 0, &ok), &ok);
  set_named(p, d, W_AREAS, l, &ok);
  number_named(p, d, W_FIRST, 0, &ok);
  if (!ok) { drop(p, d); return 0; }
  return d;
}

/* The icon in CarPlay that leads back to the app: as LIVI and DiPlay have it (oemIcons, a list; the car's library knows only the older word, for one picture) */
HERE static int icons(inside *p, u32 answer)
{
  int ok = 1, n = 0;
  u32 l = list_new(p), key = text(p, p->word[W_ICONS]);
  for (int i = 0; i < ICONS; i++) {
    if (!p->icon[i].bytes) continue;
    u32 d = dictionary(p);
    set_named(p, d, W_IMAGE, FN(f3, LIB(DATA_NEW))(0, p->icon[i].at, p->icon[i].bytes), &ok);
    number(p, d, K_WIDTH, p->icon[i].side, &ok); number(p, d, K_HEIGHT, p->icon[i].side, &ok);
    set_named(p, d, W_READY, is_true(p), &ok);
    add_new(p, l, d, &ok);
    n++;
  }
  if (!l || !key) ok = 0;
  if (ok && n) set(p, answer, key, l, &ok);
  drop(p, l); drop(p, key);
  if (!ok) p->error = BAD_NO_MEMORY;
  return ok && n;
}
/* The library asks for these two after "nightMode", and puts what it gets into the answer. 0: the car's own function is to say it */
HERE static u32 about_icon(inside *p, u32 name)
{
  if (name == LIB(K_ICON_SHOWN)) return is_true(p);
  if (name != LIB(K_ICON_LABEL)) return 0;
  u32 it = text(p, p->word[W_ICON_NAME]);
  if (!it) p->error = BAD_NO_MEMORY;
  return it;
}

/* ---- two fingers ---- */
/* The description and the reports have to fit each other, or no touch works at all. So both change here, at once, or neither: the library has set the device's pointer when the iPhone said hello, before it
 * answers /info with a session. The list is a new one for each answer; the device keeps the car's own description. */
HERE static int two_fingers(inside *p, u32 answer)
{
  u32 list = a_list(p, answer, K_HID), n = list ? FN(f1, LIB(LIST_COUNT))(list) : 0, client = MEM(LIB(CLIENT)), device = client ? MEM(client + C_TOUCH) : 0, ours = (u32)p->thunk[HOOK_REPORT];
  if (!device || MEM(device + D_SESSION) != p->session || (MEM(device + D_REPORT) != LIB(OLD_REPORT) && MEM(device + D_REPORT) != ours)) return 0;
  for (u32 i = 0; i < n; i++) {
    u32 d = a_dictionary(p, list, i), was = d ? FN(f2, LIB(DICT_GET))(d, LIB(K_SCREEN)) : 0, same = 0;
    if (!was || FN(f1, LIB(DATA_BYTES))(was) != OWN_SCREEN_BYTES) continue;
    const volatile u8 *has = (const volatile u8 *)FN(f1, LIB(DATA_AT))(was), *own = (const volatile u8 *)LIB(OWN_SCREEN);
    while (same < OWN_SCREEN_BYTES && has[same] == own[same]) same++;
    if (same < OWN_SCREEN_BYTES) continue;
    int ok = 1;
    set_new(p, d, LIB(K_SCREEN), FN(f3, LIB(DATA_NEW))(0, (u32)p->screen, SCREEN_BYTES), &ok);
    if (!ok) { MEM(device + D_REPORT) = LIB(OLD_REPORT); p->fingers = FINGERS_WANTED; return 0; }      /* also if an answer before this one had two */
    p->fingers = FINGERS_TOLD; SYNC();
    MEM(device + D_REPORT) = ours;
    return 1;
  }
  return 0;
}
HERE static void put_finger(volatile u8 *to, u32 number, u32 down, u32 x, u32 y)
{
  to[0] = (u8)number; to[1] = (u8)down; to[2] = (u8)x; to[3] = (u8)(x >> 8); to[4] = (u8)y; to[5] = (u8)(y >> 8);
}
/* deviceEvent(device, event, status, report, bytes, session), on the device's own queue. The car reports one finger; the app says where the second one is. The second one ends with the first, as the car
 * passes nothing on after that; and it never outlives it, even if the app has ended in between. One that is up is reported where it was last. */
HERE u32 inside_on_report(inside *p, u32 *r)
{
  u32 go_on = LIB(OLD_REPORT);
  const volatile u8 *from = (const volatile u8 *)r[3];
  if (r[1] != EVENT_REPORT || r[2] || r[13] != ONE_FINGER_BYTES || !p->session || r[14] != p->session || p->fingers != FINGERS_TOLD) return go_on;
  u32 down = from[0] & 1;
  if (!down || !p->first_down) p->second = 0;
  p->first_down = down;
  u32 second = p->second;
  if (second & SECOND_DOWN) { p->second_was = second; p->second_reports++; }
  put_finger(p->report, 0, down, from[1] | (u32)from[2] << 8, from[3] | (u32)from[4] << 8);
  put_finger(p->report + FINGER_BYTES, 1, second >> 31, p->second_was & SECOND_PART, p->second_was >> SECOND_Y & SECOND_PART);
  r[3] = (u32)p->report; r[13] = REPORT_BYTES;
  return go_on;
}

/* copyProperty(server, name, qualifier, error, client). FUN_100010d4 calls it with 16 bytes of its own on the stack, and behind them r4 to r8 and lr as they were in the function
 * that builds /info, which has the answer in r5 and the session in r8. */
HERE static u32 adds_to_info(inside *p, u32 *r)
{
  u32 go_on = LIB(OLD_INFO), *kept = r + 13 + 16 / 4;
  if (p->session && p->icons == ICONS_TOLD && r[12] == LIB(ASKS_CLIENT)) {
    u32 it = about_icon(p, r[1]);
    if (it) { if (r[3]) MEM(r[3]) = 0; r[0] = it; return 0; }
  }
  if (r[1] != LIB(K_NIGHT) || r[12] != LIB(ASKS_CLIENT) || kept[5] != LIB(ASKS_NIGHT) || !p->session || kept[4] != p->session) return go_on;
  u32 answer = kept[1], screens = a_list(p, answer, K_DISPLAYS), screen = screens ? a_dictionary(p, screens, 0) : 0;
  int ok = 1;
  if (!screen || FN(f1, LIB(LIST_COUNT))(screens) != 1) { p->error = BAD_NO_SCREEN; return go_on; }
  p->infos++;
  if (p->icons) { p->icons = icons(p, answer) ? ICONS_TOLD : ICONS_WANTED; if (p->icons == ICONS_TOLD) p->icons_offered++; }
  if (p->fingers && !two_fingers(p, answer)) { p->fingers = FINGERS_REFUSED; p->error = BAD_TOUCH; }      /* then this iPhone has the car's own screen, for one finger */
  if (!(p->resize | p->map)) return go_on;
  u32 map = p->map ? map_screen(p) : 0, key = text(p, p->word[W_EXTENDED]), list = features(p, map != 0, &ok);
  if (!key || !list || (p->map && !map)) ok = 0;
  if (ok) {
    int areas = p->resize && main_areas(p, screen);
    if (areas) p->areas_offered++;
    if (areas || map) set(p, answer, key, list, &ok);
    if (map) { add(p, screens, map, &ok); if (ok) { p->told_width = p->map_width; p->told_area = p->map_area[2]; p->told_fps = p->map_fps; p->maps_offered++; } }
  }
  if (!ok) p->error = BAD_NO_MEMORY;
  drop(p, list); drop(p, key); drop(p, map);
  return go_on;
}

HERE static u32 is_night(inside *p) { return FN(f1, LIB(KEEP))(MEM(p->night == NIGHT_DARK ? LIB(TRUE_AT) : LIB(FALSE_AT))); }
HERE u32 inside_on_info(inside *p, u32 *r)
{
  u32 go_on = adds_to_info(p, r), *kept = r + 13 + 16 / 4;
  if (!go_on || r[1] != LIB(K_NIGHT) || r[12] != LIB(ASKS_CLIENT) || kept[5] != LIB(ASKS_NIGHT) || !p->session || kept[4] != p->session) return go_on;
  if (p->night != NIGHT_LIGHT && p->night != NIGHT_DARK) return go_on;      /* the car says it */
  u32 it = is_night(p);
  if (!it) return go_on;
  if (r[3]) MEM(r[3]) = 0;
  r[0] = it;
  return 0;
}

/* ---- commands to the iPhone ---- */
/* takes type and params; what: for its answer, which also gets the command's number: a late answer, to a command that others have followed or from a session before, is known by it */
HERE static int tell(inside *p, u32 session, u32 what, u32 type, u32 params, int ok)
{
  u32 d = dictionary(p);
  set_new(p, d, LIB(K_TYPE), type, &ok);
  if (params) set_new(p, d, LIB(K_PARAMS), params, &ok);      /* none for want of memory: then `ok` is 0 already */
  u32 number = ++p->told;
  if (what < AREAS) p->area_told = number;
  if (ok && FN(f4, LIB(SEND_COMMAND))(session, d, (u32)p->thunk[HOOK_ANSWER], what | number << WHAT_BITS)) ok = 0;
  if (ok) p->tells++; else p->error = BAD_SEND;
  drop(p, d);
  return ok;
}
HERE static int tell_area(inside *p, u32 session, u32 to)
{
  u32 d = dictionary(p);
  int ok = 1;
  set_new(p, d, LIB(K_UUID), text(p, p->main_id), &ok);
  number_named(p, d, W_INDEX, to, &ok); number_named(p, d, W_TIME, p->switch_ms, &ok);
  set_named(p, d, W_NEXT, one_number(p, AREAS - 1 - to, &ok), &ok);
  return tell(p, session, to, text(p, p->word[W_UPDATE]), d, ok);
}
/* After new settings in the middle of a stream the library throws every picture away until a whole one comes, and it asks for one only the first time in a stream (seen at the desk with the
 * car's own library: tests/desk/test_desk.py, main_new_settings). A switch brings new settings. So the app asks through this. */
HERE static int tell_main_key(inside *p, u32 session, u32 how)
{
  u32 d = how == KEY_NAMED ? dictionary(p) : 0;
  int ok = 1;
  if (how == KEY_NAMED) set_new(p, d, LIB(K_UUID), text(p, p->main_id), &ok);
  return tell(p, session, TOLD_MAIN_KEY, FN(f1, LIB(KEEP))(LIB(K_FORCE_KEY)), d, ok);
}
HERE static int tell_map(inside *p, u32 session, u32 what)               /* TOLD_SHOW: what it is to look like, also once more when it is there; TOLD_HIDE: it is not to be drawn; TOLD_KEY: a whole picture is needed */
{
  u32 d = dictionary(p);
  int ok = 1;
  set_new(p, d, LIB(K_UUID), text(p, p->map_id), &ok);
  if (what == TOLD_SHOW) set_new(p, d, LIB(K_URL), text(p, url(p)), &ok);
  return tell(p, session, what, what == TOLD_SHOW ? text(p, p->word[W_SHOW]) : what == TOLD_HIDE ? text(p, p->word[W_HIDE]) : FN(f1, LIB(KEEP))(LIB(K_FORCE_KEY)), d, ok);
}
HERE static int tell_zoom(inside *p, u32 session, u32 how)              /* one step of the map's scale */
{
  u32 d = dictionary(p);
  int ok = 1;
  set_new(p, d, LIB(K_UUID), text(p, p->map_id), &ok);
  number_named(p, d, W_DIRECTION, how - ZOOM_IN, &ok);
  return tell(p, session, TOLD_ZOOM, text(p, p->word[W_ZOOM]), d, ok);
}
HERE static int tell_night(inside *p, u32 session)                       /* as AirPlayReceiverSessionSetNightMode of the library (0x99CC) does it for the car: for CarPlay and the map at once */
{
  u32 d = dictionary(p);
  int ok = 1;
  set_new(p, d, LIB(K_NIGHT), is_night(p), &ok);
  return tell(p, session, TOLD_NIGHT, FN(f1, LIB(KEEP))(LIB(K_SET_NIGHT)), d, ok);
}
HERE static int other_area(inside *p) { return p->screen_up && p->areas_offered && p->area_wanted < AREAS && p->area_wanted != p->area_sent; }
HERE u32 inside_teller(inside *p)                           /* our thread: it only looks if there is something to say. Twice in the queue does no harm */
{
  while (!p->stop_telling) {
    if (other_area(p) || p->show_wanted || p->hide_wanted || p->key_wanted || p->main_key_wanted || p->zoom_wanted || p->night_wanted) FN(f3, LIB(ASYNC))(p->queue, (u32)p, (u32)p->thunk[HOOK_TELL]);
    FN(f1, p->does[DO_SLEEP])(LOOK_EVERY_MS);
  }
  return 0;
}
/* From the queue of the requests, so the line for events cannot be shut meanwhile. The session itself can end on another one: inside_on_over then waits until this is through. */
HERE u32 inside_on_tell(inside *p, u32 *r)
{
  (void)r;
  p->busy = 1; SYNC();
  u32 session = p->session;                            /* read once: from here on it is 0, or inside_on_over waits */
  if (session && MEM(session + S_EVENTS)) {
    u32 to = p->area_wanted;
    if (other_area(p) && to < AREAS && tell_area(p, session, to)) p->area_sent = to;
    if (p->hide_wanted && (p->conn == NO_SOCKET || tell_map(p, session, TOLD_HIDE))) p->hide_wanted = 0;
    if (p->show_wanted && tell_map(p, session, TOLD_SHOW)) p->show_wanted = 0;      /* after it: if both are wanted, a pause has ended before it was told of */
    if (p->key_wanted && (p->conn == NO_SOCKET || tell_map(p, session, TOLD_KEY))) p->key_wanted = 0;      /* without a map there is nothing to ask for */
    if (p->night_wanted && (p->night == NIGHT_BY_CAR || tell_night(p, session))) p->night_wanted = 0;
    u32 how = p->zoom_wanted;
    if (how && (p->conn == NO_SOCKET || tell_zoom(p, session, how))) p->zoom_wanted = 0;
    if (p->main_key_wanted && (!p->screen_up || !p->areas_offered || tell_main_key(p, session, p->main_key_wanted))) p->main_key_wanted = 0;      /* main_id is only known when areas were offered */
  }
  SYNC(); p->busy = 0;
  return 0;
}
/* completion(status, answer, what), from FUN_10005a70, which has the message in r7. Its status is 0 as well when the line was shut before an answer came, or when the answer was "no" without
 * more: the message knows better. */
HERE u32 inside_on_answer(inside *p, u32 *r)
{
  u32 status = r[0], what = r[2] & ((1 << WHAT_BITS) - 1), number = r[2] >> WHAT_BITS;
  if (r[12] != LIB(ANSWER_CAME)) { p->error = BAD_ANSWER_CALLER; return 0; }
  if (MEM(r[7] + M_LINE)) status = MEM(r[7] + M_LINE);
  else if (!status && MEM(r[7] + M_STATUS) != ALL_WELL) status = MEM(r[7] + M_STATUS);
  if (number <= p->told_before) return 0;              /* from a session before this one */
  if (what < TOLDS) p->answer[what] = status;
  if (what < AREAS && !status) p->area_now = what;
  else if (what < AREAS && !MEM(r[7] + M_LINE) && number == p->area_told) {      /* the iPhone said no. If only the line was shut, the wish stays for the next connection */
    u32 wish = what;
    p->area_sent = p->area_now;
    __atomic_compare_exchange_n(&p->area_wanted, &wish, p->area_now, 0, __ATOMIC_SEQ_CST, __ATOMIC_SEQ_CST);      /* unless the app wants something else by now */
  }
  p->answers++;
  return 0;
}

HERE static int ends(inside *p, u32 *thread)
{
  if (!*thread) return 1;
  if (FN(f2, p->does[DO_WAIT])(*thread, END_WITHIN_MS)) return 0;
  FN(f1, p->does[DO_CLOSE])(*thread);
  *thread = 0;
  return 1;
}
HERE static int stop_reading(inside *p) { p->stop_reading = 1; SYNC(); return ends(p, &p->reading); }
HERE static int stop_telling(inside *p) { p->stop_telling = 1; SYNC(); return ends(p, &p->telling); }

/* ---- the map's stream ---- */
HERE static int comes(inside *p, u32 socket)                /* waits for something on it; 0: no longer */
{
  while (!p->stop_reading) {
    u32 which[2] = { 1, socket }, time[2] = { 0, LOOK_EVERY_US };
    int n = (int)FN(f5, p->does[DO_SELECT])(0, (u32)which, 0, 0, (u32)time);
    if (n > 0) return 1;
    if (n < 0) { p->error = BAD_STREAM; return 0; }
  }
  return 0;
}
HERE static int all(inside *p, u8 *to, u32 n)
{
  while (n) {
    if (!comes(p, p->conn)) return 0;
    int k = (int)FN(f4, p->does[DO_RECV])(p->conn, (u32)to, n, 0);
    if (k < 0 && FN(f0, p->does[DO_LAST_ERROR])() == WOULD_BLOCK) { FN(f1, p->does[DO_SLEEP])(1); continue; }      /* the library's sockets do not wait, nor do those that come from them */
    if (k < 0) p->error = BAD_STREAM;
    if (k <= 0 || (u32)k > n) return 0;
    to += k; n -= (u32)k;
  }
  return 1;
}
HERE static void into_ring(inside *p, u32 at, const u8 *from, u32 n)      /* n: a multiple of 4 */
{
  for (u32 i = 0; i < n; i += 4) *(volatile u32 *)(p->ring + ((at + i) & (INSIDE_RING - 1))) = *(const u32 *)(const void *)(from + i);
}
/* 128 bytes with the length and the kind, then the data. Only pictures are encrypted, all of them as one long text. A stream belongs to its thread: only that one closes its sockets. */
HERE u32 inside_reader(inside *p)
{
  u32 first = 1;
  p->conn = NO_SOCKET;
  while (p->conn == NO_SOCKET && comes(p, p->listener)) {
    p->conn = FN(f3, p->does[DO_ACCEPT])(p->listener, 0, 0);
    if (p->conn == NO_SOCKET) FN(f1, p->does[DO_SLEEP])(LOOK_EVERY_MS);
  }
  FN(f1, p->does[DO_CLOSESOCKET])(p->listener);
  p->listener = NO_SOCKET;
  if (p->conn == NO_SOCKET) return 0;
  p->start = p->put;
  p->came++;
  while (all(p, p->head, HEAD)) {
    u32 n = *(u32 *)(void *)p->head, kind = p->head[4], whole = (n + 3) & ~3u, at = p->put, head[2] = { n, kind };
    if (n > INSIDE_ROOM - 4 || !all(p, p->room, n)) { if (!p->stop_reading) p->error = BAD_STREAM; break; }
    if (kind == OP_PICTURE) {
      if (FN(f4, LIB(AES_RUN))((u32)p->aes, (u32)p->room, n, (u32)p->room)) { p->error = BAD_KEY; break; }
      if (first) { first = 0; p->show_wanted = 1; }
    } else if (kind == OP_SETTINGS) {
      if (!n) continue;                                /* an empty one comes at the start: the ones before are still good */
      if (n > INSIDE_SETTINGS) { p->error = BAD_STREAM; break; }
      p->settings_bytes = 0; SYNC();
      for (u32 i = 0; i < n; i++) p->settings[i] = p->room[i];
      SYNC(); p->settings_bytes = n;
    } else continue;
    p->writing = at + 8 + whole; SYNC();
    into_ring(p, at, (const u8 *)head, 8); into_ring(p, at + 8, p->room, whole);
    SYNC();
    p->put = at + 8 + whole;
  }
  FN(f1, p->does[DO_CLOSESOCKET])(p->conn);
  p->conn = NO_SOCKET;
  p->ended++;
  return 0;
}
HERE static u32 open_stream(inside *p, u32 session, u32 stream)      /* gives 0, or what is wrong */
{
  int e = 0;
  u32 port = 0;
  u64 id = FN(g3, LIB(DICT_NUMBER))(stream, LIB(K_ID), (u32)&e);
  if (e || !id) return BAD_NO_ID;
  if (!stop_reading(p)) return BAD_STILL_READING;
  if (p->key_set) { FN(f1, LIB(AES_END))((u32)p->aes); p->key_set = 0; }
  FN(f6, LIB(STREAM_KEY))(session + S_KEY, KEY_BYTES, (u32)id, (u32)(id >> 32), (u32)p->key, (u32)p->iv);
  e = (int)FN(f3, LIB(AES_BEGIN))((u32)p->aes, (u32)p->key, (u32)p->iv);
  for (int i = 0; i < KEY_BYTES; i++) ((volatile u8 *)p->key)[i] = ((volatile u8 *)p->iv)[i] = 0;      /* as the library does */
  if (e) return BAD_KEY;
  p->key_set = 1;
  p->conn = p->listener = NO_SOCKET;
  if (FN(f7, LIB(LISTEN))(*(volatile u16 *)(session + S_FAMILY), 1, 6, 0, (u32)&port, (u32)-STREAM_BUFFER, (u32)&p->listener)) return BAD_LISTEN;
  p->stop_reading = 0; SYNC();
  p->reading = FN(f6, p->does[DO_THREAD])(0, 0, p->reader, (u32)p, 0, 0);
  if (!p->reading) { FN(f1, p->does[DO_CLOSESOCKET])(p->listener); p->listener = NO_SOCKET; return BAD_THREAD; }
  p->port = port;
  return 0;
}

/* ---- the session ---- */
/* A session can end on one thread of the library while the next one begins on another. Only one of the two may stop our threads and change what p says about the session. */
HERE static int begin_change(inside *p)
{
  for (u32 ms = 0; ms < CHANGE_WITHIN_MS; ms++) {
    if (!__atomic_exchange_n(&p->changing, 1, __ATOMIC_SEQ_CST)) return 1;
    FN(f1, p->does[DO_SLEEP])(1);
  }
  return 0;
}
HERE static void end_change(inside *p) { __atomic_store_n(&p->changing, 0, __ATOMIC_SEQ_CST); }
/* from here on nothing of ours touches the session */
HERE static void leave_session(inside *p)
{
  p->session = 0; p->stop_telling = p->stop_reading = 1; SYNC();
  for (u32 ms = 0; p->busy && ms < END_WITHIN_MS; ms++) FN(f1, p->does[DO_SLEEP])(1);
}
/* our part of the session is over; 0: a thread of ours did not stop */
HERE static int let_go(inside *p)
{
  leave_session(p);
  int told = stop_telling(p), read = stop_reading(p);
  if (!told) p->error = BAD_STILL_TELLING;
  if (!read) p->error = BAD_STILL_READING;
  if (p->queue && told) { FN(f1, LIB(LET_GO))(p->queue); p->queue = 0; }
  if (p->key_set && read) { FN(f1, LIB(AES_END))((u32)p->aes); p->key_set = 0; }
  return told && read;
}
/* sessionCreated(server, session, client): the car's own function fills in the session's pointers. If an iPhone comes while the car still has a session, the car itself drops that one
 * for the new one, and so do we: its end can come much later. */
HERE u32 inside_on_session(inside *p, u32 *r)
{
  FN(f3, LIB(OLD_SESSION))(r[0], r[1], r[2]);
  volatile u32 *setup = (volatile u32 *)(r[1] + S_SETUP), *over = (volatile u32 *)(r[1] + S_OVER), *control = (volatile u32 *)(r[1] + S_CONTROL), *ui = (volatile u32 *)(r[1] + S_UI);
  p->sessions++;
  if (!begin_change(p)) { p->error = BAD_STILL_TELLING; return 0; }
  int free = let_go(p);
  if (!free || !(p->resize_on | p->map_on | p->icon_on | p->fingers_on)) ;          /* not possible, or all off: the session stays as the car has it */
  else if (*setup != LIB(OLD_SETUP) || *over != LIB(OLD_OVER) || *control != LIB(OLD_CONTROL) || *ui != LIB(OLD_UI)) p->error = BAD_SESSION;
  else {
    p->resize = p->resize_on; p->map = p->map_on; p->button = p->resize ? p->button_on : BUTTON_NOWHERE; p->icons = p->icon_on ? ICONS_WANTED : 0;
    p->fingers = p->fingers_on ? FINGERS_WANTED : 0; p->first_down = p->second = p->second_was = 0;
    p->screen_up = p->show_wanted = p->hide_wanted = p->key_wanted = p->main_key_wanted = p->zoom_wanted = p->areas_offered = p->maps_offered = 0;
    p->told_before = p->told;
    p->session = r[1];
    *over = (u32)p->thunk[HOOK_END]; *setup = (u32)p->thunk[HOOK_SETUP];
    if (p->resize) *control = (u32)p->thunk[HOOK_CONTROL];
    if (p->icons) *ui = (u32)p->thunk[HOOK_UI];
  }
  end_change(p);
  return 0;
}
HERE u32 inside_on_over(inside *p, u32 *r)                  /* sessionFinalized(session, client) */
{
  int mine = begin_change(p);
  if (r[0] == p->session) { if (mine) let_go(p); else leave_session(p); }      /* if the other thread does not come to an end, it or the next session tidies up */
  if (mine) end_change(p);
  return LIB(OLD_OVER);
}

/* ---- the iPhone's button for the size ---- */
/* requestUI(session, client): the iPhone wants the car's own screen. The car's own function sends an event to the unit's software, and nobody knows what that does while an app has the screen: so it is
 * only called when the app does not want the tap */
HERE u32 inside_on_ui(inside *p, u32 *r)
{
  if (r[0] != p->session || !p->icon_on) return LIB(OLD_UI);
  p->home_taps++;
  r[0] = 0;
  return 0;
}
HERE static int number_at(inside *p, u32 dict, int word, u32 *v)
{
  int e = 0;
  u32 key = text(p, p->word[word]), n = key ? (u32)FN(g3, LIB(DICT_NUMBER))(dict, key, (u32)&e) : 0;
  drop(p, key);
  if (!key) p->error = BAD_NO_MEMORY;
  if (!key || e) return 0;
  *v = n;
  return 1;
}
HERE static u32 view_in(inside *p, u32 params)
{
  int e = 0;
  u32 key = text(p, p->word[W_VIEW]), view = key ? FN(f4, LIB(DICT_TYPED))(params, key, FN(f0, LIB(DICT_TYPE))(), (u32)&e) : 0;
  drop(p, key);
  if (!key) p->error = BAD_NO_MEMORY;
  return e ? 0 : view;
}
HERE static void keep_raw(inside *p, u32 params)            /* nobody has described this command, so the app logs what the iPhone has really sent */
{
  u32 data = FN(f5, LIB(PLIST_NEW))(0, params, PLIST_BINARY, 0, 0);
  p->ask_bytes = 0;
  if (!data) { p->error = BAD_NO_MEMORY; return; }
  u32 n = FN(f1, LIB(DATA_BYTES))(data);
  const u8 *from = (const u8 *)FN(f1, LIB(DATA_AT))(data);
  for (u32 i = 0; i < n && i < ASK_BYTES; i++) ((volatile u8 *)p->ask_raw)[i] = from[i];
  p->ask_bytes = n;
  drop(p, data);
}
/* controlSession(session, command, qualifier, params, answer, client): the car's own function only writes the command's name into its log, and the iPhone gets a yes. It goes on there in any case.
 * The format of params is from shilapi/xcertplay (AirPlayInfoPlist.kt), which takes both a number and a dictionary; no iPhone's own has been seen by us */
HERE u32 inside_on_control(inside *p, u32 *r)
{
  u32 go_on = LIB(OLD_CONTROL), params = r[3], area = 0, how = ASK_UNKNOWN;
  if (r[0] != p->session || !r[1]) return go_on;
  u32 name = text(p, p->word[W_ASKS]);
  int is = name && FN(f2, LIB(SAME))(r[1], name);
  drop(p, name);
  if (!name) p->error = BAD_NO_MEMORY;
  if (!is) return go_on;
  p->ask_bytes = 0;
  if (params && FN(f1, LIB(TYPE_OF))(params) == FN(f0, LIB(DICT_TYPE))()) {
    u32 view = view_in(p, params);
    if (view && number_at(p, view, W_INDEX, &area)) how = ASK_IN_VIEW;
    else if (number_at(p, params, W_VIEW, &area)) how = ASK_NUMBER;
    else if (number_at(p, params, W_INDEX, &area)) how = ASK_INDEX;
    keep_raw(p, params);
  }
  p->ask_area = area; p->ask_how = how; SYNC();
  p->asks++;
  return go_on;
}

/* Called before a SETUP is answered, with the 136 bytes of FUN_1000b94c on the stack and behind them r4 to r11 and lr as its caller had them. The request is one of the 136;
 * the answer is where the caller wants it, at its sp + 0x10. Where the answer was given to FUN_1000b94c itself, there is something else by now. */
HERE u32 inside_on_setup(inside *p, u32 *r)
{
  u32 go_on = LIB(OLD_SETUP), *frame = r + 13, *kept = frame + 136 / 4, *above = kept + 9;
  if (r[12] != LIB(BEFORE_ANSWER) || kept[8] != LIB(SETUP_DONE)) { p->error = BAD_SETUP_CALLER; return go_on; }
  u32 request = frame[0x38 / 4], answer = above[0x10 / 4], streams = a_list(p, request, K_STREAMS);
  int ok = 1;
  p->setups++;
  if (!answer || r[0] != p->session) return go_on;
  if (!streams) {                                      /* the first one, about the session */
    if (!(p->resize | p->map)) return go_on;
    u32 key = text(p, p->word[W_ENABLED]), list = features(p, p->map != 0, &ok);
    if (!key || !FN(f2, LIB(DICT_GET))(answer, key)) set(p, answer, key, list, &ok);
    if (!ok) p->error = BAD_NO_MEMORY;
    drop(p, list); drop(p, key);
    return go_on;
  }
  u32 n = FN(f1, LIB(LIST_COUNT))(streams);
  for (u32 i = 0; i < n; i++) {
    u32 stream = a_dictionary(p, streams, i), type = stream ? number_of(p, stream, K_TYPE) : 0;
    if (type == MAIN_STREAM) p->screen_up = 1;
    if (type != MAP_STREAM || !p->map) continue;
    p->asked++;
    u32 d = dictionary(p), bad = open_stream(p, r[0], stream);
    number(p, d, K_TYPE, MAP_STREAM, &ok); number(p, d, K_PORT, p->port, &ok);
    if (!bad && ok) {
      u32 before = a_list(p, answer, K_STREAMS), had = before ? FN(f1, LIB(LIST_COUNT))(before) : 0;
      FN(f2, LIB(ADD_STREAM))(answer, d);
      before = a_list(p, answer, K_STREAMS);
      ok = before && FN(f1, LIB(LIST_COUNT))(before) == had + 1;
    }
    if (bad || !ok) p->error = bad ? bad : BAD_NO_MEMORY;      /* no port is named; the reader waits for nobody then, until the session ends */
    drop(p, d);
  }
  u32 requests = MEM(LIB(REQUESTS_AT)), queue = requests ? MEM(requests + REQUESTS_QUEUE) : 0;
  if ((p->resize | p->map) && !p->telling && (p->queue || queue)) {      /* with the icon or the fingers alone there is nothing to say: no thread of ours */
    /* kept, as the library keeps one: the car may stop its server, and give the queue and the place where it stands back, before the session is over */
    if (!p->queue) { p->queue = queue; __atomic_fetch_add((u32 *)(p->queue + QUEUE_KEPT), 1, __ATOMIC_SEQ_CST); }
    p->stop_telling = 0; SYNC();
    p->telling = FN(f6, p->does[DO_THREAD])(0, 0, p->teller, (u32)p, 0, 0);
    if (!p->telling) p->error = BAD_THREAD;
  }
  return go_on;
}

HOOK(inside_info, inside_on_info)
HOOK(inside_session, inside_on_session)
HOOK(inside_setup, inside_on_setup)
HOOK(inside_over, inside_on_over)
HOOK(inside_tell, inside_on_tell)
HOOK(inside_answer, inside_on_answer)
HOOK(inside_control, inside_on_control)
HOOK(inside_ui, inside_on_ui)
HOOK(inside_report, inside_on_report)
