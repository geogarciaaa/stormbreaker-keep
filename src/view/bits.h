/* bits.h - reads the numbers in the units of an H.264 stream, bit by bit. A 3 behind two zeros only stands there so that no start code comes about: it is left out */
#pragma once
#include "unit.h"
typedef struct { const u8 *p; u32 n, i; int z, left; u32 b; } bit_reader;      /* n bytes from p on; i: the next one; z: so many zeros in a row before it; left: bits of b that are still to come */
static inline u32 bit(bit_reader *s)
{
  if (!s->left) {
    u32 v = 0;
    if (s->i < s->n) { v = s->p[s->i++]; if (s->z >= 2 && v == 3) { s->z = 0; v = s->i < s->n ? s->p[s->i++] : 0; } s->z = v ? 0 : s->z + 1; }
    s->b = v; s->left = 8;
  }
  return s->b >> --s->left & 1;
}
static inline u32 bits(bit_reader *s, int n) { u32 v = 0; while (n--) v = v << 1 | bit(s); return v; }
static inline u32 ue(bit_reader *s) { int n = 0; while (!bit(s) && n < 31) n++; return (1u << n) - 1 + bits(s, n); }
static inline int se(bit_reader *s) { u32 k = ue(s); return k & 1 ? (int)(k / 2) + 1 : -(int)(k / 2); }
