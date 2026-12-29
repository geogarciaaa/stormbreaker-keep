/* inside30.h - what inside30.c, which runs in the car's DiPO.exe, and install30.c, which runs in an app, have in common.
 *
 * For the DipoClient.dll of an IHU 3.0 (AirPlay 210.81) only. The way it works was learnt from nis057489/Sensus-CarPlay-Core (core/inside.c, map.c;
 * GPL-2.0), which does it for the map on an IHU 3.2; an app that is given to others with this in it has to follow that licence. All offsets here are 3.0's own. */
#pragma once
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef unsigned long long u64;

enum { INSIDE_MAGIC = 0x4E503330, INSIDE_ROOM = 512 << 10, INSIDE_RING = 1 << 20, INSIDE_SETTINGS = 512, TEXT = 28, INSIDE_ALIGN = 16, ASK_BYTES = 192 };
enum { HOOK_INFO, HOOK_SESSION, HOOK_SETUP, HOOK_END, HOOK_TELL, HOOK_ANSWER, HOOK_CONTROL, HOOK_UI, HOOK_REPORT, HOOK_READER, HOOK_TELLER, HOOKS };      /* the last two: where our threads begin. Windows CE starts a thread as ARM code, whatever the address says */
enum { DO_THREAD, DO_WAIT, DO_CLOSE, DO_SLEEP, DO_ACCEPT, DO_RECV, DO_CLOSESOCKET, DO_SELECT, DO_LAST_ERROR, DOES };      /* the library uses all of them itself: their addresses are taken from there */
enum { AREA_FULL, AREA_SMALL, AREAS, TOLD_SHOW = AREAS, TOLD_KEY, TOLD_MAIN_KEY, TOLD_ZOOM, TOLD_HIDE, TOLD_NIGHT, TOLDS };      /* the areas, and what else the iPhone is told */
enum { W_AREAS, W_FIRST, W_X, W_Y, W_SAFE, W_NEXT, W_CONTROL, W_URL, W_EXTENDED, W_ENABLED, W_ALT, W_UPDATE, W_INDEX, W_TIME, W_SHOW, W_OUTSIDE, W_ASKS, W_VIEW, W_ZOOM, W_DIRECTION, W_HIDE, W_EDGE, W_ICONS, W_IMAGE, W_READY, W_ICON_NAME, WORDS };
enum { ASK_UNKNOWN, ASK_NUMBER, ASK_IN_VIEW, ASK_INDEX };             /* where the iPhone has named the area that it asks for: nowhere that we know; as viewArea; as the index in it; as viewAreaIndex */
enum { NIGHT_BY_CAR, NIGHT_LIGHT, NIGHT_DARK, NIGHTS };                 /* whether CarPlay and the map are light or dark: as the car says, or always so. It is one command for both, the one that the car itself uses */
enum { ZOOM_IN = 1, ZOOM_OUT };                                      /* zoom_wanted: one step. The iPhone's own numbers are one less (seen by DiPlay with Apple Maps, in a BYD Tang) */
enum { BUTTON_NOWHERE, BUTTON_IN_BOTH, BUTTON_IN_SMALL };              /* the areas in which the iPhone shows its own button for the size. In both it worked in the car (28 December 2026) */
enum { DOCK_BY_IPHONE, DOCK_BELOW, DOCK_BESIDE, DOCKS };                /* where CarPlay has its dock. The numbers are those of Apple's CarPlay Simulator, and were seen to work in a BYD (DiPlay, VIEW_AREAS.md) */
enum { ICONS = 3, ICON_ROOM = 64 << 10 };                            /* one picture in three sizes; an iPhone takes the one that suits it */
/* Two fingers. The car's library tells the iPhone of a screen for one: `screen` takes that description's place, with two, each with its number. A report has for each finger: its number, whether it is down, x and y (0 to 32767, the lower byte first) */
enum { FINGERS = 2, ONE_FINGER_BYTES = 5, FINGER_BYTES = 6, REPORT_BYTES = FINGERS * FINGER_BYTES, SCREEN_BYTES = 119, FINGERS_WANTED = 1, FINGERS_TOLD, FINGERS_REFUSED, SECOND_Y = 15, SECOND_PART = 0x7FFF };
#define SECOND_DOWN 0x80000000u                                      /* second: this, and x, and y from bit SECOND_Y on */
enum { URLS = 2, URL_BYTES = 128 };                                  /* the text that names what the map's screen shows: one is in use (url_now), the app writes the other one, so nobody ever reads half of a text */
enum { KEY_PLAIN = 1, KEY_NAMED, SWITCH_MS = 300 };                  /* main_key_wanted: as the library itself asks for a whole picture; the same with the name of the screen */

/* what went wrong last, in `error` */
enum { BAD_NONE, BAD_NO_SCREEN = 1, BAD_NO_MEMORY, BAD_AREA, BAD_NO_NAME, BAD_SESSION, BAD_SETUP_CALLER, BAD_NO_ID, BAD_STILL_READING, BAD_KEY, BAD_LISTEN, BAD_THREAD, BAD_STREAM,
  BAD_STILL_TELLING, BAD_SEND, BAD_ANSWER_CALLER, BAD_TOUCH };

typedef struct {
  /* written once, before anything here runs */
  u32 magic, build, lib;                               /* build: a sum over the code, so that another version of it is recognised */
  u32 thunk[HOOKS][4];                                 /* ARM: ldr ip, [pc]; ldr pc, [pc]; this structure; the function */
  u32 does[DOES];                                      /* functions of coredll.dll and ws2.dll */
  u32 reader, teller;                                  /* the thunks of these two functions */
  struct { u32 at, bytes, side; } icon[ICONS];         /* PNG pictures, behind the ring; bytes 0: none */
  u8 *room, *ring;                                     /* for the map's pictures */
  u32 small[4];                                        /* x, y, width, height in the main picture */
  u32 map_width, map_height, map_wide_mm, map_high_mm, map_fps, map_area[4], map_safe[4];      /* area: where in its picture the iPhone is to draw; safe: what of that can be seen. Both from the picture's corner */
  char word[WORDS][TEXT], map_id[40], map_url[URLS][URL_BYTES];
  u8 screen[SCREEN_BYTES];
  /* written by the app at any time. The first five count for the iPhone's next connection, the others at once. icon_on: CarPlay has an icon that leads back to the app; without it the car's own function gets the tap. dock: DOCK_, with resize_on only. button_on: BUTTON_, where the iPhone shows its own button for the size, with resize_on only. If the iPhone says no to an area, area_wanted goes back to the one that
   * is there; it can be asked for again. switch_ms: how long the iPhone may take to move from one area to the other. url_now: which text counts. show_wanted: the iPhone is to draw the map's screen, as that text says (also set here, when a stream begins); hide_wanted: it is to stop drawing it, and the stream stays. Both are 0 again when it was told */
  volatile u32 night, night_wanted;                    /* night: NIGHT_; night_wanted: the iPhone is to hear of it now. BY_CAR: what the car says counts again from the next connection on, or from when the car says something new */
  volatile u32 fingers_on, second;                     /* fingers_on counts for the iPhone's next connection; second: where the second finger is, while the car passes the first one on */
  volatile u32 resize_on, map_on, button_on, icon_on, dock, area_wanted, key_wanted, main_key_wanted, zoom_wanted, switch_ms, url_now, show_wanted, hide_wanted;
  /* written here, read by the app */
  volatile u32 infos, sessions, setups, areas_offered, maps_offered, told_width, told_area, told_fps, error;      /* told_: of the map (area: how wide that is), as this iPhone knows it. It hears that only when it connects */
  volatile u32 area_sent, area_now, tells, answers, answer[TOLDS];      /* area_now: what the iPhone has said yes to; answer: its status for the last command of each kind, 0 is good, 200 to 599 the network's "no", else the iPhone's own number or that the line was shut */
  volatile u32 fingers;                                /* FINGERS_TOLD: this iPhone knows of two; REFUSED: it could not be told, so it has one, as without all this */
  volatile u32 icons_offered, home_taps, told_dock;    /* home_taps: how often our icon in CarPlay was tapped */
  volatile u32 asks, ask_area, ask_how, ask_bytes;     /* its button was tapped: how often, the area that it wants, how it said so (ASK_), and how long that was; the first ASK_BYTES of it are in ask_raw. Nothing is changed here: the app does that with area_wanted, when it is safe */
  /* The map's stream. What is at n is at ring[n & (INSIDE_RING - 1)], up to `put`: length, kind (0 a picture, 1 settings), the data, up to a multiple of 4. `writing`: up to where it is being written at
   * this moment. The app copies what is at n, and looks after that: if writing - n is more than INSIDE_RING, some of it was written over; the copy is then thrown away, and it goes on at `put`
   * with the next whole picture (key_wanted). `start`: where this stream began. */
  volatile u32 asked, came, ended, port, settings_bytes, writing, put, start;
  volatile u32 second_reports;                         /* how many reports had two fingers down: a hundred a second, so not among what the app compares */
  /* only for here */
  volatile u32 session, resize, map, button, icons, stop_telling, stop_reading, busy, changing, screen_up;      /* resize, map, button, icons: what this session has been told that there is */
  u32 telling, reading, listener, conn, key_set, queue, told, told_before, area_told;      /* the two threads, the sockets, the library's queue for requests while the teller needs it; numbers of commands: the last, the last of the session before, the last for an area */
  char main_id[64];
  u32 first_down, second_was;                          /* as they were in the last report */
  u8 report[REPORT_BYTES];
  u32 aes[16];
  u8 key[16], iv[16], head[128], settings[INSIDE_SETTINGS], ask_raw[ASK_BYTES];
} inside;

void inside_begin(void), inside_end(void);
void inside_info(void), inside_session(void), inside_setup(void), inside_over(void), inside_tell(void), inside_answer(void), inside_control(void), inside_ui(void), inside_report(void);
u32 inside_reader(inside *p), inside_teller(inside *p);
