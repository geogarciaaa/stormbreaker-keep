/* insound.c - CarPlay's music, a little changed on its way to the car: tone, width, evenness. This code does not run in the app: view/sound.c copies it into DiPO.exe, as inside30.c. No code of the car is changed.
 *
 * READ in the DipoClient.dll of an IHU 3.0: its client (at 5A0D4) keeps at 38 a table of its own, 68 bytes that dipo_initialize copied, with the functions of DiPOAdapter.dll that play and record. The one at 18 is called for each sound that
 * goes out: (client, 3C of it, channel, 0 get ready / 1 start / 2 stop, what sound: channels, a second, bits, -, kind). Then the adapter fetches what is to be heard with dipo_audio_output_get_samples, which calls what is at 14 of the stream:
 * (time, time, time, where to, how many bytes, 18 of the stream). The stream of channel 0 is at 40 of the client.
 *   out    comes before the first of the two. At the start of music it puts `fill` into the stream, on the thread that made it, so the stream cannot be gone
 *   fill   the library puts its sound there first, and then it is worked on in place
 * Calls, Siri and the voice of the directions are of other kinds, or have another channel, and are never touched.
 *
 * Rules: as in inside30.c nothing from outside of this file; and no division and no floating point, as those would be functions from outside. */
#include "insound.h"

#define HERE __attribute__((section(".text$is_m"), used, noinline))
#define MEM(at) (*(volatile u32 *)(unsigned long)(at))
#ifndef FN
#define FN(type, at) ((type)(at))
#endif
typedef u32 (*out_fn)(u32, u32, u32, u32, u32); typedef u32 (*fill_fn)(u32, u32, u32, u32, u32, u32);
enum { OWN_FILL = 0x1420, C_MAIN = 0x40, S_FILL = 0x14, READY = 0, START = 1, MAIN = 0, KIND_DEFAULT = 1, KIND_MEDIA = 2, KIND_SPOKEN = 6 };
enum { P_CHANNELS, P_RATE, P_BITS, P_KIND = 4 };

#if defined(__arm__)
/* as in inside30.c: r[0] to r[3], then r4 to r11, ip, lr; what was on the stack is from r[13] on. What `does` gives is the answer */
#define HOOK(name, does) \
  __attribute__((naked, section(".text$is_m"), used)) void name(void) { \
    __asm__("push {r0-r11, lr}\n mov r4, sp\n bic r5, r4, #7\n mov sp, r5\n mov r1, r4\n mov r0, r12\n bl " #does "\n mov sp, r4\n str r0, [sp]\n pop {r0-r11, pc}\n"); }
__attribute__((naked, aligned(SOUND_ALIGN), section(".text$is_a"), used)) void insound_begin(void) { __asm__("bx lr\n"); }
__attribute__((naked, section(".text$is_z"), used)) void insound_end(void) { __asm__("bx lr\n"); }
#else
#define HOOK(name, does)
#endif

HERE static s32 share(s32 v, s32 of) { return (s32)(((s64)v * of + (1 << 14)) >> 15); }
HERE static s32 size_of(s32 v) { return v < 0 ? -v : v; }
HERE static s32 doublings(u32 v)                       /* how often 1 has to be doubled for it, in 1/256; v at least 1 */
{
  s32 n = 31 - __builtin_clz(v);
  u32 rest = n > 16 ? v >> (n - 16) : v << (16 - n);   /* 1.0 to 2.0, with 16 bits behind the point */
  s32 f = (s32)rest - 65536;
  return n * 256 + (s32)(((s64)f * (88064 - (s32)((s64)f * 22528 >> 16))) >> 24);      /* within 1/100 of a doubling */
}
HERE static s32 doubled(s32 by)                        /* the other way round, as a share: ONE times 2 to the power of by / 256 */
{
  s32 n = by >> 8, f = by & 255;
  s32 v = 32768 + (f * (84 * 256 + f * 44) >> 8);      /* 2^f within 1/200 */
  return n >= 0 ? v << (n > 5 ? 5 : n) : v >> (n < -15 ? 15 : -n);
}
/* 32700 * ONE / v without a division: bit by bit, once in a chunk and only if it is too loud */
HERE static s32 fits_by(u32 v)
{
  u32 rest = 0, q = 0;
  u64 n = (u64)32700 << (15 + WORK_BITS);
  for (int i = 42; i >= 0; i--) { rest = rest << 1 | (u32)(n >> i & 1); q <<= 1; if (rest >= v) { rest -= v; q |= 1; } }
  return (s32)q;
}
HERE static void chunk(insound *p)                     /* from in[] to out[], which is the chunk before that one */
{
  const sound_set *s = &p->set[p->now & 1];
  s32 top = 0;
  int works = s->on && s->rate == (s32)p->rate;
  if (!works && !p->mix && p->now == p->wanted) {      /* off: only kept back for as long as always, so that turning it on is not heard */
    for (int i = 0; i < CHUNK; i++) for (int c = 0; c < 2; c++) { p->out[i][c] = (s16)(p->late_dry[i][c] >> WORK_BITS); p->late_dry[i][c] = p->late_wet[i][c] = p->in[i][c]; }
    p->gain = p->need = ONE;
    return;
  }
  for (int i = 0; i < CHUNK; i++) {
    s32 l = p->in[i][0], r = p->in[i][1];
    p->dry[i][0] = l; p->dry[i][1] = r;
    if (!works) { p->wet[i][0] = l; p->wet[i][1] = r; continue; }
    s32 v[2] = { share(l, s->before), share(r, s->before) };
    for (int c = 0; c < 2; c++) for (int b = 0; b < s->bands; b++) {
      const s32 *k = s->filter[b];
      sound_past *o = &p->past[b][c];
      s64 y = (s64)k[0] * v[c] + (s64)k[1] * o->x1 + (s64)k[2] * o->x2 - (s64)k[3] * o->y1 - (s64)k[4] * o->y2 + o->rest;
      o->x2 = o->x1; o->x1 = v[c]; o->y2 = o->y1; o->y1 = v[c] = (s32)(y >> COEF_BITS); o->rest = (s32)(y & ((1 << COEF_BITS) - 1));
    }
    if (s->wide | s->room) {                           /* only what differs between the two: a voice in the middle is as it was, and both together are, too */
      s32 side = (v[0] - v[1]) >> 1;
      p->side_low[0] += share(side - p->side_low[0], s->low); s32 upper = side - p->side_low[0];
      p->side_low[1] += share(upper - p->side_low[1], s->low); upper -= p->side_low[1];
      p->side_soft += share(p->side[(p->side_at - (u32)s->room_by) & (SIDE_ROOM - 1)] - p->side_soft, s->high);
      p->side[p->side_at++ & (SIDE_ROOM - 1)] = upper;
      s32 more = share(upper, s->wide) + share(p->side_soft, s->room);
      v[0] += more; v[1] -= more;
    }
    p->wet[i][0] = v[0]; p->wet[i][1] = v[1];
  }
  if (works && s->even) {
    for (int i = 0; i < CHUNK; i++) for (int c = 0; c < 2; c++) { s32 a = size_of(p->wet[i][c]); if (a > top) top = a; }
    /* up at once, down in about half a second */
    p->loud = top > p->loud ? p->loud + ((top - p->loud) >> 2) : p->loud - ((p->loud - top) >> 9);
    s32 over = doublings((u32)(p->loud >> WORK_BITS) + 1) - s->even_from, to = doubled(s->even_up - (over > 0 ? over * 5 >> 3 : 0)), from = p->even_gain;
    s32 step = to - from; step = step > 64 ? 64 : step < -512 ? -512 : step;
    for (int i = 0; i < CHUNK; i++) { s32 g = from + (step * (i + 1) >> 5); p->wet[i][0] = share(p->wet[i][0], g); p->wet[i][1] = share(p->wet[i][1], g); }
    p->even_gain = from + step;
  }
  /* The limiter: this chunk is heard after the next one is known. So the way down is always long enough, and nothing is cut off */
  top = 0;
  for (int i = 0; i < CHUNK; i++) for (int c = 0; c < 2; c++) { s32 a = size_of(p->wet[i][c]); if (a > top) top = a; }
  s32 need = top > 32700 << WORK_BITS ? fits_by((u32)top) : ONE, back = p->gain + ((ONE - p->gain + 255) >> 8), to = back < need ? back : need, from = p->gain, mixed = p->mix;
  if (p->need < to) to = p->need;
  if (need < ONE) p->held++;
  s32 aim = p->now != p->wanted ? 0 : works ? ONE : 0, step = aim > mixed ? 512 : -512;      /* another set: first what came, then the other one: 64 chunks each way */
  if (size_of(aim - mixed) < 512) step = aim - mixed;
  for (int i = 0; i < CHUNK; i++) {
    s32 g = from + ((to - from) * (i + 1) >> 5), m = mixed + (step * (i + 1) >> 5);
    for (int c = 0; c < 2; c++) {
      s32 a = p->late_dry[i][c], v = m ? share(share(p->late_wet[i][c], g), m) + share(a, ONE - m) : a;
      s32 rough = 1 << (WORK_BITS - 1);
      if (m) {                                         /* dither: two throws of the dice, one step wide each. Without it what is very quiet would be rough. What is not worked on is left as it came */
        p->chance = p->chance * 1664525 + 1013904223; u32 one = p->chance >> (32 - WORK_BITS);
        p->chance = p->chance * 1664525 + 1013904223; rough = (s32)one + (s32)(p->chance >> (32 - WORK_BITS)) - (1 << (WORK_BITS - 1));
      }
      v = (v + rough) >> WORK_BITS;
      p->out[i][c] = (s16)(v > 32767 ? 32767 : v < -32768 ? -32768 : v);
      p->late_dry[i][c] = p->dry[i][c]; p->late_wet[i][c] = p->wet[i][c];
    }
  }
  p->gain = to; p->need = need; p->mix = mixed + step;
  if (!p->mix && p->now != p->wanted) {
    p->now = p->wanted;
    for (int b = 0; b < BANDS; b++) for (int c = 0; c < 2; c++) p->past[b][c].x1 = p->past[b][c].x2 = p->past[b][c].y1 = p->past[b][c].y2 = p->past[b][c].rest = 0;
    for (int i = 0; i < SIDE_ROOM; i++) ((volatile s32 *)p->side)[i] = 0;
    for (int i = 0; i < CHUNK; i++) { p->late_wet[i][0] = p->late_dry[i][0]; p->late_wet[i][1] = p->late_dry[i][1]; }
    p->side_low[0] = p->side_low[1] = p->side_soft = p->loud = 0; p->even_gain = p->gain = p->need = ONE;
  }
}
/* Any number at a time. What comes out is what went in 2 * CHUNK before */
HERE u32 insound_run(insound *p, s16 *to, u32 frames)
{
  for (u32 i = 0; i < frames; i++) {
    s32 l = to[2 * i], r = to[2 * i + 1], a = size_of(l) > size_of(r) ? size_of(l) : size_of(r);
    if ((u32)a > p->most) p->most = (u32)a;
    p->in[p->at][0] = l * (1 << WORK_BITS); p->in[p->at][1] = r * (1 << WORK_BITS);
    to[2 * i] = p->out[p->at][0]; to[2 * i + 1] = p->out[p->at][1];
    if (++p->at == CHUNK) { p->at = 0; chunk(p); }
  }
  p->frames += frames;
  return frames;
}
HERE static void quiet(insound *p)                     /* a new sound: nothing of the last one is heard */
{
  volatile u8 *from = (volatile u8 *)&p->at, *end = (volatile u8 *)(p + 1);
  while (from < end) *from++ = 0;
  p->now = p->wanted; p->even_gain = p->gain = p->need = ONE;
}
__attribute__((section(".text$is_m"), used, noinline)) u32 insound_goes_out(insound *p, u32 *r)
{
  u32 client = r[0], what = r[13];
  if (r[2] == MAIN && r[3] == READY && what) {
    u32 kind = MEM(what + 4 * P_KIND);
    p->channels = MEM(what + 4 * P_CHANNELS); p->rate = MEM(what + 4 * P_RATE); p->bits = MEM(what + 4 * P_BITS); p->kind = kind; p->begun++;
    p->takes = p->channels == 2 && p->bits == 16 && (kind == KIND_MEDIA || kind == KIND_DEFAULT || kind == KIND_SPOKEN);
  }
  if (r[2] == MAIN && r[3] == START && p->takes) {
    u32 stream = MEM(client + C_MAIN), fill = stream ? MEM(stream + S_FILL) : 0;
    if (fill && fill == p->lib + OWN_FILL) { quiet(p); p->old_fill = fill; MEM(stream + S_FILL) = (u32)(unsigned long)p->thunk[SOUND_FILL]; p->streams++; }
  }
  return FN(out_fn, p->old_out)(client, r[1], r[2], r[3], what);
}
__attribute__((section(".text$is_m"), used, noinline)) u32 insound_fills(insound *p, u32 *r)
{
  u32 is = FN(fill_fn, p->old_fill)(r[0], r[1], r[2], r[3], r[13], r[14]);
  if (r[3] && !(r[3] & 1)) insound_run(p, (s16 *)(unsigned long)r[3], r[13] >> 2);
  return is;
}
HOOK(insound_out, insound_goes_out)
HOOK(insound_fill, insound_fills)
