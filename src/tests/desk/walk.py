"""walk.py - follows Thumb-2 code from its entries, instruction by instruction, and says where it goes and which constants it reads.
Unlike a list of all halfwords it does not take the constants between the functions for instructions."""
import struct
class Lost(Exception): pass

def walk(code, entries):
    """code: the bytes, counted from 0; entries: offsets. Gives (offsets that are instructions, offsets that are constants, what leads or reads outside, constants that are not in fours)"""
    size, ops, data, out, crooked = len(code), set(), set(), [], []
    half = lambda a: struct.unpack_from('<H', code, a)[0]
    sext = lambda v, bits: v - (1 << bits) if v >> bits - 1 else v
    todo, held = list(entries), set()                       # held: under a condition, so that an end there may not be one
    def goes(at, to):
        if 0 <= to < size: todo.append(to)
        else: out.append(('goes', at, to))
    def reads(at, frm, n):
        if frm % 4: crooked.append((at, frm))
        if 0 <= frm and frm + n <= size: data.update(range(frm, frm + n))
        else: out.append(('reads', at, frm))
    while todo:
        a = todo.pop()
        while a not in ops:
            if not 0 <= a <= size - 2: out.append(('runs on', a, a)); break
            h, pc, end, n = half(a), a + 4, False, 2; base = pc & ~3
            if h >> 11 >= 0x1D:
                n, l = 4, half(a + 2)
                if h >> 11 == 0x1E and l & 0x8000:
                    s, j1, j2 = h >> 10 & 1, l >> 13 & 1, l >> 11 & 1
                    if l & 0xD000 == 0x8000:
                        if h >> 6 & 15 < 14: goes(a, pc + sext(s << 20 | j2 << 19 | j1 << 18 | (h & 63) << 12 | (l & 0x7FF) << 1, 21))
                    elif l & 0x1000: goes(a, pc + sext(s << 24 | (1 ^ j1 ^ s) << 23 | (1 ^ j2 ^ s) << 22 | (h & 0x3FF) << 12 | (l & 0x7FF) << 1, 25)); end = not l & 0x4000
                    else: raise Lost('a call into ARM code at %x' % a)
                elif h == 0xE8DF and l & 0xFFE0 == 0xF000: raise Lost('a table of jumps at %x' % a)
                elif h & 0xFF7F in (0xF85F, 0xF81F, 0xF83F, 0xF91F, 0xF93F): reads(a, base + (l & 0xFFF) * (1 if h & 0x80 else -1), 4); end = h & 0xFF7F == 0xF85F and l >> 12 == 15
                elif h & 0xFF3F == 0xED1F or h & 0xFE5F == 0xE85F and h & 0x120: reads(a, base + (l & 0xFF) * 4 * (1 if h & 0x80 else -1), 8)
                elif h & 0xFBFF in (0xF20F, 0xF2AF): raise Lost('an address made from the place of the code at %x' % a)
                elif h & 0xFFD0 in (0xE890, 0xE910) and l & 0x8000 or h & 0xFF70 == 0xF850 and l >> 12 == 15: end = True
            elif h >> 12 == 13:
                if h >> 8 & 15 < 14: goes(a, pc + sext(h & 0xFF, 8) * 2)
                else: end = True
            elif h >> 11 == 0x1C: goes(a, pc + sext(h & 0x7FF, 11) * 2); end = True
            elif h & 0xF500 == 0xB100: goes(a, pc + ((h >> 9 & 1) << 6 | (h >> 3 & 31) << 1))
            elif h >> 11 == 9: reads(a, base + (h & 0xFF) * 4, 4)
            elif h >> 11 == 0x14: raise Lost('an address made from the place of the code at %x' % a)
            elif h & 0xFF87 in (0x4700, 0x4687) or h & 0xFF00 == 0xBD00: end = True
            elif h & 0xFF87 == 0x4487: raise Lost('a computed jump at %x' % a)
            elif h & 0xFF00 == 0xBF00 and h & 15:              # IT: one to four instructions
                at = a + 2
                for _ in range(4 - next(i for i in range(4) if h >> i & 1)): held.add(at); at += 4 if half(at) >> 11 >= 0x1D else 2
            ops.update(range(a, a + n))
            if end and a not in held: break
            a += n
    return ops, data, out, crooked
