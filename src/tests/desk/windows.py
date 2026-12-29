"""windows.py - the few Windows CE functions that the library calls, each under its name or its number in coredll.dll.
What a number is, was read from how the library uses it (its arguments and what it does with the result)."""
import struct
from unicorn import UcError
from unicorn.arm_const import *
from bench import BenchError, aes_ecb, REGS, THREAD_END
s32 = lambda v: v - (1 << 32) if v >> 31 else v

def ord_1346(b): return 0 if b.short and b.short(b) else b.alloc(b.reg(0) * b.reg(1))                    # calloc
def ord_1041(b): return 0 if b.short and b.short(b) else b.alloc(b.reg(0))                               # malloc
def ord_1018(b): b.free(b.reg(0)); return 0                             # free
def ord_1044(b): b.write(b.reg(0), b.read(b.reg(1), b.reg(2))); return b.reg(0)        # memcpy
def ord_1047(b): b.write(b.reg(0), bytes([b.reg(1) & 255]) * b.reg(2)); return b.reg(0)      # memset
def ord_1068(b): return len(b.cstr(b.reg(0)))                           # strlen
def ord_1065(b): x, y = b.cstr(b.reg(0)), b.cstr(b.reg(1)); return (x > y) - (x < y)         # strcmp
def ord_1491(b): v = b.r32(b.reg(0)); b.w32(b.reg(0), v + b.reg(1)); return v                 # InterlockedExchangeAdd
def ord_516(b): return b.error                                          # GetLastError
def ord_1043(b): x, y = b.read(b.reg(0), b.reg(2)), b.read(b.reg(1), b.reg(2)); return (x > y) - (x < y)      # memcmp
def ord_1046(b): return ord_1044(b)                                     # memmove
def ord_1071(b):                                                        # strncpy
    t = b.cstr(b.reg(1))[:b.reg(2)]; b.write(b.reg(0), t.ljust(b.reg(2), b'\0')); return b.reg(0)
def ord_1409(b): return b.put(b.cstr(b.reg(0)) + b'\0')                 # _strdup
def ord_1064(b): t = b.cstr(b.reg(0)); i = (t + b'\0').find(bytes([b.reg(1) & 255])); return b.reg(0) + i if i >= 0 else 0     # strchr
def ord_1410(b): x, y = b.cstr(b.reg(0)).lower(), b.cstr(b.reg(1)).lower(); return (x > y) - (x < y)         # _stricmp
def ord_2008(b):                                                        # unsigned divide: r1 / r0, what is left in r1
    from unicorn.arm_const import UC_ARM_REG_R1
    d, n = b.reg(0), b.reg(1)
    if not d: raise BenchError('divided by 0')
    b.uc.reg_write(UC_ARM_REG_R1, n % d); return n // d
def ord_2(b): return 0                                                  # InitializeCriticalSection
def ord_3(b): return 0                                                  # DeleteCriticalSection
def ord_4(b):                                                           # EnterCriticalSection
    a, me = b.reg(0), b.now
    def ready():
        who, n = b.locks.get(a, (None, 0))
        if n and who is not me: return None
        b.locks[a] = (me, n + 1); return 0
    return b.wait(ready)
def ord_5(b):                                                           # LeaveCriticalSection
    who, n = b.locks.get(b.reg(0), (None, 0))
    if not n or who is not b.now: raise BenchError('a lock is given back by who does not have it')
    b.locks[b.reg(0)] = (who, n - 1); return 0
def ord_10(b): v = b.r32(b.reg(0)) + 1; b.w32(b.reg(0), v); return v    # InterlockedIncrement
def ord_11(b): v = b.r32(b.reg(0)) - 1; b.w32(b.reg(0), v); return v    # InterlockedDecrement
def ord_12(b): v = b.r32(b.reg(0)); b.w32(b.reg(0), b.reg(1)); return v # InterlockedExchange
def ord_1492(b):                                                        # InterlockedCompareExchange
    v = b.r32(b.reg(0))
    if v == b.reg(2): b.w32(b.reg(0), b.reg(1))
    return v
def handle(b, kind, **k): b.handle += 4; b.events[b.handle] = {'kind': kind, 'set': False, 'keeps': True, **k}; return b.handle
def ord_495(b): return handle(b, 'event', set=bool(b.reg(2)), keeps=bool(b.reg(1)))      # CreateEventW(security, manual, state, name)
def ord_494(b):                                                         # EventModify: 1 pulse, 2 reset, 3 set
    e = b.events.get(b.reg(0))
    if not e: raise BenchError('no such event: %x' % b.reg(0))
    if b.reg(1) == 1: raise BenchError('pulse')
    e['set'] = b.reg(1) == 3; return 1
def ord_553(b):                                                         # CloseHandle
    if b.reg(0) not in b.events: raise BenchError('close of what is not open: %x' % b.reg(0))
    del b.events[b.reg(0)]; return 1
def ord_492(b):                                                         # CreateThread(security, stack, function, argument, flags, id)
    if getattr(b, 'no_thread', 0) and not b.lib <= b.reg(2) < b.lib + 0x60000: b.error = 8; return 0
    t = b.thread(b.reg(2), b.reg(3), 'library' if b.lib <= b.reg(2) < b.lib + 0x60000 else 'ours'); t['handle'] = handle(b, 'thread'); return t['handle']
def ord_6(b): b.uc.reg_write(UC_ARM_REG_LR, THREAD_END); return 0       # ExitThread
def ord_496(b): t = b.tick + b.reg(0); return b.wait(lambda: 0 if b.tick >= t else None, t, 0)      # Sleep
def ord_497(b):                                                         # WaitForSingleObject
    e, ms = b.events.get(b.reg(0)), b.reg(1)
    if not e: raise BenchError('wait for what is not there: %x' % b.reg(0))
    def ready():
        if not e['set']: return None
        if not e['keeps']: e['set'] = False
        return 0
    return b.wait(ready, None if ms == 0xFFFFFFFF else b.tick + ms, 258)
def idle(b): end = b.reg(0); return b.wait(lambda: 0 if b.tick >= end else None, end, 0)
def ord_1177(b): return b.lib                                           # GetModuleHandleW
def ord_95(b): a = b.reg(0); b.classes[b.wstr(b.r32(a + 36))] = b.r32(a + 4); return 0xC001      # RegisterClassW
def ord_246(b): h = handle(b, 'window'); b.windows[h] = {'does': b.classes[b.wstr(b.reg(1))], 'mail': []}; return h      # CreateWindowExW
def ord_265(b): b.windows.pop(b.reg(0), None); return 1                 # DestroyWindow
def ord_865(b): b.windows[b.reg(0)]['mail'].append((b.reg(1), b.reg(2), b.reg(3))); return 1      # PostMessageW
def ord_861(b):                                                         # GetMessageW
    to = b.reg(0)
    def ready():
        for h, w in b.windows.items():
            if w['mail']: b.w32(to, h, *w['mail'].pop(0), b.tick, 0, 0); return 1
    return b.wait(ready)
def ord_864(b): return 0                                                # PeekMessageW
def ord_870(b): return 0                                                # TranslateMessage
def ord_859(b):                                                         # DispatchMessageW: goes on in the window's function
    h, m, x, y = struct.unpack('<4I', b.read(b.reg(0), 16))
    for i, v in enumerate((h, m, x, y)): b.uc.reg_write(REGS[i], v)
    b.uc.reg_write(UC_ARM_REG_PC, b.windows[h]['does'])
def ord_264(b): return 0                                                # DefWindowProcW
def ord_875(b): b.log.append('timer of %d ms' % b.reg(2)); return b.reg(1) or 1      # SetTimer: noted, does not come
def ord_876(b): return 1                                                # KillTimer
def ord_1601(b): b.write(b.reg(1), bytes((7 * i + 3) & 255 for i in range(b.reg(0)))); return 1     # CeGenRandom, the same each time
def ord_538(b): b.tick += 1; b.w32(b.reg(0), b.tick * 1000, 0); return 1      # QueryPerformanceCounter
def ord_539(b): b.w32(b.reg(0), 1000000, 0); return 1                   # QueryPerformanceFrequency
def ord_535(b): return b.tick                             # GetTickCount
def _two(b, *at): return struct.unpack('<%dd' % (len(at) // 2), struct.pack('<%dI' % len(at), *[b.reg(i) for i in at]))
def _pair(b, v): b.uc.reg_write(REGS[1], v >> 32 & 0xFFFFFFFF); return v & 0xFFFFFFFF
def ord_2021(b): return _pair(b, struct.unpack('<Q', struct.pack('<d', struct.unpack('<f', struct.pack('<I', b.reg(0)))[0]))[0])      # a float as a double
def ord_2029(b): x, y = _two(b, 0, 1, 2, 3); return int(x < y)
def ord_2037(b): x, y = _two(b, 0, 1, 2, 3); return int(x >= y)
def ord_2045(b): return _pair(b, int(_two(b, 0, 1)[0]) & (1 << 64) - 1)      # a double as a whole number
def timeGetTime(b): b.tick += 1; return b.tick
def ord_1113(b): b.log.append('file asked for: ' + b.cstr(b.reg(0)).decode()); return 0      # fopen: there is none
def WSAStartup(b): return 0
def dipo_stream(b): b.pictures = []; return 0            # a stream of pictures begins. The decoder is in other files of the car
def dipo_picture(b): b.pictures.append(b.read(b.arg(2), b.arg(3))); return 0      # what the library passes on: each unit with its length in front
def dipo_told(b): b.log.append(('DiPO.exe is told', b.reg(2))); return 0      # the car's own HMI callback
def ord_1054(b):                                                        # realloc
    if b.short and b.short(b): return 0
    old, n = b.reg(0), b.reg(1)
    if old and old not in b.live: raise BenchError('realloc of what was not given out: %x' % old)
    a = b.alloc(n)
    if old: b.write(a, b.read(old, min(n, b.live[old]))); b.free(old)
    return a
def ord_461(b): b.log.append('registry asked for: ' + b.wstr(b.reg(1))); return 2      # RegOpenKeyExW: there is no such key
def ord_455(b): return 0                                                # RegCloseKey
def ord_520(b): return 5                                                # TlsCall: a place for this thread's own value
def ord_15(b): return b.now['tls'].get(b.reg(0), 0)                      # TlsGetValue
def ord_16(b): b.now['tls'][b.reg(0)] = b.reg(1); return 1              # TlsSetValue
def ord_500(b): return 1                                                # ResumeThread
def GetIfTable2(b):                                                     # one network card
    a = b.alloc(8 + 0x548); b.w32(a, 1); b.w32(a + 8 + 0x420, 6); b.write(a + 8 + 0x424, bytes.fromhex('021122334455')); b.w32(b.reg(0), a); return 0
def FreeMibTable(b): b.free(b.reg(0))
def ord_75(b): b.write(b.reg(0), b.wstr(b.reg(1)).encode()[:b.reg(2) - 1] + b'\0')      # wcstombs
def ord_1417(b):                                                        # iswctype(character, kinds)
    c, k = chr(b.reg(0) & 0xFFFF), b.reg(1); a = c.isascii()
    is_ = {1: a and c.isupper(), 2: a and c.islower(), 4: a and c.isdigit(), 8: c in ' \t\n\v\f\r', 0x10: a and c.isprintable() and not c.isalnum() and c != ' ', 0x20: ord(c) < 32 or ord(c) == 127, 0x40: c == ' ', 0x80: c in '0123456789abcdefABCDEF', 0x100: a and c.isalpha()}
    if k & ~0x1FF: raise BenchError('kind of character %x' % k)
    return int(any(is_[q] for q in is_ if k & q))
def ord_1090(b): c = b.reg(0) & 0xFF; return c + 32 if 65 <= c <= 90 else c      # tolower
def ord_2536(b): t = 134113536000000000 + b.tick * 10000; b.w32(b.reg(0), t & 0xFFFFFFFF, t >> 32)      # GetSystemTimeAsFileTime
def pair(b, i): return b.reg(i) | b.reg(i + 1) << 32
def give64(b, q, rest=None):
    b.uc.reg_write(UC_ARM_REG_R1, q >> 32 & 0xFFFFFFFF)
    if rest is not None: b.uc.reg_write(UC_ARM_REG_R2, rest & 0xFFFFFFFF); b.uc.reg_write(UC_ARM_REG_R3, rest >> 32 & 0xFFFFFFFF)
    return q & 0xFFFFFFFF
def ord_2000(b):                                                        # 64-bit divide; the kinds with and without a sign give the same here
    x, y = pair(b, 0), pair(b, 2)
    if x >> 63 or y >> 63 or not y: raise BenchError('64-bit divide of %x by %x' % (x, y))
    return give64(b, x // y, x % y)
def ord_27(b): b.write(b.reg(0), bytes(172)); return 0                  # GetTimeZoneInformation: UTC
def ord_21(b): b.write(b.reg(1), b.read(b.reg(0), 8)); return 1         # FileTimeToLocalFileTime
def ord_20(b):                                                          # FileTimeToSystemTime
    import datetime
    t = datetime.datetime(1601, 1, 1) + datetime.timedelta(microseconds=struct.unpack('<Q', b.read(b.reg(0), 8))[0] // 10)
    b.write(b.reg(1), struct.pack('<8H', t.year, t.month, t.isoweekday() % 7, t.day, t.hour, t.minute, t.second, t.microsecond // 1000)); return 1
def fmt(b, f, at):                                                      # the printf family; at: which argument is the first
    import re
    def one(m):
        nonlocal at
        flags, wide, dot, size, kind = m[1], m[2], m[3], m[4], m[5]
        if kind == '%': return '%'
        if wide == '*': wide = str(b.arg(at)); at += 1
        if dot == '.*': dot = '.%d' % b.arg(at); at += 1
        if size in ('ll', 'I64'): v = b.arg(at) | b.arg(at + 1) << 32; at += 2; bits = 64
        else: v = b.arg(at); at += 1; bits = 32
        if kind in 'di': v = v - (1 << bits) if v >> bits - 1 else v; kind = 'd'
        elif kind == 'u': kind = 'd'
        elif kind == 'c': return chr(v)
        elif kind == 's': v = (b.read(v, int(dot[1:])).split(b'\0')[0] if dot else b.cstr(v)).decode('latin1')
        elif kind == 'p': kind, wide, flags = 'X', '8', '0'
        elif kind not in 'xX': raise BenchError('printf %' + kind)
        return ('%' + flags + (wide or '') + (dot or '') + kind) % v
    return re.sub(r'%([-+ #0]*)(\*|\d+)?(\.\*|\.\d+)?(ll|I64|l|h)?([a-zA-Z%])', one, f)
def ord_719(b): t = fmt(b, b.cstr(b.reg(1)).decode('latin1'), 2).encode('latin1'); b.write(b.reg(0), t + b'\0'); return len(t)      # sprintf
def ord_2672(b):                                                        # _snprintf_s(to, size, count, format, ...)
    t = fmt(b, b.cstr(b.reg(3)).decode('latin1'), 4).encode('latin1')
    if len(t) >= b.reg(1): raise BenchError('_snprintf_s: too long')
    b.write(b.reg(0), t + b'\0'); return len(t)
def ord_541(b): b.log.append(b.wstr(b.reg(0)).strip()); return 0        # OutputDebugStringW: what the library itself writes in its log

# ws2.dll. A socket is a number here; `mail` is what the other side has sent.
def sock(b, **k): b.count_sockets = getattr(b, 'count_sockets', 0) + 1; h = 0x300 + 4 * b.count_sockets; b.sockets[h] = {'port': 0, 'mail': b'', 'closed': False, 'calls': [], **k}; return h
def socket(b): return sock(b, family=b.reg(0), kind=b.reg(1))
def its(b):
    if b.reg(0) not in b.sockets: raise BenchError('no such socket: %x' % b.reg(0))
    return b.sockets[b.reg(0)]
def setsockopt(b): its(b); return 0
def ioctlsocket(b): its(b)['no_wait'] = bool(b.r32(b.reg(2))); return 0
FD_READ, FD_ACCEPT, FD_CLOSE, WOULD_BLOCK = 1, 8, 0x20, 0x2733
def WSAAsyncSelect(b): k = its(b); k['tell'] = (b.reg(1), b.reg(2), b.reg(3)); tell(b, b.reg(0)); return 0
def tell(b, h):                                                         # a window that wants to know gets a message, once for each time it reads
    k = b.sockets[h]; w, m, mask = k.get('tell') or (0, 0, 0)
    if k.get('calls') and mask & FD_ACCEPT: b.windows[w]['mail'].append((m, h, FD_ACCEPT))
    if k['mail'] and mask & FD_READ: b.windows[w]['mail'].append((m, h, FD_READ))
    elif k['closed'] and mask & FD_CLOSE and not k.get('told'): k['told'] = True; b.windows[w]['mail'].append((m, h, FD_CLOSE))
def rings(b, h, **who): b.sockets[h]['calls'].append(who); tell(b, h)
def hangs_up(b, h): b.sockets[h]['closed'] = True; tell(b, h)
def arrive(b, h, data): b.sockets[h]['mail'] += data; tell(b, h)
def goes_out(b, k, data):
    k['sent'] = k.get('sent', b'') + data
    if k.get('to') and k['kind'] == 2:                                  # on this computer: to whoever has that port
        for q in b.sockets.values():
            if q['port'] == k['to'] and q['kind'] == 2: q['mail'] += data
def WSASend(b):                                                         # (socket, pieces, how many, &sent)
    k = its(b); data = b''.join(b.read(b.r32(b.reg(1) + 8 * i + 4), b.r32(b.reg(1) + 8 * i)) for i in range(b.reg(2)))
    goes_out(b, k, data); b.w32(b.reg(3), len(data))
    if k.get('phone'): k['phone'](b, b.reg(0))
    return 0
def WSAEventSelect(b): its(b); return 0
def bind(b):
    k = its(b); p = int.from_bytes(b.read(b.reg(1) + 2, 2), 'big'); k['port'] = p or 49152 + b.reg(0) % 1000; return 0
def listen(b): its(b)['listens'] = True; return 0
def getsockname(b):
    if b.reg(0) == 0xFFFFFFFF: b.error = 10038; return -1              # the library asks for a socket that it has closed itself
    k = its(b); b.write(b.reg(1), struct.pack('<H', k['family']) + k['port'].to_bytes(2, 'big') + bytes(12 if k['family'] == 2 else 24)); return 0
def closesocket(b):
    if b.sockets.pop(b.reg(0), None) is None: raise BenchError('close of a socket that is not open: %x' % b.reg(0))
    return 0
def htons(b): v = b.reg(0) & 0xFFFF; return v >> 8 | (v & 255) << 8
ntohs = htons
def htonl(b): return int.from_bytes(b.reg(0).to_bytes(4, 'little'), 'big')
ntohl = htonl
def ord_2002(b):                                                        # 64-bit divide without a sign
    x, y = pair(b, 0), pair(b, 2)
    if not y: raise BenchError('64-bit divide by 0')
    return give64(b, x // y, x % y)
def connect(b): its(b)['to'] = int.from_bytes(b.read(b.reg(1) + 2, 2), 'big'); return 0

def accept(b):
    k = its(b)
    if not k.get('calls'): raise BenchError('accept, but nobody calls')
    if k.get('sulks'): k['sulks'] -= 1; b.error = WOULD_BLOCK; return -1
    h = sock(b, family=k['family'], kind=1, no_wait=k.get('no_wait', False));      # as Windows does: what comes from a socket that does not wait, does not wait
    b.sockets[h]['fickle'] = k.get('fickle'); b.sockets[h].update(k['calls'].pop(0), of=k['port']); return h
def recv(b):
    k, to, want, flags = its(b), b.reg(1), b.reg(2), b.reg(3)
    def ready():
        if not k['mail']: return 0 if k['closed'] else None
        n = min(want, len(k['mail']), k.get('piece', 1 << 30)); b.write(to, k['mail'][:n]); k['mail'] = k['mail'][n:]; return n
    if flags: raise BenchError('recv: flags %x' % flags)
    if k.get('fickle'):                                                 # select has said that there is something, and then there is nothing
        k['turn'] = not k.get('turn')
        if k['turn']: b.error = WOULD_BLOCK; return -1
    if k.get('broken'): b.error = 10054; return -1
    r = ready()
    if r is not None: return r
    if k.get('no_wait') or 'tell' in k: b.error = WOULD_BLOCK; return -1
    return b.wait(ready)
def send(b):
    data = b.read(b.reg(1), b.reg(2)); goes_out(b, its(b), data); return len(data)
def readable(k): return bool(k['mail'] or k['closed'] or k.get('calls'))
def select(b):                                                          # (n, to read, to write, trouble, time): only sockets to read from are used; the set then has those with something to read
    at, time = b.reg(1), b.arg(4); until = None if not time else b.tick + b.r32(time) * 1000 + b.r32(time + 4) // 1000
    if b.reg(2) or b.reg(3): raise BenchError('select: other sets')
    socks = [b.r32(at + 4 + 4 * i) for i in range(b.r32(at))]
    if any(h not in b.sockets for h in socks): raise BenchError('select on a closed socket')
    if any(b.sockets[h].get('no_select') for h in socks): b.selects = getattr(b, 'selects', 0) + 1; b.error = 10050; return -1
    def ready():
        if any(h not in b.sockets for h in socks): raise BenchError('a socket was closed while somebody waits for it')
        now = [h for h in socks if readable(b.sockets[h])]
        if now: b.w32(at, len(now), *now); return len(now)
        return None
    def late(): b.w32(at, 0); return 0
    return b.wait(ready, until, late)
def __WSAFDIsSet(b): return int(b.reg(0) in [b.r32(b.reg(1) + 4 + 4 * i) for i in range(b.r32(b.reg(1)))])
def denied(b):                                                          # for the stories in which it does not work: the n-th time
    b.tries = getattr(b, 'tries', 0) + 1; return b.tries == getattr(b, 'deny', 0)
def dipo_peek(b):                                                       # what an app does with DiPO.exe's memory
    if denied(b): return 0
    a, to, n = b.reg(0), b.reg(1), b.reg(2)
    try: b.write(to, b.read(a, n)); return 1
    except UcError: return 0
def dipo_poke(b):
    if denied(b): return 0
    b.pokes.append((b.reg(0), b.read(b.reg(1), b.reg(2)))); data = b.pokes[-1][1]
    if getattr(b, 'spoil', None) is not None and len(data) > 4: data = data[:b.spoil] + bytes([data[b.spoil] ^ 1]) + data[b.spoil + 1:]
    b.write(b.reg(0), data); return 1
def dipo_give_back(b): b.uc.mem_unmap(b.reg(0), next(n for a, n in b.rooms if a == b.reg(0)) + 4095 & ~4095); b.rooms = [r for r in b.rooms if r[0] != b.reg(0)]
def dipo_room(b): a = ROOM + 0x200000 * len(b.rooms); b.uc.mem_map(a, b.reg(0) + 4095 & ~4095); b.rooms.append((a, b.reg(0))); getattr(b, 'on_room', None) and b.on_room(); return a
def dipo_flush(b): b.flushed.append((b.reg(0), b.reg(1))); return int(not getattr(b, 'no_flush', False))
ROOM = 0x41000000
def ord_2003(b):                                                        # what a 64-bit divide without a sign leaves
    x, y = pair(b, 0), pair(b, 2)
    if not y: raise BenchError('64-bit divide by 0')
    return give64(b, x % y)
# CryptoAPI, only as the library uses it: one AES-128 block at a time, ECB (it makes the counter mode itself)
CALG_AES_128, KP_MODE, MODE_ECB = 0x660E, 4, 2
def ord_126(b): b.w32(b.reg(0), 0xC0DE0001); return 1                   # CryptAcquireContextW
def ord_127(b):                                                         # CryptReleaseContext
    if b.reg(0) != 0xC0DE0001: raise BenchError('not a crypto context')
    return 1
def ord_134(b):                                                         # CryptImportKey(context, blob, bytes, 0, flags, &key)
    kind, version, _, alg, n = struct.unpack('<BBHII', b.read(b.reg(1), 12))
    if (kind, version, alg, n, b.reg(2)) != (8, 2, CALG_AES_128, 16, 28): raise BenchError('CryptImportKey: not a plain AES-128 key')
    b.count_keys = getattr(b, 'count_keys', 0) + 1; h = 0xC0DE1000 + b.count_keys
    b.keys[h] = {'key': b.read(b.reg(1) + 12, 16), 'mode': None}; b.w32(b.arg(5), h); return 1
def key_of(b):
    if b.reg(0) not in b.keys: raise BenchError('no such key: %x' % b.reg(0))
    return b.keys[b.reg(0)]
def ord_131(b):                                                         # CryptSetKeyParam
    if b.reg(1) != KP_MODE: raise BenchError('CryptSetKeyParam %d' % b.reg(1))
    key_of(b)['mode'] = b.r32(b.reg(2)); return 1
def ord_135(b):                                                         # CryptEncrypt(key, hash, final, flags, data, &bytes, room)
    k = key_of(b); data, n = b.arg(4), b.r32(b.arg(5))
    if k['mode'] != MODE_ECB or b.reg(1) or b.reg(2) or b.reg(3) or n % 16 or b.arg(6) < n: raise BenchError('CryptEncrypt: used in another way')
    for i in range(0, n, 16): b.write(data + i, aes_ecb(k['key'], b.read(data + i, 16)))
    return 1
def ord_130(b): key_of(b); del b.keys[b.reg(0)]; return 1               # CryptDestroyKey
# doubles come and go in pairs of registers
def dbl(b, i): return struct.unpack('<d', struct.pack('<2I', b.reg(i), b.reg(i + 1)))[0]
def give(b, v): lo, hi = struct.unpack('<2I', struct.pack('<d', v)); b.uc.reg_write(UC_ARM_REG_R1, hi); return lo
def ord_2041(b): return int(dbl(b, 0) == dbl(b, 2))                     # equal
def ord_2014(b): return give(b, float(pair(b, 0)))                      # 64-bit number to double
def ord_2048(b): return give(b, dbl(b, 0) / dbl(b, 2))                  # FUN_10037540 has 1000.0 first and the clock's speed second, and wants milliseconds for each tick
def ord_2027(b): return give(b, dbl(b, 0) * dbl(b, 2))
def ord_2042(b): return give64(b, int(dbl(b, 0)))                       # double to 64-bit number
# for a touch's place; what each does follows from the library's formula, (value - from) / (to - from) * range + from
def ord_2033(b): return give(b, float(s32(b.reg(0))))                   # number to double
def ord_2016(b): return give(b, dbl(b, 0) - dbl(b, 2))
def ord_2053(b): return give(b, dbl(b, 0) + dbl(b, 2))
def ord_2043(b): return int(dbl(b, 0)) & 0xFFFFFFFF                     # double to number, what is behind the point is left out
def ord_621(b): return 1                                                # CeSetThreadPriority
def ord_1411(b):                                                        # _strnicmp
    n = b.reg(2); x, y = (b.read(b.reg(i), n).split(b'\0')[0].lower() for i in (0, 1)); return (x > y) - (x < y)
def getpeername(b): its(b); b.write(b.reg(1), struct.pack('<H', 2) + (50000).to_bytes(2, 'big') + bytes((192, 168, 7, 2)) + bytes(20)); return 0
def shutdown(b): its(b); return 0
def ord_2659(b):                                                        # strnlen
    a, n = b.reg(0), b.reg(1); return next((i for i in range(n) if b.read(a + i, 1) == b'\0'), n)
def signed64(v): return v - (1 << 64) if v >> 63 else v
def ord_2035(b): return give(b, float(signed64(pair(b, 0))))            # FUN_1001862c: the clock's ticks to a double, then divided by their number in a second
def ord_518(b):                                                         # GetExitCodeThread; a handle that is closed: 0
    if b.reg(0) not in b.events: return 0
    b.w32(b.reg(1), 0 if b.events[b.reg(0)]['set'] else 259); return 1
