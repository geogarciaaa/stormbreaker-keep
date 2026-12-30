/* door_test.c - "Wireless check" (view/door.c) on a PC: the real page over real connections. The sockets are the PC's, the firewall and the list of networks are made up. tests/keep.py runs it, not on Windows. */
#include <stdio.h>
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <signal.h>
#include <unistd.h>
#include <ihu/ihu.h>
#undef GetProcAddressW
#undef LoadLibraryW
#undef LocalFree
#undef CloseHandle
typedef void (*any_fn)(void);
static any_fn of_dll(const wchar_t *name);
#define GetProcAddressW(d, n) of_dll(n)
#define LoadLibraryW(n) ((HANDLE)(intptr_t)7)
#define LocalFree(p) free(p)
#define CloseHandle(h) 1
#include "../view/util.c"
static uint32_t skip; 
static uint32_t test_clock(void);
#define GetTickCount() test_clock()
#include "../view/door.c"
#undef GetTickCount
static uint32_t test_clock(void) { struct timeval t; gettimeofday(&t, 0); return (uint32_t)(t.tv_sec * 1000 + t.tv_usec / 1000) + skip; }
static int checks, fails;
static void check(const char *what, int ok) { checks++; fails += !ok; printf("%s %s\n", ok ? "ok   " : "FAIL ", what); }
static char logged[65536];
void log_line(int level, const char *f, ...) { va_list a; va_start(a, f); int n = (int)strlen(logged); if (n < 60000) { vsnprintf(logged + n, 2000, f, a); strcat(logged, "\n"); } va_end(a); }
void log_sync(void) { }
void wireless_look(void) { }
void *ihu_alloc(size_t n) { return calloc(1, n); }
static void *go(void *fn) { ((DWORD (*)(void *))fn)(0); return 0; }
HANDLE thread_start(const char *n, DWORD (*fn)(void *), void *a, DWORD s, int p) { pthread_t t; return pthread_create(&t, 0, go, (void *)fn) ? 0 : (HANDLE)1; }
/* ---- the unit ---- */
static int w_start(WORD v, void *d) { return 0; }
static u32 w_socket(int f, int t, int p) { int one = 1, s = socket(AF_INET, SOCK_STREAM, 0); setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &one, 4); return (u32)s; }
static int w_bind(u32 s, const void *a, int n) { const u8 *b = a; struct sockaddr_in i = { .sin_family = AF_INET, .sin_port = htons((u16)(b[2] << 8 | b[3])), .sin_addr.s_addr = htonl(INADDR_LOOPBACK) }; return b[0] != 2 || n != 16 || bind((int)s, (void *)&i, sizeof i); }
static int w_listen(u32 s, int n) { return listen((int)s, n); }
static u32 w_accept(u32 s, void *a, int *n) { socklen_t k = (socklen_t)*n; return (u32)accept((int)s, a, &k); }
static int w_recv(u32 s, void *b, int n, int f) { return (int)recv((int)s, b, (size_t)n, 0); }
static int w_send(u32 s, const void *b, int n, int f) { return (int)send((int)s, b, (size_t)n, MSG_NOSIGNAL); }
static int w_close(u32 s) { return close((int)s); }
static int w_select(int n, void *r, void *w, void *e, const void *t) { set *x = r; const int *ms = t; fd_set f; FD_ZERO(&f); FD_SET((int)x->s[0], &f); struct timeval v = { ms[0], ms[1] }; int k = select((int)x->s[0] + 1, &f, 0, 0, &v); if (k <= 0) x->count = 0; return k; }
static int w_option(u32 s, int l, int o, const void *v, int n) { struct timeval t = { *(const int *)v / 1000, 0 }; return o == 0x1005 ? setsockopt((int)s, SOL_SOCKET, SO_SNDTIMEO, &t, sizeof t) : -1; }
static int w_error(void) { return 0; }
static int walls, rules, layers, extras, module_is = 1, phone_gives, no_wall;
static DWORD f_open(const wchar_t *s, u32 a, void *i, const session *x, HANDLE *h) { if (x->flags != 1) return 9; walls++; *h = (HANDLE)5; return 0; }
static DWORD f_layer(HANDLE h, const layer *l, void *s) { layers++; return 0; }
static DWORD f_filter(HANDLE h, const filter *f, void *s, void *id) { rules += f->count == 2 && f->conditions[0].v.is.u == 6 && f->conditions[1].v.is.u == PORT && f->action == 0x1002; return 0; }
static DWORD f_close(HANDLE h) { walls--; return 0; }
static DWORD n_infos(void *to, DWORD *size)
{
  u8 *a = to; const char *list[3]; int n = 0, k = 0;
  list[n++] = "127.0.0.1"; if (module_is) list[n++] = "198.18.32.17"; if (phone_gives) list[n++] = "172.20.10.4";
  for (; k < n; k++) { u8 *e = a + 700 * k, *next = k + 1 < n ? e + 700 : 0; u32 id = 11 + (u32)k; memcpy(e, &next, sizeof next); memcpy(e + 0x19C, &id, 4); strcpy((char *)e + 0x1B0, list[k]); }
  return 0;
}
static DWORD n_add(u32 ip, u32 mask, u32 card, u32 *is, u32 *which) { if (ip != inet_addr("198.51.100.7") || card != 12) return 87; extras++; *is = 77; return 0; }
static DWORD n_away(u32 is) { if (is != 77) return 87; extras--; return 0; }
static any_fn of_dll(const wchar_t *name)
{
  static const struct { const wchar_t *name; any_fn is; } ALL[] = { { L"WSAStartup", (any_fn)w_start }, { L"socket", (any_fn)w_socket }, { L"bind", (any_fn)w_bind }, { L"listen", (any_fn)w_listen }, { L"accept", (any_fn)w_accept }, { L"recv", (any_fn)w_recv }, { L"send", (any_fn)w_send },
    { L"closesocket", (any_fn)w_close }, { L"select", (any_fn)w_select }, { L"setsockopt", (any_fn)w_option }, { L"WSAGetLastError", (any_fn)w_error }, { L"FwpmEngineOpen0", (any_fn)f_open }, { L"FwpmSubLayerAdd0", (any_fn)f_layer }, { L"FwpmFilterAdd0", (any_fn)f_filter },
    { L"FwpmEngineClose0", (any_fn)f_close }, { L"GetAdaptersInfo", (any_fn)n_infos }, { L"AddIPAddress", (any_fn)n_add }, { L"DeleteIPAddress", (any_fn)n_away } };
  if (no_wall && name[0] == 'F') return 0;
  for (unsigned i = 0; i < sizeof ALL / sizeof *ALL; i++) if (!wcscmp(ALL[i].name, name)) return ALL[i].is;
  return 0;
}
/* ---- the iPhone ---- */
static char answer[5 << 20]; static int got;
static int asks(const char *what)                      /* gives how much came */
{
  struct sockaddr_in i = { .sin_family = AF_INET, .sin_port = htons(PORT), .sin_addr.s_addr = htonl(INADDR_LOOPBACK) };
  int s = socket(AF_INET, SOCK_STREAM, 0); got = 0; if (connect(s, (void *)&i, sizeof i)) { close(s); return -1; }
  send(s, what, strlen(what), MSG_NOSIGNAL); for (int k; got < (int)sizeof answer - 1 && (k = (int)recv(s, answer + got, sizeof answer - 1 - (size_t)got, 0)) > 0; got += k) ; answer[got] = 0; close(s); return got;
}
static int until(int *(*what)(void), int v, int ms) { for (; ms > 0 && *what() != v; ms -= 20) usleep(20000); return *what() == v; }
static int *state(void) { return (int *)&door_state; } static int *running(void) { return (int *)&runs; } static int *second(void) { return (int *)&door_at[2]; }
int main(void)
{
  signal(SIGPIPE, SIG_IGN);
  door_turn(1); door_turn(1); check("a tap opens it, and a second one is nothing", until(state, DOOR_OPEN, 3000)); check("one rule in the firewall, for a session that ends with the app", walls == 1 && layers == 1 && rules == 1);
  check("the extra address is the first to try, then the one inside the car", (u32)door_at[0] == EXTRA && (u32)door_at[1] == (198u << 24 | 18 << 16 | 32 << 8 | 17) && !door_at[2] && extras == 1);
  check("Safari gets the page", asks("GET / HTTP/1.1\r\nHost: 198.51.100.7:52299\r\nAccept: */*\r\n\r\n") > 500 && strstr(answer, "200 OK") && strstr(answer, "It works") && strstr(answer, "</script>")); check("the car knows", door_hits == 1); check("and by which way, without an address in the log", strstr(logged, "the extra one") && !strstr(logged, "198.51") && !strstr(logged, "198.18"));
  char *body = strstr(answer, "\r\n\r\n"), *length = strstr(answer, "Content-Length: "); check("as long as it says", body && length && atoi(length + 16) == got - (int)(body + 4 - answer));
  check("the speed: four million bytes", asks("GET /speed HTTP/1.1\r\nHost: x\r\n\r\n") > SPEED_BYTES && got < SPEED_BYTES + 300); asks("GET /is/234 HTTP/1.1\r\n\r\n"); check("23.4 million bits a second are noted", door_speed == 234); asks("GET /is/99999999999 HTTP/1.1\r\n\r\n"); check("nonsense is not", door_speed == 234);
  check("Safari's other questions are no visits", asks("GET /favicon.ico HTTP/1.1\r\n\r\n") > 0 && strstr(answer, "404") && door_hits == 1); check("something else gets nothing", !asks("HELLO\r\n\r\n"));
  phone_gives = 1; skip += 5000; check("an iPhone gives its internet: one more address, before the one inside the car", until(second, (int)(198u << 24 | 18 << 16 | 32 << 8 | 17), 3000) && (u32)door_at[1] == (172u << 24 | 20 << 16 | 10 << 8 | 4) && extras == 1);
  door_turn(0); check("Stop: closed, and all is as before", until(running, 0, 3000) && door_state == DOOR_WAS_REACHED && !walls && !extras && !door_at[0]); check("nobody is let in any more", asks("GET / HTTP/1.1\r\n\r\n") == -1);
  no_wall = 1; module_is = phone_gives = 0; door_turn(1); usleep(300000); check("no network, no firewall: said, and nothing else", door_state == DOOR_ALONE && !door_at[0] && !walls && !extras); skip += STAYS_MS; check("after ten minutes it closes by itself", until(running, 0, 3000) && door_state == DOOR_WAS_NOT);
  module_is = 1; no_wall = 0; door_turn(1); until(state, DOOR_OPEN, 3000); door_end(); check("the app ends: nothing is left", !runs && !walls && !extras);
  int other = (int)w_socket(0, 0, 0); struct sockaddr_in i = { .sin_family = AF_INET, .sin_port = htons(PORT), .sin_addr.s_addr = htonl(INADDR_LOOPBACK) }; bind(other, (void *)&i, sizeof i); listen(other, 1); door_turn(1); check("the port is taken: said", until(running, 0, 3000) && door_state == DOOR_FAILED); close(other);
  printf("%d checks, %d failed\n", checks, fails); return fails != 0;
}
