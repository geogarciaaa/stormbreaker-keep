"""car.py - the car around the library: DiPO.exe's configuration, and what an iPhone asks for."""
import plistlib, struct, windows
from bench import Bench, BenchError
CLIENT_AT, SERVER_AT = 0x5A0D4, 0x59CAC
MAIN_UUID = 'e5f7a68d-7b0f-4305-984b-974f677a150b'

class Car(Bench):
    def __init__(s, width=748, height=856, fps=30, **k):
        super().__init__(**k)
        # what dipo_initialize puts together: the client, its settings (as DiPO.exe hands them over) and DiPO.exe's functions
        cfg = s.cfg = s.alloc(0xC0); t = s.text_at
        s.w32(cfg + 4, t('02:11:22:33:44:55')); s.w32(cfg + 8, t('Volvo')); s.w32(cfg + 0xC, t('XC90')); s.w32(cfg + 0x10, t('Volvo Cars')); s.w32(cfg + 0x14, t('Windows CE')); s.w32(cfg + 0x18, t('02:11:22:33:44:56'))
        s.w32(cfg + 0x60, width, height, 165, 189, 0x0A, fps); s.w32(cfg + 0x78, t(MAIN_UUID)); s.w32(cfg + 0x84, 1); s.w32(cfg + 0x40, 1); s.w32(cfg + 0xA4, 1, 1, 2)      # the last: the car has a touch screen, and two numbers that name it
        host = s.alloc(0x44); s.pictures = []
        for at, name in (0, 'dipo_told'), (0xC, 'dipo_stream'), (0x10, 'dipo_picture'): s.w32(host + at, s.stub(name))
        s.client = s.alloc(0xA0); s.w32(s.client + 0x34, cfg, host, 0x1234); s.w32(s.client + 0x4C, s.L(0x1210C, 0, 0, 0)); s.w32(s.client + 0x5C, 2)
        s.w32(s.lib + CLIENT_AT + 4, s.client)
        s.start()
    def start(s):                                       # the car's own start of its receiver; again after the iPhone was unplugged
        r = s.L(0x3F888, s.client)
        if r: raise BenchError('the receiver does not start: %d' % r)
        s.server = s.r32(s.client)

    def serve(s):                                       # as _ServerThread does after the start: from here on the library listens on port 5000
        s.tap(s.lib + 0x4724, lambda b: 0)              # NOT run: its announcement in the network (Bonjour)
        s.tap(s.lib + 0xAE70, lambda b: 0)              # NOT run: its comparison of its clock with the iPhone's
        r = s.L(0x57DC, s.server, 1, s.c.word(0x1000594C) - 0x10000000 + s.lib, 0, 0); s.let_run(20)
        if r or not any(k.get('listens') for k in s.sockets.values()): raise BenchError('the library does not listen')

    def end_server(s):                                  # as _ServerThread does when it is told to stop
        s.L(0x57DC, s.server, 1, s.c.word(0x10005948) - 0x10000000 + s.lib, 0, 0); s.let_run(50); s.release(s.server); s.w32(s.client, 0); s.let_run(50)
        for at in (0x24, 0x28, 0x2C, 0x30):
            if s.r32(s.client + at): s.release(s.r32(s.client + at)); s.w32(s.client + at, 0)

class iPhone:
    """Connects to the library's own server and asks as an iPhone does: bytes over the network, both ways. Nothing in the library is called from here."""
    HELLO = dict(deviceID='AA:BB:CC:DD:EE:01', macAddress='AA:BB:CC:DD:EE:01', name='iPhone', model='iPhone17,1', osBuildVersion='23C55', osVersion='26.2', sourceVersion='900.10.1', sessionUUID='4B7C0B6C-53D3-4F0B-8B9A-0D7C6B3F5A21', timingPort=50123)
    PLIST = 'application/x-apple-binary-plist'
    def __init__(s, car): s.car, s.seq, s.heard, s.on, s.commands = car, 0, [], None, []; s.says, s.answers, s.code, s.bare = 0, True, 200, False; s.line = s.connect(5000)
    def listener(s, port): return next(h for h, k in s.car.sockets.items() if k['port'] == port and k.get('listens'))
    def connect(s, port, **k):
        before = set(s.car.sockets); windows.rings(s.car, s.listener(port), **k); s.car.let_run(60)
        new = [h for h, k in s.car.sockets.items() if h not in before and k.get('of') == port]
        if len(new) != 1: raise BenchError('nobody takes the call to port %d' % port)
        return new[0]
    @staticmethod
    def message(data):                                  # first line, fields, body, what is left; None: not all there
        head, gap, rest = data.partition(b'\r\n\r\n')
        if not gap: return None
        first, *lines = head.decode().split('\r\n'); fields = dict(l.split(': ', 1) for l in lines); n = int(fields.get('Content-Length', 0))
        return None if len(rest) < n else (first, fields, rest[:n], rest[n:])
    def ask(s, method, url='rtsp://192.168.7.1/1', body=None): s.post(method, url, body); return s.reply()
    def post(s, method, url='rtsp://192.168.7.1/1', body=None):
        c, k = s.car, s.car.sockets[s.line]; s.seq += 1; k['sent'] = b''; data = b'' if body is None else plistlib.dumps(body, fmt=plistlib.FMT_BINARY)
        windows.arrive(c, s.line, ('%s %s RTSP/1.0\r\nCSeq: %d\r\nX-Apple-Device-ID: 0xaabbccddee01\r\n' % (method, url, s.seq) + ('Content-Type: %s\r\nContent-Length: %d\r\n' % (s.PLIST, len(data)) if data else '') + '\r\n').encode() + data)
        s.asked = '%s %s' % (method, url)
    def reply(s, within=4000):
        c, k = s.car, s.car.sockets[s.line]; end = c.tick + within
        while not (m := s.message(k['sent'])):
            if c.tick >= end: raise BenchError('%s: no answer' % s.asked)
            c.let_run(5)
        if m[1].get('CSeq') != str(s.seq): raise BenchError('the answer is for another question: %s' % m[1])
        return int(m[0].split()[1]), plistlib.loads(m[2]) if m[2] else None
    def good(s, *a, **k):
        status, answer = s.ask(*a, **k)
        if status != 200: raise BenchError('%s: %d' % (a[0], status))
        return answer
    def info(s, **k): return s.good('GET', '/info', k or None)
    def hello(s): r = s.good('SETUP', body=s.HELLO); s.event_port = r['eventPort']; return r
    def streams(s, *types): return s.good('SETUP', body={'streams': [{'type': t, 'streamConnectionID': i} for t, i in types]})
    def record(s): windows.rings(s.car, s.listener(s.event_port), phone=s.hears); s.good('RECORD')
    def send(s, port, data=b''):                        # opens a stream and sends what is in it
        h = s.connect(port); windows.arrive(s.car, h, data); return h
    def teardown(s, **k): return s.good('TEARDOWN', body=k)
    def hears(s, b, h):                                 # a command from the car, on the line for events. The phone answers with the status that the test wants, or not at all
        k = b.sockets[h]
        while m := s.message(k['sent']):
            k['sent'] = m[3]; s.commands.append((m[0], m[1].get('Content-Type'), plistlib.loads(m[2]))); s.heard.append((h, m[1].get('CSeq', '0').encode()))
            if s.answers: windows.arrive(b, h, s.answer(s.says))
    def answer(s, says):                                # to the oldest command without one
        s.on, seq = s.heard.pop(0); body = b'' if s.bare else plistlib.dumps({'status': says}, fmt=plistlib.FMT_BINARY)
        return b'RTSP/1.0 %d OK\r\nCSeq: %s\r\nContent-Type: %s\r\nContent-Length: %d\r\n\r\n' % (s.code, seq, s.PLIST.encode(), len(body)) + body

APP, APP_MEMORY = 0x30000000, 0x31000000
class App:
    """An app that puts app.dll's code into DiPO.exe. After that its own memory is taken away: whatever still needs it, stops the test."""
    def __init__(s, car, dll):
        s.b = b = car; d = s.d = open(dll, 'rb').read(); pe = struct.unpack_from('<I', d, 0x3C)[0]; b.pokes, b.rooms, b.flushed, b.tries = [], [], [], 0
        n, o = struct.unpack_from('<H', d, pe + 6)[0], struct.unpack_from('<H', d, pe + 20)[0]; b.uc.mem_map(APP, 0x100000); b.uc.mem_map(APP_MEMORY, 0x20000)
        for i in range(n):
            vs, va, rs, ra = struct.unpack_from('<4I', d, pe + 24 + o + 40 * i + 8); b.write(APP + va, d[ra:ra + min(vs, rs)])
        e = APP + struct.unpack_from('<I', d, pe + 24 + 96)[0]; cnt = b.r32(e + 24); f, nm, od = (APP + b.r32(e + k) for k in (28, 32, 36)); s.ex = {}
        for i in range(cnt): s.ex[b.cstr(APP + b.r32(nm + 4 * i)).decode()] = APP + b.r32(f + 4 * struct.unpack('<H', b.read(od + 2 * i, 2))[0])
        names = 'inside outside wishes thunk small resize_on map_on fingers_on second fingers second_reports area_wanted key_wanted zoom_wanted infos sessions setups areas_offered maps_offered error area_sent area_now tells answers answer asked came ended port settings_bytes put start session busy screen_up telling reading listener conn key_set settings room ring key iv build queue changing writing word lib told stop_telling main_key_wanted switch_ms button_on asks ask_area ask_how ask_bytes ask_raw show_wanted hide_wanted url_now map_url told_width told_fps icon_on dock icons_offered home_taps told_dock icon told_area'.split()
        s.at = dict(zip(names, struct.unpack('<%dI' % len(names), b.read(s.ex['desk_sizes'], 4 * len(names))))); s.at['size'] = s.at['inside']
        s.outside = APP_MEMORY; b.w32(s.outside, *[b.stub(x) for x in ('dipo_peek', 'dipo_poke', 'dipo_room', 'dipo_give_back', 'dipo_flush')])
        s.there = 0
    def wish(s, resize=1, map=1, small=(0, 0, 748, 428), fps=30, size=(640, 384, 115, 69), inner=None, safe=(96, 16, 448, 352), button=0, icon=0, dock=0, fingers=0, pictures=()):      # inner: where in the map's picture the iPhone draws, all of it if not said; pictures: up to three of (bytes, side), for the icon
        at, all_three = APP_MEMORY + 0xA000, []
        for data, side in pictures: s.b.write(at, data); all_three += [at, len(data), side]; at += len(data) + 15 & ~15
        s.b.w32(APP_MEMORY + 0x100, *small, *size, fps, *(inner or (0, 0, *size[:2])), *safe, resize, map, button, icon, dock, fingers, *(all_three + [0] * 9)[:9])
    def install(s):
        b = s.b; b.w32(APP_MEMORY + 0x200, s.there); r = b.call(s.ex['desk_install'], s.outside, b.lib, APP_MEMORY + 0x100, APP_MEMORY + 0x200, APP_MEMORY + 0x1000)
        s.there = b.r32(APP_MEMORY + 0x200); return r - (1 << 32) if r >> 31 else r
    def still(s): r = s.b.call(s.ex['desk_still'], s.outside, s.b.lib, s.there); return r - (1 << 32) if r >> 31 else r
    def find(s): return s.b.call(s.ex['desk_find'], s.outside, s.b.lib)
    def same(s): return s.b.call(s.ex['desk_same'], s.outside, s.b.lib, s.there)
    def remove(s): return s.b.call(s.ex['desk_remove'], s.outside, s.b.lib, s.there)
    HOOKS = {'inside_info': (0, 0x3C8E0), 'inside_session': (1, 0), 'inside_setup': (2, 0x3D534), 'inside_over': (3, 0x3CCEC), 'inside_control': (6, 0x3CEC0), 'inside_ui': (7, 0x3D440), 'inside_report': (8, 0x1910)}      # which thunk, and where the library goes on after it
    def hook(s, name): return s.at['thunk'] + 16 * s.HOOKS[name][0]
    def leaves(s, name, f): s.b.tap(s.b.lib + s.HOOKS[name][1], lambda b: f())
    def gone(s): s.b.uc.mem_unmap(APP, 0x100000); s.b.uc.mem_unmap(APP_MEMORY, 0x20000)
    def get(s, name): return s.b.r32(s.there + s.at[name])
    def put(s, name, v): s.b.w32(s.there + s.at[name], v)
