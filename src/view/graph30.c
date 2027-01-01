/* graph30.c - the phone's picture on an IHU 3.0, made and shown by the unit's own parts.
 *
 *   pictures with start codes -> queue -> [graph thread] -> DecoderFilterH264 -> a gate of ours -> DTDVideoRenderer -> the video plane
 * Both filters are the unit's (DirectShow), joined as the unit's own players join them. The renderer draws on the video plane, so no
 * picture comes back to the program: the window is left see-through where it lies (qml/main.qml), and fingers are counted on its rows.
 *
 * What is known, and from where. Seen in a car, an IHU 3.0, in December 2026, with this chain inside a copy of the car's own
 * AndroidAuto.exe: 1280x720 at 30, the middle 640 columns shown as 748x840, sharp, for more than ten minutes without a lost picture;
 * the reversing camera came and went by itself. Seen in the car this is for, the same month: this chain in a program of its own (LysviewA9's
 * scenery, a clip of 1280x720, 138 of 139 pictures drawn), and since then with CarPlay's stream, 748x856, on long drives. What the first
 * program had done before the chain began, and what is done about it here:
 *   COM              started on the graph thread, and ended there
 *   the filters      made by their class, or straight from the unit's files if they are not registered
 *   a window         none: the renderer is given no window, and the thread needs no messages (it had none there either)
 *   NDeviceLib       started once here, as the unit's FIM.exe starts it
 *   the decoder      the car's app asks the car for it ("resource 1, client 24") before it plays, so no other player had it. With CarPlay one
 *                    has: DiPO.exe loads the unit's own player, these same two filters, before each stream's first picture. So that player
 *                    is ended first (factory_stop), and nothing is opened while the display's mode says that a picture of the car's is up
 *   drawing          the decoder gives each picture to the renderer itself and waits until that has drawn it. Here it does not wait, see drawer()
 *   being in front   the car's HMI told that program when to show. Here the window's own place decides (shell.cpp), and the
 *                    display's mode is watched: when anything else takes it, the camera for one, the picture steps aside
 *   priority         none of its own there, none here
 * Never used: video plane 4, the display's registers, the car's HMI.
 *
 * A second video, the one for the driver display, may go through the same decoder: see "a second video" below. The renderer knows nothing of it.
 *
 * The decoder's picture is not the bytes but an address of them, rows of 2048: the gate adds `from` to it and tells the renderer a
 * picture `wide` wide, which cuts the phone's margins off. The renderer draws from the top left of its window, as wide as told and
 * width x rows / columns x (ay / ax) high, cut down to a multiple of 4 (read out of the unit's DTDVideoRenderer.dll). */
#include "unit.h"
#include "graph30.h"
#include "bits.h"
#include "turns.h"

#define LEFT_OPEN L"\\Temp\\Nemoplay-decoder.open"      /* the same file as Mjolnir's: the decoder and the display are the unit's, whichever of the two left them open */

typedef int hr;
enum { PLANE_MODE = 12, FILM_MODE = 6 };               /* the display's mode with a picture on the video plane; with the unit's own film player */
enum { CLOSE_MS = 2500, STUCK_MS = 3000, SLOW_MS = 10000 };     /* the longest wait for the end; in a filter longer than this is a hang; the same while joining */
enum { Q_MOST = 330, Q_BYTES = 12 << 20, CFG = 256 };        /* more than video.c keeps (SLOTS): after a slow opening all of that comes at once */
enum { E_PTR = (int)0x80004003, E_NOTIMP = (int)0x80004001, E_NOIF = (int)0x80004002, E_NOTCONN = (int)0x80040209, E_NOTIME = (int)0x80040249,
       E_NOALLOC = (int)0x8004020A, E_MEMORY = (int)0x8007000E };
#define FENCE() __atomic_thread_fence(__ATOMIC_SEQ_CST)
#define ADD(v, n) __atomic_add_fetch(&(v), (n), __ATOMIC_SEQ_CST)
#define SWAP(v, n) __atomic_exchange_n(&(v), (n), __ATOMIC_SEQ_CST)

/* The unit's code calls ARM code: a small ARM step in front of each function it gets. (On a PC, in the tests, the function itself.) */
#if defined(__arm__) || defined(_M_ARM)
#define DOOR(n) __asm__(".text\n.p2align 2\ndoor_" #n ":\n.word 0xE59FC004, 0xE38CC001, 0xE12FFF1C, " #n "\n"); extern void door_##n(void);
#define D(n) ((void *)((u32)door_##n & ~1u))
#else
#define DOOR(n)
#define D(n) ((void *)n)
#endif
#define OURS __attribute__((used)) static

/* the stream; the width the decoder is told; the columns that may be shown and the place for them; how many are; the picture on the screen and the shape told for it */
static struct { int w, h, told, from, all_wide, pw, ph, wide, dw, dh, ax, ay; } P;
static struct {
  unsigned kept, odd, overflow, key, pieces;           /* pictures: into the queue, unreadable, times the queue was full, whole ones, later parts of one */
  unsigned fed, decoded, drawn, fails;                 /* into the decoder, out of it, taken by the renderer, refused in a row */
  unsigned sw, sh, offered[4], bytes;                  /* the size in the stream itself; what the decoder offers; what one of its pictures holds */
  unsigned joins, plane_told;                          /* how often the renderer was asked to join; the step before the plane is in the log */
  unsigned renewed, renewed_at, spoiled, spoiled_at;               /* how often there were new filters in the same stream, and what `decoded` was then; how often because the renderer refused all, in a row, and what `drawn` was then */
} I;

/* A step that may end badly: it is on the disk before it is taken. Never with a lock held that another thread waits for, and never in a filter's call. */
#define STEP(...) box_step(__VA_ARGS__)

/* The decoder does not start with every width: a stream 748 wide stays black unless its firmware is told 960 (sls13n's finding, seen in cars;
 * OpenIHU's docs/carplay-fullscreen, DEC-1 and DEC-2, do it inside the filter). Here the stream's type says it. NOT seen in a car this way, so after a
 * try that fed the decoder and got nothing out, the next one tells the true width. The same for the finer picture, 940 wide (kaamo5's Lysview; NOT seen in our car). */
enum { ODD_WIDTH = 748, HIGH_WIDTH = 940, MIDDLE_WIDTH = 880, TOLD_WIDTH = 960 };
static int odd_width(int w) { return w == ODD_WIDTH || w == HIGH_WIDTH || w == MIDDLE_WIDTH; }
static int other_width;                                /* see graph30_other_width() */
int graph30_other_width(void) { int r = other_width; other_width = 0; return r; }      /* once: the next opening may fail before it gets to the width */
static int tell_true;                                  /* the width that is told as it is, after such a try; 0: none */

enum { NV2X_CODE = 0x3158324E };                       /* 'N2X1' */
enum { DECODER_STRIDE = 2048 };                        /* the decoder's NV12 output is an address of rows of this pitch (seen in a car; see the file header) */

/* ---- state ---- */
static volatile int state, gate, quit, on, lit, mode, started;     /* gate: decoded pictures may go on. lit: the plane is up, and only then do the filters start */
static volatile int contended;                         /* another program's player still has the decoder: joining is tried, but nothing runs unless the renderer joins */
static volatile int capture;                           /* the decoder feeds our own pin, its pictures copied out for the GL path */
static volatile u32 busy;                              /* when the graph thread went into a filter; 0: it is not in one */
static volatile u32 drawn_since;                       /* when the renderer got the picture that it is drawing; 0: it has none */
static volatile int need_key = 1, ended;
static volatile int want_x, want_y, want_w, want_h, rows;
static int up_x, up_y, up_w, up_h, aside, waits = -2;  /* aside: something else took the display; the picture waits for the mode it knew */
static u32 up_at, up_fed, key_since, key_asked, key_asks;
static HANDLE thread, gone, qev, qm, pm, cm;
static char why[120];

static void fail(const char *t, hr r)
{
  if (state == G30_FAILED) return;
  if (r) fmt(why, sizeof why, "%s (%x)", t, (unsigned)r); else fmt(why, sizeof why, "%s", t);
  LOGE("[graph] %s", why);
  FENCE(); state = G30_FAILED; gate = 0;
}
static u32 now_not_0(void) { u32 t = GetTickCount(); return t ? t : 1; }
static void enter(void) { busy = now_not_0(); }
static void leave(void) { busy = 0; }
int graph30_state(void)
{
  int s = state;
  u32 b = busy, d = drawn_since;
  if (d && s != G30_NONE && GetTickCount() - d > STUCK_MS && drawn_since == d) return G30_HUNG;     /* the decoder goes on without it, so nothing else would tell */
  if (b && s != G30_NONE && GetTickCount() - b > (u32)(s == G30_OPENING || !started ? SLOW_MS : STUCK_MS) && busy == b) return G30_HUNG;
  return s;
}
const char *graph30_error(void) { return graph30_state() == G30_HUNG ? "one of the unit's filters does not answer" : why; }
unsigned graph30_shown(void) { return I.drawn; }
int graph30_capture(void) { return capture && (state == G30_READY || state == G30_PICTURE); }      /* not of a picture that has been closed, or has failed */
int graph30_idle(void) { return started && !gate && !busy; }
int graph30_rows(void) { return rows; }
static int ready(void)
{
  if (!qm) qm = CreateMutexW(0, 0, 0);
  if (!pm) pm = CreateMutexW(0, 0, 0);
  if (!cm) cm = CreateMutexW(0, 0, 0);
  if (!qev) qev = CreateEventW(0, 0, 0, 0);
  if (!gone) gone = CreateEventW(0, 1, 0, 0);
  return qm && pm && cm && qev && gone;
}
static int take(HANDLE m, u32 ms) { u32 r = WaitForSingleObject(m, ms); return r == 0 || r == 0x80; }

/* ---- the display: the only place that reads or sets its mode. An object is made and ended for each use, as FIM.exe does ----
 * Up: Show, RequestDisp(3), then the mode. Down: the mode back to what it was, RequestDisp(0), Hide(1). */
typedef unsigned object[0x100 / 4];
static struct {
  void *(*mon)(void *); void (*mon_end)(void *); int (*get)(void *); int (*set)(void *, int);
  void *(*srf)(void *); void (*srf_end)(void *); void (*show)(void *, int, int, int, int, int, int, int, int); void (*hide)(void *, int); void (*disp)(void *, int);
} f;
static volatile int plane_state;                       /* 0 not looked up, 1 all there, 2 only the reading, 3 nothing */
static object surface __attribute__((aligned(64)));
static int made;

static void plane_load(void)
{
  static object lib __attribute__((aligned(64)));
  static volatile int at_it;
  int st = 3;
  if (plane_state) return;
  while (__atomic_exchange_n(&at_it, 1, __ATOMIC_ACQUIRE)) Sleep(1);
  if (!plane_state) {
    HANDLE d = LoadLibraryW(L"NDeviceLib.dll"), g = LoadLibraryW(L"GraphicsLib.dll");
    void *(*make)(void *) = d ? GetProcAddressW(d, L"??0NDeviceLibInitializer@@QAA@XZ") : 0;
    void (*init)(void *) = d ? GetProcAddressW(d, L"?Initialize@NDeviceLibInitializer@@QAAXXZ") : 0;
    if (make && init) {
      make(lib); init(lib);
      f.mon = GetProcAddressW(d, L"??0NMonitorSystem@@QAA@XZ"); f.mon_end = GetProcAddressW(d, L"??1NMonitorSystem@@UAA@XZ");
      f.get = GetProcAddressW(d, L"?GetMonitorMode@NMonitorSystem@@QAAHXZ"); f.set = GetProcAddressW(d, L"?SetMonitorMode@NMonitorSystem@@QAAHH@Z");
      if (f.mon && f.mon_end && f.get) st = 2;
    }
    if (st == 2 && g) {
      f.srf = GetProcAddressW(g, L"??0NVideoSurface@@QAA@XZ"); f.srf_end = GetProcAddressW(g, L"??1NVideoSurface@@UAA@XZ");
      f.show = GetProcAddressW(g, L"?Show@NVideoSurface@@QAAXHHHHHHHH@Z"); f.hide = GetProcAddressW(g, L"?Hide@NVideoSurface@@QAAXH@Z");
      f.disp = GetProcAddressW(g, L"?RequestDisp@NVideoSurface@@AAAXH@Z");     /* may be missing */
      if (f.set && f.srf && f.srf_end && f.show && f.hide) st = 1;
    }
    LOG("[graph] the display's library: %s", st == 1 ? "all there" : st == 2 ? "only the mode can be read" : "not there");
    __atomic_store_n(&plane_state, st, __ATOMIC_RELEASE);
  }
  __atomic_store_n(&at_it, 0, __ATOMIC_RELEASE);
}
static int plane_mode(void)                            /* -1: it cannot be read */
{
  object o __attribute__((aligned(64)));
  plane_load();
  if (plane_state == 3) return -1;
  f.mon(o);
  int m = f.get(o);
  f.mon_end(o);
  return m;
}
static int mode_set(int m) { object o __attribute__((aligned(64))); f.mon(o); int r = f.set(o, m); f.mon_end(o); return r; }
/* the old mode back, but only over our own: a third one may be the camera's */
static int put_back(int old, int also)
{
  int m = plane_mode();
  if ((m == PLANE_MODE || (also && m == old)) && old >= 0 && old != PLANE_MODE) { mode_set(old); m = plane_mode(); }
  return m >= 0 && m != PLANE_MODE;
}
/* In another mode than ours and the old one the display is somebody else's, the reversing camera's for one, and there is only one video surface.
 * Hidden then, it is the camera's picture that goes: aaayd saw that in a car, the camera's buttons were there and its picture was black. So it is
 * left as it is, and hidden once the old mode is back, see graph30_tidy. */
static volatile int left_up;
static int been_up;                                    /* our picture has been on the display, and `mode` is the display's own from before that */
static int plane_hide(int old)                         /* 1: the display has left the picture's mode */
{
  if (plane_state != 1) return 0;
  put_back(old, 1);
  int now = plane_mode();
  if (now >= 0 && now != old && now != PLANE_MODE) { left_up = 1; return 1; }
  left_up = 0;
  if (!made) { f.srf(surface); made = 1; }
  if (f.disp) f.disp(surface, 0);
  f.hide(surface, 1);
  f.srf_end(surface); made = 0;
  return put_back(old, 0);
}
static int plane_show(int old, int x, int y, int w, int h)     /* 0: it did not work, and what was done has been undone */
{
  if (plane_state != 1) return 0;
  if (!made) { f.srf(surface); made = 1; }
  left_up = 0;
  f.show(surface, x, y, w, h, 0, 0, 0, 0);
  if (f.disp) f.disp(surface, 3);
  if (plane_mode() != old || !mode_set(PLANE_MODE)) { plane_hide(old); return 0; }     /* somebody took the display meanwhile: never over it */
  return 1;
}

/* The file that says "a program has the decoder open" (see vdp.c) is there for as long as the filters are joined. While the picture
 * is up it also holds the mode the display had before: a run that dies leaves the display in the picture's mode. */
enum { JOINED = -1, GONE = -2 };
static void note(int old)
{
  DWORD put;
  if (old == GONE) { DeleteFileW(LEFT_OPEN); return; }
  HANDLE h = CreateFileW(LEFT_OPEN, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE) return;
  WriteFile(h, &old, 4, &put, 0);
  CloseHandle(h);
}
void graph30_check(void)
{
  DWORD n = 0;
  int *v = ihu_file_exists(LEFT_OPEN) ? ihu_read_file(LEFT_OPEN, &n) : 0;
  if (v && n == 4 && *v >= 0 && plane_mode() == PLANE_MODE) {
    if (ready()) { mode = *v; been_up = 1; }           /* if the camera comes just now, graph30_tidy does the rest */
    LOGE("[graph] a run ended with its picture up: the display gets mode %d back", *v);
    LOG("[graph] the display %s", plane_hide(*v) ? "is as it was" : "does not leave the picture's mode");
    note(JOINED);
  }
  if (v) ihu_free(v);
}
/* The unit's decoder answers to events of this name: is one there, then it is at work in another program. Ours makes them too, and may leave them
 * behind in this program (own_events). From then on they cannot be told from another program's, so the safe answer counts: somebody may have it. */
static int own_events;
static int events_there(void)
{
  SetLastError(0);
  HANDLE e = CreateEventW(0, 0, 0, L"AVCDECResEvent");
  int there = !e || GetLastError() == 183;      /* failure is unknown: leave the decoder alone */
  if (e) CloseHandle(e);
  return there;
}

int graph30_held(void) { return events_there(); }
int graph30_left_events(void) { return own_events; }
int graph30_mode(void) { return plane_state ? plane_mode() : -1; }      /* nothing is loaded for a line in the log */

/* The unit's own CarPlay player, which has the decoder and the renderer when a stream begins. Read out of the unit's files: before the first picture
 * DiPO.exe asks for resource 1 as client 0x12, and DiPOAdapter.dll calls NVideoPlayerSystem::LoadFile (device 4) and Play; DipoClient.dll lets the stream
 * begin only when both are back. The player lives in another program, so it is ended with the call DiPO.exe ends it with.
 * The stream goes on: the ring's writer never looks for a reader (DipoClient.dll), and carplay.c keeps the ring empty.
 * Nothing is said to the resource manager: the claim is DiPO.exe's, which gives it back after its own Stop, if that one says 0. So a second
 * Stop is asked here, only to have in the log what DiPO.exe will get. 1: the decoder's events are gone, and with them the player. */
enum { EVENTS_GONE_MS = 1500, EVENTS_POLL_MS = 50, STOP_MS = 3000 };
static struct { void *(*make)(void *, u32); void (*end)(void *); u32 (*stop)(void *); HANDLE go, done; volatile u32 said; volatile int stuck; } player;
static u64 player_object[4096 / sizeof(u64)];          /* DiPOAdapter.dll has 20 bytes for one */

static DWORD player_thread(void *unused)               /* the calls into the other program, so that one which never comes back holds up nothing here */
{
  (void)unused;
  for (;;) {
    WaitForSingleObject(player.go, 0xFFFFFFFFu);
    memset(player_object, 0, sizeof player_object);
    player.make(player_object, 0);
    player.said = player.stop(player_object);
    player.end(player_object);
    SetEvent(player.done);
  }
  return 0;
}
static int player_ready(void)
{
  if (player.done) return 1;
  HANDLE d = LoadLibraryW(L"NDeviceLib.dll");          /* started by plane_load */
  player.make = d ? GetProcAddressW(d, L"??0NVideoPlayerSystem@@QAA@K@Z") : 0;
  player.end = d ? GetProcAddressW(d, L"??1NVideoPlayerSystem@@UAA@XZ") : 0;
  player.stop = d ? GetProcAddressW(d, L"?Stop@NVideoPlayerSystem@@QAAKXZ") : 0;
  if (!player.make || !player.end || !player.stop) { LOGE("[graph] NDeviceLib.dll has no NVideoPlayerSystem: the unit's own player cannot be ended"); return 0; }
  HANDLE done = CreateEventW(0, 0, 0, 0);
  if (!(player.go = CreateEventW(0, 0, 0, 0)) || !done || !thread_start("player", player_thread, 0, 256 * 1024, 251)) return 0;
  player.done = done;
  return 1;
}
static int player_stop(void)                           /* 0: it did not come back */
{
  if (player.stuck) return 0;
  SetEvent(player.go);
  if (!WaitForSingleObject(player.done, STOP_MS)) return 1;
  player.stuck = 1;                                    /* for good: that thread is still in there */
  LOGE("[graph] Stop has not come back after %u ms", (u32)STOP_MS);
  return 0;
}
/* 1: nobody else has the decoder any more. 0: somebody may have it. -1: the call hangs, and nothing more is to be tried */
static int factory_stop(void)
{
  int there = 1;
  if (!player_ready()) return 0;
  STEP("ending the unit's own player");
  u32 t = GetTickCount();
  if (!player_stop()) return -1;
  u32 r = player.said;
  LOG("[graph] the unit's own player: Stop says %x after %u ms", r, GetTickCount() - t);
  for (t = GetTickCount(); (there = events_there()) && GetTickCount() - t < EVENTS_GONE_MS; ) Sleep(EVENTS_POLL_MS);
  if (there && own_events) { LOG("[graph] the decoder's events are there, but our own filters left some: nobody can tell, so the decoder will not run without the renderer"); return 0; }
  if (there) { LOGE("[graph] the decoder's events are still there after %u ms", GetTickCount() - t); return 0; }
  LOG("[graph] the decoder's events are gone after %u ms: the unit's own player had them", GetTickCount() - t);
  if (!player_stop()) return -1;
  r = player.said;
  LOG("[graph] a second Stop says %x: DiPO.exe may get the same for its own%s", r, r ? ", and then does not give the video resource back until the unit restarts" : "");
  return 1;
}

/* Before a decoder picture is copied out in capture mode, its bytes must really be there: a wrong type or a short buffer would
 * otherwise read past the end and fault. IsBadReadPtr (coredll) says whether a byte can be read; if it is not there we cannot
 * check and do not block the picture. */
static int (*is_bad_read)(const void *, u32);
static int checked_read;
static int readable_byte(const void *p)
{
  if (!checked_read) { HANDLE c = LoadLibraryW(L"coredll.dll"); is_bad_read = c ? (int (*)(const void *, u32))GetProcAddressW(c, L"IsBadReadPtr") : 0; checked_read = 1; if (!is_bad_read) LOG("[graph] IsBadReadPtr is not there: capture pictures are copied unchecked"); }
  return !is_bad_read || !is_bad_read(p, 1);
}
static int readable(const u8 *p, u32 n) { readable_byte(p); return is_bad_read && !is_bad_read(p, n); }      /* all of it; the first call looks the function up. 0 without it */
static int frame_readable(const u8 *base, u32 stride, u32 luma_rows)     /* the first and last byte of the luma plane and of the chroma plane */
{
  u32 luma = stride * luma_rows, total = luma + luma / 2;
  return readable_byte(base) && readable_byte(base + luma - 1) && readable_byte(base + luma) && readable_byte(base + total - 1);
}

/* ---- a picture from the phone. It is also the sample the decoder gets, so it is copied once ---- */
typedef struct frame { void **vt; volatile int refs; struct frame *next; u32 n, no, came, due, time, run; u8 key, first, more, second; u8 d[]; } frame;      /* time, run, second: for two videos, see there */
static void *frame_vt[19];
static frame *head, *tail;
static volatile u32 count, bytes, whole;               /* whole: count without later parts */
static u8 sps[CFG], pps[CFG];
static u32 nsps, npps, cfg_w, cfg_h, numbers;
static volatile u32 cfg_refs;                          /* how many pictures the decoder has to keep for later ones */
static volatile int loose;                             /* the stream has pictures that no later one needs */

static u32 came_at, due_at;                            /* of what is given next, see graph30_times() */
void graph30_times(unsigned came, unsigned due) { came_at = came; due_at = due; }

static void drop(frame *x) { if (!ADD(x->refs, -1)) ihu_free(x); }
static void drop_list(frame *x) { while (x) { frame *n = x->next; drop(x); x = n; } }
static frame *take_all(void) { frame *x = head; head = tail = 0; count = bytes = whole = 0; return x; }     /* qm is held */

static volatile int player_gone;
int graph30_alone(void) { return player_gone; }
int graph30_waiting(void) { return (int)whole; }
int graph30_room(void)
{
  if (!qm || !take(qm, 10)) return 0;
  int room = Q_MOST - (int)count;
  if (bytes >= Q_BYTES) room = 0;
  ReleaseMutex(qm);
  return room > 0 ? room : 0;
}

/* one piece after the other, between start codes of three or four bytes. 0 at the end, -1: this is not such a stream */
static int piece(const u8 *p, u32 n, u32 *at, const u8 **q, u32 *k)
{
  u32 i = *at, j;
  if (i >= n) return 0;
  while (i < n && !p[i]) i++;
  if (i < 2 + *at || i >= n || p[i] != 1) return i >= n && *at ? 0 : -1;
  i++;
  for (j = i; j + 2 < n && (p[j + 2] > 1 || p[j] || p[j + 1]); ) j += p[j + 2] > 1 ? 3 : 1;
  if (j + 2 >= n) j = n;
  *q = p + i; *at = j;
  while (j > i && !p[j - 1]) j--;
  *k = j - i;
  return *k && !(**q & 0x80) ? 1 : -1;
}

/* the picture's size, as the stream's own settings say it, in whole blocks of 16 */
static int size_of(const u8 *p, u32 n, u32 *w, u32 *h, u32 *refs)
{
  bit_reader s = { p, n, 1, 0, 0, 0 };
  u32 prof = bits(&s, 8), i, k, c;
  bits(&s, 16); ue(&s);
  if (prof == 100 || prof == 110 || prof == 122 || prof == 244 || prof == 44 || prof == 83 || prof == 86 || prof == 118 || prof == 128) {
    c = ue(&s); if (c == 3) bit(&s);
    ue(&s); ue(&s); bit(&s);
    if (bit(&s)) for (i = 0; i < (c == 3 ? 12u : 8u); i++) if (bit(&s)) {
      int last = 8, next = 8;
      for (k = 0; k < (i < 6 ? 16u : 64u); k++) { if (next) { u32 v = ue(&s); next = (last + (v & 1 ? (int)(v / 2) + 1 : -(int)(v / 2))) & 255; } if (next) last = next; }
    }
  }
  ue(&s); c = ue(&s);
  if (!c) ue(&s);
  else if (c == 1) { bit(&s); ue(&s); ue(&s); k = ue(&s); if (k > 255) return 0; while (k--) ue(&s); }
  *refs = ue(&s); bit(&s);
  *w = (ue(&s) + 1) * 16; *h = (ue(&s) + 1) * 16;
  if (!bit(&s)) *h *= 2;
  return s.i <= s.n && *w <= 4096 && *h <= 4096;
}
static int other_size(void) { return cfg_w && (cfg_w != (u32)((P.w + 15) & ~15) || cfg_h != (u32)((P.h + 15) & ~15)); }

/* The decoder gets each piece with its length in front, and the stream's settings inside every whole picture. */
void graph30_give(const u8 *p, u32 n)
{
  static struct { const u8 *p; u32 n; } part[128];
  const u8 *q;
  u32 k, at = 0, total = 0, w, h, refs;
  int parts = 0, r, more = 0, idr = 0, pic = 0, had_s = 0, had_p = 0, full = 0, s = state;
  frame *x, *old = 0;
  if (s != G30_OPENING && s != G30_READY && s != G30_PICTURE) return;
  while (parts < 128 && (r = piece(p, n, &at, &part[parts].p, &part[parts].n)) > 0) parts++;
  if (r || !parts || parts == 128) { if (I.odd++ < 5) LOGE("[graph] a picture that cannot be read, %u bytes", n); need_key = 1; return; }
  for (int i = 0; i < parts; i++) {
    q = part[i].p; k = part[i].n;
    int t = *q & 31;
    if (t == 9 || t == 12) continue;                   /* marks and filling: the decoder gets on without them */
    if (t == 7 && k <= CFG && k > 3 && size_of(q, k, &w, &h, &refs)) {
      if (w != cfg_w || h != cfg_h || refs != cfg_refs) LOG("[graph] the stream itself says %ux%u, and that %u pictures are kept", w, h, refs);
      memcpy(sps, q, k); nsps = k; had_s = 1; I.sw = cfg_w = w; I.sh = cfg_h = h; cfg_refs = refs;
    }
    if (t == 8 && k <= CFG && k > 1) { memcpy(pps, q, k); npps = k; had_p = 1; }
    if (t == 5) idr = 1;
    if (t >= 1 && t <= 5 && !(*q & 0x60) && !loose) { loose = 1; LOG("[graph] the stream has pictures that no later one needs"); }
    if (t >= 1 && t <= 5) { if (!pic && t != 3 && t != 4 && k > 1 && !(q[1] & 0x80)) more = 1; pic = 1; }     /* not the picture's first block: the rest of one */
    total += 4 + k;
  }
  if (other_size()) { fail("the phone sends another size than was agreed", 0); return; }
  if (!pic) return;                                    /* only the settings: kept, and sent with the next whole picture */
  if (more) { I.pieces++; if (need_key) return; }
  else if (idr) { if (!nsps || !npps) { need_key = 1; return; } if (!had_s) total += 4 + nsps; if (!had_p) total += 4 + npps; I.key++; }
  else if (need_key) return;
  if (total > (u32)(P.w * P.h * 3)) { I.odd++; need_key = 1; return; }     /* more than the decoder was promised */
  if (!(x = ihu_alloc(sizeof *x + total))) { need_key = 1; I.overflow++; return; }
  x->vt = frame_vt; x->refs = 1; x->came = came_at; x->due = due_at; x->n = total; x->key = (u8)(idr && !more); x->more = (u8)more;
  u8 *o = x->d;
#define PUT(a, m) do { o[0] = (u8)((m) >> 24); o[1] = (u8)((m) >> 16); o[2] = (u8)((m) >> 8); o[3] = (u8)(m); memcpy(o + 4, a, m); o += 4 + (m); } while (0)
  if (idr && !more && !had_s) PUT(sps, nsps);
  if (idr && !more && !had_p) PUT(pps, npps);
  for (int i = 0; i < parts; i++) { q = part[i].p; k = part[i].n; if ((*q & 31) != 9 && (*q & 31) != 12) PUT(q, k); }
  if (!take(qm, 100)) { ihu_free(x); need_key = 1; return; }
  if ((!idr || more) && need_key) { ReleaseMutex(qm); ihu_free(x); return; }     /* emptied meanwhile: what this one builds on is gone */
  if (idr && !more && (!gate || need_key)) old = take_all();                     /* nothing before a whole picture is needed, unless it is being shown */
  else if (count >= Q_MOST || bytes + total > Q_BYTES) { old = take_all(); I.overflow++; full = !idr || more; }
  if (full) need_key = 1;
  else {
    if (more) x->no = numbers - 1; else { x->no = numbers++; whole++; }
    if (idr && !more) { need_key = 0; key_asks = 0; }
    if (tail) tail->next = x; else head = x;
    tail = x; count++; bytes += total; I.kept++;
  }
  ReleaseMutex(qm);
  drop_list(old);
  if (full) { ihu_free(x); return; }
  SetEvent(qev);
}

/* ---- COM, only what is used ---- */
typedef struct { u32 a, b, c, d; } guid;
#define DS(x) { x, 0x11CE0AD4, 0x20003AB0, 0x70A70BAF }           /* 56a868xx-0ad4-11ce-b03a-0020af0ba770 */
#define FOURCC(x) { x, 0x00100000, 0xAA000080, 0x719B3800 }
static const guid IUNK = { 0, 0, 0xC0, 0x46000000 }, IPIN = DS(0x56A86891), IFILTER = DS(0x56A86895), ISAMPLE = DS(0x56A8689A), IMEMIN = DS(0x56A8689D),
  IGRAPH = DS(0x56A868A9), IWINDOW = DS(0x56A868B4), IBASICV = DS(0x56A868B5), IBAG = { 0x55272A00, 0x11CE42CB, 0xAA003581, 0x51B84B00 },
  IFACTORY = { 1, 0, 0xC0, 0x46000000 }, C_GRAPH = { 0xE436EBB3, 0x11CE524F, 0x2000539F, 0x70A70BAF },
  C_DEC = { 0xC0D6622F, 0x4F4BB27A, 0x1611BAAD, 0xCBCBFF7F }, C_REN = { 0xFF979EF3, 0x41B6921D, 0xB1468BB0, 0x7CC398BB },
  VIDS = FOURCC(0x73646976), H264 = FOURCC(0x34363248), NV2X = FOURCC(0x5832564E), VIDEO2 = { 0xF72A76A0, 0x11D0EB0A, 0x0000E4AC, 0xBA16CCC0 };
static int is(const guid *a, const guid *b) { return a->a == b->a && a->b == b->b && a->c == b->c && a->d == b->d; }
typedef struct { guid major, sub; u32 fixed, temporal, sample; guid format; void *unk; u32 n; void *p; } media_type;
typedef struct { u32 source[4], target[4], rate, errors, time[2], interlace, protect, ax, ay, control, spare; u32 size; int w, h; unsigned short planes, bits; u32 four, image, rest[4]; } video_info;
typedef char sizes_check[sizeof(media_type) == 0x48 && sizeof(video_info) == 0x70 ? 1 : -1];
typedef struct { void **vt; } com;
#define M(o, i, ...) ((hr (*)(void *, ##__VA_ARGS__))((com *)(o))->vt[i])
static hr ask(void *o, const guid *g, void *out) { *(void **)out = 0; return M(o, 0, const guid *, void *)(o, g, out); }
static void let_go(void *pp) { void **p = pp, *o = *p; *p = 0; if (o) M(o, 2)(o); }

/* Both types as the unit's own players give them. Into the decoder: the true size, three bytes a point. Out of it: rows in whole 32, a byte and a half a point. */
static media_type t_in, t_out, t_dec;                 /* into the decoder; what the renderer is told; the same as the decoder itself would say it */
static video_info v_in, v_out, v_dec;
/* How long a picture lasts, in 100 ns: 30 a second, as the unit's players say. A renderer that is told 60 joins as well, and takes 30.0 a second all the same (0.1.12 in a car). */
enum { EACH = 333333 };
static const media_type *scan_type;                    /* scan_join: what the renderer is offered instead of t_out */
static void type(media_type *t, video_info *v, const guid *sub, u32 four, u32 image)
{
  memset(t, 0, sizeof *t); memset(v, 0, sizeof *v);
  t->major = VIDS; t->sub = *sub; t->temporal = 1; t->sample = image; t->format = VIDEO2; t->n = sizeof *v; t->p = v;
  v->time[0] = EACH; v->size = 40; v->w = P.w; v->h = P.h; v->planes = 1; v->bits = 12; v->four = four; v->image = image;
}

/* ---- the picture as a sample ---- */
OURS hr s_ask(frame *x, const guid *g, void **o) { if (!o) return E_PTR; *o = 0; if (!is(g, &IUNK) && !is(g, &ISAMPLE)) return E_NOIF; ADD(x->refs, 1); *o = x; return 0; }
OURS hr s_hold(frame *x) { return ADD(x->refs, 1); }
OURS hr s_drop(frame *x) { int r = ADD(x->refs, -1); if (!r) ihu_free(x); return r; }
OURS hr s_data(frame *x, u8 **o) { if (!o) return E_PTR; *o = x->d; return 0; }
OURS hr s_size(frame *x) { return (hr)x->n; }
OURS hr s_time(frame *x, u32 *a, u32 *b) { if (!x->time) return E_NOTIME; if (!a || !b) return E_PTR; a[0] = x->time; b[0] = x->time + 1; a[1] = b[1] = 0; return 0; }     /* no time on a live picture, so none is early or late. With two videos it is the picture's number, by which it is known again behind the decoder; the renderer never sees it */
OURS hr s_yes(frame *x) { (void)x; return 0; }
OURS hr s_no(frame *x) { (void)x; return 1; }
OURS hr s_key(frame *x) { return !x->key; }
OURS hr s_first(frame *x) { return !x->first; }
OURS hr s_type(frame *x, void **o) { (void)x; if (!o) return E_PTR; *o = 0; return 1; }
OURS hr s_number(frame *x, u32 *a, u32 *b) { if (!a || !b) return E_PTR; a[0] = x->no; a[1] = 0; b[0] = x->no + 1; b[1] = 0; return 0; }
DOOR(s_ask) DOOR(s_hold) DOOR(s_drop) DOOR(s_data) DOOR(s_size) DOOR(s_time) DOOR(s_yes) DOOR(s_no) DOOR(s_key) DOOR(s_first) DOOR(s_type) DOOR(s_number)

/* ---- our end that feeds the decoder: a bare pin ---- */
static struct { void **vt; void *peer; } src;
static void *src_vt[18];
static void *(*co_alloc)(u32);
OURS hr o_ask(void *s, const guid *g, void **o) { if (!o) return E_PTR; *o = 0; if (!is(g, &IUNK) && !is(g, &IPIN)) return E_NOIF; *o = s; return 0; }
OURS hr o_one(void *s) { (void)s; return 1; }
OURS hr o_not(void *s) { (void)s; return E_NOTIMP; }
OURS hr o_ok(void *s) { (void)s; return 0; }
OURS hr o_part(void *s) { (void)s; if (!src.peer) return 1; let_go(&src.peer); return 0; }
OURS hr o_peer(void *s, void **o) { (void)s; if (!o) return E_PTR; *o = src.peer; if (!*o) return E_NOTCONN; M(*o, 1)(*o); return 0; }
OURS hr o_type(void *s, media_type *t)                /* the caller frees the format */
{
  (void)s;
  if (!t) return E_PTR;
  memcpy(t, &t_in, sizeof *t);
  if (!(t->p = co_alloc(sizeof v_in))) return E_MEMORY;
  memcpy(t->p, &v_in, sizeof v_in);
  return 0;
}
OURS hr o_info(void *s, u32 *i) { if (!i) return E_PTR; memset(i, 0, 8 + 256); i[1] = (u32)s; ((unsigned short *)(i + 2))[0] = 'U'; ((unsigned short *)(i + 2))[1] = 't'; return 0; }
OURS hr o_way(void *s, u32 *d) { (void)s; if (!d) return E_PTR; *d = 1; return 0; }
OURS hr o_name(void *s, unsigned short **o) { (void)s; if (!o) return E_PTR; if (!(*o = co_alloc(8))) return E_MEMORY; (*o)[0] = 'U'; (*o)[1] = 't'; (*o)[2] = 0; return 0; }
OURS hr o_takes(void *s, const media_type *t) { (void)s; return t && is(&t->major, &VIDS) && is(&t->sub, &H264) ? 0 : 1; }
DOOR(o_ask) DOOR(o_one) DOOR(o_not) DOOR(o_ok) DOOR(o_part) DOOR(o_peer) DOOR(o_type) DOOR(o_info) DOOR(o_way) DOOR(o_name) DOOR(o_takes)

/* ---- the gate between decoder and renderer: the decoder believes it talks to the renderer's pin, and every picture passes here ---- */
static struct { void **pin; void **mem; void *to, *to_mem; } mid;
static void *mid_vt[18], *mem_vt[9];
#define ON(i, ...) M(mid.to, i, ##__VA_ARGS__)(mid.to
OURS hr m_ask(void *s, const guid *g, void **o) { (void)s; if (!o) return E_PTR; *o = is(g, &IUNK) || is(g, &IPIN) ? (void *)&mid.pin : is(g, &IMEMIN) ? (void *)&mid.mem : 0; return *o ? 0 : E_NOIF; }
enum { JOIN_LINES = 40 };                              /* in the log, for one try */
OURS hr m_join(void *s, void *from, const media_type *t)
{
  (void)s;
  if (!t) return E_PTR;
  I.offered[0] = t->sub.a;
  if (t->p && t->n >= sizeof(video_info) && is(&t->format, &VIDEO2)) { const video_info *v = t->p; I.offered[1] = (u32)v->w; I.offered[2] = (u32)v->h; I.offered[3] = v->image; }
  if (capture) return 0;                               /* a terminal sink: take it, nothing downstream to pass it to */
  const media_type *give = scan_type ? scan_type : &t_out;     /* while scanning, offer the renderer the type being tried, not the one that already failed */
  hr r = ON(4, void *, const media_type *), from, give);
  if (I.joins++ < JOIN_LINES) {
    const video_info *v = give->p && give->n >= sizeof(video_info) && is(&give->format, &VIDEO2) ? give->p : 0;
    LOG("[graph] the decoder offers %ux%u, %u bytes, type %x; the renderer is told %dx%d, type %x, and says %x", I.offered[1], I.offered[2], I.offered[3], I.offered[0], v ? v->w : 0, v ? v->h : 0, give->sub.a, (unsigned)r);
  }
  return r;
}
OURS hr m_part(void *s) { (void)s; if (capture) return 0; return ON(5)); }
OURS hr m_peer(void *s, void *a) { (void)s; if (capture) { if (!a) return E_PTR; *(void **)a = 0; return E_NOTCONN; } return ON(6, void *), a); }
OURS hr m_type(void *s, void *a) { (void)s; if (capture) { media_type *m = a; if (!m) return E_PTR; memcpy(m, &t_out, sizeof *m); if (!(m->p = co_alloc(sizeof v_out))) return E_MEMORY; memcpy(m->p, &v_out, sizeof v_out); return 0; } return ON(7, void *), a); }
OURS hr m_info(void *s, void *a) { (void)s; if (capture) { u32 *i = a; if (!i) return E_PTR; memset(i, 0, 8 + 256); ((unsigned short *)(i + 2))[0] = 'P'; return 0; } return ON(8, void *), a); }
OURS hr m_way(void *s, void *a) { (void)s; if (capture) { u32 *d = a; if (!d) return E_PTR; *d = 0; return 0; } return ON(9, void *), a); }
OURS hr m_name(void *s, void *a) { (void)s; if (capture) { unsigned short **o = a; if (!o) return E_PTR; if (!(*o = co_alloc(4))) return E_MEMORY; (*o)[0] = 'P'; (*o)[1] = 0; return 0; } return ON(10, void *), a); }
OURS hr m_takes(void *s, void *a) { (void)s; if (capture) { (void)a; return 0; } return ON(11, void *), a); }
OURS hr m_types(void *s, void *a) { (void)s; if (capture) { if (a) *(void **)a = 0; return E_NOTIMP; } return ON(12, void *), a); }
OURS hr m_inside(void *s, void *a, void *b) { (void)s; if (capture) { (void)a; (void)b; return E_NOTIMP; } return ON(13, void *, void *), a, b); }
OURS hr m_end(void *s) { (void)s; if (capture) return 0; return ON(14)); }
static void drop_waiting(void);
OURS hr m_flush(void *s) { (void)s; if (capture) return 0; drop_waiting(); return ON(15)); }
OURS hr m_flushed(void *s) { (void)s; if (capture) return 0; return ON(16)); }
OURS hr m_noalloc(void *s, void **o) { (void)s; if (!o) return E_PTR; *o = 0; return E_NOALLOC; }
OURS hr m_alloc(void *s, void *a, u32 b) { (void)s; if (capture) { (void)a; (void)b; return 0; } hr r = M(mid.to_mem, 4, void *, u32)(mid.to_mem, a, b); LOG("[graph] the renderer and the decoder's memory: %x", (unsigned)r); return r; }
OURS hr m_wants(void *s, void *a) { (void)s; if (capture) { (void)a; return E_NOTIMP; } return M(mid.to_mem, 5, void *)(mid.to_mem, a); }
/* ---- drawing on a thread of its own ----
 * As the unit joins them, the decoder's thread gives each picture to the renderer itself and waits until it is on the screen. The renderer needs about 13 ms for one and
 * then waits for the next refresh, the decoder needs about 8 (both from logs of a car): together never less than two refreshes, so 30 pictures a second at most.
 * Here the picture is only laid down for drawer(), and the decoder goes on. One waits at most: a newer one takes its place, so nothing piles up. Seen in a car (0.1.15): it works, and up to 35 were shown in a second, but only 28 to 33 of 51 to 61 a second, nearly each for two
 * refreshes. 0.1.17 waited 4 to 10 ms before each picture, in case it was begun too early: no difference. What the second refresh is needed for is NOT known, see trace.c.
 * What is laid down is a sample with an address in the decoder's own memory. The sample is kept (the decoder has four of them, and two are needed here); what lies at that
 * address stays as long as later pictures build on it. So this is only done if the stream says that LEAST_REFS or more are kept (an iPhone says 4) and that each one is
 * needed. Otherwise the decoder waits as before, and so it does with the first one: that may carry a new type, which the renderer has to see. */
enum { LEAST_REFS = 3, DRAW_PRIORITY = 249, QUICK_MS = 18 };     /* QUICK_MS: within one refresh of the screen, 16.7 ms */
static volatile int lent;                              /* somebody uses the renderer for the driver display, see graph30_with_renderer() */
static volatile int inside;                            /* somebody is in the filters with a picture, or holds one of the decoder's samples */
static void *volatile waiting;                         /* the newest picture that is not drawn yet, a sample of the decoder's; 0: none */
static void *volatile older;                           /* the one before it. Not kept for WAY_NEWEST */
static volatile int drawing;                           /* drawer() has a picture, or is just taking it */
static volatile u32 draw_run;                          /* the thread that this is not the number of ends */
static volatile int apart;                             /* 1: drawer() is there */
static volatile int laid;                              /* 1: and it has been given a picture. Both stay as they were until the next opening */
static HANDLE draw_go, draw_thread;
volatile int graph30_own_drawing = 1;
static hr (*co_init)(void *, u32);
static void (*co_end)(void);

/* Far behind, as after a slow opening, while the decoder has to wait for the renderer: only some pictures are drawn, so that it catches up. Not none: carplay.c and
 * watch() would take that for a decoder that gives nothing. */
enum { BEHIND = 3, BEHIND_DRAWN = 15 };
static int skipped(void) { return whole > BEHIND && I.decoded % BEHIND_DRAWN != 1; }
static volatile u32 last_at;                           /* where the picture lies that the renderer took last; 0: none since the filters were joined */
static hr give_on(void *sample);
/* A sample has no number of its own. Written by the decoder's thread while nobody else knows the sample, read by the one that draws. */
static struct { void *volatile sample; volatile u32 no, at; } number[8];      /* at: where the picture lies; 0: not known */
static u32 number_of(void *sample) { for (int i = 0; i < 8; i++) if (number[i].sample == sample) return number[i].no; return 0; }
static void number_is(void *sample, u32 no)
{
  int free = 0;
  for (int i = 7; i >= 0; i--) if (!number[i].sample) free = i;
  for (int i = 0; i < 8; i++) if (number[i].sample == sample) free = i;
  number[free].no = no; number[free].at = 0; FENCE(); number[free].sample = sample;
}
/* A picture's place in the decoder's memory is its own only while a later one needs that picture; then the decoder may use it for any new one, also for one of the driver display's video, however long it still waits here.
 * How soon it does is up to its chip. In Mjolnir nothing of that kind was seen with CarPlay's video alone. So each new place is compared with those of the pictures that wait or are being drawn: if one is among them, only
 * the newest picture is drawn from then on, as that waits for the shortest time. */
static void *volatile in_hand;                         /* the one that drawer() draws just now */
static volatile int crowded;                           /* that has come about, so often since the filters were joined */
static void lies_at(u32 at, void *sample)              /* the decoder's thread, for each picture of either video that comes out */
{
  for (int i = 0; i < 8; i++) {
    void *x = number[i].sample;
    if (!x || x == sample || number[i].at != at || (x != waiting && x != older && x != in_hand)) continue;
    if (!ADD(crowded, 0)) LOG("[graph] the decoder has used the place of a picture that was still to be drawn: from now on the newest one is drawn");
    ADD(crowded, 1);
  }
}
static u32 place_of(void *sample) { u32 *d = 0; return M(sample, 11)(sample) == 4 && M(sample, 3, u32 **)(sample, &d) >= 0 && d && !((u32)d & 3) ? *d : 0; }      /* 0: it holds the picture itself */
static void has_place(void *sample) { u32 at = place_of(sample); if (at) lies_at(at, sample); for (int i = 0; i < 8; i++) if (number[i].sample == sample) number[i].at = at; }
static struct { volatile u32 n, sum, most, quick, steps[G30_STEPS]; } hold;     /* written by the thread that draws alone; a number lost now and then does not matter */
unsigned graph30_hold(unsigned *most, unsigned *quick, unsigned steps[G30_STEPS])
{
  u32 n = hold.n, sum = hold.sum;
  *most = hold.most; *quick = hold.quick;
  hold.n = hold.sum = hold.most = hold.quick = 0;
  for (int i = 0; i < G30_STEPS; i++) { steps[i] = hold.steps[i]; hold.steps[i] = 0; }
  return n ? sum / n : 0;
}
static int in_turn(void) { return !apart || loose || cfg_refs < LEAST_REFS; }
int graph30_apart(void) { return apart && laid; }
int graph30_in_turn(void) { return gate && state == G30_PICTURE && !capture && in_turn(); }

static void stepped(u32 now)                           /* a picture has appeared */
{
  static u32 before;
  u32 n = screen_steps(now - before);
  if (I.drawn) hold.steps[n < 1 ? 0 : n < G30_STEPS ? n - 1 : G30_STEPS - 1]++;      /* the first one has none before it */
  before = now;
}
/* When the last one was seen. If the renderer draws it is when it had taken that one: the one before is on the screen then, and this one follows with the next swap */
static volatile u32 shown_at;
static void seen(u32 no, u32 now) { trace(PATH_SEEN); stepped(now); shown_at = now; ways_seen(no - 1, now); }
static int on_way;                                     /* drawer() only: a picture went into the display directly and is not seen yet, */
static u32 direct_no;                                  /* this one */
static void *renderer(void);
static int plane_is_ours(int closely) { return gate && lit && on && state == G30_PICTURE && (!closely || plane_mode() == PLANE_MODE); }      /* hide() ends `gate` before it touches the display */
static hr draw(void *sample, int newer)                /* by one thread at a time. newer: there is a newer one */
{
  int moved = P.from != 0, may = graph30_apart() && !in_turn() && plane_is_ours(0);      /* may: drawer() is here, and the plane is on */
  u8 *d = 0;
  if ((moved || (may && direct_state >= DIRECT_SOON && I.bytes == 4)) && (I.bytes != 4 || M(sample, 3, u8 **)(sample, &d) < 0 || !d || ((u32)d & 3))) {
    if (moved) { fail("the decoder's picture is not an address", 0); return 0; }
    d = 0;
  }
  if (moved) *(u32 *)d += (u32)P.from;
  trace(newer ? PATH_DRAW_OLDER : PATH_DRAW);
  u32 t = GetTickCount();
  drawn_since = now_not_0();
  int direct = may && d ? direct_draw(renderer(), *(u32 *)d, plane_is_ours) : 0;
  void *to = mid.to_mem;                               /* 0: down() has not waited for this any longer, and left all as it was */
  hr r = direct || !to ? 0 : M(to, 6, void *)(to, sample);
  drawn_since = 0;
  u32 now = GetTickCount();
  t = now - t;
  if (direct < 0 || (!direct && !to)) { if (moved) *(u32 *)d -= (u32)P.from; return 0; }
  if (direct) { on_way = 1; direct_no = number_of(sample); } else if (!r) seen(number_of(sample), now);
  hold.n++; hold.sum += t; hold.quick += t <= QUICK_MS; if (t > hold.most) hold.most = t;
  if (!r && !direct && may && d) direct_check(renderer(), *(u32 *)d, readable, plane_is_ours);
  if (moved) *(u32 *)d -= (u32)P.from;
  if (!r) { if (I.bytes == 4 && (d || (M(sample, 3, u8 **)(sample, &d) >= 0 && d)) && !((u32)d & 3)) last_at = *(u32 *)d; if (!I.drawn++) LOG("[graph] the renderer has taken the first picture"); I.fails = 0; if (gate && state == G30_READY) state = G30_PICTURE; }
  else { if (!I.fails) LOGE("[graph] the renderer refuses a picture: %x", (unsigned)r); if (ADD(I.fails, 1) >= 30) fail("the renderer does not take the pictures", r); }
  return r;
}
static void drop_waiting(void)                         /* any thread */
{
  ADD(inside, 1);
  void *x = SWAP(waiting, 0), *y = SWAP(older, 0);
  if (x) M(x, 2)(x);
  if (y) M(y, 2)(y);
  ADD(inside, -1);
}
/* ---- which one is next, and when: see WAY_ in unit.h ----
 * SECOND and ORDER need one more of the decoder's four samples: one is drawn, two wait, and the fourth is free for the next picture, once the renderer has let go the one before. What lies in the
 * older one's memory stays only if the stream keeps one picture more than otherwise. It is the first half of a draw alone that reads it.
 * SECOND: a single one waits for a while after the last one, so that it is not seen at the very next refresh, unless another one comes. ORDER does that only with a map, where some 30 a second come,
 * 15 or 50 ms apart. direct.c knows how long; for the renderer it is SECOND_MS: so long after the last one a draw can still begin and be seen after two refreshes, 33 ms. */
enum { SECOND_MS = 27 };
static u32 drawn_no;                                   /* the last one that drawer() took */
static int further(void) { int w = ways_now(); return w == WAY_NEWEST || cfg_refs <= LEAST_REFS || loose || crowded ? 0 : w == WAY_SECOND ? 2 : 1; }      /* so many after the last one is the next one; 0: the newest */
static void skip_one(void *x) { if (x) { trace(PATH_SKIPPED); M(x, 2)(x); } }
/* 0: none is there, or, with *wait, not yet. Whatever comes out belongs to the caller. *newer: a newer one is left */
static void *next_picture(int *wait, int *newer)
{
  u32 now = GetTickCount(), rest = direct_rest();
  int by = further();
  *wait = *newer = 0;
  if (by) {
    void *o = older, *w = waiting;                     /* only their numbers are looked at: they are not ours yet */
    if (o && (int)(number_of(o) - drawn_no) >= by) {
      o = SWAP(older, 0);
      if (o && (int)(number_of(o) - drawn_no) > 0) { *newer = waiting != 0; return o; }
      skip_one(o);
    } else if (w && (int)(number_of(w) - drawn_no) == 1 && (by == 2 || !ways_many(now)) && now - shown_at < (rest ? rest : SECOND_MS)) { *wait = 1; return 0; }
  }
  void *x = SWAP(waiting, 0);
  skip_one(SWAP(older, 0));
  return x;
}
static DWORD drawer(void *number)
{
  u32 mine = (u32)number;
  int has_com = co_init(0, 0) >= 0;                      /* the decoder's own thread, which gave the pictures to the renderer so far, has it too */
  direct_begin();
  while (mine == draw_run) {
    ADD(inside, 1); ADD(drawing, 1);                   /* before it takes the picture: whoever sees neither of them finds none that is on its way */
    int wait, newer;
    void *x = next_picture(&wait, &newer);
    int none = !x;
    on_way = 0;
    in_hand = x;
    if (x && gate && mine == draw_run) { drawn_no = number_of(x); draw(x, newer); }
    in_hand = 0;
    if (x) M(x, 2)(x);
    if (on_way) { u32 at = direct_seen(plane_is_ours); if (at) seen(direct_no, at); }      /* the decoder has its sample back meanwhile */
    ADD(drawing, -1); ADD(inside, -1);
    if (wait) Sleep(1); else if (none) WaitForSingleObject(draw_go, 100);
  }
  direct_end();
  if (has_com) co_end();
  return 0;
}
static void drawer_start(void)                         /* graph thread, before the filters run */
{
  apart = 0;
  if (!graph30_own_drawing) { LOG("[graph] the decoder draws its pictures itself, one after the other"); return; }
  drawn_no = 0;
  if (!draw_go) draw_go = CreateEventW(0, 0, 0, 0);
  if (draw_go) draw_thread = thread_start("drawing", drawer, (void *)ADD(draw_run, 1), 128 * 1024, DRAW_PRIORITY);
  if (draw_thread) apart = 1; else LOGE("[graph] no thread for the drawing, error %u: the decoder does it itself", GetLastError());
}
/* The picture is laid down, and the decoder goes on; or it waits until it is drawn. */
static void lay_down(void *sample, int wait)
{
  M(sample, 1)(sample);
  laid = 1;
  void *old = SWAP(waiting, sample);
  if (old && further()) old = SWAP(older, old);
  skip_one(old);
  SetEvent(draw_go);
  while (wait && gate && (waiting || (FENCE(), drawing))) Sleep(1);      /* in this order, the other way round than drawer() */
}
OURS hr m_picture(void *s, void *sample)
{
  (void)s;
  ADD(inside, 1);
  hr r = give_on(sample);
  ADD(inside, -1);
  return r;
}
/* ---- a second video in the same decoder ----
 * The unit has one video decoder, and the filter here has it. With graph30_two the pictures of both videos go into it in turns as one stream (turns.c), each with its number as its time. The filter gives
 * that time to the decoded picture (read in DecoderFilterH264.dll of an IHU 3.0: of the pictures that are on their way, the one with the earliest time is the next one). So the gate knows whose it is:
 * CarPlay's goes on to the renderer as ever, without its time; of the other one only the address is noted, for gauge.c, which has the unit's scaler draw it on the driver display.
 * Nothing of the second video is taken before some of CarPlay's own pictures have come back under their numbers. If anything is not as expected, the filters are let go as if the camera had come,
 * carplay.c begins anew, and then CarPlay is alone. */
volatile int graph30_two;
enum { TWO_PLACES = 33 };                              /* the decoder's filter takes no more places for pictures from its driver */
enum { TWO_SLOTS = 64, TWO_PROVEN = 8, TWO_WAIT = 32 };      /* pictures that are remembered; so many of CarPlay's have to come back first; so many of the second video may wait */
enum { TWO_LEVEL = 60, TWO_LEVEL_MS = 300 };           /* pictures: once in so many nothing may be on its way. If that does not come about by itself (3 to 6 are on their way in the car while CarPlay moves), nothing goes in until all are back, which
                                                        * takes a few ms each. If they do not come back in time the decoder has swallowed one: then each later picture has the number of the one before it, and nobody knows whose it is */
enum { TWO_TRIES = 2 };                                /* after so many breaks CarPlay stays alone until the app is opened anew */
static turns both;                                     /* for the graph thread */
static struct {
  volatile int on, broken, breaks, alone, never;       /* on: these filters get one stream of both. alone: no more tries; never: the second video does not fit in */
  volatile u32 run, proven, in, out, given, came, level, held, anew, oldest;      /* run: counts the beginnings; what was given for an earlier one is thrown away. in, out: the numbers of the last picture on each side; given, came: only of the second video */
  struct { volatile u32 second, number, kept; } slot[TWO_SLOTS];
  struct { volatile u32 number, at; } done[TWO_SLOTS];
  frame *head, *tail; u32 waits; int its_turn;         /* qm is held */
  HANDLE tell;
  struct { u32 at, came, left; } place[TWO_PLACES]; int places; u32 soonest, robbed;      /* see places_seen() */
} two = { .run = 1 };
static void two_break(const char *what)                /* any thread; the graph thread ends it */
{
  if (!two.on || two.broken) return;
  LOGE("[two] %s: CarPlay's picture begins anew", what);
  if (ADD(two.breaks, 1) >= TWO_TRIES) two.alone = 1;
  two.broken = 1;
}
void graph30_second_bad(void) { if (two.on) { two.alone = 1; two_break("the pictures are not decoded as they should be"); } }
static void two_anew(void) { two.anew = two.in; FENCE(); two.proven = 0; ADD(two.run, 1); }      /* the second video has to begin with a whole picture again. What went in before does not prove anything any more */
int graph30_second_never(void) { return two.never == TURNS_SIZES && !two.alone ? TWO_SIZES : two.never || two.alone; }
/* How soon does the decoder use a picture's place again when no later one needs that picture any more? Its chip decides that, and its program cannot be read here, so it is measured for the log. The driver
 * display's scaler reads the newest picture of the second video for some ms, and that one may be free as soon as the next one has come: with long-term pictures often only the newest one is kept without a gap */
static void places_seen(u32 at, u32 number, int second)      /* before two.came counts it */
{
  int i = 0;
  while (i < two.places && two.place[i].at != at) i++;
  if (i == TWO_PLACES) return;
  if (i == two.places) two.places++;
  else if (two.place[i].left) { u32 after = number - two.place[i].left; if (!two.soonest || after < two.soonest) two.soonest = after; }
  else if (two.place[i].came) two.robbed++;
  two.place[i].at = at; two.place[i].came = second ? two.came + 1 : 0; two.place[i].left = 0;
}
static void places_left(u32 number)                    /* two.oldest is new */
{
  for (int i = 0; i < two.places; i++) if (two.place[i].came && !two.place[i].left && (int)(two.place[i].came - 1 - two.oldest) < 0) two.place[i].left = number;
}
/* Where CarPlay's own pictures lie, for the driver display's mirror. The renderer still gets them as ever; the scaler only reads */
enum { FIRST_KEPT = 4 };
volatile int graph30_mirrors;
static u32 first_at[FIRST_KEPT]; static volatile u32 first_came;
int graph30_first_done(unsigned number, unsigned *at)
{
  u32 came = first_came; FENCE();
  if (!came || !two.on || two.broken) return 0;
  if (!number) number = came;
  if (came - number > 1) return 0;
  *at = first_at[number % FIRST_KEPT]; FENCE();
  return first_came - number <= 1 ? (int)number : 0;
}
/* A picture comes out of the decoder. 1: it is not CarPlay's, or nobody knows whose it is; the renderer must not have it */
static int two_took(void *sample)
{
  u32 a[2] = { 0, 0 }, b[2] = { 0, 0 };
  hr r = M(sample, 5, u32 *, u32 *)(sample, a, b);
  M(sample, 6, u32 *, u32 *)(sample, 0, 0);
  if (r < 0 || a[1] || !a[0] || a[0] - two.out - 1 >= two.in - two.out) { two_break("a picture has come out of the decoder without its number"); return two.given != 0; }
  u32 i = a[0] % TWO_SLOTS;
  two.out = a[0];
  u32 at = place_of(sample);
  if (at) places_seen(at, a[0], (int)two.slot[i].second);
  if (!two.slot[i].second) {
    if (at) { first_at[(first_came + 1) % FIRST_KEPT] = at; FENCE(); first_came++; if (graph30_mirrors && two.tell) SetEvent(two.tell); }
    if ((int)(a[0] - two.anew) > 0) ADD(two.proven, 1);
    return 0;
  }
  if (!at) { two_break("a picture of the second video has no address"); return 1; }
  two.done[two.came % TWO_SLOTS].number = two.slot[i].number; two.done[two.came % TWO_SLOTS].at = at; FENCE();
  lies_at(at, sample);
  two.oldest = two.came + 1 - two.slot[i].kept;        /* those before that are needed no more, and their places are free from now on: after a whole one all of them */
  FENCE();
  places_left(a[0]);
  two.came++;
  if (two.tell) SetEvent(two.tell);
  return 1;
}
unsigned graph30_second_run(void) { return two.on && !two.broken && !two.never && gate && state == G30_PICTURE && two.proven >= TWO_PROVEN ? two.run : 0; }
void graph30_second_tell(void *event) { two.tell = event; }
static void two_drop(void) { frame *x = 0; if (qm && take(qm, 100)) { x = two.head; two.head = two.tail = 0; two.waits = 0; ReleaseMutex(qm); } drop_list(x); }
static void ways_fresh(void) { memset((void *)number, 0, sizeof number); crowded = 0; ways_anew(); }      /* for new filters: what was on its way does not come any more */
static void two_fresh(void)                            /* for new filters: what was on its way does not come any more, and where the last ones lay is not theirs */
{
  two_drop();
  two.in = two.out = two.given = two.came = two.level = two.held = two.oldest = 0;
  two.places = 0; two.soonest = two.robbed = 0; first_came = 0; two_anew();
}
int graph30_second_give(unsigned run, const u8 *sets, u32 nsets, const u8 *p, u32 n, unsigned number)
{
  if (!run || run != graph30_second_run() || nsets + n > (u32)(P.w * P.h * 3)) return 0;
  frame *x = ihu_alloc(sizeof *x + nsets + n);
  if (!x) return 0;
  x->vt = frame_vt; x->refs = 1; x->n = nsets + n; x->no = number; x->run = run; x->second = 1;
  memcpy(x->d, sets, nsets); memcpy(x->d + nsets, p, n);
  int is = take(qm, 100);
  if (is && two.waits >= TWO_WAIT) { is = 0; ReleaseMutex(qm); }
  if (!is) { ihu_free(x); return 0; }
  if (two.tail) two.tail->next = x; else two.head = x;
  two.tail = x; two.waits++;
  ReleaseMutex(qm);
  SetEvent(qev);
  return 1;
}
int graph30_second_done(unsigned number, unsigned *at)
{
  u32 came = two.came; FENCE();
  for (u32 back = 0; back < SECOND_STAYS && back < came; back++) {
    u32 which = came - 1 - back, i = which % TWO_SLOTS;
    if (number && two.done[i].number != number) continue;
    number = two.done[i].number; *at = two.done[i].at; FENCE();
    return two.came - came + back < SECOND_STAYS && (int)(which - two.oldest) >= 0 ? (int)number : 0;
  }
  return 0;
}
static frame *next_one(void)                           /* qm is held. In turns, if both have something */
{
  frame *x = two.head;
  if (x && (!head || two.its_turn)) { two.head = x->next; if (!two.head) two.tail = 0; two.waits--; two.its_turn = 0; }
  else if ((x = head)) { head = x->next; if (!head) tail = 0; count--; whole -= !x->more; bytes -= x->n; two.its_turn = 1; }
  if (x) x->next = 0;
  return x;
}
static void say_head(const frame *x)                   /* of a picture that turns.c does not take: with its first bytes one can see what is new in it */
{
  enum { KIND = 31, SLICES = 5, SHOWN = 16 };
  char text[4 * SHOWN];
  for (u32 at = 0, l; at + 4 < x->n; at += 4 + l) {
    const u8 *p = x->d + at;
    l = (u32)p[0] << 24 | (u32)p[1] << 16 | (u32)p[2] << 8 | p[3];
    if (!l || l > x->n - at - 4) return;
    if ((p[4] & KIND) > SLICES) continue;
    LOG("[two] that picture is of %s video, %u bytes, and begins with %s", x->second ? "the second" : "CarPlay's", x->n, hex_text(text, sizeof text, p + 4, l, SHOWN));
    return;
  }
}
/* The same picture as a part of the common stream; the caller drops x. 0: it does not go into the decoder */
static frame *turned(const frame *x)                   /* graph thread */
{
  int whose = x->second ? TURNS_SECOND : TURNS_MAIN;
  u32 room = x->n + TURNS_MORE, n = 0;
  frame *y = x->more ? 0 : ihu_alloc(sizeof *y + room);
  if (x->first) { turns_begin(&both); two_anew(); }
  if (y) n = turns_picture(&both, whose, x->d, x->n, y->d, room);
  if (!n && y && x->key && both.n) {                   /* CarPlay's own whole one, with other settings: all begins anew with it */
    LOG("[two] %s: the common stream begins anew", both.why);
    turns_begin(&both); two_anew();
    n = turns_picture(&both, whose, x->d, x->n, y->d, room);
  }
  if (!n) {
    if (y) ihu_free(y);
    const char *what = !y ? "a picture has come in parts, or there is no memory" : both.why;
    if (y) say_head(x);
    if (!x->second) { if (!y || both.never) two.alone = 1; two_break(what); return 0; }
    LOG("[two] the second video needs a whole picture: %s", what);
    two.never |= both.never; both.never = 0;
    turns_leave(&both); ADD(two.run, 1);
    return 0;
  }
  if (two.in == two.out) two.level = two.in;
  else if (two.given && two.in - two.level > TWO_LEVEL) {
    u32 t = GetTickCount();
    while (two.in != two.out && !quit && !two.broken && gate && GetTickCount() - t < TWO_LEVEL_MS) Sleep(1);
    two.held++;
    if (two.in != two.out) { ihu_free(y); if (gate && !quit) two_break("the decoder has not given a picture back"); return 0; }
    two.level = two.in;
  }
  y->vt = frame_vt; y->refs = 1; y->n = n; y->no = y->time = two.in + 1; y->key = both.n == 1; y->first = x->first; y->more = 0; y->came = x->came; y->due = x->due;
  two.slot[y->time % TWO_SLOTS].second = x->second; two.slot[y->time % TWO_SLOTS].number = x->no; two.slot[y->time % TWO_SLOTS].kept = (u32)both.video[TURNS_SECOND].recent; FENCE();
  two.in = y->time; two.given += x->second;
  return y;
}
static hr give_on(void *sample)
{
  u8 *d = 0;
  if (!sample) return E_PTR;
  if (two.on && two_took(sample)) return 0;
  trace(PATH_OUT);
  I.decoded++;
  number_is(sample, ways_out(GetTickCount()) + 1);     /* from 1 on: 0 is none */
  has_place(sample);
  if (!I.bytes) { I.bytes = (u32)M(sample, 11)(sample); LOG("[graph] the first picture has come out of the decoder: it holds %u bytes", I.bytes); }
  if (!gate) return 0;
  if (capture) {                                       /* no renderer: copy the picture out for the GL path instead of passing it on */
    u32 luma_rows = ((u32)P.h + 31) & ~31u;
    if (skipped()) return 0;
    if (I.bytes != 4 && I.bytes < DECODER_STRIDE * luma_rows * 3 / 2) { fail("the decoded sample is neither an address nor a full frame", (hr)I.bytes); return 0; }
    if (M(sample, 3, u8 **)(sample, &d) < 0 || !d) { if (!I.fails++) LOGE("[graph] the decoded picture has no data"); return 0; }
    const u8 *base = I.bytes == 4 ? *(const u8 *const *)d : d;    /* an address of the bytes, or the bytes themselves */
    if (!base) { if (!I.fails++) LOGE("[graph] the decoded picture's address is null"); return 0; }
    if (!frame_readable(base, DECODER_STRIDE, luma_rows)) { if (!I.fails) LOGE("[graph] the decoded picture cannot be read: base %x, stride %u, luma rows %u", (unsigned)base, (unsigned)DECODER_STRIDE, luma_rows); if (ADD(I.fails, 1) >= 30) fail("the decoded pictures cannot be read", 0); return 0; }
    if (!video_from_graph(base, DECODER_STRIDE, luma_rows)) return 0;   /* no memory for the drawing buffers: do not count it or move on */
    I.fails = 0;
    if (!I.drawn++) LOG("[graph] the first picture is copied from the decoder: address %x, stride %u, luma rows %u, crop %dx%d, memory ok", (unsigned)base, (unsigned)DECODER_STRIDE, luma_rows, P.wide, P.h);
    if (state == G30_READY) state = G30_PICTURE;
    return 0;
  }
  int wait = in_turn();
  if (wait && skipped()) return 0;
  if (!apart) return draw(sample, 0);
  lay_down(sample, wait || I.decoded == I.renewed_at + 1);      /* the first one of these filters: see above. What the renderer says about it is counted in draw(); the decoder would end for good if it heard of it */
  return 0;
}
OURS hr m_pictures(void *s, void **a, int n, int *done) { if (!a || !done) return E_PTR; *done = 0; for (int i = 0; i < n; i++) { hr r = m_picture(s, a[i]); if (r) return r; ++*done; } return 0; }
DOOR(m_ask) DOOR(m_join) DOOR(m_part) DOOR(m_peer) DOOR(m_type) DOOR(m_info) DOOR(m_way) DOOR(m_name) DOOR(m_takes) DOOR(m_types) DOOR(m_inside)
DOOR(m_end) DOOR(m_flush) DOOR(m_flushed) DOOR(m_noalloc) DOOR(m_alloc) DOOR(m_wants) DOOR(m_picture) DOOR(m_pictures)

static void tables(void)
{
  void *a[19] = { D(s_ask), D(s_hold), D(s_drop), D(s_data), D(s_size), D(s_time), D(s_yes), D(s_key), D(s_yes), D(s_no), D(s_yes), D(s_size), D(s_yes), D(s_type), D(s_yes), D(s_first), D(s_yes), D(s_number), D(s_yes) };
  void *b[18] = { D(o_ask), D(o_one), D(o_one), D(o_not), D(o_not), D(o_part), D(o_peer), D(o_type), D(o_info), D(o_way), D(o_name), D(o_takes), D(o_not), D(o_not), D(o_ok), D(o_ok), D(o_ok), D(o_ok) };
  void *c[18] = { D(m_ask), D(o_one), D(o_one), D(o_not), D(m_join), D(m_part), D(m_peer), D(m_type), D(m_info), D(m_way), D(m_name), D(m_takes), D(m_types), D(m_inside), D(m_end), D(m_flush), D(m_flushed), D(o_ok) };
  void *d[9] = { D(m_ask), D(o_one), D(o_one), D(m_noalloc), D(m_alloc), D(m_wants), D(m_picture), D(m_pictures), D(o_ok) };
  memcpy(frame_vt, a, sizeof a); memcpy(src_vt, b, sizeof b); memcpy(mid_vt, c, sizeof c); memcpy(mem_vt, d, sizeof d);
  src.vt = src_vt; mid.pin = mid_vt; mid.mem = mem_vt;
}

/* ---- joining and letting go, on the graph thread ---- */
static hr (*co_make)(const guid *, void *, u32, const guid *, void *);
static struct { int com; HANDLE dll[2]; void *graph, *dec, *ren, *din, *dout, *rin, *dmem; } G;
static void *renderer(void) { return G.ren; }

int graph30_with_renderer(renderer_use *use, void *about)
{
  if (!gate) return -1;                                /* `inside` is not touched then: graph30_open takes it for a picture that never came back */
  ADD(inside, 1); ADD(lent, 1);                        /* down() waits for that before it stops or gives back anything */
  int r = gate && G.ren ? use(G.ren, readable, about) : -1;
  ADD(lent, -1); ADD(inside, -1);
  return r;
}

/* The camera and a call end our picture on the video plane, and it takes the phone two seconds to send a new one. Until then the window shows the last one,
 * which is copied out of the decoder's memory right before the filters go (idea: nis057489's CarPlay Full, whose window has the pictures anyway). NOT seen in a car:
 * whether this program may read that memory. So it is asked first whether all of it can be read, and tried once while all is quiet (TRIED_AFTER): the log tells then
 * how it went, and a program that ends in it does not do it again, see video_keep(). */
enum { TRIED_AFTER = 90 };                             /* pictures */
static void keep_last(int trial)                       /* graph thread. trial: only to see whether it works; the picture is still up, so nothing stays */
{
  u32 at = last_at, luma_rows = ((u32)P.h + 31) & ~31u, all = DECODER_STRIDE * luma_rows * 3 / 2, t = GetTickCount();
  if (!at || !G.dec || capture || ended || !video_keep_may()) return;      /* none was up, or the filters have gone already: an older one stays as it is */
  if (!trial) last_at = 0;                             /* the phone sends nothing while nothing moves: it may remain the last one */
  int may = readable((const u8 *)at, all), kept = video_keep(may ? (const u8 *)at : 0, DECODER_STRIDE, luma_rows);
  LOG("[graph] the last picture %s%s: it is at %x, %u bytes, after %u ms", kept ? "is kept" : may ? "is not kept" : "cannot be read", trial ? ", as a trial" : "", at, all, GetTickCount() - t);
  if (!may) video_keeps_none = 1;                      /* so it was each time in a car: such an address means nothing to a program. Not asked again in this run */
  if (trial) video_keep(0, 0, 0);                      /* else an old one would be there for a moment when the camera comes */
}

/* as it is registered; otherwise straight from the unit's own file, and nothing is written in the registry */
static int make(const guid *c, const wchar_t *file, int i, void **out)
{
  hr (*get)(const guid *, const guid *, void *);
  void *fac = 0;
  *out = 0;
  hr r = co_make(c, 0, 1, &IFILTER, out);
  if (r >= 0 && *out) return 1;
  LOG("[graph] %S is not registered (%x): taken from the file", file, (unsigned)r);
  *out = 0;
  if (!(G.dll[i] = LoadLibraryW(file)) || !(get = GetProcAddressW(G.dll[i], L"DllGetClassObject"))) return 0;
  r = get(c, &IFACTORY, &fac);
  if (r < 0 || !fac) return 0;
  r = M(fac, 3, void *, const guid *, void *)(fac, 0, &IFILTER, out);
  let_go(&fac);
  return r >= 0 && *out;
}
static void *pin(void *filter, u32 way)
{
  void *e = 0, *p;
  u32 n, d;
  if (M(filter, 10, void *)(filter, &e) < 0 || !e) return 0;
  for (int i = 0; i < 8; i++) {
    p = 0; n = 0;
    if (M(e, 3, u32, void *, u32 *)(e, 1, &p, &n) || !p) break;
    d = 9;
    if (M(p, 9, u32 *)(p, &d) >= 0 && d == way) { let_go(&e); return p; }
    let_go(&p);
  }
  let_go(&e);
  return 0;
}
#define TRY(t, x) do { hr r_ = (x); if (r_ < 0) { fail(t, r_); return 0; } } while (0)
#define HAVE(t, x) do { if (!(x)) { fail(t, 0); return 0; } } while (0)

/* Log the media types a pin lists - IPin::EnumMediaTypes (slot 12), IEnumMediaTypes::Next (slot 3) - so a car run shows
 * exactly what the decoder can put out. The enumerated types are left to leak: a handful of small structs an open, a diagnostic. */
static void list_types(void *p, const char *who)
{
  void *e = 0;
  int i = 0;
  if (M(p, 12, void *)(p, &e) < 0 || !e) { LOG("[graph] %s lists no types", who); return; }
  for (; i < 16; i++) {
    media_type *mt = 0; u32 got = 0;
    if (M(e, 3, u32, void *, u32 *)(e, 1, &mt, &got) != 0 || !mt) break;
    const video_info *v = (mt->p && mt->n >= sizeof(video_info) && is(&mt->format, &VIDEO2)) ? mt->p : 0;
    LOG("[graph] %s type %d: subtype %x, fourcc %x, %dx%d", who, i, mt->sub.a, v ? v->four : 0, v ? v->w : 0, v ? v->h : 0);
  }
  let_go(&e);
  if (!i) LOG("[graph] %s listed nothing", who);
}

/* the stream as the decoder is told of it, and its pictures as it would offer them */
static void stream_type(void)
{
  type(&t_in, &v_in, &H264, 0x31637661, (u32)(P.told * P.h * 3));     /* 'avc1' */
  v_in.w = P.told; v_in.target[2] = v_in.source[2] = (u32)P.told; v_in.target[3] = v_in.source[3] = (u32)P.h;
  type(&t_dec, &v_dec, &NV2X, NV2X_CODE, (u32)P.told * (((u32)P.h + 31) & ~31u) * 3 / 2);
  v_dec.w = P.told;
}

/* The plain join failed: ask the renderer itself what it takes and try the join with each - as the renderer lists it, and
 * again at the stream's own full size with that subtype. The software path proves the screen does 748x856, so a type the
 * renderer accepts at that size exists; this finds it. The first join that takes wins; every attempt is logged so even a
 * run that joins nothing still shows exactly what the renderer wanted. */
static hr scan_join(void)
{
  void *e = 0;
  hr r = (hr)0x80004005;
  if (M(G.rin, 12, void *)(G.rin, &e) < 0 || !e) { LOG("[graph] the renderer lists no types to scan"); return r; }
  for (int i = 0; i < 16; i++) {
    media_type *mt = 0, ts, td; video_info vs, vd; u32 got = 0;
    if (M(e, 3, u32, void *, u32 *)(e, 1, &mt, &got) != 0 || !mt) break;
    guid sub = mt->sub;
    const video_info *v = (mt->p && mt->n >= sizeof(video_info) && is(&mt->format, &VIDEO2)) ? mt->p : 0;
    u32 four = v ? v->four : sub.a;
    scan_type = mt;
    r = M(G.dout, 3, void *, const media_type *)(G.dout, &mid.pin, mt);
    LOG("[graph] scan %d: the renderer's type as listed (subtype %x, fourcc %x, %dx%d) joins: %x", i, sub.a, four, v ? v->w : 0, v ? v->h : 0, (unsigned)r);
    if (r >= 0) break;
    type(&ts, &vs, &sub, four, v_out.image);           /* the renderer is offered the picture's own width, the decoder the one it was told */
    vs.w = P.wide; vs.ax = (u32)P.ax; vs.ay = (u32)P.ay;
    type(&td, &vd, &sub, four, v_dec.image);
    vd.w = P.told;
    scan_type = &ts;
    r = M(G.dout, 3, void *, const media_type *)(G.dout, &mid.pin, &td);
    LOG("[graph] scan %d: that subtype at %dx%d joins: %x", i, P.wide, P.h, (unsigned)r);
    if (r >= 0) break;
  }
  scan_type = 0;
  let_go(&e);
  return r;
}

/* What is shown of the stream: `wide` columns and all rows, as large as fits the place, in their own shape. */
static int gcd(int a, int b) { while (b) { int c = a % b; a = b; b = c; } return a; }
static void shape(int wide)
{
  P.wide = wide;
  P.dw = P.pw & ~3; P.dh = (P.dw * P.h / wide) & ~3;       /* the renderer wants multiples of 4 */
  if (P.dh > (P.ph & ~3)) { P.dh = P.ph & ~3; P.dw = (P.dh * wide / P.h) & ~3; }
  int g = gcd(P.dw * P.h, P.dh * wide);
  P.ax = P.dw * P.h / g; P.ay = P.dh * wide / g;
  type(&t_out, &v_out, &NV2X, NV2X_CODE, (u32)wide * (((u32)P.h + 31) & ~31u) * 3 / 2);
  v_out.w = wide; v_out.ax = (u32)P.ax; v_out.ay = (u32)P.ay;
  rows = P.dh;
}
static hr join(void)                                   /* the decoder to the renderer, in the shape that is set */
{
  STEP("joining the decoder to the renderer: %d columns, %d rows", P.wide, P.h);
  hr r = M(G.dout, 3, void *, const media_type *)(G.dout, &mid.pin, 0), q;
  if (r >= 0) return r;
  q = M(G.dout, 3, void *, const media_type *)(G.dout, &mid.pin, &t_dec);
  LOG("[graph] joining: %x without a type, %x with the decoder's", (unsigned)r, (unsigned)q);
  return q;
}
/* If the whole picture does not join, a narrower one says why. 704 columns of 856 rows stay below the 1,843,200 that DTDVideoRenderer.dll holds, at three
 * bytes a point (OpenIHU's REN-1 raises that number); 640 columns were seen in a car. They are the left ones, so that the address the renderer gets is
 * the decoder's own and a finger still means the same place. Joining does not touch the display. */
static const int PART[] = { 704, 640 };
static hr join_part(void)
{
  hr r = (hr)0x80004005;
  if (P.all_wide > P.pw) return r;                     /* a picture finer than its place: a part of it would be shown too large */
  for (unsigned i = 0; i < sizeof PART / sizeof *PART; i++) {
    if (PART[i] >= P.all_wide) continue;
    shape(PART[i]);
    if ((r = join()) >= 0) { LOG("[graph] only a part of the picture joins: %d columns of %d", P.wide, P.all_wide); return r; }
  }
  shape(P.all_wide);
  return r;
}

static int build(void)
{
  HANDLE o = LoadLibraryW(L"ole32.dll");
  u32 lines = (u32)(P.h + 31) & ~31u;
  void *x;
  HAVE("ole32.dll is missing", o);
  co_init = GetProcAddressW(o, L"CoInitializeEx"); co_end = GetProcAddressW(o, L"CoUninitialize");
  co_make = GetProcAddressW(o, L"CoCreateInstance"); co_alloc = GetProcAddressW(o, L"CoTaskMemAlloc");
  HAVE("COM is missing", co_init && co_end && co_make && co_alloc);
  hr r = co_init(0, 0);
  LOG("[graph] COM on this thread: %x", (unsigned)r);
  if (r >= 0) G.com = 1; else if (r != (hr)0x80010106) TRY("COM does not start", r);
  r = co_make(&C_GRAPH, 0, 1, &IGRAPH, &G.graph);
  if (r >= 0 && !G.graph) r = (hr)0x80004005;
  TRY("no filter graph can be made", r);
  HAVE("the unit's decoder is not found", make(&C_DEC, L"\\Windows\\DecoderFilterH264.dll", 0, &G.dec));
  if (ask(G.dec, &IBAG, &x) >= 0 && x) {               /* the number is pointed at */
    u32 one = 1, v[4] = { 0, 0, 0, 0 };
    v[2] = (u32)&one;
    r = M(x, 4, const wchar_t *, void *)(x, L"DecMode", v);
    let_go(&x);
    LOG("[graph] the decoder's mode is set: %x", (unsigned)r);
  }
  HAVE("the unit's renderer is not found", make(&C_REN, L"\\Windows\\DTDVideoRenderer.dll", 1, &G.ren));
  TRY("the decoder does not go into the graph", M(G.graph, 3, void *, const wchar_t *)(G.graph, G.dec, L"AA+ H264"));
  TRY("the renderer does not go into the graph", M(G.graph, 3, void *, const wchar_t *)(G.graph, G.ren, L"AA+ picture"));
  HAVE("the decoder has no way in", G.din = pin(G.dec, 0));
  stream_type();
  STEP("the decoder is given the stream's type: %dx%d, told as %d wide", P.w, P.h, P.told);
  r = M(G.din, 4, void *, const media_type *)(G.din, &src, &t_in);
  if (r < 0 && P.told != P.w) {
    LOG("[graph] the decoder does not take a stream told as %d wide (%x); now the true width", P.told, (unsigned)r);
    P.told = P.w; stream_type();
    r = M(G.din, 4, void *, const media_type *)(G.din, &src, &t_in);
  }
  TRY("the decoder does not take the stream", r);
  src.peer = G.din; M(G.din, 1)(G.din);
  LOG("[graph] the decoder takes a stream of %dx%d, told as %d wide", P.w, P.h, P.told);
  HAVE("the decoder has no way out", G.dout = pin(G.dec, 1));
  HAVE("the renderer has no way in", G.rin = pin(G.ren, 0));
  mid.to = G.rin;
  TRY("the renderer takes no pictures from memory", ask(G.rin, &IMEMIN, &mid.to_mem));
  r = join();
  if (r < 0) r = join_part();
  if (r < 0 && !contended) { STEP("no shape joins; scanning what each side offers"); list_types(G.dout, "the decoder puts out"); r = scan_join(); }
  LOG("[graph] the decoder offers %ux%u, %u bytes a picture, type %x; joined to the renderer: %x", I.offered[1], I.offered[2], I.offered[3], I.offered[0], (unsigned)r);
  if (r < 0 && contended) { fail("another player still has the decoder, and the renderer does not join", r); return 0; }     /* and so the decoder is never run beside it */
  if (r < 0) {
    /* The renderer will not take the stream at this size. Keep the decode - it works - and draw the pictures ourselves: the
     * decoder feeds our own pin as a terminal sink (mid, now in capture mode, answers the connection itself instead of passing
     * it to the renderer), m_picture copies each NV12 picture into video.c, and the app's GL path shows it full-screen. The
     * graph is run filter by filter, never as a whole (see begin), so a decoder with no renderer downstream still runs. */
    capture = 1; two.on = 0; FENCE();                  /* without a renderer there is no scaler, and nothing has gone in yet */
    r = M(G.dout, 3, void *, const media_type *)(G.dout, &mid.pin, &t_dec);     /* our NV2X type first, so the copy's stride and layout are the ones we expect */
    if (r < 0) r = M(G.dout, 3, void *, const media_type *)(G.dout, &mid.pin, 0);
    LOG("[graph] capture mode: the decoder feeds our own pin (join %x, offered %ux%u, %u bytes, type %x)", (unsigned)r, I.offered[1], I.offered[2], I.offered[3], I.offered[0]);
    TRY("the decoder will not feed the capture pin either", r);
    /* only a full NV2X frame of the size we asked for is safe to copy at the 2048 pitch; any other type or size would read past the buffer */
    HAVE("capture: the decoder offers a type or size we cannot copy", I.offered[0] == NV2X.a && I.offered[1] == (u32)P.told && I.offered[2] >= (u32)P.h && I.offered[2] <= lines);
  } else {
    /* seen in a car when another program had just been ended with its picture up: half the width, and no joining */
    HAVE("the decoder offers another size than the stream's", !I.offered[1] || (I.offered[1] == (u32)P.told && I.offered[2] >= (u32)P.h && I.offered[2] <= lines));
  }
  TRY("the decoder takes no pictures from memory", ask(G.din, &IMEMIN, &G.dmem));
  return 1;
}
/* All that may touch the display waits until the plane is up: place, way of drawing, and the start. Until then the filters are only joined. */
static int begin(void)
{
  void *x;
  hr r, q;
  if (ask(G.ren, &IBASICV, &x) >= 0 && x) {
    r = M(x, 31, int, int, int, int)(x, 0, 0, P.dw, P.dh);     /* left, top, width, height */
    let_go(&x);
    LOG("[graph] the picture's place 0,0 %dx%d, shape %d:%d: %x", P.dw, P.dh, P.ax, P.ay, (unsigned)r);
    TRY("the renderer refuses the picture's place", r);
  }
  if (ask(G.ren, &IWINDOW, &x) >= 0 && x) {            /* 0, then 5, as the unit's players set it */
    int got = -1;
    r = M(x, 9, int)(x, 0); q = M(x, 9, int)(x, 5);
    M(x, 10, int *)(x, &got);
    let_go(&x);
    LOG("[graph] the way of drawing: %x %x, now %d", (unsigned)r, (unsigned)q, got);
  }
  drawer_start();
  STEP("the decoder gets ready");
  TRY("the decoder does not get ready", M(G.dec, 5)(G.dec));     /* each filter by itself: the graph's own start stood still on such a unit */
  STEP("the renderer gets ready");
  TRY("the renderer does not get ready", M(G.ren, 5)(G.ren));
  STEP("the decoder runs");
  TRY("the decoder does not run", M(G.dec, 6, u32, u32, u32)(G.dec, 0, 0, 0));
  STEP("the renderer runs");
  TRY("the renderer does not run", M(G.ren, 6, u32, u32, u32)(G.ren, 0, 0, 0));
  return 1;
}
static int begin_capture(void)                         /* capture mode: only the decoder, by itself; no plane, no renderer */
{
  STEP("the decoder gets ready, without a renderer");
  TRY("the decoder does not get ready", M(G.dec, 5)(G.dec));
  STEP("the decoder runs, without a renderer");
  TRY("the decoder does not run", M(G.dec, 6, u32, u32, u32)(G.dec, 0, 0, 0));
  return 1;
}
enum { INSIDE_MS = 500, INSIDE_POLL_MS = 5 };
static int left_behind;                                /* so often filters have been left as they were: the decoder stays open for as long as this program is there */
static int down(void)                                  /* the renderer first: it lets go of a decoder that waits in it. 1: all is given back, and nothing was left behind earlier */
{
  int drawn = 1;                                       /* drawer() has ended, or there was none */
  gate = 0; FENCE();
  for (int i = 0; lent && i < INSIDE_MS / INSIDE_POLL_MS; i++) Sleep(INSIDE_POLL_MS);      /* the scaler reads the decoder's memory through the renderer; the next one is not let in any more */
  ADD(draw_run, 1);                                    /* it ends after the picture that it is drawing */
  if (draw_go) SetEvent(draw_go);
  if (G.ren) M(G.ren, 4)(G.ren);
  if (draw_thread) { drawn = !WaitForSingleObject(draw_thread, INSIDE_MS); CloseHandle(draw_thread); draw_thread = 0; }
  drop_waiting();
  int stops = G.dec && drawn && !lent;
  if (stops) M(G.dec, 4)(G.dec);                       /* only now: it does not know that drawer() reads its memory, and may give that back. If that goes on, it is left running */
  for (int i = 0; inside && i < INSIDE_MS / INSIDE_POLL_MS; i++) Sleep(INSIDE_POLL_MS);
  int busy = inside || !drawn;                         /* looked at once: who gets out of there only after this has not let the decoder be stopped. Until 0.19.0 that decoder was given back while it still ran, if the map was just being
                                                        * drawn when the iPhone went. This, and draw()'s look at mid.to_mem, are from Stormbreaker 0.3.1 */
  if (G.dec && !stops && !busy) M(G.dec, 4)(G.dec);
  drop_waiting();                                      /* laid down when drawer() had ended already */
  if (busy) {                              /* never seen. What it is using is not given back then */
    fail("a picture is still on its way through the filters", 0);
    memset(&G, 0, sizeof G); src.peer = 0; mid.to = 0; mid.to_mem = 0;
    left_behind++;
    return 0;
  }
  if (G.graph) { if (G.rin) M(G.graph, 9, void *)(G.graph, G.rin); if (G.dout) M(G.graph, 9, void *)(G.graph, G.dout); if (G.din) M(G.graph, 9, void *)(G.graph, G.din); }
  let_go(&src.peer);
  if (G.graph && G.ren) M(G.graph, 4, void *)(G.graph, G.ren);
  if (G.graph && G.dec) M(G.graph, 4, void *)(G.graph, G.dec);
  let_go(&mid.to_mem); let_go(&G.dmem); let_go(&G.rin); mid.to = 0; let_go(&G.dout); let_go(&G.din); let_go(&G.ren); let_go(&G.dec); let_go(&G.graph);
  if (G.com) co_end();
  G.com = 0;
  for (int i = 0; i < 2; i++) { if (G.dll[i]) FreeLibrary(G.dll[i]); G.dll[i] = 0; }
  return !left_behind;
}

/* ---- on the screen and off it ---- */
static int hide(void)                                  /* any thread. The renderer lock covers the gate/on transition; 1: the display has left the picture's mode */
{
  frame *old = 0;
  int mine = !pm || take(pm, 150);                     /* a thread that is stuck in show is not waited for */
  int was = gate || lit || on;                         /* what waits for its place is kept: the phone is often faster than the window */
  gate = 0; lit = 0; FENCE();
  if (state == G30_PICTURE) state = G30_READY;
  if (mine && on) { on = !plane_hide(mode); LOG("[graph] the picture is taken off the screen: the display %s", on ? "does NOT leave its mode yet" : "is as it was"); if (!on) note(JOINED); }
  if (mine && pm) ReleaseMutex(pm);
  if (was && qm && take(qm, 50)) { old = take_all(); need_key = 1; ReleaseMutex(qm); drop_list(old); }
  return mine && !on;
}
static int show(int old)
{
  int ok = 0;
  if (!take(pm, 150)) return 0;
  up_w = want_w; FENCE();
  up_x = want_x; up_y = want_y; up_h = want_h; FENCE();
  if (!on && gate && up_w > 0 && up_w == want_w && plane_mode() == old) {     /* the camera may have come since: its surface is the same one */
    mode = old; on = 1; FENCE();
    note(old);
    ok = plane_show(old, up_x, up_y, up_w, up_h);
    LOG("[graph] the picture is put on the screen at %d,%d %dx%d, the mode was %d: %s", up_x, up_y, up_w, up_h, old, ok ? "up" : "refused, and undone");
    if (!ok || !gate) { on = !plane_hide(old); if (!on) note(JOINED); ok = 0; }     /* a hide that came meanwhile wins */
  }
  if (ok) { been_up = 1; lit = 1; up_at = GetTickCount(); up_fed = I.fed; }
  ReleaseMutex(pm);
  return ok;
}
/* What plane_hide has left up is taken away once the display is in its old mode again, or in ours, if that is what the camera gives back: then it is
 * put back from here. Any thread but Qt's, now and then. */
void graph30_tidy(void)
{
  if (!left_up || on) return;
  int m = plane_mode();
  if ((m != mode && m != PLANE_MODE) || !take(pm, 150)) return;
  if (left_up && !on) { plane_hide(mode); LOG("[graph] the display is in mode %d again: what was left of the picture %s", m, left_up ? "stays for now" : "is taken away"); }
  ReleaseMutex(pm);
}
/* The filters are let go while something else has the display. Kept ones refused the pictures afterwards, eight times of eighteen in aaayd's car, and
 * new ones took them every time. Nothing is joined again here: once the old mode is back graph30_wants_key says so, and carplay.c begins anew. */
static volatile int away;
static void part(int m)                                /* graph thread */
{
  if (away || on) return;
  STEP("letting the filters go, as the display is in mode %d", m);
  enter(); keep_last(0); int all = down(); leave();
  started = 0; away = 1; waits = m;
  if (all) note(GONE);                                 /* else the decoder is still open, and is left alone until the unit has restarted */
}
/* New filters in the place of these, in the same stream. The unit's renderer shows a picture by a swap, which the display has to carry out. If one does not come about in time, the renderer notes that and
 * refuses whatever follows, and only a new one is without that note (READ in DTDVideoRenderer.dll of an IHU 3.0). That is what becomes of it when its plane goes away and comes back: the kept filters refused the
 * first picture two times of two, and so CarPlay ended in the home tile (car logs, 29 December 2026). In all logs so far new ones took it, a hundred times of a hundred. Joining them takes about 50 ms. */
static void renew(void)                                /* graph thread; the plane is away, and the display is free */
{
  u32 t = GetTickCount();
  STEP("new filters, as the picture was away");
  int before = left_behind;                            /* by an earlier opening: that says nothing about these */
  enter(); down(); started = 0; leave();
  if (left_behind != before) { fail("the filters before these do not go", 0); return; }
  if (quit || ended) return;
  two_fresh(); ways_fresh();
  last_at = 0; I.fails = 0; I.renewed++; I.renewed_at = I.decoded;
  enter(); int joined = build(); leave();
  if (joined && capture) { capture = 0; fail("the renderer does not join a second time", 0); }      /* video.c goes by what there was at the opening */
  if (state != G30_FAILED) LOG("[graph] new filters are there after %u ms, for the %u. time in this stream", GetTickCount() - t, I.renewed);
  if (qev) SetEvent(qev);                              /* a picture may be waiting already */
}
int graph30_covered(void) { return left_up; }          /* until graph30_tidy has seen the display given back */
/* Is the display somebody else's now? After our picture has been up, any other mode than the one from before it may be the camera's, however long it stays. It may
 * also be a new mode of the car's (never seen: it was 2 each time), but that is not guessed: it counts as free once CarPlay is asked for anew. As in nis057489's
 * CarPlay Core. */
static int others(int m) { return m == PLANE_MODE || m == FILM_MODE || left_up || (been_up && m != mode); }
void graph30_anew(void) { if (!on && !left_up) been_up = 0; }
/* It is fed and shows nothing: that is the end of this try. If nothing even came out, the width it was told may be why. */
enum { SILENT_FED = 10, SILENT_MS = 6000 };
static void watch(u32 t)
{
  if (!started || state != G30_READY || I.fed - up_fed < SILENT_FED || t - up_at <= SILENT_MS) return;
  FENCE();
  if (!gate) return;                                   /* hide() on another thread is just taking the picture away: it ends `gate` before it changes `state`. Found by kaamo5 (Lysview) */
  if (odd_width(P.w) && !I.decoded) { tell_true = tell_true == P.w ? 0 : P.w; LOG("[graph] nothing came out of the decoder: the next try tells it %s", tell_true ? "the true width" : "the other width"); other_width = tell_true != 0; }
  fail("pictures go into the decoder and none comes out", 0);
}
/* Only the place's height is another: the iPhone draws in the upper part of its picture, and the rest is to be ours. The surface stays up, and the pictures go on. Taken away and put up again it would
 * need a whole picture, and for that carplay.c begins the stream anew. If the unit does not follow, the lower part stays black, as before. Not seen in a car yet (29 December 2026) */
static void other_height(void)
{
  int h = want_h;
  if (!take(pm, 150)) return;                          /* the next round */
  if (on && gate && made && h > 0 && plane_mode() == PLANE_MODE) {
    f.show(surface, up_x, up_y, up_w, h, 0, 0, 0, 0);
    up_h = h;
    LOG("[graph] the picture's place is %d high now", h);
  }
  ReleaseMutex(pm);
}
/* each round of the graph thread: is the picture wanted, may it be up, and is the display still ours */
static void guard(void)
{
  static u32 looked;
  u32 t = GetTickCount();
  int s = state, m;
  if (!want_w) { if (on || gate) hide(); return; }
  if (on && want_x == up_x && want_y == up_y && want_w == up_w && want_h != up_h) other_height();
  else if (on && (want_x != up_x || want_y != up_y || want_w != up_w || want_h != up_h)) hide();
  if (t - looked < 100) return;
  looked = t;
  m = plane_mode();
  if (m >= 0 && m != PLANE_MODE && m != FILM_MODE && m != mode && !aside) aside = 1;
  if (on) {
    if (m != PLANE_MODE) { LOG("[graph] the display went to mode %d: the picture steps aside", m); aside = 1; hide(); part(m); }
    else watch(t);
    return;
  }
  if (s != G30_READY && s != G30_PICTURE) return;
  if (m < 0 || m == PLANE_MODE || m == FILM_MODE || (aside && m != mode)) {
    if (waits != m) { waits = m; LOG("[graph] the display is in mode %d, which is another's: the picture waits", m); }
    return;
  }
  waits = -2; aside = 0;
  if (started && !capture) { renew(); looked = 0; return; }      /* these have shown pictures, and their plane has been away since */
  if (need_key || away) return;                        /* and the gate stays closed: nothing may reach the renderer before its plane is up */
  if (!I.plane_told) { I.plane_told = 1; STEP("the plane comes up"); return; }     /* that took time: the mode is read anew before anything is shown */
  gate = 1; FENCE();
  show(m);
  if (!want_w) hide();
}
int graph30_wants_key(void)
{
  u32 t = GetTickCount();
  int s = state;
  if ((!want_w && !capture) || (!need_key && !away) || waits != -2 || (s != G30_READY && s != G30_PICTURE)) { key_since = 0; return 0; }     /* capture never gets a place (want_w stays 0), but still needs whole pictures */
  if (!key_since) { key_since = t ? t : 1; return 0; }
  if (t - key_since < 1000 || (key_asked && t - key_asked < 3000)) return 0;
  if (++key_asks > 5) { fail("the phone sends no whole picture", 0); return 0; }
  key_asked = t ? t : 1;
  return 1;
}
void graph30_place(int x, int y, int w, int h)
{
  if (w <= 0 || h <= 0) {
    want_w = 0; aside = 0;
    if (qev) SetEvent(qev);                 /* the graph thread hides without blocking Qt */
    if (!thread) hide();
    return;
  }
  if (want_w == w && want_x == x && want_y == y) { want_h = h; FENCE(); if (qev) SetEvent(qev); return; }      /* so that guard() never sees it unwanted in between */
  want_w = 0; FENCE(); want_x = x; want_y = y; want_h = h; FENCE(); want_w = w; FENCE();
  if (qev) SetEvent(qev);
}

/* The renderer refuses one after the other: see renew(). Its plane goes away then, new filters are made, and carplay.c gets a whole picture. If that does not help either, all ends as ever, in draw() or run(). */
enum { SPOILED = 3, SPOILED_TIMES = 3, SPOILED_OVER = 300 };      /* refused in a row; so often, unless so many pictures were taken since */
static int spoiled(u32 bad)                            /* bad: what the decoder refused in a row: if it draws itself it hears of the first refusal, and refuses everything itself */
{
  if (!gate || capture || !I.fails || I.fails + bad < SPOILED) return 0;
  if (I.drawn - I.spoiled_at >= SPOILED_OVER) I.spoiled = 0;
  if (I.spoiled >= SPOILED_TIMES) return 0;
  I.spoiled++; I.spoiled_at = I.drawn;
  LOGE("[graph] the renderer refuses all pictures: it gets new filters");
  return 1;
}

static DWORD run(void *unused)
{
  frame *x;
  int fresh = 1, sour = 0;                             /* sour: these filters are of no use any more */
  static int tried;
  u32 bad = 0;
  (void)unused;
  note(JOINED);
  enter();
  if (build()) { leave(); if (state == G30_OPENING) state = G30_READY; LOG("[graph] joined; nothing is started and the display is untouched"); } else leave();
  while (!quit && state != G30_FAILED) {
    SEEN(SEEN_GRAPH);
    if (capture) { if (!gate) { up_at = GetTickCount(); up_fed = I.fed; gate = 1; lit = 1; FENCE(); } else watch(GetTickCount()); }     /* no plane to wait for: let the pictures flow as soon as we are joined */
    else guard();
    if (two.broken) { hide(); part(mode); two.broken = !away; if (!away) Sleep(INSIDE_POLL_MS); continue; }      /* graph30_wants_key says so from then on, as after the camera */
    if (sour || spoiled(bad)) { sour = !hide(); bad = 0; if (sour) Sleep(INSIDE_POLL_MS); continue; }
    if (!gate || !lit) { fresh = 1; WaitForSingleObject(qev, 100); continue; }
    if (!started) { bad = 0; enter(); int k = capture ? begin_capture() : begin(); leave(); if (!k) break; started = 1; LOG(capture ? "[graph] the decoder runs; its pictures are ours to draw" : "[graph] the filters run"); continue; }
    if (!tried && I.drawn > TRIED_AFTER && !whole) { tried = 1; enter(); keep_last(1); leave(); }
    if (!take(qm, 1000)) continue;
    x = next_one();
    ReleaseMutex(qm);
    if (!x) { WaitForSingleObject(qev, 100); continue; }
    if (x->second && (fresh || !two.on || x->run != two.run)) { drop(x); continue; }
    if (fresh && !x->key) { drop(x); need_key = 1; continue; }
    if (!x->second) { x->first = (u8)fresh; fresh = 0; }
    int whose = x->second;
    if (two.on) { frame *y = turned(x); drop(x); if (!(x = y)) continue; }
    if (!I.fed) STEP("the first picture goes into the decoder: %u bytes", x->n);
    int counts = !whose && !x->more;                   /* ways.c numbers CarPlay's own pictures alone, as they come out again */
    if (counts) { ways_in(x->came, x->due); trace(PATH_IN); }
    enter(); hr r = M(G.dmem, 6, void *)(G.dmem, x); leave();
    if (counts) { trace(PATH_BACK); if (r) ways_refused(); }
    drop(x); I.fed += !whose;
    if (r) bad++; else bad = 0;
    if (r && bad == 1) LOGE("[graph] the decoder refuses a picture: %x", (unsigned)r);
    if (bad >= 30) fail("the decoder does not take the pictures", r);
  }
  hide();
  STEP("letting the filters go");
  enter(); keep_last(0); int all = down(); leave();
  if (all && !on) note(GONE);                          /* see part() */
  LOG("[graph] the filters are let go: %u pictures went in, %u came out, %u were taken by the renderer; %u whole ones, %u unreadable, queue full %u times, %u in parts",
      I.fed, I.decoded, I.drawn, I.key, I.odd, I.overflow, I.pieces);
  if (two.on) LOG("[two] one stream for two videos: %u pictures went in, number %u came out last; %u of the second video went in, %u came out; it had to begin %u times; held up %u times, to see that none is missing; breaks so far %u%s", two.in, two.out, two.given, two.came, two.run, two.held, two.breaks, two.alone ? ", so CarPlay stays alone from now on" : "");
  if (crowded) LOG("[graph] %d pictures lost their place while they were still to be drawn", crowded);
  if (two.on && two.came) LOG("[two] the decoder has %d places for its pictures. One that was free was used again after %u pictures at the soonest (0: never); one that was still needed %u times", two.places, two.soonest, two.robbed);
  SetEvent(gone);
  return 0;
}

static int close_thread(void)
{
  if (!thread) return 1;
  quit = 1; SetEvent(qev);
  if (WaitForSingleObject(gone, CLOSE_MS)) { fail("one of the unit's filters does not answer", 0); return 0; }
  CloseHandle(thread); thread = 0;
  if (state != G30_FAILED) state = G30_NONE;
  if (!own_events && !contended && events_there()) { own_events = 1; LOG("[graph] the decoder's events stay behind in this program: they say nothing from now on"); }
  return 1;
}

int graph30_open(int w, int h, int from, int wide, int pw, int ph)
{
  static int told;
  frame *old;
  int m;
  if (ended || !ready() || !take(cm, 200)) return 0;
  hide();
  if ((thread && !close_thread()) || on) { ReleaseMutex(cm); LOGE("[graph] the last try has not let go yet"); return 0; }
  why[0] = 0; state = G30_NONE;
  if (inside) { fail("a picture of the last run has never come back from the filters", 0); ReleaseMutex(cm); return 0; }      /* the next one would be waited for without an end */
  apart = laid = other_width = 0;
  m = plane_mode();
  LOG("[graph] %dx%d, columns %d to %d, for a place of %dx%d; the display's mode is %d", w, h, from, from + wide, pw, ph, m);
  if (others(m)) { ReleaseMutex(cm); LOG("[graph] so the car itself has a picture up: its decoder is left alone"); return -1; }
  if (ihu_file_exists(LEFT_OPEN)) { ReleaseMutex(cm); if (!(told & 1)) LOGE("[graph] a program has ended with the decoder open: it is left alone until the unit has restarted"); told |= 1; return -1; }
  told &= ~2;
  if (plane_state != 1) { fail("the display's library is not as expected", 0); ReleaseMutex(cm); return 0; }
  if (w < 16 || h < 16 || w > 1920 || h > 1088 || from < 0 || wide < 16 || from + wide > w || ((from | wide) & 1) || pw < 16 || ph < 16 || pw > 768 || ph > 1024) {
    fail("a size that cannot be", 0); ReleaseMutex(cm); return 0;
  }
  contended = 0; player_gone = 0;
  if (events_there()) {
    int r = factory_stop();
    if (r < 0) { fail("the unit's own player does not end", 0); ReleaseMutex(cm); return 0; }
    contended = !r; player_gone = r;
  }
  if (ended) { ReleaseMutex(cm); return 0; }           /* the program ends meanwhile */
  m = plane_mode();                                    /* ending that player may have changed it */
  if (others(m)) { ReleaseMutex(cm); LOG("[graph] the display's mode is %d now: the decoder is left alone", m); return -1; }
  mode = m;                                      /* do not overwrite a mode change during joining */
  nsps = npps = cfg_w = cfg_h = numbers = 0;    /* old parameter sets do not cross a reopen */
  P.w = w; P.h = h; P.from = from; P.all_wide = wide; P.pw = pw; P.ph = ph;
  P.told = odd_width(w) && tell_true != w ? TOLD_WIDTH : w;
  shape(wide);
  memset(&I, 0, sizeof I); I.sw = cfg_w; I.sh = cfg_h;
  tables();
  last_at = 0; ways_fresh();
  two.broken = two.never = 0; two_fresh();
  two.on = graph30_two && !two.alone;
  if (two.on) LOG("[two] the decoder is to take a second video as well, in turns with CarPlay's");
  gate = lit = quit = started = capture = 0; busy = drawn_since = 0; loose = 0; cfg_refs = 0; away = 0; aside = 0; waits = -2; key_since = key_asked = key_asks = 0;
  if (!take(qm, 100)) { fail("the queue is held", 0); ReleaseMutex(cm); return 0; }
  old = take_all(); need_key = 1;
  state = G30_OPENING; FENCE();
  ReleaseMutex(qm);
  drop_list(old);
  ResetEvent(gone);
  if (!(thread = thread_start("graph", run, 0, 128 * 1024, 251))) { fail("no thread", 0); ReleaseMutex(cm); return 0; }
  for (u32 t = GetTickCount(); state == G30_OPENING && GetTickCount() - t < SLOW_MS; ) Sleep(10);
  m = graph30_state();
  ReleaseMutex(cm);
  if (m == G30_OPENING) fail("the unit's filters do not answer while they are joined", 0);
  return m == G30_READY || m == G30_PICTURE;
}

int graph30_close(void)
{
  int r;
  frame *old = 0;
  hide(); two_drop();
  if (qm && take(qm, 50)) {                 /* release frames queued before a place existed */
    old = take_all(); need_key = 1;
    ReleaseMutex(qm);
    drop_list(old);
  }
  if (!cm) return 1;
  if (!take(cm, 200)) return 0;
  r = close_thread();
  if (r) { rows = 0; away = 0; player_gone = 0; }
  ReleaseMutex(cm);
  return r && hide();
}

int graph30_end(void) { ended = 1; want_w = 0; int r = graph30_close(); graph30_tidy(); return r && !inside; }      /* inside: drawer() has not come back from the renderer, see down() */
