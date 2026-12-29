/* chip.c - asks the video decoder of an IHU 3.0 directly, without the unit's DirectShow filter.
 *
 * The decoding is done by a second processor in the unit's chip. Two drivers lead there. CPM1: carries messages: one is sent, the event it names comes, and the answer is fetched with the same
 * message. VDP1: gives the memory that both sides use. There is one message to open a video, one to decode, one to close, and one for each of four pieces of input: "say when it is free".
 * To open a video says how large it is and which part of the memory it may use. The answer has a handle, which all further messages for that video carry, the places of its pictures, and two
 * places for its input: a ring for the units of the stream, without start codes, and a list of where each of them is and how long.
 *
 * How the messages look was read in the unit's own DecoderFilterH264.dll (December 2026), and an app of ours has opened and closed the decoder this way in this car (27 December 2026). Whether
 * it takes two videos at the same time, and whether it keeps to the part of the memory that it is given, is not known: that is what chip_test.c is for. */
#include "chip.h"

#define MESSAGES L"CPM1:"
#define MEMORY L"VDP1:"
#define ANSWER_EVENT L"AVCDECResEvent"
static const wchar_t *const SLOT_EVENT[CHIP_SLOTS] = { L"AVCDECStreamEvent0", L"AVCDECStreamEvent1", L"AVCDECStreamEvent2", L"AVCDECStreamEvent3" };

enum { SEND = 1, FETCH = 2 };                          /* of CPM1: */
enum { MEMORY_FROM = 0x13D7, MEMORY_BYTES = 0x13D8, MEMORY_MAP = 0x13DC, MEMORY_LET_GO = 0x13DE };      /* of VDP1: */
enum { TASK = 0x41, OPEN = 0x4104, DECODE = 0x4105, CLOSE = 0x4107, SLOT_FREE = 0x4108 };      /* the last one and the three after it: for pieces 0 to 3 */
enum { ANSWER_MS = 1000, LATE_MS = 2000, HURRY_MS = 300, STUCK_MS = 3000 };      /* so long an answer may take, as in the unit's filter; so long a late one is still waited for, so that all can be closed */
enum { THERE = 183 };                                  /* ERROR_ALREADY_EXISTS */
enum { MEMORY_MOST = 512 << 20, ENTRY = 8, PICTURE_ALIGN = 64, ROW_STEP = 32, ROWS_MOST = 1120, ENTRIES_MOST = 1 << 20 };
enum { NOTHING_MORE = 3, LOST = -2, NOT_SAID = 0x7FFFFFFF };      /* results of DECODE, besides 0, with which the unit's filter goes on: it has to be given more; probably a picture was lost, as the filter counts these. The last one is ours, for an answer that was not filled in */

typedef struct { u32 task, what; const wchar_t *event; u32 one, also_one; const void *in; u32 in_bytes; } message;
typedef struct { u32 unused[4]; void *out; u32 out_bytes; } answer;
/* the answers, in words */
enum { OPEN_WORDS = 60, O_RESULT = 0, O_HANDLE, O_PICTURES, O_WIDTH, O_ROWS, O_AT, O_ENTRIES = 38, O_LIST, O_RING_BYTES, O_RING, O_TEXT, O_CODE = 58 };
enum { DECODE_WORDS = 187, D_RESULT = 0, D_PICTURES, D_FIRST, D_EACH = 5, D_CODE = 185 };
enum { CLOSE_WORDS = 2 };

static HANDLE messages = INVALID_HANDLE_VALUE, memory = INVALID_HANDLE_VALUE, answered;
static BOOL (*control)(HANDLE, DWORD, const void *, DWORD, void *, DWORD, DWORD *, void *);
static volatile u32 calls_since;                       /* 0: no call into a driver is under way */
static u32 longest = ANSWER_MS, late = LATE_MS;
static int trust, codes_told;
static chip_part all;
static u8 *mapped;                                     /* where `all` is for us */
static chip_stream *opened[CHIP_SLOTS];                /* the videos that are open */
static struct { HANDLE event; message m; int waits; chip_part list, ring; } slot[CHIP_SLOTS];      /* waits: it was said to be told, and has not been yet; what is in it lies there */
static int left[CHIP_SLOTS];                           /* this piece still waited when all was let go: its event may be there from then */

int chip_trust(void) { return trust; }
int chip_stuck(void) { u32 since = calls_since; return since && (int)(GetTickCount() - since) > STUCK_MS; }
void chip_hurry(void) { longest = late = HURRY_MS; }
static void doubt(int how) { if (trust < how) trust = how; }

/* ---- the drivers ---- */
static int call(HANDLE driver, u32 what, const void *in, u32 in_bytes, void *out, u32 out_bytes)
{
  DWORD got = 0;
  calls_since = GetTickCount() | 1;
  int ok = control(driver, what, in, in_bytes, out, out_bytes, &got, 0);
  calls_since = 0;
  return ok;
}
static int send(const message *m)
{
  if (call(messages, SEND, m, sizeof *m, 0, 0)) return 1;
  doubt(CHIP_NOT_TAKEN);
  LOGE("[chip] message %x is not taken, error %u", m->what, GetLastError());
  return 0;
}
/* One message, and its answer. 0: there is none. All of it is static: an answer that comes too late must not find anything else there */
static int ask(u32 what, const u32 *in, u32 in_bytes, u32 *out, u32 out_bytes, u32 *took)
{
  static message m;
  static answer a;
  if (trust == CHIP_UNSURE || messages == INVALID_HANDLE_VALUE) return 0;
  m = (message){ TASK, what, ANSWER_EVENT, 1, 1, in, in_bytes };
  a = (answer){ { 0 }, out, out_bytes };
  __sync_synchronize();                                /* what the decoder is to read is in the memory */
  u32 t = GetTickCount();
  if (!send(&m)) return 0;
  if (WaitForSingleObject(answered, longest) != WAIT_OBJECT_0) {
    doubt(CHIP_TOO_SLOW);
    LOGE("[chip] message %x has no answer after %u ms", what, GetTickCount() - t);
    if (WaitForSingleObject(answered, late) != WAIT_OBJECT_0) { doubt(CHIP_UNSURE); LOGE("[chip] and none after %u ms: nothing more is asked", GetTickCount() - t); return 0; }
    LOG("[chip] it came after %u ms", GetTickCount() - t);
  }
  int ok = call(messages, FETCH, &m, sizeof m, &a, sizeof a);
  if (!ok) { doubt(CHIP_UNSURE); LOGE("[chip] the answer to message %x cannot be fetched, error %u: nothing more is asked", what, GetLastError()); }
  if (took) *took = GetTickCount() - t;
  __sync_synchronize();
  return ok;
}
static int say_when_free(int i, const chip_part *list, const chip_part *ring)
{
  slot[i].m = (message){ TASK, (u32)(SLOT_FREE + i), SLOT_EVENT[i], 1, 1, 0, 0 };
  if (!send(&slot[i].m)) return 0;
  slot[i].waits = 1; slot[i].list = *list; slot[i].ring = *ring;
  return 1;
}
static int look_at_slots(void)                         /* 0: something is wrong */
{
  static u32 word;
  for (int i = 0; i < CHIP_SLOTS; i++) {
    if (!slot[i].waits || WaitForSingleObject(slot[i].event, 0) != WAIT_OBJECT_0) continue;
    answer a = { { 0 }, &word, sizeof word };
    if (!call(messages, FETCH, &slot[i].m, sizeof slot[i].m, &a, sizeof a)) { doubt(CHIP_UNSURE); LOGE("[chip] the answer for piece %d of the input cannot be fetched, error %u", i, GetLastError()); return 0; }
    slot[i].waits = 0;
  }
  return 1;
}
static HANDLE driver(const wchar_t *name)
{
  HANDLE h = CreateFileW(name, GENERIC_READ | GENERIC_WRITE, 0, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE) LOGE("[chip] the driver %S cannot be opened, error %u", name, GetLastError());
  return h;
}
static HANDLE event_of_ours(const wchar_t *name, int *from_before, int *others)
{
  SetLastError(0);
  HANDLE e = CreateEventW(0, 0, 0, name);
  if (!e) LOGE("[chip] the event %S cannot be made, error %u", name, GetLastError());
  else if (GetLastError() != THERE) *from_before = 0;
  else if (*from_before) { WaitForSingleObject(e, 0); LOG("[chip] the event %S is there from our own last step", name); }      /* the wait: it may have come since */
  else { *others = 1; LOG("[chip] the event %S is there already: another program has the decoder", name); }
  return e;
}
static int map_memory(void)
{
  u32 at = 0;
  if (!call(memory, MEMORY_FROM, 0, 0, &all.from, sizeof all.from)) { LOGE("[chip] where the decoder's memory is cannot be asked, error %u", GetLastError()); return 0; }
  if (!call(memory, MEMORY_MAP, 0, 0, &at, sizeof at) || !at) { LOGE("[chip] the decoder's memory cannot be had, error %u", GetLastError()); return 0; }
  mapped = (u8 *)at;
  if (!call(memory, MEMORY_BYTES, 0, 0, &all.bytes, sizeof all.bytes)) { LOGE("[chip] how large the decoder's memory is cannot be asked, error %u", GetLastError()); return 0; }
  LOG("[chip] the decoder's memory: %u MB (%x bytes) from %x, for us at %x", all.bytes >> 20, all.bytes, all.from, at);
  if (all.bytes && all.bytes <= MEMORY_MOST && all.from <= 0u - all.bytes && at <= 0u - all.bytes && !((all.from | at) % sizeof(u32))) return 1;
  LOGE("[chip] that cannot be");
  return 0;
}
int chip_connect(chip_part *whole)
{
  int others = 0, never = 0, ok;                       /* never: the answer itself is always waited for */
  chip_disconnect();
  if (trust == CHIP_UNSURE) return 0;                  /* from before */
  if (!control) control = dll_function(dll_load("coredll.dll"), "DeviceIoControl");
  if (!control) return 0;
  ok = (answered = event_of_ours(ANSWER_EVENT, &never, &others)) != 0;
  for (int i = 0; i < CHIP_SLOTS && ok && !others; i++) ok = (slot[i].event = event_of_ours(SLOT_EVENT[i], &left[i], &others)) != 0;
  if (ok && !others) ok = (messages = driver(MESSAGES)) != INVALID_HANDLE_VALUE && (memory = driver(MEMORY)) != INVALID_HANDLE_VALUE && map_memory();
  if (ok && !others) { *whole = all; return 1; }
  chip_disconnect();
  return others ? -1 : 0;
}
static void let_go(HANDLE *h, HANDLE none) { if (*h != none && !CloseHandle(*h)) LOGE("[chip] a handle does not close, error %u", GetLastError()); *h = none; }
/* The unit's filter, which decodes CarPlay's picture in our program, opens both drivers itself. Is there room for it and for us? */
void chip_doors(void)
{
  static const wchar_t *const NAME[] = { MESSAGES, MEMORY };
  if (messages == INVALID_HANDLE_VALUE || memory == INVALID_HANDLE_VALUE) return;
  for (int i = 0; i < 2; i++) {
    HANDLE h = CreateFileW(NAME[i], GENERIC_READ | GENERIC_WRITE, 0, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
    if (h == INVALID_HANDLE_VALUE) { LOG("[chip] the driver %S lets in ONE AT A TIME, error %u", NAME[i], GetLastError()); continue; }
    LOG("[chip] the driver %S lets in A SECOND ONE", NAME[i]);
    let_go(&h, INVALID_HANDLE_VALUE);
  }
}
void chip_disconnect(void)
{
  for (int i = 0; i < CHIP_SLOTS; i++) if (opened[i]) chip_close(opened[i]);
  let_go(&answered, 0);
  if (mapped && !call(memory, MEMORY_LET_GO, 0, 0, 0, 0)) LOGE("[chip] the decoder's memory cannot be let go, error %u", GetLastError());
  mapped = 0;
  let_go(&memory, INVALID_HANDLE_VALUE);
  for (int i = 0; i < CHIP_SLOTS; i++) { let_go(&slot[i].event, 0); left[i] |= slot[i].waits; slot[i].waits = 0; }
  let_go(&messages, INVALID_HANDLE_VALUE);
  if (trust == CHIP_NOT_TAKEN) trust = CHIP_FINE;
}

/* ---- places in the memory ---- */
static int within(chip_part p, chip_part in) { return p.bytes && p.from >= in.from && p.bytes <= in.bytes && p.from - in.from <= in.bytes - p.bytes; }
static int meet(chip_part a, chip_part b) { return a.from < b.from ? b.from - a.from < a.bytes : a.from - b.from < b.bytes; }
static u32 places(const chip_stream *s) { return s->pictures + 2; }
static chip_part place(const chip_stream *s, u32 i)    /* its pictures, its list, its ring */
{
  if (i < s->pictures) return (chip_part){ s->at[i], CHIP_ROW * (s->rows + s->rows / 2) };
  return i == s->pictures ? s->list : s->ring;
}
u32 chip_takes(const chip_stream *s)
{
  u32 end = s->part.from;
  for (u32 i = 0; i < places(s); i++) { chip_part p = place(s, i); if (p.from + p.bytes > end) end = p.from + p.bytes; }
  return end - s->part.from;
}
int chip_clash(const chip_stream *a, const chip_stream *b)
{
  for (u32 i = 0; i < places(a); i++) for (u32 k = 0; k < (a == b ? i : places(b)); k++) {
    chip_part p = place(a, i), q = place(b, k);
    if (meet(p, q)) { LOG("[chip] %s has %x to %x, and %s has %x to %x", a->name, p.from, p.from + p.bytes, b->name, q.from, q.from + q.bytes); return 1; }
  }
  return 0;
}
volatile u32 *chip_memory(u32 at) { return (volatile u32 *)(mapped + (at - all.from)); }

/* ---- a video ---- */
static void log_text(const u32 *words)                 /* the decoder may say something in words */
{
  enum { BYTES = 64 };
  static char t[BYTES + 1];
  memcpy(t, words, BYTES);
  for (int i = 0; i < BYTES && t[i]; i++) if (t[i] < ' ' || t[i] > '~') t[i] = '?';
  if (t[0]) LOG("[chip] it says: %s", t);
}
static int usable(chip_stream *s)                      /* its places are there, and in the part that it was given */
{
  if (!s->pictures || s->pictures > CHIP_PICTURES || !s->rows || s->rows > ROWS_MOST) { LOG("[chip] %s: %u pictures of %u rows cannot be", s->name, s->pictures, s->rows); return 0; }
  for (u32 i = 0; i < places(s); i++) {
    chip_part p = place(s, i);
    if (within(p, s->part) && !(p.from % (i < s->pictures ? PICTURE_ALIGN : 1)) && (i != s->pictures || !(p.from % sizeof(u32)))) continue;
    LOG("[chip] %s: %x to %x is not in the part from %x to %x", s->name, p.from, p.from + p.bytes, s->part.from, s->part.from + s->part.bytes);
    return 0;
  }
  return !chip_clash(s, s);
}
int chip_open(chip_stream *s, const char *name, chip_part part, u32 w, u32 h, int first, int slots)
{
  enum { A_SECOND = 30, MODE = 1 };
  static u32 in[7], out[OPEN_WORDS];
  int free = 0;
  memset(s, 0, sizeof *s);
  s->name = name; s->part = part; s->first = first; s->slots = slots;
  while (free < CHIP_SLOTS && opened[free]) free++;
  if (free == CHIP_SLOTS || !within(part, all)) { LOGE("[chip] %s cannot be opened: %x bytes from %x", name, part.bytes, part.from); return 0; }
  box_step("the decoder is to open %s: %ux%u, memory from %x to %x, pieces %d to %d", name, w, h, part.from, part.from + part.bytes, first, first + slots - 1);
  in[0] = part.from; in[1] = part.bytes; in[2] = w; in[3] = h; in[4] = A_SECOND; in[5] = 0; in[6] = MODE;
  memset(out, 0, sizeof out);
  out[O_RESULT] = NOT_SAID;
  if (!ask(OPEN, in, sizeof in, out, sizeof out, &s->took)) return 0;
  LOG("[chip] %s: result %d, code %x, %u ms", name, (int)out[O_RESULT], out[O_CODE], s->took);
  log_text(out + O_TEXT);
  if (out[O_RESULT]) return 0;
  opened[free] = s; s->is_open = 1;                    /* so it is closed, whatever else is in the answer */
  s->handle = out[O_HANDLE]; s->pictures = out[O_PICTURES]; s->rows = (out[O_ROWS] + ROW_STEP - 1) & ~(u32)(ROW_STEP - 1);
  s->list = (chip_part){ out[O_LIST], out[O_ENTRIES] < ENTRIES_MOST ? out[O_ENTRIES] * ENTRY : 0 }; s->ring = (chip_part){ out[O_RING], out[O_RING_BYTES] };
  u32 low = ~0u, high = 0;
  for (u32 i = 0; i < s->pictures && i < CHIP_PICTURES; i++) { u32 at = s->at[i] = out[O_AT + i]; if (at < low) low = at; if (at > high) high = at; }
  LOG("[chip] %s: handle %x, %u pictures of %ux%u, the lowest at %x, the highest at %x; a list of %u at %x, a ring of %u bytes at %x", name, s->handle, s->pictures, out[O_WIDTH], out[O_ROWS], low, high,
      out[O_ENTRIES], s->list.from, s->ring.bytes, s->ring.from);
  return usable(s) ? 1 : -1;
}
static int decode(chip_stream *s, int piece, u32 entry, u32 n);
/* The driver has still to say of some pieces that they are free. What is not fetched stays in it, and whoever opens the decoder next finds its event: so the test took itself for another program
 * (in the car, 28 December 2026). ask_more: the decoder may let go of a piece only when it is asked once more */
static void fetch_the_last(chip_stream *s, int ask_more)
{
  enum { FETCH_MS = 300 };
  u32 waiting = 0;
  for (u32 t = GetTickCount(); trust == CHIP_FINE; Sleep(1)) {
    if (!look_at_slots()) return;
    waiting = 0;
    for (int i = s->first; i < s->first + s->slots; i++) waiting |= (u32)slot[i].waits << i;
    if (!waiting || GetTickCount() - t > FETCH_MS) break;
    s->came = 0;
    if (ask_more && !decode(s, 0, 0, 0)) break;
  }
  if (waiting) LOG("[chip] %s: %s the decoder has not let go of the pieces %x of its input", s->name, ask_more ? "before it is closed" : "closed, and", waiting);
}
int chip_close(chip_stream *s)
{
  static u32 in[2], out[CLOSE_WORDS];
  u32 took = 0;
  for (int i = 0; i < CHIP_SLOTS; i++) if (opened[i] == s) opened[i] = 0;
  if (!s->is_open) return 1;
  fetch_the_last(s, 1);
  s->is_open = 0;
  in[0] = s->handle; in[1] = 0;
  out[0] = NOT_SAID; out[1] = 0;
  int ok = ask(CLOSE, in, sizeof in, out, sizeof out, &took) && !out[0];
  if (ok) LOG("[chip] %s is closed, %u ms", s->name, took);
  else { doubt(CHIP_UNSURE); LOGE("[chip] %s is NOT closed: result %d", s->name, (int)out[0]); }
  fetch_the_last(s, 0);
  return ok;
}

/* ---- pictures ---- */
static int harmless(u32 code) { return !code || code == 4 || code == (u32)-11 || code == (u32)-12; }      /* the unit's filter says nothing of these */
static int decode(chip_stream *s, int piece, u32 entry, u32 n)      /* n 0: nothing new */
{
  enum { AT_ONCE = 1, CODES_TOLD = 8, ANSWERS_TOLD = 12, AFTER_PICTURES = D_FIRST + CHIP_PICTURES * D_EACH };                /* AT_ONCE: each picture as soon as it is there */
  static u32 in[6], out[DECODE_WORDS];
  u32 took = 0;
  in[0] = s->handle; in[1] = n ? (u32)piece : 0; in[2] = n; in[3] = n ? s->list.from + entry * ENTRY : 0; in[4] = AT_ONCE; in[5] = 0;
  memset(out, 0, sizeof out);
  out[D_RESULT] = NOT_SAID;
  if (!ask(DECODE, in, sizeof in, out, sizeof out, &took)) return 0;
  s->took += took; s->result = (int)out[D_RESULT];
  if (s->told < ANSWERS_TOLD) {
    const u32 *p = out + D_FIRST;
    s->told++;
    LOG("[chip] %s: %u units: result %d, code %x, %u pictures, the first: %u %x %x %x %x; then %x %x; %u ms", s->name, n, s->result, out[D_CODE], out[D_PICTURES], p[0], p[1], p[2], p[3], p[4], out[AFTER_PICTURES], out[AFTER_PICTURES + 1], took);
  }
  if (!harmless(out[D_CODE]) && codes_told++ < CODES_TOLD) LOG("[chip] %s: decoding says code %x with result %d", s->name, out[D_CODE], (int)out[D_RESULT]);
  if (s->result == LOST) s->lost++;
  if (s->result == NOTHING_MORE || s->result == LOST) return 1;
  if (out[D_RESULT]) { LOGE("[chip] %s: decoding is refused, result %d, code %x", s->name, (int)out[D_RESULT], out[D_CODE]); return 0; }
  for (u32 i = 0; i < out[D_PICTURES]; i++) {
    u32 which = i < CHIP_PICTURES ? out[D_FIRST + i * D_EACH] : CHIP_PICTURES;
    if (which >= s->pictures || s->came >= CHIP_PICTURES) { LOGE("[chip] %s: %u pictures, and one of them is number %u of %u", s->name, out[D_PICTURES], which, s->pictures); return 0; }
    s->out[s->came++] = s->at[which];
  }
  return 1;
}
static int decode_all(chip_stream *s, int piece, u32 entry, u32 n)      /* until it wants more input, as the unit's filter does it */
{
  enum { TIMES_MOST = 8 };
  if (!decode(s, piece, entry, n)) return 0;
  for (int i = 0; i < TIMES_MOST && s->result != NOTHING_MORE; i++) if (!decode(s, 0, 0, 0)) return 0;
  return 1;
}
static int is_free(chip_part list, chip_part ring) { for (int i = 0; i < CHIP_SLOTS; i++) if (slot[i].waits && (meet(slot[i].list, list) || meet(slot[i].ring, ring))) return 0; return 1; }
static int free_slot(chip_stream *s, chip_part list, chip_part ring)      /* below 0: none, and none is to be had */
{
  for (u32 t = GetTickCount();; Sleep(1)) {
    if (!look_at_slots()) return -1;
    for (int i = s->first; i < s->first + s->slots; i++) if (!slot[i].waits && is_free(list, ring)) return i;
    if (GetTickCount() - t > longest) { doubt(CHIP_TOO_SLOW); LOGE("[chip] %s: no piece of the input is free after %u ms", s->name, GetTickCount() - t); return -1; }
    if (!decode(s, 0, 0, 0)) return -1;                /* it may let go of a piece only when it is asked for more */
  }
}
int chip_decode(chip_stream *s, const u32 *units, u32 n)
{
  u32 bytes = 0;
  const u32 *u = units;
  s->came = 0; s->took = 0;
  if (!s->is_open) return 0;
  if (!n) return look_at_slots() && decode_all(s, 0, 0, 0);
  for (u32 i = 0; i < n; i++) { bytes += *u; u += 1 + (*u + sizeof *u - 1) / sizeof *u; }
  if (n * ENTRY > s->list.bytes || bytes > s->ring.bytes) { LOGE("[chip] %s: %u units of %u bytes do not fit", s->name, n, bytes); return 0; }
  if ((s->next_entry + n) * ENTRY > s->list.bytes) s->next_entry = 0;
  if (s->next_byte + bytes > s->ring.bytes) s->next_byte = 0;
  chip_part list = { s->list.from + s->next_entry * ENTRY, n * ENTRY }, ring = { s->ring.from + s->next_byte, bytes };
  int piece = free_slot(s, list, ring);
  if (piece < 0) return 0;
  volatile u32 *entry = chip_memory(list.from);
  u = units;
  for (u32 i = 0, at = ring.from; i < n; i++) {
    copy_fast((void *)(mapped + (at - all.from)), u + 1, *u);      /* the unit's own memcpy, with which its filter does this */
    *entry++ = *u; *entry++ = at;
    at += *u; u += 1 + (*u + sizeof *u - 1) / sizeof *u;
  }
  u32 first = s->next_entry;
  s->next_entry += n; s->next_byte += bytes;
  __sync_synchronize();
  return say_when_free(piece, &list, &ring) && decode_all(s, piece, first, n);
}
int chip_ends(chip_stream *s)
{
  static const u32 END_OF_STREAM[] = { 1, 0x0B };      /* one unit of one byte */
  return chip_decode(s, END_OF_STREAM, 1);
}
