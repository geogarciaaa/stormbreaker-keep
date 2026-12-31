/* convert.c - rows of the iPhone's map, sixteen dots at a time with the processor's vector unit. Only this file and the decoder are compiled for it (VECTOR in build.py).
 * row_colours and copy_groups are from Sensus-CarPlay-Core (core/convert.c; copy_large in core/util.c), changed here for u and v in rows of their own, and for both ranges of values.
 * BT.601. The iPhone says in the settings of its map that it uses all values from 0 to 255 (read in the car's log, December 2026); until 0.1.7 they were taken for 16 to 235, so what is dark was too dark, and the colours were too strong. */
#include <arm_neon.h>
#include "unit.h"

static const struct { u8 black, gain; int16_t blue, red, green_u, green_v; } COLOURS[] = { { 16, 149, 129, 102, -25, -52 }, { 0, 128, 113, 90, -22, -46 } };      /* 16 to 235, and 0 to 255. gain in 1/128, the others in 1/64 */

void row_colours(u32 *to, const u8 *y, const u8 *u, const u8 *v, int n, int all_values)
{
  const int16_t blue_u = COLOURS[!!all_values].blue, red_v = COLOURS[!!all_values].red, green_u = COLOURS[!!all_values].green_u, green_v = COLOURS[!!all_values].green_v;
  const uint8x8_t black = vdup_n_u8(COLOURS[!!all_values].black), gain = vdup_n_u8(COLOURS[!!all_values].gain);
  const int16x8_t middle = vdupq_n_s16(128);
  uint8x16x4_t out;
  out.val[3] = vdupq_n_u8(255);
  for (; n >= 16; n -= 16, to += 16, y += 16, u += 8, v += 8) {
    const uint8x16_t l = vld1q_u8(y);
    const int16x8_t cb = vsubq_s16(vreinterpretq_s16_u16(vmovl_u8(vld1_u8(u))), middle), cr = vsubq_s16(vreinterpretq_s16_u16(vmovl_u8(vld1_u8(v))), middle);
    const int16x8_t a = vreinterpretq_s16_u16(vshrq_n_u16(vmull_u8(vqsub_u8(vget_low_u8(l), black), gain), 1));      /* all in 1/64 */
    const int16x8_t b = vreinterpretq_s16_u16(vshrq_n_u16(vmull_u8(vqsub_u8(vget_high_u8(l), black), gain), 1));
    const int16x8_t blue = vmulq_n_s16(cb, blue_u), red = vmulq_n_s16(cr, red_v), green = vmlaq_n_s16(vmulq_n_s16(cb, green_u), cr, green_v);
    const int16x8x2_t bb = vzipq_s16(blue, blue), gg = vzipq_s16(green, green), rr = vzipq_s16(red, red);
    out.val[0] = vcombine_u8(vqrshrun_n_s16(vqaddq_s16(a, bb.val[0]), 6), vqrshrun_n_s16(vqaddq_s16(b, bb.val[1]), 6));
    out.val[1] = vcombine_u8(vqrshrun_n_s16(vqaddq_s16(a, gg.val[0]), 6), vqrshrun_n_s16(vqaddq_s16(b, gg.val[1]), 6));
    out.val[2] = vcombine_u8(vqrshrun_n_s16(vqaddq_s16(a, rr.val[0]), 6), vqrshrun_n_s16(vqaddq_s16(b, rr.val[1]), 6));
    vst4q_u8((u8 *)to, out);
  }
}

/* Two rows of a picture with the colours that they share, against the last picture. Bit g of the answer: something of the sixteen dots from 16 * g on is new, and `was` has it now */
u64 rows_new(const u8 *const now[4], u8 *const was[4], int groups)      /* both rows, u, v */
{
  enum { AHEAD = 96 };                                 /* this processor fetches nothing by itself */
  u64 which = 0;
  for (int g = 0; g < groups; g++) {
    const int at = g * 16, half = g * 8;
    if (!(g & 1)) for (int i = 0; i < 2; i++) { __builtin_prefetch(now[i] + at + AHEAD); __builtin_prefetch(was[i] + at + AHEAD); }
    const uint8x16_t a = vld1q_u8(now[0] + at), b = vld1q_u8(now[1] + at);
    const uint8x8_t u = vld1_u8(now[2] + half), v = vld1_u8(now[3] + half);
    const uint8x16_t d = vorrq_u8(vorrq_u8(veorq_u8(a, vld1q_u8(was[0] + at)), veorq_u8(b, vld1q_u8(was[1] + at))), veorq_u8(vcombine_u8(u, v), vcombine_u8(vld1_u8(was[2] + half), vld1_u8(was[3] + half))));
    const uint32x2_t h = vreinterpret_u32_u8(vorr_u8(vget_low_u8(d), vget_high_u8(d)));
    if (!(vget_lane_u32(h, 0) | vget_lane_u32(h, 1))) continue;
    which |= (u64)1 << g;
    vst1q_u8(was[0] + at, a); vst1q_u8(was[1] + at, b); vst1_u8(was[2] + half, u); vst1_u8(was[3] + half, v);
  }
  return which;
}

/* A row between two others, and a third longer: a and b are rows of n bytes (a multiple of 24), one below the other, and `quarters` of 4 come from b. In the row itself three dots become four in the same way. */
void larger_row(u8 *to, const u8 *a, const u8 *b, int quarters, int n)
{
  enum { THREE = 24, FOUR = 32 };
  u8 line[GAUGE_W + 1];
  const uint8x8_t of_a = vdup_n_u8((u8)(4 - quarters)), of_b = vdup_n_u8((u8)quarters), three = vdup_n_u8(3);
  for (int i = 0; i < n; i += 8) vst1_u8(line + i, vrshrn_n_u16(vmlal_u8(vmull_u8(vld1_u8(a + i), of_a), vld1_u8(b + i), of_b), 2));
  line[n] = line[n - 1];
  for (int i = 0; i < n; i += THREE, to += FOUR) {
    const uint8x8x3_t is = vld3_u8(line + i);
    const uint8x8_t next = vext_u8(is.val[0], vld1_dup_u8(line + i + THREE), 1);      /* the first dot of the three after these */
    uint8x8x4_t out;
    out.val[0] = is.val[0];
    out.val[1] = vrshrn_n_u16(vaddw_u8(vmull_u8(is.val[1], three), is.val[0]), 2);
    out.val[2] = vrhadd_u8(is.val[1], is.val[2]);
    out.val[3] = vrshrn_n_u16(vaddw_u8(vmull_u8(is.val[2], three), next), 2);
    vst4_u8(to, out);
  }
}
void mix(u8 *to, const u8 *from, const u8 *with, int share, u32 n)      /* share: of MIX_ALL so many parts of `with`; n: a multiple of 16 */
{
  const uint8x8_t old = vdup_n_u8((u8)(MIX_ALL - share)), new = vdup_n_u8((u8)share);
  for (u32 i = 0; i < n; i += 16) {
    __builtin_prefetch(from + i + 96); __builtin_prefetch(with + i + 96);
    const uint8x16_t a = vld1q_u8(from + i), b = vld1q_u8(with + i);
    vst1q_u8(to + i, vcombine_u8(vrshrn_n_u16(vmlal_u8(vmull_u8(vget_low_u8(a), old), vget_low_u8(b), new), 7), vrshrn_n_u16(vmlal_u8(vmull_u8(vget_high_u8(a), old), vget_high_u8(b), new), 7)));
  }
}

void fill_fourth(u32 *at, u32 pieces)                  /* the fourth byte of each dot becomes 255, sixteen dots in one go */
{
  if (pieces) __asm__ volatile("vmov.i32 q8, #0xFF000000\n 1: vldmia %0, {d0-d7}\n vorr q0, q0, q8\n vorr q1, q1, q8\n vorr q2, q2, q8\n vorr q3, q3, q8\n vstmia %0!, {d0-d7}\n subs %1, %1, #1\n bne 1b"
    : "+r"(at), "+r"(pieces) : : "d0", "d1", "d2", "d3", "d4", "d5", "d6", "d7", "d16", "d17", "cc", "memory");
}
void copy_groups(u32 *to, const u32 *from, u32 pieces)  /* pieces of sixteen dots, each in one go: the memory of pictures is slow to write in small ones */
{
  if (pieces) __asm__ volatile("1: vldmia %1!, {d0-d7}\n vstmia %0!, {d0-d7}\n subs %2, %2, #1\n bne 1b"
    : "+r"(to), "+r"(from), "+r"(pieces) : : "d0", "d1", "d2", "d3", "d4", "d5", "d6", "d7", "cc", "memory");
}
