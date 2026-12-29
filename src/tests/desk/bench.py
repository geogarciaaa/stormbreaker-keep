"""bench.py - the car's own DipoClient.dll (IHU 3.0, AirPlay 210.81) running in an ARM emulator on the Mac.

What is real: every instruction of the library, its start-up data, its words, its plist reader and writer.
What is stood in for: Windows (coredll, ws2, MMTimer), written here in Python, and the network to the iPhone.
Rules: a Windows call that is not written here, a memory fault, or a run that does not end is an ERROR, never a silent 0."""
import ctypes, struct, sys, os
from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_INVALID, UC_HOOK_MEM_WRITE
from unicorn.arm_const import *
from xs import client
import re, collections
_twice = [n for n, k in collections.Counter(re.findall(r'^def (\w+)', open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'windows.py')).read(), re.M)).items() if k > 1]
if _twice: raise SystemExit('windows.py writes these twice: %s' % _twice)

LIB, HEAP, HEAP_END, STUB, STACK, STACK_TOP, END, THREAD_END = 0x10000000, 0x60000000, 0x62000000, 0x50000000, 0x70000000, 0x700F0000, 0x50080000, 0x50080010
REGS = [getattr(__import__('unicorn.arm_const', fromlist=['x']), 'UC_ARM_REG_R%d' % i) for i in range(13)]
THUMB = 0x20
TRUE_AT, FALSE_AT = 0x595C0, 0x595C4
LIMIT, SLICE = int(os.environ.get('BENCH_LIMIT', 60_000_000)), 400_000

class BenchError(Exception): pass

_system = ctypes.CDLL('/usr/lib/libSystem.B.dylib')
def aes_ecb(key, blocks):                               # Apple's own AES, so that neither the library nor our code checks itself
    out = ctypes.create_string_buffer(len(blocks)); n = ctypes.c_size_t()
    if _system.CCCrypt(0, 0, 2, key, len(key), None, blocks, len(blocks), out, len(blocks), ctypes.byref(n)): raise BenchError('CCCrypt')
    return out.raw
assert aes_ecb(bytes(range(16)), bytes.fromhex('00112233445566778899aabbccddeeff')).hex() == '69c4e0d86a7b0430d8cdb78070b4c55a'   # FIPS-197

class Bench:
    def __init__(s, shift=0):
        """shift: the library is loaded that much higher, as Windows may do it"""
        s.c = c = client(); s.lib = LIB + shift; s.uc = uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A9)
        uc.mem_map(s.lib, 0x80000); uc.mem_map(STUB, 0x100000); uc.mem_map(HEAP, HEAP_END - HEAP); uc.mem_map(STACK, 0x100000)
        uc.reg_write(UC_ARM_REG_C1_C0_2, uc.reg_read(UC_ARM_REG_C1_C0_2) | 0xF << 20); uc.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
        for n, v, vs, ra, rs in c.sec: uc.mem_write(s.lib + v, c.d[ra:ra + min(rs, max(vs, rs))])
        if shift: s._relocate(shift)
        s.reuse = None                                  # {}: memory that was given back is given out again at once, as Windows may do it. Else never, so that giving it back twice is always seen
        s.stubs, s.live, s.freed, s.events, s.log, s.threads, s.sockets, s.keys, s.taps = {}, {}, set(), {}, [], [], {}, {}, {}
        s.heap, s.handle, s.tick, s.error, s.on_sleep, s.fault, s.missing = HEAP + 0x1000, 0x900, 1000, 0, None, None, None
        s._imports(); s.now = None; s.locks = {}; s.classes = {}; s.windows = {}; s.idle = s.stub('idle'); s.tls = {}; s.on_tick = s.short = s.hold = None
        uc.hook_add(UC_HOOK_CODE, s._stub, begin=STUB, end=STUB + 0xFFFF)
        uc.hook_add(UC_HOOK_MEM_INVALID, s._bad)
        uc.hook_add(UC_HOOK_CODE, lambda u, a, n, x: u.emu_stop(), begin=THREAD_END, end=THREAD_END + 3)
        s.text = s.read(s.lib + 0x1000, 0x42670)
    # memory
    def read(s, a, n): return bytes(s.uc.mem_read(a, n))
    def write(s, a, b): s.uc.mem_write(a, bytes(b))
    def r32(s, a): return struct.unpack('<I', s.read(a, 4))[0]
    def w32(s, a, *v): s.write(a, struct.pack('<%dI' % len(v), *[x & 0xFFFFFFFF for x in v]))
    def cstr(s, a):
        b = b''
        while b'\0' not in b: b += s.read(a + len(b), 1)
        return b[:-1]
    def wstr(s, a):
        b = b''
        while b[-2:] != b'\0\0' or len(b) % 2: b += s.read(a + len(b), 2)
        return b[:-2].decode('utf-16le')
    def alloc(s, n):
        size = max(16, n + 31 & ~15)
        if s.reuse is not None and s.reuse.get(size): a = s.reuse[size].pop(); s.freed.discard(a)
        else: a = s.heap; s.heap += size
        s.live[a] = n
        if s.heap > HEAP_END: raise BenchError('heap is full')
        s.write(a, bytes(max(16, n + 15 & ~15))); return a
    def put(s, b): a = s.alloc(len(b)); s.write(a, b); return a
    def text_at(s, t): return s.put(t.encode() + b'\0')
    def free(s, a):
        if not a: return
        if a in s.freed: raise BenchError('freed twice: %x' % a)
        if a not in s.live: raise BenchError('free of what was not given out: %x' % a)
        n = s.live.pop(a); s.write(a, b'\xDD' * n); s.freed.add(a)      # use after free shows
        if s.reuse is not None: s.reuse.setdefault(max(16, n + 31 & ~15), []).append(a)
    def _relocate(s, by):
        c = s.c; pe = struct.unpack_from('<I', c.d, 0x3C)[0]; at, size = struct.unpack_from('<2I', c.d, pe + 24 + 96 + 5 * 8); q = c.off(c.base + at); end = q + size
        while q < end:
            page, n = struct.unpack_from('<2I', c.d, q)
            for i in range((n - 8) // 2):
                e = struct.unpack_from('<H', c.d, q + 8 + 2 * i)[0]
                if e >> 12 == 3: a = s.lib + page + (e & 0xFFF); s.w32(a, s.r32(a) + by)
                elif e >> 12: raise BenchError('relocation of kind %d' % (e >> 12))
            q += n
    def _imports(s):
        c, d = s.c, s.c.d; pe = struct.unpack_from('<I', d, 0x3C)[0]; q = c.off(c.base + struct.unpack_from('<I', d, pe + 24 + 96 + 8)[0]); k = 0
        name = lambda rva: d[c.off(c.base + rva):d.index(b'\0', c.off(c.base + rva))].decode('latin1')
        while True:
            ilt, _, _, nm, iat = struct.unpack_from('<5I', d, q); q += 20; i = 0
            if not nm: break
            while v := struct.unpack_from('<I', d, c.off(c.base + (ilt or iat)) + 4 * i)[0]:
                n = 'ord_%d' % (v & 0xFFFF) if v >> 31 else name(v + 2); a = STUB + 16 * k; k += 1
                s.w32(a, 0xE12FFF1E); s.w32(s.lib + iat + 4 * i, a); s.stubs[a] = n; i += 1
        s.next_stub = STUB + 16 * k
    def stub(s, name):                                  # an address of a Windows function, for our own code
        a = s.next_stub; s.next_stub += 16; s.w32(a, 0xE12FFF1E); s.stubs[a] = name; return a
    # running
    def reg(s, i): return s.uc.reg_read(REGS[i])
    def arg(s, i): return s.reg(i) if i < 4 else s.r32(s.uc.reg_read(UC_ARM_REG_SP) + 4 * (i - 4))
    def _bad(s, uc, kind, a, n, v, u): s.fault = 'memory fault at %x, from %x' % (a, uc.reg_read(UC_ARM_REG_PC)); return False
    def _stub(s, uc, a, n, u):
        name = s.stubs.get(a)
        if not name: return
        import windows
        f = getattr(windows, name, None)
        if not f:
            s.missing = '%s(%s) from %x' % (name, ', '.join('%x' % s.reg(i) for i in range(4)), uc.reg_read(UC_ARM_REG_LR)); uc.emu_stop(); return
        try: r = f(s)
        except Exception as e: s.fault = '%s: %s, from %x' % (name, e, uc.reg_read(UC_ARM_REG_LR)); uc.emu_stop(); return
        if r is not None:
            uc.reg_write(UC_ARM_REG_R0, r & 0xFFFFFFFF)
    def tap(s, at, f):                                  # f(bench) when the library gets to a place; if it gives a number, that is the function's answer
        def on(uc, a, n, u):
            r = f(s)
            if r is not None: uc.reg_write(UC_ARM_REG_R0, r & 0xFFFFFFFF); uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
        s.taps[at] = s.uc.hook_add(UC_HOOK_CODE, on, begin=at, end=at + 3); return s.taps[at]
    def untap(s, at): s.uc.hook_del(s.taps.pop(at))
    # Threads: one runs until it has to wait, then the next that can go on does. Time only passes when all wait.
    ALL = REGS + [UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_CPSR] + [UC_ARM_REG_D0 + i for i in range(32)]
    def wait(s, ready, until=None, late=0):             # from a Windows function: go on when ready() gives a number, or with `late` at the time `until`
        r = ready()
        if r is not None: return r
        s.now.update(ready=ready, until=until, late=late, regs=[s.uc.reg_read(r) for r in s.ALL]); s.uc.emu_stop()
        s.now['waits'] = True; return None
    def thread(s, fn, arg, by):
        if fn & 1: raise BenchError('a thread begins at Thumb code: %x. Windows CE starts it as ARM code (ihu/thread.s)' % fn)
        place = next((i for i in range(1, 12) if i not in {t['place'] for t in s.threads}), None)
        if not place: raise BenchError('too many threads')
        top = STACK + 0x10000 * place - 0x100; t = {'place': place, 'name': '%s %x' % (by, fn), 'by': by, 'ready': None, 'until': None, 'waits': False, 'done': False, 'handle': None, 'tls': {}}
        regs = [0] * len(s.ALL); regs[0] = arg; regs[13] = top; regs[14] = THREAD_END; regs[15] = fn; regs[16] = 0x1F
        t['regs'] = regs; s.threads.append(t); return t
    def _next(s):
        if s.on_tick: s.on_tick()
        for t in s.threads[1:] + s.threads[:1]:         # the one that is being tested comes last, so that the others get their turn
            if t['done'] or s.hold and s.hold(t): continue
            if not t['waits']: return t, None
            r = t['ready']()
            if r is not None: return t, r
        times = [t for t in s.threads if not t['done'] and not (s.hold and s.hold(t)) and t['waits'] and t['until'] is not None]
        if not times: raise BenchError('all wait for each other: ' + ', '.join(t['name'] for t in s.threads if not t['done']))
        t = min(times, key=lambda t: t['until']); s.tick = max(s.tick, t['until']); return t, t['late']() if callable(t['late']) else t['late']
    def _on(s, t, r):                                   # lets a thread go on
        uc = s.uc; s.now = t
        uc.reg_write(UC_ARM_REG_CPSR, t['regs'][16])   # the mode first: each has its own stack pointer
        for q, v in zip(s.ALL, t['regs']):
            if q != UC_ARM_REG_PC: uc.reg_write(q, v)
        pc = t['regs'][15]
        if t['waits']: uc.reg_write(UC_ARM_REG_R0, r & 0xFFFFFFFF); pc = t['regs'][14]; uc.reg_write(UC_ARM_REG_CPSR, t['regs'][16] & ~THUMB | (THUMB if pc & 1 else 0))
        t['waits'] = False; t['ready'] = t['until'] = None; return pc
    def call(s, fn, *a, regs=None, sp=None, until=END):
        uc = s.uc; sp = (sp or STACK_TOP - 0x400) & ~7; extra = a[4:]; sp -= len(extra) * 4 + 7 & ~7
        if extra: s.w32(sp, *extra)
        marks = {r: 0xBAD00000 + r for r in range(4, 12)}; marks.update({r: v for r, v in (regs or {}).items() if r in marks})
        first = [0] * len(s.ALL)
        for r, v in {**marks, **dict(enumerate(a[:4])), **(regs or {})}.items(): first[r] = v & 0xFFFFFFFF
        first[13], first[14], first[15], first[16] = sp, END, fn, 0x1F | (THUMB if fn & 1 else 0)
        main = {'place': 0, 'name': 'the test', 'by': 'test', 'ready': None, 'until': None, 'waits': False, 'done': False, 'handle': None, 'tls': s.tls, 'regs': first}
        s.threads.insert(0, main); s.fault = s.missing = None; t, pc, left = main, s._on(main, None), LIMIT
        try:
            while True:
                try: uc.emu_start(pc, END if until == END else until, count=min(left, SLICE))
                except UcError as e: raise BenchError('%s; %s; pc %x, in %s' % (e, s.fault, uc.reg_read(UC_ARM_REG_PC), t['name'])) from None
                left -= SLICE
                if s.missing: raise BenchError('a Windows function that is not written: ' + s.missing)
                if s.fault: raise BenchError(s.fault)
                pc = uc.reg_read(UC_ARM_REG_PC) & ~1
                if t is main and pc == until: break
                if pc == THREAD_END: s.end_thread(t)
                elif not t['waits']:
                    if left <= 0: raise BenchError('it does not end: pc %x %s, in %s' % (pc, s.stubs.get(pc, ''), t['name']))
                    t['regs'] = [uc.reg_read(r) for r in s.ALL]      # its time is up, the next one's turn
                    s.threads.remove(t); s.threads.append(t) if t is not main else s.threads.insert(0, t)
                t, r = s._next(); pc = s._on(t, r)
                if s.uc.reg_read(UC_ARM_REG_CPSR) & THUMB: pc |= 1
        finally: s.threads.remove(main)
        if until == END:
            if uc.reg_read(UC_ARM_REG_SP) != sp: raise BenchError('the stack is not as it was after %x' % fn)
            for q, v in marks.items():
                if v & 0xFFFFFFFF != uc.reg_read(REGS[q]): raise BenchError('r%d is not as it was after %x' % (q, fn))
        return uc.reg_read(UC_ARM_REG_R0)
    def end_thread(s, t):
        t['done'] = True
        if t['handle'] in s.events: s.events[t['handle']]['set'] = True
        s.threads.remove(t)
    def let_run(s, ms):                                 # the threads run for that long
        end = s.tick + ms; s.call(s.idle, end)
    def L(s, rva, *a): return s.call(s.lib + rva, *a)
    # the library's own plist reader and writer; Python's plistlib is on the other side
    def from_plist(s, data):
        e = s.alloc(4); r = s.L(0x193B8, s.put(data), len(data), 1, s.L(0x13790), e)
        if not r or s.r32(e): raise BenchError('the library does not read this plist: %x' % s.r32(e))
        return r
    def to_plist(s, obj):
        import plistlib
        data = s.L(0x1281C, 0, obj, 200, 0, 0)
        if not data: raise BenchError('the library does not write this')
        b = s.read(s.L(0x12240, data), s.L(0x12218, data)); s.release(data); return plistlib.loads(b)
    def release(s, o): s.L(0x12B5C, o)
