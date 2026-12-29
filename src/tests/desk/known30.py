"""known30.py - makes resize/known30.h: everything in the car's library that inside30.c relies on, and its checksum.
Words that Windows changes when it loads the library somewhere else are left out."""
import re, struct, sys, os
from xs import client
c = client(); d = c.d; here = os.path.dirname(os.path.abspath(__file__))
src = open(here + '/../../resize/inside30.c').read()
names = dict(re.findall(r'\b([A-Z][A-Z_]+) = (0x[0-9A-F]{4,5})\b', src)); at = {k: int(v, 16) for k, v in names.items()}
pe = struct.unpack_from('<I', d, 0x3C)[0]; q = c.off(c.base + struct.unpack_from('<I', d, pe + 24 + 96 + 40)[0]); end = q + struct.unpack_from('<I', d, pe + 24 + 96 + 44)[0]; moved = set()
while q < end:
    page, n = struct.unpack_from('<2I', d, q)
    for i in range((n - 8) // 2):
        e = struct.unpack_from('<H', d, q + 8 + 2 * i)[0]
        if e >> 12: moved.add(page + (e & 0xFFF))
    q += n
starts = sorted(f[1] - c.base for f in c.f); spans = []
def function(a):                                        # from the function that a is in, to the next one
    s = max(x for x in starts if x <= a); spans.append((s, min(x for x in starts if x > s)))
WORDS_OF_IT = {k for k in at if k.startswith('K_')}
DATA = {'DICT_KEYS', 'DICT_VALUES', 'LIST_VALUES', 'TRUE_AT', 'FALSE_AT', 'REQUESTS_AT', 'CLIENT'}      # tables of addresses and two pointers: nothing there stays the same
for k, a in at.items():
    if k in WORDS_OF_IT: t = d[c.off(c.base + a) + 8:].split(b'\0')[0]; spans.append((a, a + 8 + (len(t) + 4 & ~3)))
    elif k == 'OWN_SCREEN': spans.append((a, a + 64))      # 62 bytes
    elif k not in DATA: function(a)
for a in (0x1003B22C, 0x10020B2C, 0x10021B58, 0x10021364, 0x100028E4, 0x10020EB4, 0x100014A0, 0x10020EC8, 0x100426F0, 0x100426A4, 0x1001A478,      # the way of a touch: how the screen is described, made and started, and how its report gets to the iPhone
          0x1000B94C, 0x10011128, 0x10004908, 0x100010D4, 0x10009BA4, 0x10008854, 0x10005A70, 0x10005964, 0x1000B5F0, 0x1000F888 + 0x30000, 0x10011F94, 0x10026CAC, 0x10027568, 0x1001CD74, 0x1001C2B4, 0x10008440, 0x10006064, 0x10010354, 0x1000FA74, 0x10002F40, 0x10007F54, 0x10010950): function(a - c.base)       # the callers, whose stacks are read, and what is relied on about queues, the server's settings and the end of a session
# The Windows functions that inside30.c uses are among those that the library itself uses: where Windows puts their addresses, in the order of DO_... in inside30.h
USES = [('coredll.dll', 492), ('coredll.dll', 497), ('coredll.dll', 553), ('coredll.dll', 496), ('ws2.dll', 'accept'), ('ws2.dll', 'recv'), ('ws2.dll', 'closesocket'), ('ws2.dll', 'select'), ('coredll.dll', 516)]
places = {}; q = c.off(c.base + struct.unpack_from('<I', d, pe + 24 + 96 + 8)[0]); text = lambda a: d[c.off(c.base + a):].split(b'\0')[0].decode()
while (entry := struct.unpack_from('<5I', d, q))[3]:
    i = 0
    while v := struct.unpack_from('<I', d, c.off(c.base + entry[0]) + 4 * i)[0]:
        if v >> 31: places[text(entry[3]).lower(), v & 0xFFFF] = entry[4] + 4 * i
        else: places[text(entry[3]).lower(), text(v + 2)] = entry[4] + 4 * i; n = v + 2 & ~3; spans.append((n, n + (len(text(v + 2)) + 7 & ~3)))
        i += 1
    spans.append((entry[0], entry[0] + 4 * i)); q += 20      # which function belongs to which place: Windows does not change this list
runs = []
for s, e in sorted(set(spans)):
    a = s
    for w in range(s, e + 4, 4):
        if w >= e or w in moved or any(w + i in moved for i in (1, 2, 3)):
            if w > a: runs.append((a, (w - a) // 4))
            a = w + 4
runs = sorted(set(runs)); total = 0x811C9DC5
for a, n in runs:
    for w in struct.unpack_from('<%dI' % n, d, c.off(c.base + a)): total = (total ^ w) * 0x01000193 & 0xFFFFFFFF
out = '/* made by known30.py: do not change by hand */\nstatic const struct { u32 at, words; } KNOWN[] = {\n' + ''.join('  { 0x%X, %d },\n' % r for r in runs) + '};\n#define KNOWN_SUM 0x%08Xu\nstatic const u32 USES[DOES] = { %s };\n' % (total, ', '.join('0x%X' % places[u] for u in USES))
open(here + '/../../resize/known30.h', 'w').write(out)
print('%d pieces, %d words of the library are relied on, sum %08X' % (len(runs), sum(n for _, n in runs), total))
