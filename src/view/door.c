/* door.c - "Wireless check": can an iPhone in the car's own hotspot reach this head unit at all, and how fast? CarPlay without a cable needs that before anything else, and on an IHU 3.2 it is where klusekP's SensusCarPlay stopped (1.0.16-beta).
 * For ten minutes after a tap there is one small page of our own at PORT, for Safari on the iPhone. It says that it was reached, and measures how fast the way is. Nothing of the iPhone or the car is asked, changed or sent anywhere.
 *
 * The hotspot is the connectivity module's. On a 3.2 it lets its guests through while the car has its internet over Bluetooth: a computer got through then, to the address that the unit has from the phone that gives the internet (klusekP,
 * docs/how-it-works.md, 9). An iPhone did not. But it was the same iPhone that gave the internet, and that address is in the iPhone's own network: it looks for it over Bluetooth, and not in the hotspot. So there is another address here,
 * EXTRA, of a kind that is for examples only (RFC 5737) and nobody has: what goes to it takes the way to the internet, and that leads through this unit. Whether it arrives is what the check is to tell.
 * The firewall's structures and how its rules have to be: klusekP's src/wall.h and sock.h (GPL-3.0). The rule is one for a session that ends with this program, and so does the address with the check, at the latest with the unit's next start. */
#include "unit.h"

enum { PORT = 52299, STAYS_MS = 600000, LOOK_MS = 4000, TURN_MS = 500, PATIENCE_MS = 5000, NONE = -1 };
enum { SPEED_BYTES = 4 << 20, PIECE = 32768 };
enum { EXTRA = 198u << 24 | 51u << 16 | 100u << 8 | 7u };
volatile int door_state, door_hits, door_speed, door_at[DOORS];      /* speed: in tenths of a million bits a second; at: addresses to try, 0: none */
static volatile int wanted, runs;

/* ---- the unit's sockets ---- */
static struct {
  int (*startup)(WORD, void *); u32 (*open)(int, int, int); int (*bind)(u32, const void *, int); int (*listen)(u32, int); u32 (*accept)(u32, void *, int *); int (*recv)(u32, void *, int, int); int (*send)(u32, const void *, int, int);
  int (*close)(u32); int (*select)(int, void *, void *, void *, const void *); int (*option)(u32, int, int, const void *, int); int (*error)(void);
} net;
typedef struct { u32 count, s[64]; } set;
static int net_load(void)
{
  static const wchar_t *const NAMES[] = { L"WSAStartup", L"socket", L"bind", L"listen", L"accept", L"recv", L"send", L"closesocket", L"select", L"setsockopt", L"WSAGetLastError" };
  static u8 data[1024];
  static int is;
  if (is) return 1;
  HANDLE d = LoadLibraryW(L"ws2.dll");
  void *f[sizeof NAMES / sizeof *NAMES];
  _Static_assert(sizeof f == sizeof net, "one for each name");
  for (unsigned i = 0; i < sizeof NAMES / sizeof *NAMES; i++) if (!d || !(f[i] = (void *)GetProcAddressW(d, NAMES[i]))) { LOGE("[door] ws2.dll has no %S", NAMES[i]); return 0; }
  memcpy(&net, f, sizeof net);
  int e = net.startup(0x0202, data);
  if (e) { LOGE("[door] no sockets: %d", e); return 0; }
  return is = 1;
}
static int comes(u32 s, u32 ms)                        /* 1: there is something */
{
  set r = { 1, { s } };
  const int t[2] = { (int)(ms / 1000), (int)(ms % 1000 * 1000) };
  return net.select(0, &r, 0, 0, t) > 0 && r.count == 1;
}

/* ---- the unit's firewall: one rule, to let connections in to PORT ---- */
typedef struct { u32 a; u16 b, c; u8 d[8]; } guid;
typedef struct { u32 type; union { u32 u; const void *p; } is; } value;      /* type 1: a byte, 2: 16 bits, 4: where 64 bits are */
typedef struct { guid field; u32 match; value v; } condition;
typedef struct { guid key; const wchar_t *name, *text; u32 flags, any[8]; } session;
typedef struct { guid key; const wchar_t *name, *text; u32 flags, any[3]; u16 weight, pad; } layer;
typedef struct { guid key; const wchar_t *name, *text; u32 flags, any[3]; guid layer, sublayer; value weight; u32 count; const condition *conditions; u32 action, rest[15]; } filter;
#if __SIZEOF_POINTER__ == 4
_Static_assert(sizeof(condition) == 28 && sizeof(filter) == 152 && sizeof(layer) == 44 && __builtin_offsetof(filter, layer) == 40 && __builtin_offsetof(filter, weight) == 72 && __builtin_offsetof(filter, action) == 88, "as in fwpmtypes.h");
#endif
static HANDLE wall;
static DWORD (*wall_close)(HANDLE);
static void wall_open(void)
{
  static const guid IN4 = { 0xe1cd9fe7, 0xf4b5, 0x4273, { 0x96, 0xc0, 0x59, 0x2e, 0x48, 0x7b, 0x86, 0x50 } }, PROTOCOL = { 0x3971ef2b, 0x623e, 0x4f9a, { 0x8c, 0xb1, 0x6e, 0x79, 0xb8, 0x06, 0xb9, 0xa7 } },
    LOCAL_PORT = { 0x0c1ba1af, 0x5765, 0x453f, { 0xaf, 0x22, 0xa8, 0xf7, 0x91, 0xac, 0x77, 0x5b } };
  static const u32 HIGH[2] = { ~0u, ~0u };
  guid ours = { 0x4e4c5953, 0, 0, { 0xa3, 0x7c, 0x4e, 0x4f, 0x52, 0x44, 0x4c, 0x59 } };
  HANDLE d = LoadLibraryW(L"fwpuclnt.dll");
  DWORD (*start)(const wchar_t *, u32, void *, const session *, HANDLE *) = d ? (DWORD (*)(const wchar_t *, u32, void *, const session *, HANDLE *))GetProcAddressW(d, L"FwpmEngineOpen0") : 0;
  DWORD (*add_layer)(HANDLE, const layer *, void *) = d ? (DWORD (*)(HANDLE, const layer *, void *))GetProcAddressW(d, L"FwpmSubLayerAdd0") : 0;
  DWORD (*add_filter)(HANDLE, const filter *, void *, void *) = d ? (DWORD (*)(HANDLE, const filter *, void *, void *))GetProcAddressW(d, L"FwpmFilterAdd0") : 0;
  wall_close = d ? (DWORD (*)(HANDLE))GetProcAddressW(d, L"FwpmEngineClose0") : 0;
  if (!start || !add_layer || !add_filter || !wall_close) { LOG("[door] the unit has no firewall that is known here"); return; }
  session s = { .name = L"Nordlys", .text = L"Nordlys", .flags = 1 };      /* all of it goes with this program */
  DWORD e = start(0, 10, 0, &s, &wall);
  if (e) { wall = 0; LOGE("[door] the firewall cannot be asked: %x", e); return; }
  u32 t = GetTickCount(), id[2] = { 0, 0 };
  ours.b = (u16)t; ours.c = (u16)(t >> 16);
  layer l = { .key = ours, .name = L"Nordlys", .text = L"Nordlys", .weight = 0xFFFF };
  condition c[2] = { { PROTOCOL, 0, { 1, { 6 } } }, { LOCAL_PORT, 0, { 2, { PORT } } } };
  filter f = { .name = L"Nordlys", .text = L"Nordlys", .flags = 8, .layer = IN4, .sublayer = ours, .count = 2, .conditions = c, .action = 0x1002 };      /* 8: no other rule takes it back */
  f.weight.type = 4; f.weight.is.p = HIGH;
  e = add_layer(wall, &l, 0);
  if (!e) e = add_filter(wall, &f, 0, id);
  LOG("[door] the firewall lets connections in to port %d: %x (0 is good)", PORT, e);
}
static void wall_shut(void) { if (wall) wall_close(wall); wall = 0; }

/* ---- which addresses to try ---- */
static u32 number(const char *t) { u32 out = 0; for (int i = 0; i < 4; i++) { u32 v = 0; while (*t >= '0' && *t <= '9') v = v * 10 + (u32)(*t++ - '0'); out = out << 8 | (v & 255); if (*t) t++; } return out; }
static int is_private(u32 a) { return a >> 24 == 10 || a >> 16 == 0xC0A8 || a >> 20 == 0xAC1; }
static int is_inner(u32 a) { return a >> 17 == 0xC612 >> 1; }      /* 198.18: between the car's own boxes */
static const char *kind(u32 a) { return a == EXTRA ? "the extra one" : is_inner(a) ? "inside the car" : a >> 8 == 0xAC140A ? "of an iPhone that gives its internet" : a >> 8 == 0xC0A837 ? "of the hotspot" : is_private(a) ? "private" : "another"; }
static u32 turned(u32 v) { return v >> 24 | (v >> 8 & 0xFF00) | (v & 0xFF00) << 8 | v << 24; }
static u32 extra_is, extra_tried;                      /* what takes EXTRA away again */
static HANDLE ip_dll;
static void addresses(void)
{
  enum { ROOM = 16384, OWN = 0x1B0, INDEX = 0x19C };    /* of IP_ADAPTER_INFO */
  static u32 told;
  if (!ip_dll) ip_dll = LoadLibraryW(L"iphlpapi.dll");
  DWORD (*infos)(void *, DWORD *) = ip_dll ? (DWORD (*)(void *, DWORD *))GetProcAddressW(ip_dll, L"GetAdaptersInfo") : 0;
  DWORD (*add)(u32, u32, u32, u32 *, u32 *) = ip_dll ? (DWORD (*)(u32, u32, u32, u32 *, u32 *))GetProcAddressW(ip_dll, L"AddIPAddress") : 0;
  DWORD size = ROOM;
  u32 list[DOORS] = { 0 }, n = 0, sum = 1, card = 0;
  u8 *room = infos ? ihu_alloc(ROOM) : 0;
  if (room && !infos(room, &size)) for (int inner = 0; inner < 2; inner++) {
    int left = 24;
    for (const u8 *a = room; a && left--; a = *(u8 *const *)(const void *)a) {
      u32 own = number((const char *)a + OWN);
      if (own == EXTRA || is_inner(own) != inner || !(inner || is_private(own))) continue;
      if (inner) memcpy(&card, a + INDEX, 4);
      if (n < (u32)DOORS - 1) list[n++] = own;
      sum = sum * 31 + own;
    }
  }
  if (room) LocalFree(room);
  if (card && add && !extra_tried) {                   /* at the card that leads to the module: what comes from there comes in by it */
    u32 which = 0;
    extra_tried = 1;
    DWORD e = add(turned(EXTRA), ~0u, card, &extra_is, &which);
    LOG("[door] the extra address: %u (0 is good)", e);
    if (e) extra_is = 0;
  }
  if (extra_is) for (u32 i = n++; ; i--) { list[i] = i ? list[i - 1] : EXTRA; if (!i) break; }      /* the first one to try */
  for (int i = 0; i < DOORS; i++) door_at[i] = (int)list[i];
  if (sum == told) return;
  told = sum;
  LOG("[door] addresses to try: %u", n);
  for (u32 i = 0; i < n && i < (u32)DOORS; i++) LOG("[door]   %s", kind(list[i]));
}
static void extra_away(void)
{
  DWORD (*away)(u32) = ip_dll ? (DWORD (*)(u32))GetProcAddressW(ip_dll, L"DeleteIPAddress") : 0;
  if (extra_is && away) LOG("[door] the extra address goes: %u (0 is good)", away(extra_is));
  extra_is = extra_tried = 0;
}

/* ---- the page ---- */
static const char PAGE[] =
  "<!doctype html><meta name=viewport content='width=device-width'><title>Nordlys</title><body style='background:#0a0d1c;color:#fff;font:20px -apple-system;padding:40px 24px'>"
  "<h1 style='color:#5fe0b5'>It works</h1><p>Your iPhone reached the head unit over the car's Wi-Fi.<p id=s>Measuring the speed\xE2\x80\xA6"
  "<script>var t=Date.now();fetch('/speed').then(function(r){return r.arrayBuffer()}).then(function(b){var m=Math.round(b.byteLength*8/(Date.now()-t)/100);s.textContent='Speed: '+(m/10)+' Mbit/s. Look at Nordlys in your car.';fetch('/is/'+m)})"
  ".catch(function(){s.textContent='The speed could not be measured.'})</script>";
static int put_all(u32 s, const void *p, u32 n)
{
  const u8 *b = p;
  while (n && wanted) { int k = net.send(s, b, (int)(n < PIECE ? n : PIECE), 0); if (k <= 0) return 0; b += k; n -= (u32)k; }
  return !n;
}
static int begins(const char *t, const char *with) { while (*with && *t == *with) t++, with++; return !*with; }
static void serve(u32 s, u32 from)
{
  static u8 nothing[PIECE];
  char ask[1025], head[200];
  int n = 0, whole = 0;
  while (n < 1024 && !whole && comes(s, PATIENCE_MS)) {
    int k = net.recv(s, ask + n, 1024 - n, 0);
    if (k <= 0) break;
    n += k; ask[n] = 0;
    for (int i = 0; i + 3 < n; i++) if (begins(ask + i, "\r\n\r\n")) whole = 1;
  }
  if (!whole || !begins(ask, "GET /")) return;
  const char *what = ask + 4;
  if (begins(what, "/speed ")) {
    fmt(head, sizeof head, "HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\nCache-Control: no-store\r\nContent-Length: %d\r\nConnection: close\r\n\r\n", SPEED_BYTES);
    int ok = put_all(s, head, (u32)strlen(head));
    for (int i = 0; ok && i < SPEED_BYTES / PIECE; i++) ok = put_all(s, nothing, PIECE);
    return;
  }
  if (begins(what, "/is/")) {
    int v = 0;
    for (what += 4; *what >= '0' && *what <= '9' && v < 100000; what++) v = v * 10 + *what - '0';
    if (v > 0 && v < 100000) { door_speed = v; LOG("[door] THE WAY FROM THE IPHONE: %d.%d million bits a second", v / 10, v % 10); }
    fmt(head, sizeof head, "HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n");
    put_all(s, head, (u32)strlen(head));
    return;
  }
  if (!begins(what, "/ ")) { fmt(head, sizeof head, "HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"); put_all(s, head, (u32)strlen(head)); return; }
  for (const char *h = ask; *h; h++) if (begins(h, "\nHost: ")) { LOG("[door] SOMEBODY REACHED US, at an address that is %s; it comes from one that is %s", kind(number(h + 7)), kind(from)); break; }
  door_hits++;
  fmt(head, sizeof head, "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nCache-Control: no-store\r\nContent-Length: %d\r\nConnection: close\r\n\r\n", (int)sizeof PAGE - 1);
  if (put_all(s, head, (u32)strlen(head))) put_all(s, PAGE, sizeof PAGE - 1);
}
static DWORD door_thread(void *unused)
{
  u8 at[16] = { 2, 0, PORT >> 8, PORT & 255 };          /* at each address that the unit has */
  u32 s = (u32)NONE, since = GetTickCount(), looked = 0;
  (void)unused;
  door_hits = door_speed = 0;
  wireless_look();
  if (net_load()) s = net.open(2, 1, 6);
  if (s == (u32)NONE || net.bind(s, at, sizeof at) || net.listen(s, 4)) {
    LOGE("[door] it cannot be opened: %d", net.error ? net.error() : 0);
    if (s != (u32)NONE) net.close(s);
    door_state = DOOR_FAILED; wanted = 0; runs = 0;
    return 0;
  }
  wall_open();
  LOG("[door] open for %d minutes at port %d", STAYS_MS / 60000, PORT);
  while (wanted && GetTickCount() - since < STAYS_MS) {
    if (!looked || GetTickCount() - looked > LOOK_MS) { addresses(); looked = GetTickCount() | 1; door_state = door_at[0] ? DOOR_OPEN : DOOR_ALONE; }
    if (!comes(s, TURN_MS)) continue;
    u8 who[28] = { 0 };
    int size = sizeof who, most = PATIENCE_MS;
    u32 one = net.accept(s, who, &size), from;
    if (one == (u32)NONE) { Sleep(TURN_MS); continue; }
    net.option(one, 0xFFFF, 0x1005, &most, 4);         /* what is sent is given up after a while */
    memcpy(&from, who + 4, 4);
    serve(one, turned(from));
    net.close(one);
  }
  net.close(s); wall_shut(); extra_away();
  LOG("[door] closed; it was reached %d times", door_hits);
  for (int i = 0; i < DOORS; i++) door_at[i] = 0;
  door_state = door_hits ? DOOR_WAS_REACHED : DOOR_WAS_NOT;
  log_sync();
  wanted = 0; runs = 0;
  return 0;
}
void door_turn(int on)                                 /* on the page's thread */
{
  if (!on) { wanted = 0; return; }
  if (__sync_lock_test_and_set(&runs, 1)) return;
  wanted = 1; door_state = DOOR_ALONE;
  HANDLE th = thread_start("door", door_thread, 0, 0, 252);
  if (th) CloseHandle(th); else { wanted = 0; runs = 0; door_state = DOOR_FAILED; }
}
void door_end(void) { wanted = 0; for (int i = 0; runs && i < 40; i++) Sleep(50); }
