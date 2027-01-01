/* video.c - the unit's own H.264 decoder (Renesas OpenMAX IL, libomxr_core.dll), used the way the unit's DecoderFilterH264.dll
 * uses it, and the pictures it makes. From SensusAuto, whose decoder this is.
 *
 *   carplay.c -> queue -> [decoder thread] -> OMX -> [picture thread]: copy -> one of four pictures -> the drawing thread
 *
 * The parameter numbers and structures were read out of the unit's DLLs. Structures are arrays of 32-bit words here. */
#include "unit.h"
#include "graph30.h"
#include "second.h"

enum { STATE_LOADED = 1, STATE_IDLE = 2, STATE_RUN = 3, CMD_STATE = 0 };
enum { P_VIDEO_INIT = 0x01000004, P_PORT = 0x02000001, P_FORMAT = 0x06000001, P_STORE_UNIT = 0x7F005000 };
enum { FLAG_EOS = 1, FLAG_END_OF_FRAME = 0x10, NV12 = 0x15, TRY_LATER = (int)0x80001011 };

typedef struct {                                       /* OMX_BUFFERHEADERTYPE */
  u32 size, version; u8 *data; u32 room, filled, offset; void *app, *platform, *in_private, *out_private, *mark, *mark_data;
  u32 ticks, pad, time_lo, time_hi, flags, out_port, in_port;
} omx_buffer;
typedef char buffer_check[__builtin_offsetof(omx_buffer, flags) == 0x40 && __builtin_offsetof(omx_buffer, ticks) == 0x30 ? 1 : -1];
typedef struct omx {                                   /* OMX_COMPONENTTYPE */
  u32 size, version; void *component, *app; void *get_version;
  int (*command)(struct omx *, u32, u32, void *);
  int (*get)(struct omx *, u32, void *); int (*set)(struct omx *, u32, void *);
  void *get_config, *set_config, *extension; int (*state)(struct omx *, u32 *); void *tunnel, *use;
  int (*allocate)(struct omx *, omx_buffer **, u32, void *, u32); int (*release)(struct omx *, u32, omx_buffer *);
  int (*empty)(struct omx *, omx_buffer *); int (*fill)(struct omx *, omx_buffer *);
} omx;
typedef char omx_check[__builtin_offsetof(omx, command) == 0x14 && __builtin_offsetof(omx, allocate) == 0x38 && __builtin_offsetof(omx, empty) == 0x40 ? 1 : -1];

/* ---- what is asked for ---- */
static struct { int w, h, x, y, cw, ch; } want, now;       /* now: what the open decoder was opened for */
static volatile int asked, wanted;                     /* asked: counts video_start and video_stop; wanted: 1 after a start */
static volatile int plane;                             /* the 3.0 DirectShow filters draw on the unit's video plane */
static unsigned plane_seen;
static volatile int stop_pending, decoder_closing;
static lock lk;
enum { VIDEO_CLOSE_MS = 11000, VIDEO_POLL_MS = 20 };
static HANDLE work, room, state_event, filled_event;
volatile unsigned video_pictures;
volatile int video_failed, video_opening;

/* ---- the queue from carplay.c ---- */
#define SLOTS 300                                      /* five seconds of pictures at 60 a second, ten at 30: ending the unit's own player and joining the filters takes a while */
#define SLOT_STEP 16384u                               /* most pictures are far smaller than a key picture */
static struct { u8 *p; u32 n, cap, ts, due; int config; } slot[SLOTS];
static u32 slot_in, slot_out, slots_full;
static int in_use = -1;                                /* the slot that decoder() reads without the lock, for as long as an opening takes: nothing is written there */

/* ---- the pictures ---- */
static u8 *picture[4];
static u32 picture_room;
static int pic_w, pic_h, newest = -1, showing = -1, looking = -1, is_fresh, picture_mode;

void video_push(const u8 *p, u32 n, u32 ts, u32 due, int config)
{
  lock_in(&lk);
  if (slot_in - slot_out >= SLOTS || !wanted || (int)(slot_in % SLOTS) == in_use) {
    if (slots_full++ < 5) LOGE("[video] a picture is lost: %s", wanted ? "the decoder does not keep up" : "nothing is started");
    lock_out(&lk);
    return;
  }
  u32 i = slot_in % SLOTS;
  if (slot[i].cap < n) {
    u32 cap = (n + SLOT_STEP) & ~(SLOT_STEP - 1);
    if (slot[i].p) ihu_free(slot[i].p);
    slot[i].p = ihu_alloc(cap);
    slot[i].cap = slot[i].p ? cap : 0;
  }
  if (slot[i].cap >= n) { copy_fast(slot[i].p, p, n); slot[i].n = n; slot[i].ts = ts; slot[i].due = due; slot[i].config = config; slot_in++; }
  else LOGE("[video] no memory for a picture of %u bytes", n);
  lock_out(&lk);
  SetEvent(work);
}

static void plane_sync(void)
{
  lock_in(&lk);
  if (plane) {
    if (plane == 1) {                                  /* the plane draws itself: count what the renderer took. Capture (2) counts in video_from_graph */
      unsigned shown = graph30_shown();
      __sync_add_and_fetch(&video_pictures, shown - plane_seen);
      plane_seen = shown;
    }
    int state = graph30_state();
    if (state == G30_FAILED || state == G30_HUNG) video_failed = 1;
  }
  lock_out(&lk);
}

int video_room(void)
{
  if (!work) return SLOTS - (int)(slot_in - slot_out);
  lock_in(&lk);
  int room = SLOTS - (int)(slot_in - slot_out);
  lock_out(&lk);
  if (plane) {
    plane_sync();
    int graph_room = graph30_room();
    return room < graph_room ? room : graph_room;
  }
  return room;
}

int video_plane(void) { return plane == 1; }           /* 1: the plane draws. Capture (2) presents through video_take, like the OMX path */

/* ---- the decoder ---- */
static struct {
  HANDLE dll; int (*init)(void), (*deinit)(void), (*get)(omx **, const char *, void *, void *), (*release)(omx *), (*log_mode)(u32);
} lib;
#ifndef SECOND
int omx_open;                                          /* successful OMX_Init calls in both copies of this file */
volatile int omx_guard;                                /* serializes init/deinit with the shared count */
#else
extern int omx_open;
extern volatile int omx_guard;
#endif
static void omx_lock(void) { while (__sync_lock_test_and_set(&omx_guard, 1)) Sleep(1); }
static void omx_unlock(void) { __sync_lock_release(&omx_guard); }
static omx *dec;
static int omx_failed, omx_initialized;                /* this copy owns one successful OMX_Init */
static volatile u32 at_state;
static volatile int broken;                            /* errors since the last picture */
#define PORT_WORDS 24
static u32 port[2][PORT_WORDS];
static u32 first_port;
#define MOST 32
static omx_buffer *in_all[MOST], *out_all[MOST];
static omx_buffer *in_free[MOST], *out_full[64];
static volatile u32 in_put, in_got, out_put, out_got;
static u32 fed, fed_bytes, ready_told;

static int on_omx_event(omx *h, void *app, u32 event, u32 a, u32 b, void *p)
{
  (void)h; (void)app; (void)p;
  if (event == 0) { LOGD("[video] done: command %u, %u", a, b); if (a == CMD_STATE) { at_state = b; SetEvent(state_event); } }
  else if (event == 1) { LOGE("[video] the decoder reports error %x (%u)", a, b); if (a != 0x80001005u) broken++; }
  else if (event == 3) LOG("[video] the decoder has new settings for port %u (%x)", a, b);
  else LOGD("[video] decoder event %u: %x %x", event, a, b);
  return 0;
}
static int on_emptied(omx *h, void *app, omx_buffer *b) { (void)h; (void)app; lock_in(&lk); in_free[in_put++ % MOST] = b; lock_out(&lk); SetEvent(room); return 0; }
static int on_filled(omx *h, void *app, omx_buffer *b) { (void)h; (void)app; lock_in(&lk); out_full[out_put++ % 64] = b; lock_out(&lk); SetEvent(filled_event); return 0; }
static void *const callbacks[3] = { (void *)on_omx_event, (void *)on_emptied, (void *)on_filled };

static int go_to(u32 state, const char *name)
{
  ResetEvent(state_event);
  int e = dec->command(dec, CMD_STATE, state, 0);
  LOGD("[video] to state %s: %x", name, e);
  return e;
}
static int reached(u32 state, const char *name)
{
  for (u32 t = GetTickCount(); GetTickCount() - t < 2000; ) { if (at_state == state) return 1; WaitForSingleObject(state_event, 50); }
  LOGE("[video] the decoder does not reach the state %s", name);
  return 0;
}

static void show_port(const char *when, const u32 *p)
{
  LOG("[video] port %u, %s: %u buffers (at least %u) of %u bytes, %ux%u, row %d, rows %u, coding %x, colour %x", p[2], when, p[4], p[5], p[6], p[12], p[13], (int)p[14], p[15], p[19], p[20]);
}

static int open_graph(int w, int h)
{
  broken = 0; fed = fed_bytes = ready_told = 0;
  second_opens();
  int r = graph30_open(w, h, now.x, now.cw, FULL_W, resize_top(now.cw, now.ch) ? now.ch : FULL_H);
  second_opened(r > 0);
  lock_in(&lk); plane = r > 0 ? (graph30_capture() ? 2 : 1) : 0; plane_seen = 0; lock_out(&lk);     /* 1: on the plane. 2: capture - the decoder runs, we draw its pictures */
  return r;
}

static int omx_library(void)
{
  if (omx_failed) return 0;
  if (!lib.dll) {
    HANDLE d = dll_load("libomxr_core.dll");
    if (!d) return 0;
    lib.init = dll_function(d, "OMX_Init");
    lib.deinit = dll_function(d, "OMX_Deinit");
    lib.get = dll_function(d, "OMX_GetHandle");
    lib.release = dll_function(d, "OMX_FreeHandle");
    lib.log_mode = dll_function(d, "OMXR_SetLogMode");
    if (!lib.init || !lib.get || !lib.release) {
      FreeLibrary(d); omx_failed = 1; lib.dll = 0; return 0;
    }
    lib.dll = d;
  }
  return lib.init && lib.get && lib.release;
}

static int release_buffer(omx_buffer **slot, u32 port, const char *what)
{
  if (!*slot) return 1;
  int e = dec->release(dec, port, *slot);
  *slot = 0;
  if (e) LOGE("[video] releasing the %s failed: %x", what, (unsigned)e);
  return !e;
}

/* Close the OpenMAX side without changing the video_failed flag. The caller decides whether this
 * is a retry, a fallback, or the end of the program. */
static int close_omx(void)
{
  int ok = 1, e = 0, f = 0;
  if (dec) {
    LOG("[video] closing the decoder, %u pictures were given to it, %u kB", fed, fed_bytes >> 10);
    if (at_state == STATE_RUN) {
      if (go_to(STATE_IDLE, "idle")) ok = 0;
      else if (!reached(STATE_IDLE, "idle")) ok = 0;
    }
    if (at_state == STATE_IDLE && go_to(STATE_LOADED, "loaded")) ok = 0;
    lock_in(&lk); picture_mode = 0; lock_out(&lk);
    for (int i = 0; i < MOST; i++) {
      if (!release_buffer(&in_all[i], first_port, "input buffer")) ok = 0;
      if (!release_buffer(&out_all[i], first_port + 1, "output buffer")) ok = 0;
    }
    if (!reached(STATE_LOADED, "loaded")) ok = 0;
    e = lib.release(dec);
    if (e) LOGE("[video] releasing the decoder handle failed: %x", (unsigned)e);
    dec = 0;
  }
  if (omx_initialized) {
    omx_lock();
    omx_initialized = 0;
    if (__sync_sub_and_fetch(&omx_open, 1) == 0 && lib.deinit) {
      f = lib.deinit();
      if (f) LOGE("[video] OMX_Deinit failed: %x", (unsigned)f);
    }
    omx_unlock();
  }
  if (e || f) ok = 0;
  LOGD("[video] released: %x %x", e, f);
  return ok;
}

static int shut(void)
{
  decoder_closing = 1;
  if (plane) {
    lock_in(&lk); plane = 0; lock_out(&lk);
    LOG("[video] letting the 3.0 DirectShow filters go, %u pictures were given to them, %u kB", fed, fed_bytes >> 10);
    int r = graph30_close();
    decoder_closing = 0; stop_pending = 0;
    if (r) { second_closed(); carplay_both_ended(); } else video_failed = 1;
    return r;
  }
  int ok = close_omx();
  decoder_closing = 0; stop_pending = 0;
  if (!ok) video_failed = 1;
  return ok;
}

#define TRY(what, call) do { int e_ = (call); LOGD("[video] " what ": %x", e_); if (e_) { LOGE("[video] " what " failed: %x", e_); goto omx_fail; } } while (0)

static int open_decoder(int w, int h)
{
  int graph_w = w, graph_h = h;
  u32 init[4] = { 16, 0 }, unit[4] = { 16, 0 };
  if (!omx_library()) {
    if (lib.dll) lib.dll = 0;
    return open_graph(graph_w, graph_h);
  }
  w = (w + 15) & ~15;
  h = (h + 15) & ~15;
  now.w = w; now.h = h;
  lock_in(&lk); plane = 0; lock_out(&lk);
  if (lib.log_mode) lib.log_mode(0);
  broken = 0; at_state = STATE_LOADED;
  in_put = in_got = out_put = out_got = 0; fed = fed_bytes = ready_told = 0;
  omx_lock();
  int init_result = lib.init();
  if (!init_result) {
    omx_initialized = 1;
    __sync_add_and_fetch(&omx_open, 1);
  }
  omx_unlock();
  if (init_result) {
    LOGE("OMX_Init failed: %x", init_result);
    if (lib.dll) FreeLibrary(lib.dll);
    lib.dll = 0; omx_failed = 1;
    return open_graph(graph_w, graph_h);
  }
  int omx_result = lib.get(&dec, "OMX.RENESAS.VIDEO.DECODER.H264", 0, (void *)callbacks);
  if (omx_result || !dec) {
    if (!close_omx()) {
      LOGE("[video] OpenMAX cleanup failed after OMX_GetHandle");
      video_failed = 1;
    }
    if (lib.dll) FreeLibrary(lib.dll);
    lib.dll = 0; omx_failed = 1;
    return open_graph(graph_w, graph_h);
  }
  omx_failed = 0;
  TRY("video ports", dec->get(dec, P_VIDEO_INIT, init));
  first_port = init[3];
  LOGD("[video] %u ports from %u", init[2], init[3]);
  for (u32 i = 0; i < 2; i++) {
    u32 *p = port[i];
    memset(p, 0, sizeof port[i]);
    p[0] = 0x60; p[2] = first_port + i;
    TRY("port settings", dec->get(dec, P_PORT, p));
    show_port("as it was", p);
    p[12] = (u32)w; p[13] = (u32)h;
    if (i) { p[14] = (u32)((w + 31) & ~31); p[15] = (u32)((h + 31) & ~31); p[20] = NV12; }
    TRY("port settings wanted", dec->set(dec, P_PORT, p));
  }
  u32 f[7] = { 0x1C, 0, first_port + 1, 0, 0, NV12, 0 };
  int e = dec->set(dec, P_FORMAT, f);
  LOGD("[video] output colour NV12: %x", e);
  unit[2] = first_port;
  e = dec->get(dec, P_STORE_UNIT, unit);
  if (!e) { unit[3] = 0; e = dec->set(dec, P_STORE_UNIT, unit); }
  LOGD("[video] whole pictures at a time: %x", e);
  for (u32 i = 0; i < 2; i++) { port[i][0] = 0x60; port[i][2] = first_port + i; TRY("port settings read back", dec->get(dec, P_PORT, port[i])); show_port("now", port[i]); }
  if (port[0][4] > MOST || port[1][4] > MOST || !port[0][4] || !port[1][4]) { LOGE("[video] a number of buffers that cannot be"); goto omx_fail; }

  if (go_to(STATE_IDLE, "idle")) { LOGE("[video] the decoder does not accept idle"); goto omx_fail; }
  for (u32 k = 0; k < 2; k++) for (u32 i = 0; i < port[k][4]; i++) {
    omx_buffer *b = 0;
    int r = dec->allocate(dec, &b, first_port + k, 0, port[k][6]);
    if (r || !b) { LOGE("[video] buffer %u of port %u: %x", i, first_port + k, r); goto omx_fail; }
    if (!i) LOGD("[video] buffers of port %u: header size %x version %x, %u bytes at %x", first_port + k, b->size, b->version, b->room, (u32)b->data);
    (k ? out_all : in_all)[i] = b;
    if (!k) { lock_in(&lk); in_free[in_put++ % MOST] = b; lock_out(&lk); }
  }
  if (!reached(STATE_IDLE, "idle")) goto omx_fail;
  if (go_to(STATE_RUN, "running") || !reached(STATE_RUN, "running")) { LOGE("[video] the decoder does not run"); goto omx_fail; }
  lock_in(&lk); picture_mode = 1; lock_out(&lk);
  for (u32 i = 0; i < port[1][4]; i++) {
    int r = dec->fill(dec, out_all[i]);
    if (r) { LOGE("[video] giving output buffer %u: %x", i, r); goto omx_fail; }
  }
  LOG("[video] the decoder runs");
  return 1;

omx_fail:
  if (!close_omx()) {
    LOGE("[video] OpenMAX cleanup failed; trying DirectShow anyway");
    video_failed = 1;
  }
  return open_graph(graph_w, graph_h);
}

static omx_buffer *free_input(void)
{
  for (u32 t = GetTickCount(); GetTickCount() - t < 1000; ) {
    omx_buffer *b = 0;
    lock_in(&lk); if (in_got != in_put) b = in_free[in_got++ % MOST]; lock_out(&lk);
    if (b) return b;
    WaitForSingleObject(room, 50);
  }
  LOGE("[video] the decoder has not taken a picture for a second");
  return 0;
}

/* one picture, or the stream's settings and the picture after them: in pieces if it is larger than a buffer */
static int give(const u8 *a, u32 an, const u8 *b, u32 bn, u32 ts, u32 due)
{
  u32 at = 0, all = an + bn;
  u64 us = (u64)ts * 1000u;
  if (plane) {
    graph30_times(ts, due);
    if (an) graph30_give(a, an);
    if (bn) graph30_give(b, bn);
    fed++; fed_bytes += all;
    return 1;
  }
  while (at < all) {
    omx_buffer *q = free_input();
    if (!q) return 0;
    u32 n = 0;
    while (n < q->room && at < all) {
      const u8 *from = at < an ? a + at : b + (at - an);
      u32 k = at < an ? an - at : all - at;
      if (k > q->room - n) k = q->room - n;
      copy_fast(q->data + n, from, k);
      n += k; at += k;
    }
    q->filled = n; q->offset = 0; q->ticks = 0;
    q->time_lo = (u32)us; q->time_hi = (u32)(us >> 32);
    q->flags = at == all ? FLAG_END_OF_FRAME : 0;
    int e;
    for (int i = 0; (e = dec->empty(dec, q)) == TRY_LATER && i < 100; i++) Sleep(5);
    if (e) {
      LOGE("[video] the decoder does not take %u bytes: %x", n, e);
      lock_in(&lk); in_free[in_put++ % MOST] = q; lock_out(&lk);
      return 0;
    }
  }
  fed++; fed_bytes += all;
  return 1;
}

/* ---- the thread that feeds the decoder ---- */
static DWORD decoder(void *unused)
{
  static u8 config[1024];
  u32 config_n = 0, config_all = 0;
  int seen = 0, open = 0, bad = 0;
  (void)unused;
  touch_stack(16);
  for (;;) {
    WaitForSingleObject(work, 250);
    SEEN(SEEN_DECODER);
    if (seen != asked) {
      seen = asked;
      if (!shut()) LOGE("[video] decoder shutdown failed during a restart");
      config_n = config_all = 0; open = 0; bad = 0;
      lock_in(&lk);
      if (!wanted) { newest = showing = -1; slot_out = slot_in; }
      lock_out(&lk);
    }
    while (wanted && seen == asked) {
      u32 i, have;
      SEEN(SEEN_DECODER);
      lock_in(&lk); have = slot_in - slot_out; i = slot_out % SLOTS; if (have) in_use = (int)i; lock_out(&lk);
      if (!have) break;
      if (!open) {
        lock_in(&lk); now = want; lock_out(&lk);
        video_opening = 1;
        u32 since = GetTickCount();
        int opened = open_decoder(now.w, now.h);
        video_opening = 0;
        LOG("[video] opening the decoder took %u ms and gave %d; %u pictures wait", GetTickCount() - since, opened, slot_in - slot_out);
        if (seen != asked) { lock_in(&lk); in_use = -1; lock_out(&lk); break; }      /* stopped or begun anew meanwhile: that opening is closed again, and says nothing about the new stream */
        if (opened < 0) {
          LOG("[video] decoder is busy; will retry");
          Sleep(2000);
          open = 0;
        }
        else {
          open = opened > 0 ? 1 : -1;
          if (open < 0) {
            LOGE("[video] there will be no picture");
            video_failed = 1;
            if (!shut()) LOGE("[video] decoder shutdown failed after the open failure");
          }
        }
      }
      if (slot[i].config) {
        char h[200];
        LOG("[video] the stream's settings, %u bytes: %s", slot[i].n, hex_text(h, sizeof h, slot[i].p, slot[i].n, 48));
        if (slot[i].n <= sizeof config) { memcpy(config, slot[i].p, slot[i].n); config_n = config_all = slot[i].n; } else LOGE("[video] settings too large");
      } else if (open > 0) {
        if (fed < 3 || slot[i].n > 200000) { char h[80]; LOGD("[video] picture %u, %u bytes, time %u: %s", fed, slot[i].n, slot[i].ts, hex_text(h, sizeof h, slot[i].p, slot[i].n, 16)); }
        if (give(config, config_n, slot[i].p, slot[i].n, slot[i].ts, slot[i].due)) { config_n = 0; bad = 0; } else bad++;
        if (bad > 3 || broken > 20) {
          LOGE("[video] the decoder is started anew");
          if (!shut()) LOGE("[video] decoder shutdown failed while restarting");
          open = 0; bad = 0; config_n = config_all;
        }
      }
      lock_in(&lk); in_use = -1; if (seen == asked) slot_out++; lock_out(&lk);
    }
  }
  return 0;
}

/* one decoded NV12 picture, already cropped, into a free drawing buffer: y/uv point at the crop's top-left, row is the source pitch. 0: no room */
static int store(const u8 *y, const u8 *uv, u32 row, int w, int h)
{
  u32 need = (u32)w * (u32)h * 3 / 2;
  int to;
  if (picture_room < need) {
    lock_in(&lk);
    newest = showing = looking = -1;
    for (int i = 0; i < 4; i++) picture[i] = ihu_alloc(need);     /* the old ones are left: one may be on its way to the screen */
    picture_room = picture[0] && picture[1] && picture[2] && picture[3] ? need : 0;
    if (!picture_room) for (int i = 0; i < 4; i++) { if (picture[i]) ihu_free(picture[i]); picture[i] = 0; }     /* nothing published (newest -1); free the partial set so the next try does not leak it */
    lock_out(&lk);
    if (!picture_room) { LOGE("[video] no memory for pictures: %u bytes each", need); return 0; }
  }
  lock_in(&lk);
  for (to = 0; to == newest || to == showing || to == looking; to++) ;
  lock_out(&lk);
  u8 *o = picture[to];
  for (int i = 0; i < h; i++, y += row, o += (u32)w) copy_fast(o, y, (u32)w);
  for (int i = 0; i < h / 2; i++, uv += row, o += (u32)w) copy_fast(o, uv, (u32)w);
  lock_in(&lk);
  pic_w = w; pic_h = h; newest = to; is_fresh = 1;
  lock_out(&lk);
  __sync_add_and_fetch(&video_pictures, 1);
  return 1;
}

/* ---- the thread that takes the pictures ---- */
static void keep(const omx_buffer *b)
{
  const u32 *p = port[1];
  u32 row = p[14], rows = p[15] ? p[15] : p[13], h = (u32)now.ch, t = GetTickCount();
  static u32 slow, most, sum, count;
  if (!row) row = (u32)((now.w + 31) & ~31);
  if (b->room && row * rows + row * h / 2 > b->room) { LOGE("[video] a picture smaller than it should be: %u bytes, row %u, rows %u", b->room, row, rows); return; }
  store(b->data + b->offset + row * (u32)now.y + (u32)now.x, b->data + b->offset + row * rows + row * (u32)(now.y / 2) + (u32)now.x, row, now.cw, now.ch);
  t = GetTickCount() - t;
  if (t > most) most = t;
  sum += t;
  if (t > 15) slow++;
  if (++count == 300) { LOGD("[video] taking a picture over: %u ms on average, %u at most, %u of 300 over 15 ms", sum / 300, most, slow); count = sum = most = slow = 0; }
}

static DWORD taker(void *unused)
{
  (void)unused;
  touch_stack(8);
  for (;;) {
    WaitForSingleObject(filled_event, 250);
    for (;;) {
      omx_buffer *b = 0;
      int run;
      lock_in(&lk); run = picture_mode; if (out_got != out_put) b = out_full[out_got++ % 64]; lock_out(&lk);
      if (!b) break;
      if (!run) continue;
      if (b->filled) {
        if (!ready_told) { ready_told = 1; LOG("[video] the first picture has come out: %u bytes, flags %x, brightness of its middle %u", b->filled, b->flags, b->data[b->offset + port[1][14] * (u32)(now.h / 2) + (u32)now.w / 2]); }
        broken = 0;                                    /* it copes */
        keep(b);
      } else LOGD("[video] an empty buffer has come out, flags %x", b->flags);
      b->filled = 0; b->offset = 0; b->flags = 0;
      int e = dec ? dec->fill(dec, b) : -1;
      if (e && picture_mode) LOGE("[video] giving an output buffer back: %x", e);
    }
  }
  return 0;
}

const u8 *video_take(const u8 **uv, int *w, int *h, int *fresh)
{
  if (plane) plane_sync();                              /* count/watch the graph either way */
  if (plane == 1) return 0;                             /* the plane draws itself */
  const u8 *r = 0;
  if (!work) return 0;
  lock_in(&lk);
  if (newest >= 0) { *fresh = is_fresh || showing != newest; is_fresh = 0; showing = newest; r = picture[newest]; *w = pic_w; *h = pic_h; *uv = r + pic_w * pic_h; }
  lock_out(&lk);
  return r;
}

/* A picture the DirectShow decoder made in capture mode (graph30, when the renderer would not take the stream): the sample
 * is an address of NV12 rows of `stride`, the luma plane `luma_rows` tall. Cropped by this stream's own rect - the same one
 * the OMX path uses - straight into the drawing buffers, so the GL path shows it full-screen without the video plane. */
int video_from_graph(const u8 *base, u32 stride, u32 luma_rows)
{
  return store(base + stride * (u32)now.y + (u32)now.x, base + stride * luma_rows + stride * (u32)(now.y / 2) + (u32)now.x, stride, now.cw, now.ch);
}

/* ---- the last picture of the video plane, see keep_last() in graph30.c ---- */
static u8 *kept;
static volatile int kept_w, kept_h, kept_news;         /* kept_w 0: there is none */
volatile int video_keeps_none;
enum { KEPT_BYTES = FULL_W * FULL_H * 3 / 2 };

/* 64 bytes with each access: the decoder's memory is slow to read, in small pieces most of all (from nis057489's CarPlay Core) */
static void copy_large(u8 *to, const u8 *from, u32 n)
{
#if defined(__arm__) || defined(_M_ARM)
  u32 left = ((u32)to | (u32)from) & 3 ? 0 : n / 64;   /* these instructions want whole words */
  if (left) __asm__ volatile("1: vldmia %1!, {d0-d7}\n vstmia %0!, {d0-d7}\n subs %2, %2, #1\n bne 1b"
    : "+r"(to), "+r"(from), "+r"(left) : : "d0", "d1", "d2", "d3", "d4", "d5", "d6", "d7", "cc", "memory");
  if (!(((u32)to | (u32)from) & 3)) n %= 64;
#endif
  if (n) copy_fast(to, from, n);
}
static int keep_proven, keep_marked;                   /* it has worked in this run; the mark is there */
int video_keep_may(void)
{
  if (video_keeps_none) return 0;
  if (!keep_proven && !keep_marked) keep_marked = carplay_mark(L"keep-try", 1);
  return keep_proven || keep_marked;
}
static int copy_kept(const u8 *base, u32 stride, u32 luma_rows)
{
  int w = now.cw, h = now.ch;
  kept_w = 0;
  if (!base || video_keeps_none || w <= 0 || h <= 0 || (u32)w * (u32)h * 3 / 2 > KEPT_BYTES) return 0;
  if (!kept && !(kept = ihu_alloc(KEPT_BYTES))) { LOGE("[video] no memory for the last picture"); return 0; }
  const u8 *y = base + stride * (u32)now.y + (u32)now.x, *uv = base + stride * luma_rows + stride * (u32)(now.y / 2) + (u32)now.x;
  u8 *to = kept;
  for (int i = 0; i < h; i++, y += stride, to += w) copy_large(to, y, (u32)w);
  for (int i = 0; i < h / 2; i++, uv += stride, to += w) copy_large(to, uv, (u32)w);
  if (!keep_proven) {
    char a[60], b[60];
    keep_proven = 1;
    LOG("[video] the last picture can be read. In its middle: brightness %s, colour %s", hex_text(a, sizeof a, kept + w * (h / 2) + w / 2, 12, 12), hex_text(b, sizeof b, kept + w * h + w * (h / 4) + (w / 2 & ~1), 12, 12));
  }
  kept_h = h; kept_news = 1;
  __sync_synchronize();
  kept_w = w;
  return 1;
}
int video_keep(const u8 *base, u32 stride, u32 luma_rows)
{
  int r = copy_kept(base, stride, luma_rows);
  if (keep_marked) { keep_marked = 0; carplay_mark(L"keep-try", 0); }
  return r;
}
int video_kept(int *x, int *y, int *w, int *h)         /* in the middle of the place, as carplay.c puts it */
{
  int kw = kept_w;
  if (!kw) return 0;
  *w = kw; *h = kept_h; *x = FULL_X + (FULL_W - *w) / 2; *y = FULL_Y + (FULL_H - *h) / 2;
  return 1;
}
const u8 *video_kept_take(const u8 **uv, int *w, int *h, int *fresh)
{
  int kw = kept_w;
  if (!kw) return 0;
  *w = kw; *h = kept_h; *uv = kept + *w * *h; *fresh = kept_news; kept_news = 0;
  return kept;
}

static void threads(void)
{
  if (work) return;
  lock_init(&lk);
  room = CreateEventW(0, 0, 0, 0); state_event = CreateEventW(0, 0, 0, 0); filled_event = CreateEventW(0, 0, 0, 0); work = CreateEventW(0, 0, 0, 0);
  thread_start("decoder", decoder, 0, 256 * 1024, 246);
  thread_start("pictures", taker, 0, 128 * 1024, 246);
}

void video_start(int w, int h, int x, int y, int cw, int ch)
{
  threads();
  lock_in(&lk);
  want.w = w; want.h = h; want.x = x; want.y = y; want.cw = cw; want.ch = ch;
  if (in_use >= 0) slot_in = (u32)in_use + 1;          /* a full queue would go on in the slot that is being read: so it begins behind it, with all others before it */
  slot_out = slot_in; slots_full = 0; video_failed = 0; wanted = 1; asked++;
  lock_out(&lk);
  SetEvent(work);
}

void video_stop(void)
{
  if (!work) return;
  lock_in(&lk); wanted = 0; asked++; stop_pending = 1; lock_out(&lk);
  SetEvent(work);
}

void video_end(void)
{
  video_stop();
  u32 started = GetTickCount();
  while ((stop_pending || decoder_closing) && GetTickCount() - started < VIDEO_CLOSE_MS) Sleep(VIDEO_POLL_MS);
  if (stop_pending || decoder_closing) {
    LOGE("[video] decoder did not finish closing");
    video_failed = 1;
  }
  if (graph30_end()) { second_closed(); carplay_both_ended(); } else video_failed = 1;
}
