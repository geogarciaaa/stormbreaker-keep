/* insound.h - what insound.c, which runs in the car's DiPO.exe, and the app (view/sound.c) have in common: CarPlay's music on its way to the car. For the DipoClient.dll of an IHU 3.0 only, as inside30.h */
#pragma once
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef int s32; typedef long long s64;
#if __SIZEOF_LONG__ == 8
typedef unsigned long u64;                             /* as stdint.h has it on a PC */
#else
typedef unsigned long long u64;
#endif
 typedef short s16;

enum { SOUND_MAGIC = 0x4E534F55, SOUND_ALIGN = 16, BANDS = 5, TERMS = 5, CHUNK = 32, SIDE_ROOM = 1024, COEF_BITS = 28, WORK_BITS = 12, ONE = 1 << 15 };      /* CHUNK: so many at a time, and as many are kept back, 0.7 ms: that is how the limiter knows what comes. ONE: 1.0 of all shares */
enum { SOUND_OUT, SOUND_FILL, SOUND_HOOKS };
typedef struct {                                       /* how it is to sound */
  s32 on, bands, rate;                                        /* the filters are for this many a second; with another number the music is left alone */
  s32 before;                                          /* ONE: as it came. Less makes room for what is raised */
  s32 filter[BANDS][TERMS];                            /* b0 b1 b2 a1 a2, with COEF_BITS behind the point; y = b0 x + b1 x1 + b2 x2 - a1 y1 - a2 y2 */
  s32 wide, room, room_by, low, high;                  /* what is added of the difference between left and right; of it once more, room_by later; the shares of two simple filters: below `low` nothing is widened, above `high` the later one is soft */
  s32 even, even_from, even_up;                        /* 1: loud and quiet are brought closer: what is above even_from (in 1/256 of a doubling) counts for less than half, and all is raised by even_up */
} sound_set;
typedef struct { s32 x1, x2, y1, y2, rest; } sound_past;      /* rest: what the last rounding left over goes into the next sample, so that nothing adds up at the low end */
typedef struct {
  /* written once */
  u32 magic, build, lib, thunk[SOUND_HOOKS][4], old_out;      /* old_out: where the car's own table led */
  /* written by the app: the set that is not in use, and then `wanted` */
  sound_set set[2]; volatile u32 wanted;
  /* read by the app. streams: how often music began with us in between; channels, rate, bits, kind: of the last sound that began, whatever it was */
  volatile u32 streams, begun, channels, rate, bits, kind, frames, held, most;      /* held: chunks that the limiter had to take back; most: the loudest that came, of 32768 */
  /* only for here */
  u32 old_fill, takes, now, at, seen, side_at, turn;
  u32 chance;
  s32 mix, gain, loud, even_gain, need, side_low[2], side_soft;
  sound_past past[BANDS][2];
  s32 in[CHUNK][2], dry[CHUNK][2], wet[CHUNK][2], late_dry[CHUNK][2], late_wet[CHUNK][2]; s16 out[CHUNK][2];
  s32 side[SIDE_ROOM];
} insound;
void insound_begin(void), insound_end(void), insound_out(void), insound_fill(void);
u32 insound_run(insound *p, s16 *to, u32 frames);
