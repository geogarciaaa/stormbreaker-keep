"""test_desk.py [story ...] - what is shown at the desk about inside30.c and install30.c. Each story starts the car's own library anew.

The expected values are written out here by hand; none is taken from our code. Every story ends with the same look around: the library's code is as it was, none of our threads or sockets
is left, and the app's own memory has been taken away since the installation, so that whatever still needs it would have stopped the story."""
import copy, functools, hashlib, os, time, struct, sys, tempfile, traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
import bench, windows
from car import *
from bench import aes_ecb, HEAP, UC_ARM_REG_SP as SP

HERE = os.path.dirname(os.path.abspath(__file__)); DLL = os.environ.get('DESK_DLL') or os.path.join(HERE, 'app.dll')
MAP_UUID = 'b8000000-3030-4d41-8000-0000000000b8'; MAP_URL = 'maps:/car/instrumentcluster?showETA=yes&maneuverLayout=topAligned'
FRONT = 12288                                           # our code and what it keeps, in whole pages
ROOM = FRONT + (512 << 10) + (1 << 20) + (64 << 10)     # and behind it the map's pictures, twice, and the icon's
HOOKS = 11                                              # how many ways lead into our code, inside30.h
COMMAND = ('POST /command RTSP/1.0', 'application/x-apple-binary-plist')
STORIES = {}
def story(f): STORIES[f.__name__] = f; return f
class Wrong(Exception): pass
def same(what, got, want):
    if got != want or type(got) is not type(want): raise Wrong('%s\n      is      %r\n      must be %r' % (what, got, want))

def box(x, y, w, h): return dict(originXPixels=x, originYPixels=y, widthPixels=w, heightPixels=h)
def area(x, y, w, h, safe=None): return dict(box(x, y, w, h), safeArea=box(*safe) if safe else box(x, y, w, h))
def free(a): a['safeArea']['drawUIOutsideSafeArea'] = True; return a
def with_areas(info, first=0, small=(0, 0, 748, 428)):
    """the main screen as it must be with two areas; everything else as the car has it"""
    d = copy.deepcopy(info); d['displays'][0].update(viewAreas=[free(area(0, 0, 748, 856)), free(area(*small))], initialViewArea=first, adjacentViewAreas=[1 - first], viewAreaTransitionControl=True)
    d['extendedFeatures'] = ['viewAreas']; return d
def with_map(info, fps=30):
    d = copy.deepcopy(info); d['extendedFeatures'] = ['altScreen', 'viewAreas']
    d['displays'].append(dict(uuid=MAP_UUID, features=0, maxFPS=fps, widthPixels=640, heightPixels=384, widthPhysical=115, heightPhysical=69, initialURL=MAP_URL, initialViewArea=0,
                              viewAreas=[area(0, 0, 640, 384, (96, 16, 448, 352))])); return d

class Try:
    """the car with our code in it, or without"""
    def __init__(s, app=True, shift=0, car=None, serve=True, **wish):
        s.car = car or Car(shift=shift); s.a = None
        if app: s.install(**wish)
        if not car and serve: s.car.serve()
    def install(s, want=1, **wish): s.a = App(s.car, DLL); s.a.wish(**wish); same('install30', s.a.install(), want); s.a.gone(); return s.a
    def call(s, types=((110, 1234567890123),), start=True):                 # an iPhone comes: hello, /info, streams, RECORD, picture stream
        p = s.p = iPhone(s.car); s.first = p.info(); s.hello = p.hello(); s.info = p.info()
        s.got = p.streams(*types); s.port = {d['type']: d['dataPort'] for d in s.got['streams']}
        if start: p.record(); s.line = {110: p.send(s.port[110])}
        return p
    def get(s, *names): return tuple(s.a.get(n) for n in names) if len(names) > 1 else s.a.get(names[0])
    def run(s, ms=200): s.car.let_run(ms)
    def around(s):
        c = s.car; same("the library's code", c.read(c.lib + 0x1000, 0x42670) == c.text, True); same('our threads that are left', [t['name'] for t in c.threads if t['by'] == 'ours'], [])
    def end(s, how='teardown'):
        c = s.car
        if how == 'teardown': s.p.teardown()
        windows.hangs_up(c, s.p.line); s.run(400); s.around()
        same('sockets that are left', sorted(k['port'] for k in c.sockets.values() if not k.get('phone')), [5000, 5000]); same('keys that are left', c.keys, {})
        if s.a: same('session, threads, busy', s.get('session', 'telling', 'reading', 'busy', 'key_set'), (0, 0, 0, 0, 0))

def plain():                                            # the car without us
    t = Try(app=False); t.call(); t.end(); return t

class Stream:
    """what an iPhone sends for the map: made with Python's hashlib and Apple's AES, not with the library"""
    def __init__(s, number, session_key=bytes(16)):
        half = lambda salt: hashlib.sha512(b'%s%d' % (salt, number) + session_key).digest()[:16]
        s.key, s.count, s.left = half(b'AirPlayStreamKey'), int.from_bytes(half(b'AirPlayStreamIV'), 'big'), b''
    def crypt(s, data):
        n = max(0, len(data) - len(s.left) + 15) // 16; s.left += aes_ecb(s.key, b''.join((s.count + i & (1 << 128) - 1).to_bytes(16, 'big') for i in range(n))) if n else b''; s.count += n
        out = (int.from_bytes(data, 'big') ^ int.from_bytes(s.left[:len(data)], 'big')).to_bytes(len(data), 'big'); s.left = s.left[len(data):]; return out
    @staticmethod
    def record(kind, data): return struct.pack('<IB', len(data), kind).ljust(128, b'\xEE') + data
    def picture(s, data): return s.record(0, s.crypt(data))
def noise(n, seed): return hashlib.shake_128(b'%d' % seed).digest(n)
def ring(t, p, n): r, i = t.get('ring'), p % (1 << 20); whole = t.car.read(r + i, min(n, (1 << 20) - i)); return whole + t.car.read(r, n - len(whole))
def records(t, start):                                  # what the app finds in the ring
    put = t.get('put'); out = []
    while start != put: n, kind = struct.unpack('<2I', ring(t, start, 8)); out.append((kind, ring(t, start + 8, n))); start += 8 + (n + 3 & ~3)
    return out

# ---- the bench itself ----
@story
def bench_our_code_stands_alone():
    """nothing in what is put into DiPO.exe needs an address that Windows would have to correct, or leads out of it. This looks at all of it, also at what no story runs"""
    import walk
    t = Try(serve=False); c = t.car; a = t.a; d = a.d; data = a.at['size'] + 15 & ~15; code = c.read(a.there + data, FRONT - data).rstrip(b'\0'); pe = struct.unpack_from('<I', d, 0x3C)[0]; same('code', len(code) > 3000, True)
    n, o = struct.unpack_from('<H', d, pe + 6)[0], struct.unpack_from('<H', d, pe + 20)[0]; parts = [struct.unpack_from('<4I', d, pe + 24 + o + 40 * i + 8) for i in range(n)]; place = d.index(code); start = next(place - r + v for _, v, z, r in parts if r <= place < r + z); end = start + len(code)
    rva, size = struct.unpack_from('<2I', d, pe + 24 + 96 + 40); q = next((rva - v + r for z, v, _, r in parts if v <= rva < v + z), 0) if size else 0; stop = q + size; corrected = []
    while q < stop:
        page, m = struct.unpack_from('<2I', d, q); corrected += [page + (e & 0xFFF) for e in struct.unpack_from('<%dH' % ((m - 8) // 2), d, q + 8) if e >> 12]; q += m
    same('addresses to correct', [hex(x) for x in corrected if start <= x < end], [])
    entries = [c.r32(a.there + a.at['thunk'] + 16 * k + 12) for k in range(HOOKS)]; same('all of them Thumb', {e & 1 for e in entries}, {1}); same('where our threads begin', [c.r32(a.there + a.at['thunk'] + 16 * HOOKS + 36 + 4 * k) - a.there - a.at['thunk'] for k in range(2)], [16 * (HOOKS - 2), 16 * (HOOKS - 1)]); here = a.there + data
    ops, consts, out, crooked = walk.walk(code + b'\0' * (-len(code) % 4), [(e & ~1) - here for e in entries] + [0]); same('what leads out', out, []); same('constants that are not in fours', crooked, [])
    same('instructions that are constants as well', sorted(ops & consts), []); left = set(range(len(code))) - ops - consts; filler = {b'\0\0', b'\x00\xbf', b'\xfe\xde'}
    same('what is neither', [hex(x) for x in sorted(left) if code[x & ~1:(x & ~1) + 2] not in filler], []); same('the same remainder of 16', (start % 16, here % 16), (0, 0))
@story
def bench_plist():
    c = Car(); x = {'a': [1, 2 ** 40, {'b': True, 'c': False}], 'text': 'Volvo', 'data': b'\0\1', 'real': 1.5, 'much': 'x' * 300}
    o = c.from_plist(plistlib.dumps(x, fmt=plistlib.FMT_BINARY)); same('there and back', c.to_plist(o), x)
@story
def bench_stream_key():
    """the iPhone's key for a stream, made in Python, is the one that the library writes in its own log"""
    t = Try(app=False); t.call(types=((110, 1234567890123),)); s = Stream(1234567890123)
    line = [l for l in t.car.log if 'inKey' in str(l)][0].split('[')[-1].strip(' ]'); same('key', bytes(int(x, 16) for x in line.split()), s.key)
    line = [l for l in t.car.log if 'inIV' in str(l)][0].split('[')[-1].strip(' ]'); same('iv', bytes(int(x, 16) for x in line.split()), s.count.to_bytes(16, 'big')); t.end()
@story
def bench_plain_car():
    """what the car says without us, written out: if this changes, every other story compares with something else"""
    t = plain(); same('displays', t.info['displays'], [dict(uuid=MAIN_UUID, features=10, maxFPS=30, widthPixels=748, heightPixels=856, widthPhysical=165, heightPhysical=189)])
    same('no screens before the first SETUP', 'displays' in t.first, False); same('SETUP', sorted(t.hello), ['eventPort', 'timingPort']); same('streams', [d['type'] for d in t.got['streams']], [110])
    same('version', t.info['sourceVersion'], '210.81')

# ---- what the iPhone is told ----
def offers(want, feature, **wish):
    p = plain(); t = Try(**wish); t.call()
    same('/info before there is a session', t.first, p.first); same('/info', t.info, want(p.info)); same('SETUP', t.hello, {**t.hello, 'enabledFeatures': feature}); same('SETUP, what is in it', sorted(t.hello), sorted([*p.hello, 'enabledFeatures']))
    same('/info once more', t.p.info(), t.info); same('/info with a wish in it', t.p.info(qualifier=['something']), t.info); same('error', t.get('error'), 0); t.end()
@story
def offer_resize(): offers(with_areas, ['viewAreas'], map=0)
@story
def offer_map(): offers(with_map, ['altScreen', 'viewAreas'], resize=0)
@story
def offer_inner():                                       # the map has CarPlay's size, and the iPhone draws in the middle of it
    def inner(i): d = with_map(i); d['displays'][1].update(widthPixels=748, heightPixels=856, widthPhysical=134, heightPhysical=154, viewAreas=[area(48, 240, 640, 384, (144, 256, 448, 352))]); return d
    offers(inner, ['altScreen', 'viewAreas'], resize=0, size=(748, 856, 134, 154), inner=(48, 240, 640, 384), safe=(144, 256, 448, 352))
    t = Try(resize=0, size=(748, 856, 134, 154), inner=(48, 240, 640, 384), safe=(144, 256, 448, 352)); t.call(types=((110, 1), (111, 2))); same('what it was told of the size is noted, and of the part in it', t.get('told_width', 'told_area'), (748, 640)); t.end()
@story
def offer_both(): offers(lambda i: with_map(with_areas(i)), ['altScreen', 'viewAreas'])
@story
def offer_other_area(): offers(lambda i: with_areas(i, small=(100, 56, 500, 300)), ['viewAreas'], map=0, small=(100, 56, 500, 300))
@story
def offer_nothing():
    p = plain(); t = Try(resize=0, map=0); t.call(); same('/info', t.info, p.info); same('SETUP', sorted(t.hello), sorted(p.hello)); same('streams', t.got, p.got)
    c = t.car; same("the session's pointers", (c.r32(t.p.car.r32(c.client + 4) + 0x20) - c.lib, c.r32(c.r32(c.client + 4) + 0x40) - c.lib), (0x3CCEC, 0x3D534)); t.end()
@story
def offer_small_first():
    p = plain(); t = Try(map=0); t.a.put('area_wanted', 1); t.call(); same('/info', t.info, with_areas(p.info, first=1)); t.run(500); same('nothing to say', t.p.commands, []); t.end()
@story
def offer_switched_on_later():
    """new settings count from the next connection: the one that is running stays whole"""
    p = plain(); t = Try(resize=0, map=0); t.call(); t.a.put('resize_on', 1); same('/info now', t.p.info(), p.info); t.end(); t.call(); same('/info after', t.info, with_areas(p.info)); t.end()
@story
def offer_area_that_does_not_fit():
    p = plain(); t = Try(map=0)
    for i, v in enumerate((400, 0, 400, 400)): t.car.w32(t.a.there + t.a.at['small'] + 4 * i, v)
    t.call(); same('/info', t.info, p.info); same('error', t.get('error'), 3); t.end()

# ---- the iPhone's button for the size ----
def with_button(info, first=0):
    d = with_areas(info)
    for a in d['displays'][0]['viewAreas'][first:]: a['viewAreaTransitionControl'] = True
    return d
def PNG(n): return b'\x89PNG\r\n\x1a\n' + bytes((i * n + n) & 255 for i in range(90 + n))
PICTURES = (PNG(7) * 9, 120), (PNG(11) * 21 + b'x', 180), (PNG(5) * 33 + b'xyz', 256)
def with_icon(info, pictures=None):
    d = copy.deepcopy(info); d.update(oemIconVisible=True, oemIconLabel='Stormbreaker', oemIcons=[dict(imageData=data, widthPixels=side, heightPixels=side, prerendered=True) for data, side in (pictures or PICTURES)]); return d
def plain_answer(body): t = Try(app=False); p = t.call(); got = p.good('POST', '/command', body); t.end(); return got
def asks(p, *params): return p.good('POST', '/command', {'type': 'requestViewArea', **({'params': params[0]} if params else {})})
def noted(t): return t.get('asks', 'ask_area', 'ask_how')
@story
def offer_button(): offers(with_button, ['viewAreas'], map=0, button=1)
@story
def offer_button_in_small():
    """only where a tap on it can do something: in the small area, as with the tile"""
    offers(lambda i: with_button(i, 1), ['viewAreas'], map=0, button=2); offers(lambda i: with_map(with_button(i, 1)), ['altScreen', 'viewAreas'], button=2)
@story
def offer_button_and_map(): offers(lambda i: with_map(with_button(i)), ['altScreen', 'viewAreas'], button=1)
@story
def offer_button_without_areas(): offers(with_map, ['altScreen', 'viewAreas'], resize=0, button=1)
@story
def offer_button_later():
    """it counts from the next connection, as the areas do"""
    p = plain(); t = Try(map=0); t.call(); t.a.put('button_on', 1); same('/info now', t.p.info(), with_areas(p.info)); t.end(); t.call(); same('/info after', t.info, with_button(p.info)); t.a.put('button_on', 0); t.end(); t.call(); same('and off again', t.info, with_areas(p.info)); t.end()
@story
def button_is_tapped():
    """what the iPhone asks for is noted, however it says it, with the bytes that it sent. The iPhone gets a yes; the size stays until the app wants another"""
    t = Try(map=0, button=1); p = t.call(); same('before', noted(t), (0, 0, 0)); n = 0
    for params, area, how in (({'displayUUID': MAIN_UUID, 'viewArea': 1}, 1, 1), ({'displayUUID': MAIN_UUID, 'viewArea': {'viewAreaIndex': 1}}, 1, 2), ({'uuid': MAIN_UUID, 'viewAreaIndex': 1}, 1, 3), ({'viewArea': 0}, 0, 1), ({'viewArea': {'viewAreaIndex': 0}}, 0, 2)):
        n += 1; same('the answer', asks(p, params), {}); same('noted, %r' % params, noted(t), (n, area, how)); size = t.get('ask_bytes'); same('its bytes', plistlib.loads(t.car.read(t.a.there + t.a.at['ask_raw'], size)), params)
    t.run(300); same('nothing is said, and the size is as it was', (p.commands, t.get('area_wanted', 'area_sent', 'error')), ([], (0, 0, 0)))
    t.a.put('area_wanted', 1); t.run(); same('the app wants it', p.commands, [switch(1)]); same('now', t.get('area_now'), 1); t.end()
@story
def button_in_another_way():
    """a request that says the area in a way that we do not know is a tap all the same"""
    t = Try(map=0, button=1); p = t.call(); at = t.a.there + t.a.at['ask_raw']; behind = t.car.read(at + 192, 8)
    for i, params in enumerate((None, {}, {'viewArea': {}}, {'viewArea': [1]}, {'other': 1}, {'viewArea': {'name': 'x' * 400}})):
        same('the answer', asks(p) if params is None else asks(p, params), {}); same('noted, %d' % i, noted(t), (i + 1, 0, 0))
    same('a long one', t.get('ask_bytes') > 400, True); same('its beginning, and no more than there is room for', (t.car.read(at, 8), t.car.read(at + 192, 8)), (b'bplist00', behind))
    asks(p); same('one without anything has no bytes', t.get('ask_bytes', 'error'), (0, 0)); t.end()
@story
def button_other_commands():
    """what else the library does not know, and what it does, goes on as ever, and is no tap"""
    t = Try(map=0, button=1); p = t.call(); q = Try(app=False); o = q.call(); lines = lambda x: [str(l).split('[DiPO')[-1] for l in x.car.log if 'SessionControl' in str(l)]
    for kind in ('requestUI', 'requestViewAreas', 'requestViewAre', 'suggestUI', 'x' * 300):
        body = {'type': kind, 'params': {'viewArea': 1}}; same(kind, p.good('POST', '/command', body), o.good('POST', '/command', body))
    same('noted', (noted(t), t.get('error')), ((0, 0, 0), 0)); same('the car writes the names down as without us', lines(t), lines(q)); same('it does', len(lines(q)) > 2, True); t.end(); q.end()
@story
def button_loses_no_memory():
    """a tap, one that says nothing that we know, and a command that is no tap: as many times as one likes, the program does not grow"""
    t = Try(map=0, button=1); p = t.call(); used = []
    for i in range(6):
        for _ in range(5): asks(p, {'viewArea': 1}); asks(p, {'viewArea': {'viewAreaIndex': 0}}); asks(p, {'other': 'x' * 300}); p.good('POST', '/command', {'type': 'requestUI'})
        used.append((sum(t.car.live.values()), len(t.car.live)))
    same('memory in use', set(used[1:]), {used[1]}); same('taps', t.get('asks'), 90); t.end()
@story
def button_wished_later():
    """our code is there from the resize test, and now the button's test begins, and the other way round: as the app does it"""
    p = plain(); t = Try(map=0); t.call(); t.end()
    for button, want in ((1, with_button), (0, with_areas)):
        a = App(t.car, DLL); a.wish(map=0, button=button); a.there = t.a.there; same('again', a.install(), 1); a.gone(); t.a = a; t.call(); same('/info, %d' % button, t.info, want(p.info)); t.end()
@story
def button_after_the_session():
    """each session anew; and where only the map is on, the car's own function stays"""
    t = Try(map=0, button=1); p = t.call(); asks(p, {'viewArea': 1}); t.end(); p = t.call(); asks(p, {'viewArea': 0}); same('they are counted on', noted(t), (2, 0, 1)); t.end()
    t = Try(resize=0, button=1); p = t.call(); c = t.car; same('its own', c.r32(c.r32(c.client + 4) + 0x24) - c.lib, 0x3CEC0); asks(p, {'viewArea': 1}); same('not noted', noted(t), (0, 0, 0)); t.end()

# ---- switching ----
def switch(to): return (*COMMAND, {'type': 'updateViewArea', 'params': {'uuid': MAIN_UUID, 'viewAreaIndex': to, 'animationDurationMillis': 300, 'adjacentViewAreas': [1 - to]}})
@story
def switch_there_and_back():
    t = Try(map=0); p = t.call(); t.a.put('area_wanted', 1); now = p.info()['displays'][0]['initialViewArea']; same('asked before it is said', (now, p.commands), (0, [])); t.run(); same('small', p.commands, [switch(1)]); same('area_now, answers', t.get('area_now', 'answers', 'answer', 'error'), (1, 1, 0, 0))
    t.run(1000); same('said once', len(p.commands), 1); same('/info says what is shown', (p.info()['displays'][0]['initialViewArea'], p.info()['displays'][0]['adjacentViewAreas']), (1, [0]))
    t.a.put('area_wanted', 0); t.run(); same('and full', p.commands, [switch(1), switch(0)]); same('area_now', t.get('area_now'), 0)
    posts = []; c = t.car; t.a.put('area_wanted', 7); c.tap(c.lib + 0x1D188, lambda b: posts.append(1) if b.now['by'] == 'ours' else None); t.run(); same('there is no area 7', (len(p.commands), posts), (2, [])); t.end()
@story
def switch_before_record():
    """wanted before the line for events is open: it is not lost"""
    t = Try(map=0); p = t.call(start=False); t.a.put('area_wanted', 1); t.run(300); same('not yet', p.commands, []); p.record(); p.send(t.port[110]); t.run(); same('then', p.commands, [switch(1)]); same('error', t.get('error'), 0); t.end()
@story
def switch_refused():
    """the wish goes back, so that the app sees it and can ask again; what the iPhone is told later is what is really there"""
    t = Try(map=0); p = t.call(); p.says = -6705; t.a.put('area_wanted', 1); t.run(); same('area_now, its answer', (t.get('area_now'), t.car.r32(t.a.there + t.a.at['answer'] + 4)), (0, 2 ** 32 - 6705)); same('not again and again', len(p.commands), 1)
    same('wanted, sent', t.get('area_wanted', 'area_sent'), (0, 0)); same('/info', p.info()['displays'][0]['initialViewArea'], 0); p.says = 0; t.a.put('area_wanted', 1); t.run(); same('asked again', p.commands, [switch(1)] * 2); same('there', t.get('area_now', 'area_wanted'), (1, 1)); t.end()
@story
def switch_refused_too_late():
    """the no comes when the app wants something else already, or the same once more"""
    t = Try(map=0); p = t.call(); p.answers = False
    for to in (1, 0, 1): t.a.put('area_wanted', to); t.run(100)
    for says in (-6705, 0, 0): data = p.answer(says); windows.arrive(t.car, p.on, data); t.run(100)
    same('all three', p.commands, [switch(1), switch(0), switch(1)]); same('the last one counts', t.get('area_wanted', 'area_sent', 'area_now'), (1, 1, 1)); t.end()
    t = Try(map=0); p = t.call(); p.answers = False; line = t.car.sockets[p.line]; t.a.put('area_wanted', 1); t.run(); same('sent', len(p.commands), 1); same('/info meanwhile, and what is there', (p.info()['displays'][0]['initialViewArea'], t.get('area_now', 'area_sent')), (1, (0, 1))); t.a.put('area_wanted', 0); t.run(); same('the library waits for the answer', len(p.commands), 1)
    for says in (-6705, 0): data = p.answer(says); windows.arrive(t.car, p.on, data); t.run()
    same('back', p.commands, [switch(1), switch(0)]); same('wanted, sent, there', t.get('area_wanted', 'area_sent', 'area_now', 'answers'), (0, 0, 0, 2)); t.end()
@story
def switch_answered_without_a_word():
    """a bare 200 is a yes, a bare 503 is none"""
    for code, now in ((200, (1, 0)), (503, (0, 503))):
        t = Try(map=0); p = t.call(); p.code, p.bare = code, True; t.a.put('area_wanted', 1); t.run(); same('area_now, answer', (t.get('area_now'), t.car.r32(t.a.there + t.a.at['answer'] + 4)), now); t.end()
@story
def switch_without_answer():
    """the session ends while the iPhone still owes an answer. Which thread of the library then has the last word, is a matter of who is faster: both are tried"""
    seen = []
    for slow in (False, True):
        t = Try(map=0); c = t.car; events = []; where = []; c.tap(c.lib + 0x1C4B8, lambda b: events.append(b.now)); p = t.call(); p.answers = False; t.a.put('area_wanted', 1); t.run(); same('sent', p.commands, [switch(1)])
        c.tap(c.lib + 0x3CCEC, lambda b: where.append(b.now is events[0])); line = c.sockets[p.line]
        ending = []; c.tap(c.lib + 0x8440, lambda b: ending.append(1))
        if slow: c.hold = lambda x: x is events[0] and ending and not p.message(line['sent'])
        p.teardown(); c.hold = None; t.end('done'); same('ended once', len(where), 1); seen += where; same('answers', t.get('answers'), 1); same('the wish stays for the next connection', t.get('area_wanted'), 1); same('not taken for a yes', (t.get('area_now'), t.car.r32(t.a.there + t.a.at['answer'] + 4) != 0), (0, True))
    same('on one thread, and on the other', seen, [False, True])
@story
def switch_on_the_right_queue():
    """our commands go out on the thread that also takes the requests"""
    asks, tells = set(), set(); t = Try(map=0); c = t.car; c.tap(c.lib + 0x118A0, lambda b: asks.add(b.now['name'])); c.tap(c.lib + 0x82E0, lambda b: tells.add(b.now['name']))
    t.call(); t.a.put('area_wanted', 1); t.run(); t.end(); same('one thread', (len(asks), tells), (1, asks))
@story
def switch_while_ending():
    """the end waits until a command is through, but not for ever"""
    for free_after, least, most in ((300, 280, 420), (None, 1990, 2300)):
        t = Try(map=0); c = t.car; p = t.call(); t.a.put('busy', 1); took = []
        c.tap(c.lib + 0x8854, lambda b: took.append(b.tick)); c.tap(c.lib + 0x3CCEC, lambda b: took.append(b.tick))
        if free_after:
            stop = c.tick + free_after; busy = t.a.there + t.a.at['busy']
            c.on_tick = lambda: c.tick >= stop and c.w32(busy, 0)
        t.p.teardown(); c.on_tick = None; same('it took', least <= took[1] - took[0] <= most, True); t.a.put('busy', 0); windows.hangs_up(c, p.line); t.run(300); t.around()

# ---- CarPlay's own picture while the area changes ----
AVCC = bytes.fromhex('0164001fffe100042764001f01000428ee3cb0')
def unit(kind, n): d = bytes([kind]) + noise(n - 1, n); return struct.pack('>I', n) + d
WHOLE, NEXT = unit(0x25, 60), unit(0x21, 40)
class Main:
    """an iPhone's large picture: with(...) gives what reaches DiPO.exe (the kinds of the units in it), and what the car asks for meanwhile"""
    def __init__(s, t, p, number=1234567890123): s.t, s.p, s.stream, s.line = t, p, Stream(number), p.send(t.port[110])
    def settings(s): r = bytearray(Stream.record(1, AVCC)); r[16:24] = struct.pack('<2f', 748, 856); return bytes(r)
    @staticmethod
    def kinds(d):
        i, out = 0, []
        while i + 4 < len(d): out.append(d[i + 4] & 31); i += 4 + struct.unpack_from('>I', d, i)[0]
        return out
    def sends(s, *what):                                # 'S': new settings; 'K': a whole picture; 'n': one that needs the one before
        n, c = len(s.t.car.pictures), len(s.p.commands); windows.arrive(s.t.car, s.line, b''.join(s.settings() if x == 'S' else s.stream.picture(WHOLE if x == 'K' else NEXT) for x in what)); s.t.run(300)
        return [s.kinds(d) for d in s.t.car.pictures[n:]], [x[2] for x in s.p.commands[c:]]
@story
def main_new_settings():
    """The car's own library, without us: after new settings in mid-stream nothing goes on before a whole picture, and it asks for one the first time in a stream only. That may be what stood still in the car on 28 December 2026"""
    t = Try(app=False); p = t.call(start=False); p.record(); m = Main(t, p); key = {'type': 'forceKeyFrame'}
    same('the beginning', m.sends(*'SKnn'), ([[7, 8, 5], [1], [1]], [])); same('with a whole one', m.sends(*'SKn'), ([[7, 8, 5], [1]], [])); same('without', m.sends(*'Snnn'), ([], [key])); same('ten more', m.sends(*'nnnnnnnnnn'), ([], []))
    same('a whole one', m.sends(*'Kn'), ([[7, 8, 5], [1]], [])); same('the second time it does not ask', m.sends(*'Snnnnn'), ([], [])); t.end()
@story
def main_settings_twice():
    """Two new settings without a whole picture between them, and the library gives the same memory back twice. So resize.c never switches while the library waits for a whole picture"""
    t = Try(app=False); p = t.call(start=False); p.record(); m = Main(t, p); m.sends(*'SKn')
    try: m.sends(*'SnSn'); end = 'nothing'
    except BenchError as e: end = str(e).split(':')[1].strip()
    same('what happens', end, 'freed twice')
@story
def main_settings_lost():
    """The same where Windows gives that memory out again at once: no error, but the decoder gets something else as its settings. Without the library's second pointer to them it gets the right ones: so resize.c takes it out while they wait"""
    good = '000000042764001f0000000428ee3cb0'
    for without, want in (0, 'dd' * 16), (1, good):
        t = Try(app=False); p = t.call(start=False); p.record(); c = t.car; m = Main(t, p); m.sends(*'SKn'); c.reuse = {}; kept = c.r32(c.lib + 0x5A0D4) + 0x60
        for i in range(2):
            m.sends(*'Sn')
            if without: c.w32(kept, 0)
        m.sends('K'); same('what the decoder gets as its settings, %s the second pointer' % ('without' if without else 'with'), c.pictures[-1][:16].hex(), want)
@story
def main_key():
    """so the app asks: as the library does, or with the name of the screen"""
    t = Try(); p = t.call(types=((110, 1234567890123), (111, 5)), start=False); p.record(); m = Main(t, p); t.run(); m.sends(*'SKnSnKn'); same('stands', m.sends(*'Snnn'), ([], []))
    for how, want in (1, {'type': 'forceKeyFrame'}), (2, {'type': 'forceKeyFrame', 'params': {'uuid': MAIN_UUID}}):
        n = len(p.commands); t.a.put('main_key_wanted', how); t.run(); same('asked, way %d' % how, [x[2] for x in p.commands[n:]], [want]); same('once', (t.get('main_key_wanted', 'area_now', 'area_sent', 'error'), t.car.r32(t.a.there + t.a.at['answer'] + 16)), ((0, 0, 0, 0), 0))
    same('and on', m.sends(*'Kn'), ([[7, 8, 5], [1]], [])); t.end()
@story
def main_key_only_with_areas():
    """without areas our code does not know the screen's name: it says nothing, and the wish does not stay for the next connection"""
    t = Try(resize=0); p = t.call(types=((110, 1), (111, 5))); t.run(); n = len(p.commands)
    for how in 1, 2: t.a.put('main_key_wanted', how); t.run(); same('nothing', (len(p.commands), t.get('main_key_wanted')), (n, 0))
    t.end()
@story
def main_switch_time():
    """how long the change takes is the app's to say"""
    t = Try(map=0); p = t.call(); t.a.put('switch_ms', 0); t.a.put('area_wanted', 1); t.run(); same('at once', p.commands[-1][2]['params']['animationDurationMillis'], 0)
    t.a.put('switch_ms', 300); t.a.put('area_wanted', 0); t.run(); same('as before', p.commands[-1][2]['params']['animationDurationMillis'], 300); t.end()

# ---- the map ----
def with_stream(number=9876543210987, **k): t = Try(**k); p = t.call(types=((110, 1234567890123), (111, number))); return t, p, Stream(number)
@story
def map_stream():
    t, p, s = with_stream(); same('SETUP', [sorted(d) for d in t.got['streams']], [['dataPort', 'type']] * 2); same('the port is open', t.car.sockets[p.listener(t.port[111])]['kind'], 1)
    sets = bytes.fromhex('0142c01effe1000567420a1e00'); pictures = [noise(n, n) for n in (1, 4097, 15, 16, 60000, 3)]
    data = s.record(1, sets) + s.record(1, b'') + s.picture(pictures[0]) + s.record(2, b'x' * 9) + b''.join(s.picture(x) for x in pictures[1:4]) + s.record(4, b'') + s.record(5, b'yy') + s.picture(pictures[4]) + s.record(1, sets[:-2]) + s.picture(pictures[5])
    h = p.connect(t.port[111]); t.car.sockets[h]['piece'] = 1000
    for i in range(0, len(data), 7777): windows.arrive(t.car, h, data[i:i + 7777]); t.run(20)
    t.run(300); same('what comes out', records(t, t.get('start')), [(1, sets)] + [(0, x) for x in pictures[:5]] + [(1, sets[:-2]), (0, pictures[5])]); same('settings', t.car.read(t.a.there + t.a.at['settings'], t.get('settings_bytes')), sets[:-2])
    same('the look of the map, once', p.commands, [(*COMMAND, {'type': 'showUI', 'params': {'uuid': MAP_UUID, 'url': MAP_URL}})])
    t.a.put('key_wanted', 1); t.run(); same('a whole picture', p.commands[1:], [(*COMMAND, {'type': 'forceKeyFrame', 'params': {'uuid': MAP_UUID}})]); same('came, ended, error', t.get('came', 'ended', 'error', 'key_wanted'), (1, 0, 0, 0)); t.end()
@story
def map_zoom():
    """one step of the map's scale, for each time that the app wants one; without a map nothing is told, and the wish does not wait for the next one"""
    t, p, s = with_stream(); step = lambda n: (*COMMAND, {'type': 'changeMapZoomLevel', 'params': {'uuid': MAP_UUID, 'zoomDirection': n}}); t.a.put('zoom_wanted', 1); t.run(300); same('no stream yet', (p.commands, t.get('zoom_wanted')), ([], 0))
    h = p.connect(t.port[111]); windows.arrive(t.car, h, s.picture(noise(100, 1))); t.run(300); n = len(p.commands)
    t.a.put('zoom_wanted', 1); t.run(); t.a.put('zoom_wanted', 2); t.run(); same('in, and out', p.commands[n:], [step(0), step(1)]); same('once each', (t.get('zoom_wanted', 'error')), (0, 0)); p.says = -6705; t.a.put('zoom_wanted', 1); t.run()
    same('a no is noted', t.car.r32(t.a.there + t.a.at['answer'] + 4 * 5), -6705 & 0xFFFFFFFF); t.a.put('key_wanted', 1); t.run(); same('and what comes after it is still told', p.commands[-1][2]['type'], 'forceKeyFrame'); t.end()
@story
def map_look():
    """the app gives another text for what the map's screen shows: the iPhone is told at once, and the next one that connects hears it from the beginning. The text that is in use is never written to"""
    t, p, s = with_stream(); other = 'maps:/car/instrumentcluster/instructioncard?showETA=no'; show = lambda url: (*COMMAND, {'type': 'showUI', 'params': {'uuid': MAP_UUID, 'url': url}}); h = p.connect(t.port[111]); windows.arrive(t.car, h, s.picture(noise(100, 1))); t.run(300); n = len(p.commands); at = t.a.there + t.a.at['map_url']
    t.car.write(at + 128, other.encode() + b'\0'); t.run(300); same('written, and not said yet', (p.commands[n - 1:], t.get('url_now')), ([show(MAP_URL)], 0)); t.a.put('url_now', 1); t.a.put('show_wanted', 1); t.run(); same('said, once', (p.commands[n:], t.get('show_wanted', 'error')), ([show(other)], (0, 0)))
    t.car.write(at, b'maps:/x\0'); t.a.put('url_now', 0); t.a.put('show_wanted', 1); t.run(); same('and the first place again', p.commands[-1], show('maps:/x')); t.a.put('url_now', 1); t.end(); t.call(); same('the next iPhone', t.info['displays'][1]['initialURL'], other); d = t.info['displays'][1]; same('and what it was told of the size is noted', t.get('told_width', 'told_fps'), (d['widthPixels'], d['maxFPS']))
@story
def map_hidden():
    """the iPhone is to stop drawing the map's screen, and to go on: the stream stays. Without a map nothing is told, and the wish does not wait for the next one"""
    t, p, s = with_stream(); hide = (*COMMAND, {'type': 'stopUI', 'params': {'uuid': MAP_UUID}}); t.a.put('hide_wanted', 1); t.run(300); same('no stream yet', (p.commands, t.get('hide_wanted')), ([], 0))
    h = p.connect(t.port[111]); windows.arrive(t.car, h, s.picture(noise(100, 1))); t.run(300); n = len(p.commands); t.a.put('hide_wanted', 1); t.run(); same('told, once', (p.commands[n:], t.get('hide_wanted', 'error', 'ended')), ([hide], (0, 0, 0)))
    t.a.put('show_wanted', 1); t.run(); same('and drawn again', p.commands[-1][2]['type'], 'showUI'); windows.arrive(t.car, h, s.picture(noise(90, 2))); t.run(300); same('the same stream goes on', len(records(t, t.get('start'))), 2)
    n = len(p.commands); t.a.put('show_wanted', 1); t.a.put('hide_wanted', 1); t.run(); same('both at once: the last word is that it is drawn', [c[2]['type'] for c in p.commands[n:]], ['stopUI', 'showUI'])
    p.says = -6705; t.a.put('hide_wanted', 1); t.run(); same('a no is noted', t.car.r32(t.a.there + t.a.at['answer'] + 4 * 6), -6705 & 0xFFFFFFFF); t.end()
@story
def map_ring_goes_round():
    """and whenever another thread gets its turn, also in the middle of writing, what the app may read by the rule in inside30.h is right"""
    t, p, s = with_stream(resize=0); c = t.car; h = p.connect(t.port[111]); pictures = [noise(100000 + i, i) for i in range(23)]; seen = t.get('start'); out = []; RING = 1 << 20; middle = [0, 0]
    places = [seen + sum(8 + (len(x) + 3 & ~3) for x in pictures[:i]) for i in range(24)]
    def look():
        put, writing = t.get('put', 'writing'); i = next((i for i in range(23) if writing - places[i] <= RING), None)
        if i is None or places[i + 1] > put: return
        middle[0] += writing != put; k = next(k for k in range(23) if put - places[k] <= RING); middle[1] += k < i      # what the simple rule, put - n, would have let through
        if ring(t, places[i], 8 + len(pictures[i])) != struct.pack('<2I', len(pictures[i]), 0) + pictures[i]: raise BenchError('picture %d is spoilt, put %d, writing %d' % (i, put, writing))
    c.on_tick = look; bench.SLICE = 50_000
    for x in pictures: windows.arrive(c, h, s.picture(x)); t.run(30); out += records(t, seen); seen = t.get('put')
    c.on_tick = None; same('more than once around', seen > 2 << 20, True); same('looked while it was being written, and where the simple rule is wrong', [n > 20 for n in middle], [True, True]); same('all of them', out == [(0, x) for x in pictures], True); t.end()
@story
def map_line_is_moody():
    """accept and recv say `not now` although select has said that there is something"""
    t, p, s = with_stream(resize=0); k = next(k for k in t.car.sockets.values() if k['port'] == t.port[111]); k['sulks'] = 3; k['fickle'] = True; x = [noise(3000 + i, i) for i in range(5)]
    windows.rings(t.car, p.listener(t.port[111])); t.run(500); h = next(h for h, k in t.car.sockets.items() if k.get('of') == t.port[111]); [windows.arrive(t.car, h, s.picture(i)) for i in x]; t.run(1500); same('refused so often', k.get('sulks'), 0); same('came, ended, error', t.get('came', 'ended', 'error'), (1, 0, 0)); same('all of them', records(t, t.get('start')) == [(0, i) for i in x], True); t.end()
@story
def map_line_breaks():
    """select or recv fail: it is said, and nobody runs in circles"""
    for where in ('listener', 'select', 'recv'):
        t, p, s = with_stream(resize=0); c = t.car; c.selects = 0
        if where == 'listener': next(k for k in c.sockets.values() if k['port'] == t.port[111])['no_select'] = True; t.run(1000)
        else: h = p.send(t.port[111], s.picture(b'abcd')); t.run(); k = c.sockets[h]; k['no_select' if where == 'select' else 'broken'] = True; windows.arrive(c, h, b'x'); t.run(1000)
        same(where, (t.get('ended', 'error'), c.selects), ((int(where != 'listener'), 12), int(where != 'recv'))); t.end()
@story
def map_too_long():
    t, p, s = with_stream(); h = p.send(t.port[111], s.record(0, b'')[:0] + struct.pack('<IB', 1 << 20, 0).ljust(128, b'\0')); t.run(); same('ended, error', t.get('came', 'ended', 'error'), (1, 1, 12)); same('nothing in the ring', t.get('put'), 0); t.end()
@story
def map_settings_too_long():
    t, p, s = with_stream(); p.send(t.port[111], s.record(1, b'z' * 513)); t.run(); same('ended, error', t.get('ended', 'error', 'settings_bytes'), (1, 12, 0)); t.end()
@story
def map_nobody_calls():
    t, p, s = with_stream(); t.run(3000); same('waits', t.get('came', 'ended', 'error'), (0, 0, 0)); t.end(); same('gave up', t.get('came', 'ended', 'error'), (0, 0, 0))
@story
def map_stops_in_a_picture():
    t, p, s = with_stream(); p.send(t.port[111], s.picture(noise(5000, 1))[:3000]); t.run(); t.end(); same('error', t.get('error', 'put'), (0, 0))
@story
def map_before_the_main_screen():
    """as long as there is no main picture, there is nothing to switch"""
    t = Try(); p = t.p = iPhone(t.car); p.info(); p.hello(); p.info(); p.streams((111, 6)); p.record(); t.a.put('area_wanted', 1); t.run(); same('nothing yet', p.commands, []); r = p.streams((110, 5)); p.send(r['streams'][0]['dataPort']); t.run(); same('now', p.commands, [switch(1)]); t.end()
@story
def map_again_in_one_session():
    t, p, s = with_stream(); p.send(t.port[111], s.picture(b'one')); t.run(); p.teardown(streams=[{'type': 111}]); got = p.streams((111, 77)); s = Stream(77); at = t.get('put'); p.send(got['streams'][0]['dataPort'], s.picture(b'two')); t.run()
    same('the second one', records(t, at), [(0, b'two')]); same('came, ended, error', t.get('came', 'ended', 'error'), (2, 1, 0)); t.end()
@story
def map_without_a_number():
    t = Try(); p = t.call(); r = p.good('SETUP', body={'streams': [{'type': 111}]}); same('no port for it', r.get('streams', []), []); same('error', t.get('error'), 7); t.end()
@story
def map_not_offered():
    """resizing alone: an iPhone that asks for a second stream all the same gets the car's own answer"""
    q = Try(app=False); q.call(types=((110, 5), (111, 6))); t = Try(map=0); t.call(types=((110, 5), (111, 6))); same('streams', [d['type'] for d in t.got['streams']], [d['type'] for d in q.got['streams']]); same('error', t.get('error', 'asked'), (0, 0)); t.end()

# ---- sessions come and go ----
@story
def session_after_session():
    """how it ends does not matter, and nothing piles up: from the third to the sixth no more memory is in use than without us"""
    def grow(t, both):
        used = []
        for i in range(6):
            p = t.call(types=((110, 10 + i), (111, 20 + i)) if both else ((110, 10 + i),))
            if both:
                p.send(t.port[111], Stream(20 + i).picture(noise(999, i))); t.a.put('area_wanted', 1 - t.get('area_now')); t.run(300); same('commands of session %d' % i, sorted(x[2]['type'] for x in p.commands), ['showUI', 'updateViewArea'])
            t.end('teardown' if i % 2 else 'hang up'); used.append((sum(t.car.live.values()), len(t.car.events)))
        return [(y[0] - x[0], y[1] - x[1]) for x, y in zip(used[2:], used[3:])]
    same('growth of memory and handles', grow(Try(), True), grow(Try(app=False), False))
@story
def session_iphone_comes_back():
    """the iPhone calls again before its old line is shut. The car itself drops the old session for the new one: the new one has it all, and what comes later from the old one harms nobody"""
    q = plain()
    for late in (False, True):
        t = Try(); c = t.car; old = t.call(types=((110, 1), (111, 2))); old.answers = not late; t.a.put('area_wanted', 1); t.run(); same('the first', old.commands, [switch(1)]); windows.arrive(c, t.line[110], b''); ends = []; c.tap(c.lib + 0x3CCEC, lambda b: ends.append(b.reg(0)))
        new = t.call(types=((110, 3), (111, 4))); t.run(); same('/info', t.info, with_map(with_areas(q.info, first=1))); same('SETUP', t.hello['enabledFeatures'], ['altScreen', 'viewAreas']); same('streams', set(t.port), {110, 111}); same('the car shuts the old line itself', old.line in c.sockets, False); t.run(400)
        same('still there', (t.get('session') != 0, t.get('error'), len(old.commands)), (True, 0, 1)); s = Stream(4); new.send(t.port[111], s.picture(b'abcd')); t.a.put('area_wanted', 0); t.run(); same('the second', [x for x in new.commands if x == switch(0)], [switch(0)]); same('its map', records(t, t.get('start')), [(0, b'abcd')])
        t.end(); same('one has ended, once: the touch screen keeps the old one, as it does without us', (len(ends), len(set(ends))), (1, 1))
@story
def session_late_answers():
    """an answer to a command of the session before comes when the new one has a command of its own under way. The stand-in gives the library's own function for answers what it gets then"""
    for says in (0, -6705):
        t = Try(map=0); c = t.car; old = t.call(); old.answers = False; t.a.put('area_wanted', 1); t.run(); first = t.get('told'); new = t.call(); new.answers = False; t.a.put('area_wanted', 0); t.run(); same('under way', (new.commands, t.get('area_now', 'area_sent')), ([switch(0)], (1, 0)))
        n = t.get('answers'); m = c.alloc(0x9E00); c.w32(m + 0x2074, 200); c.tap(c.lib + 0x5B00, lambda b: b.uc.emu_stop() if b.now['by'] == 'test' else None); c.call(c.lib + 0x5AF8, says, 0, 1 | first << 8, regs={5: t.a.there + t.a.at['thunk'] + 16 * 5, 7: m}, until=c.lib + 0x5B00); same('nothing has changed', (t.get('area_now', 'area_sent', 'area_wanted'), t.get('answers') - n, t.get('error')), ((1, 0, 0), 0, 0))
        data = new.answer(0); windows.arrive(c, new.on, data); t.run(); same('then its own', t.get('area_now', 'area_sent', 'area_wanted'), (0, 0, 0)); t.end()
@story
def session_the_other_thread_hangs():
    """the thread that is changing the session does not come to an end: the old one is over all the same, nothing is given back twice, and the next connection has it all"""
    t = Try(); c = t.car; p = t.call(types=((110, 1), (111, 2))); t.a.put('changing', 1); p.post('TEARDOWN', body={}); same('its answer', p.reply(12000)[0], 200); windows.hangs_up(c, p.line); t.run(9000); t.around(); same('left', (t.get('session', 'changing'), t.get('queue') != 0, t.get('key_set')), ((0, 1), True, 1)); t.a.put('changing', 0)
    t.call(types=((110, 1), (111, 2))); same('screens', len(t.info['displays']), 2); same('error', t.get('error'), 0); t.a.put('area_wanted', 1); t.run(); same('it speaks', t.p.commands, [switch(1)]); t.end()
@story
def session_ends_as_we_speak():
    """the session ends on one thread at every place where the other one is about to say something"""
    t = Try(map=0); c = t.car; t.call(); a = t.a; tell = a.there + a.at['thunk'] + 16 * 4; session = t.get('session'); place = a.there + a.at['session']; reads = [0]
    from unicorn import UC_HOOK_MEM_READ
    def read(uc, kind, at, n, v, u):
        reads[0] += 1
        if reads[0] == 2: a.put('session', 0)                   # as the other thread does right after this one has looked
    hook = c.uc.hook_add(UC_HOOK_MEM_READ, read, begin=place, end=place + 3); a.put('stop_telling', 1); a.put('area_wanted', 1); c.call(tell); same('looked once', reads[0], 1); c.uc.hook_del(hook); a.put('session', session); a.put('stop_telling', 0); t.run(100); t.end()
@story
def session_old_ends_as_new_begins():
    """on one thread of the library the old session ends, on another the new one begins, and our threads take their time to stop. Both orders"""
    for order in (['over', 'session'], ['session', 'over']):
        t = Try(); c = t.car; old = t.call(types=((110, 1), (111, 2))); old.answers = False; t.a.put('area_wanted', 1); t.run(); came = []; until = [0]; worker = []; thunk = t.a.there + t.a.at['thunk']; free = []
        def comes(b, name): came.append((name, b.now['name'])); free.append(t.get('changing') == 0); until[0] = until[0] or b.tick + 600
        new = iPhone(c); new.first = new.info()
        def begins(b):                                  # the new session is about to be made: this thread stands still here, until the old one is ending on the other
            reached.append(1)
            if order[0] == 'over' and not came: worker.append(b.now); b.uc.emu_stop()
        def owed(b):                                    # the answer that was still owed is given up, on the other thread: that one stands still until the new session is about to be made
            if not reached: other.append(b.now); b.uc.emu_stop()
        reached, other = [], []; c.tap(c.lib + 0x5A70, owed)
        c.tap(c.lib + 0x104DC, begins); c.tap(thunk + 16 * 3, lambda b: comes(b, 'over')); c.tap(thunk + 16, lambda b: comes(b, 'session'))
        c.hold = lambda x: x['by'] == 'ours' and (not until[0] or c.tick < until[0]) or x in worker and not came or x in other and not (reached if order[0] == 'over' else came)
        old.post('TEARDOWN', body={}); new.post('SETUP', body=new.HELLO); old.reply(); status, t.hello = new.reply(); c.hold = None; same("SETUP is taken", status, 200); new.event_port = t.hello['eventPort']; t.p = new; t.info = new.info()
        same('the order', [n for n, _ in came], order); same('two threads, and the second found the first at it', (came[0][1] != came[1][1], free), (True, [True, False])); same('SETUP', t.hello.get('enabledFeatures'), ['altScreen', 'viewAreas']); same('error', t.get('error'), 0)
        r = new.streams((110, 3), (111, 4)); new.record(); new.send(r['streams'][0]['dataPort']); t.run(); same('threads of ours', len([x for x in c.threads if x['by'] == 'ours']), 2); windows.hangs_up(c, old.line); t.end()
@story
def session_server_stops_first():
    """the car stops its server, and gives its queue back, while there is still a session and something to say"""
    for unanswered in (False, True):
        t = Try(); c = t.car; p = t.call(types=((110, 1), (111, 2))); queue = c.r32(c.r32(c.lib + 0x59CC4) + 4); same('kept', t.get('queue'), queue); p.answers = not unanswered
        if unanswered: t.a.put('area_wanted', 1); t.run()
        c.hold = lambda x: x['by'] == 'ours'; c.end_server(); same('its place is empty', c.r32(c.lib + 0x59CC4), 0); c.hold = None; t.a.put('area_wanted', 0 if unanswered else 1); t.a.put('key_wanted', 1); t.run()
        for k, h in list(c.sockets.items()):
            if h.get('phone') or k in (p.line, t.line[110]): windows.hangs_up(c, k)
        t.run(3000); t.around(); same('session, threads, queue, key', t.get('session', 'telling', 'reading', 'busy', 'key_set', 'queue'), (0,) * 6); same('the queue is given back', queue in c.live, False)
@story
def session_question_from_elsewhere():
    """the car's own program asks the server for something, just as /info does, but not from there"""
    t = Try(); t.call(); c = t.car; night = c.lib + 0x44D6C; before = t.get('infos')
    r = c.call(c.lib + 0x10D4, c.server, 1, night, 0, 0, regs={8: c.r32(c.client + 4), 5: 0x1234}); same('its answer', r, c.r32(c.lib + 0x595C0)); same('nothing of ours', (t.get('infos') - before, t.get('error')), (0, 0)); c.release(r); t.end()
@story
def session_begins_as_the_app_wants_it_by_then():
    """nothing of the session before is left: the wish of now is what the next one begins with, and nothing has to be said"""
    p = plain(); t = Try(map=0); t.call(); t.end(); t.a.put('area_wanted', 1); t.a.put('key_wanted', 1); t.call(); same('/info', t.info, with_areas(p.info, first=1)); t.run(300); same('nothing to say', t.p.commands, []); t.end()
@story
def session_new_server():
    """the iPhone was unplugged: the car throws its server away and makes a new one"""
    t = Try(); t.call(); t.end(); c = t.car; there = t.a.there; c.end_server(); same('no server', c.r32(c.client), 0); a = App(c, DLL); a.wish(); a.there = there; same('not yet', a.install(), 0); a.gone(); c.start()
    a = App(c, DLL); a.wish(); a.there = there; same('again', a.install(), 1); same('nothing new', len(c.rooms), 0); a.gone(); t.a = a; c.serve(); t.call(types=((110, 1), (111, 2))); same('screens', len(t.info['displays']), 2); t.end()
@story
def session_with_little_time():
    """the threads are cut off at other places"""
    for slice_ in (977, 5003, 20011):
        bench.SLICE = slice_; bench.LIMIT = 400_000_000; t, p, s = with_stream(); x = noise(3000, 5); p.send(t.port[111], s.picture(x)); t.a.put('area_wanted', 1); t.run(300)
        same('picture', records(t, t.get('start')), [(0, x)]); same('commands', sorted(c[2]['type'] for c in p.commands), ['showUI', 'updateViewArea']); t.end()
@story
def session_other_place():
    """Windows has loaded the library somewhere else, as it does in the car"""
    t = Try(shift=0x32340000); p = t.call(types=((110, 1), (111, 2))); same('screens', len(t.info['displays']), 2); same('areas', t.info['displays'][0]['viewAreas'][1], free(area(0, 0, 748, 428))); p.send(t.port[111], Stream(2).picture(b'hello')); t.a.put('area_wanted', 1); t.run()
    same('picture', records(t, t.get('start')), [(0, b'hello')]); same('commands', sorted(c[2]['type'] for c in p.commands), ['showUI', 'updateViewArea']); t.end()

# ---- little memory ----
SHARES = 8                                              # they run side by side: each tries every eighth n
def starve(share, begin, look, whole, ends=(), **wish):
    """the memory runs out at the n-th request inside our addition, for every n. The library's own function for the key of a stream (0xE278) stops DiPO.exe when that happens to it, with the
    car's own streams too: its requests are left out, as we cannot help it"""
    n = share + 1; seen = set()
    while True:
        t = Try(**wish); c = t.car; count = [0]; inside = [None]; key = [False]
        def give(b):
            if inside[0] and b.now['name'] == inside[0] and not key[0]:
                count[0] += 1
                if count[0] == n: t.in_set = any(0x14868 <= b.r32(b.uc.reg_read(SP) + 4 * i) - b.lib < 0x14C00 for i in range(60)); return True
        c.tap(t.a.there + t.a.hook(begin), lambda b: inside.__setitem__(0, b.now['name'])); t.a.leaves(begin, lambda: inside.__setitem__(0, None))
        for at in ends: c.tap(c.lib + at, lambda b: inside.__setitem__(0, None))
        c.tap(c.lib + 0xE278, lambda b: key.__setitem__(0, True)); c.tap(c.lib + 0x1E5A4, lambda b: key.__setitem__(0, False)); c.short = give
        r = look(t); c.short = None; seen.add(r); same('it is said when something is missing, and only then', bool(t.get('error')), r != whole); t.end()
        if count[0] < n: return n, seen
        n += SHARES
def memory_info(share):
    p = plain(); whole = with_map(with_areas(p.info)); [a.update(viewAreaStatusBarEdge=2) for a in whole['displays'][0]['viewAreas']]; adds = ('viewAreas', 'initialViewArea', 'adjacentViewAreas', 'viewAreaTransitionControl')
    def look(t):
        t.call(); got = copy.deepcopy(t.info); same('the features', got.pop('extendedFeatures', ['altScreen', 'viewAreas']), ['altScreen', 'viewAreas']); d = got['displays']
        if len(d) > 1: same('the map is whole', d.pop(), whole['displays'][1])
        has = [k for k in adds if k in d[0]]
        for k in has: same(k, d[0].pop(k), whole['displays'][0][k])
        if not getattr(t, 'in_set', False): same('all four or none, unless the dictionary itself had no memory for them', len(has) in (0, 4), True)
        if 'viewAreas' in has: same('with the areas comes the rest', len(has), 4)
        same('all else is as it was', got, p.info); return len(has), len(t.info['displays']), 'extendedFeatures' in t.info
    n, seen = starve(share, 'inside_info', look, (4, 2, True), dock=2); same('requests tried', n > 60, True); same('nothing, and all', (share != 0 or (0, 1, False) in seen) and (4, 2, True) in seen, True)
def memory_setup(share):
    def look(t): t.call(types=((110, 1), (111, 2))); return tuple(t.hello.get('enabledFeatures', ())), 111 in t.port
    n, seen = starve(share, 'inside_setup', look, (('altScreen', 'viewAreas'), True)); same('what was seen', seen <= {((), True), (('altScreen', 'viewAreas'), False), (('altScreen', 'viewAreas'), True)} and (share != 0 or (('altScreen', 'viewAreas'), False) in seen), True)
def memory_button(share):
    def look(t): p = t.call(); n = len(p.commands); same('the iPhone gets a yes', asks(p, {'viewArea': {'viewAreaIndex': 1}}), {}); same('nothing is said', len(p.commands), n); return (*noted(t), t.get('ask_bytes') > 0)
    n, seen = starve(share, 'inside_control', look, (1, 1, 2, True)); same('what was seen', seen <= {(1, 1, 2, True), (0, 0, 0, False), (1, 1, 2, False), (1, 0, 0, True)}, True)
def memory_icon(share):
    """all three pictures are there, or none; whatever else is missing, the rest of the answer is the car's own"""
    def look(t):
        t.call(); got, own = copy.deepcopy(t.info), with_icon(plain_info); pictures = got.pop('oemIcons', None); same('the pictures', pictures in (None, own['oemIcons']), True)
        label, shown = got.pop('oemIconLabel', None), got.pop('oemIconVisible', None); same('the label', label in ('Stormbreaker', plain_info.get('oemIconLabel')), True); return pictures is not None, label == 'Stormbreaker', shown is True
    plain_info = plain().info; n, seen = starve(share, 'inside_info', look, (True, True, True), ends=(0x12B8,), resize=0, map=0, icon=1, pictures=PICTURES)
for i_ in range(SHARES):
    for f_ in (memory_info, memory_setup, memory_button, memory_icon): STORIES['%s_%d' % (f_.__name__, i_)] = functools.partial(f_, i_)

# ---- the installation ----
@story
def install_writes_little():
    t = Try(serve=False); c = t.car; same('what is written', [(a - (c.server if a >= HEAP else t.a.there), len(d)) for a, d in c.pokes], [(0, FRONT), (0x24, 4), (0x1C, 4)]); same('new memory', len(c.rooms), 1); same('told that there is new code', c.flushed, [(t.a.there, FRONT)])
    a = App(c, DLL); a.wish(small=(8, 8, 80, 80), map=0); a.there = t.a.there; same('again', a.install(), 1); same('only wishes', all(t.a.there <= x < t.a.there + FRONT for x, d in c.pokes) and not c.rooms, True); same('small', [c.r32(a.there + a.at['small'] + 4 * i) for i in range(4)], [8, 8, 80, 80]); same('flags', (a.get('resize_on'), a.get('map_on')), (1, 0))
    same('remove', a.remove(), 1); a.gone(); same("the server's pointers", (c.r32(c.server + 0x1C) - c.lib, c.r32(c.server + 0x24) - c.lib), (0x3C8E0, 0x3F704)); t.around()
@story
def install_app_starts_anew():
    t = Try(); there = t.a.there; t.call(); t.install(small=(0, 0, 400, 400)); same('the same place', (t.a.there, len(t.car.rooms)), (there, 0)); t.run(); t.end(); p = plain(); t.call(); same('/info', t.info, with_map(with_areas(p.info, small=(0, 0, 400, 400)))); t.end()
@story
def install_dipo_starts_anew():
    """the app still has the place in the DiPO.exe before: nothing is written there, and it is put in place as if for the first time"""
    old = Car(); a = App(old, DLL); a.wish(); same('at first', a.install(), 1)
    for something in (False, True):
        c = Car(); a = App(c, DLL); a.wish(); a.there = 0x41800000
        if something: c.uc.mem_map(0x41800000, 0x1000); c.write(0x41800000, b'\x55' * 0x1000)
        same('nothing to remove', a.remove(), 0); same('written', c.pokes, []); same('new', (a.install(), a.there), (1, c.rooms[0][0])); a.gone(); c.serve(); t = Try(app=False, car=c); t.a = a; t.call(types=((110, 1), (111, 2))); same('screens', len(t.info['displays']), 2); t.end()
        if something: same('as it was', c.read(0x41800000, 0x1000), b'\x55' * 0x1000)
@story
def install_app_ends_between_the_pointers():
    """one of the two pointers is ours, the other one the car's: the next start of the app puts it right, whichever it is"""
    for slot, own in ((0x1C, 0x3C8E0), (0x24, 0x3F704)):
        t = Try(serve=False); c = t.car; there = t.a.there; c.w32(c.server + slot, c.lib + own); a = App(c, DLL); a.wish(); same('put right', (a.install(), a.there, c.rooms), (1, there, [])); same('both are ours', [c.r32(c.server + k) - there for k in (0x1C, 0x24)], [t.a.at['thunk'], t.a.at['thunk'] + 16]); same('remove', a.remove(), 1)
        same("the server's pointers", (c.r32(c.server + 0x1C) - c.lib, c.r32(c.server + 0x24) - c.lib), (0x3C8E0, 0x3F704))
@story
def install_no_thread():
    """Windows gives us no new thread: CarPlay goes on without what needs it"""
    t = Try(); t.car.no_thread = 1; p = t.call(types=((110, 1), (111, 2))); same('error', t.get('error'), 11); same('streams', set(t.port), {110}); t.a.put('area_wanted', 1); t.run(); same('nothing is said', p.commands, []); t.end()
@story
def install_functions():
    """the functions of Windows are those that the library itself has been given"""
    t = Try(serve=False); c = t.car; same('names', [c.stubs[c.r32(t.a.there + t.a.at['thunk'] + 16 * HOOKS + 4 * i)] for i in range(9)], ['ord_492', 'ord_497', 'ord_553', 'ord_496', 'accept', 'recv', 'closesocket', 'select', 'ord_516'])
    for i in (0x59110, 0x59034): refused(0, lambda c: c.w32(c.lib + i, 0))
@story
def install_old_version_is_there():
    t = Try(serve=False); c = t.car; t.car.w32(t.a.there + t.a.at['build'], 123); a = App(c, DLL); a.wish(); same('refused', a.install(), -7); same('written', c.pokes, [])
@story
def install_remove_in_a_session():
    t = Try(); t.call(); a = App(t.car, DLL); a.there = t.a.there; same('remove', a.remove(), 1); a.gone(); t.a.put('area_wanted', 1); t.run(); same('it goes on as it was', t.p.commands, [switch(1)]); t.end(); p = plain(); t.call(); same('/info after that', t.info, p.info); t.end()
@story
def install_it_does_not_always_work():
    """reading or writing fails, each time another one: what is said, what is left behind, and that the next call puts it right"""
    n = 0
    while True:
        n += 1; c = Car(); a = App(c, DLL); a.wish(); c.deny = n; r = a.install()
        if r == 1: same('tried', n > 60, True); break
        same('said', r, -5); half = c.r32(c.server + 0x24) != c.lib + 0x3F704; same('memory that is left', len(c.rooms), int(a.there != 0)); same('no pointer to nothing', half <= (a.there != 0), True)
        c.deny = 0; same('the next time', a.install(), 1); same('one room', len(c.rooms), 1); a.gone(); c.serve(); t = Try(app=False, car=c) if n % 16 == 0 else None
        if t: t.a = a; t.call(types=((110, 1), (111, 2))); same('screens', len(t.info['displays']), 2); t.end()
@story
def install_again_does_not_always_work():
    """the same when our code is there already, from an earlier start of the app or before the car made a new server"""
    for known in (False, True):
        n = 0
        while True:
            n += 1; t = Try(serve=False); c = t.car; there = t.a.there; a = App(c, DLL); a.wish(small=(0, 0, 300, 300)); a.there = there if known else 0; c.deny = n
            if known: c.w32(c.server + 0x1C, c.lib + 0x3C8E0); c.w32(c.server + 0x24, c.lib + 0x3F704)
            r = a.install(); same('no second copy', c.rooms, [])
            if r == 1 and c.tries < n: same('tried', n > 60, True); break
            same('said', r in (-5, 1), True); c.deny = 0; same('the next time', (a.install(), a.there), (1, there)); same('small', c.r32(there + a.at['small'] + 8), 300)
@story
def install_written_wrongly():
    for at in (0, 700, 8191): c = Car(); a = App(c, DLL); a.wish(); c.spoil = at; same('refused', a.install(), -4); same("the server's pointers, memory", (c.r32(c.server + 0x1C) - c.lib, c.r32(c.server + 0x24) - c.lib, c.rooms), (0x3C8E0, 0x3F704, []))
def refused(want, change=lambda c: None, **wish):
    c = Car(); change(c); before = c.read(c.lib, 0x5E000), c.read(c.server, 0x200); a = App(c, DLL); a.wish(**wish); same('refused', a.install(), want); same('written, new memory', (c.pokes, c.rooms), ([], [])); same('as it was', (c.read(c.lib, 0x5E000), c.read(c.server, 0x200)) == before, True)
@story
def install_code_is_not_made_known():
    c = Car(); a = App(c, DLL); a.wish(); c.no_flush = True; same('refused', (a.install(), a.there), (-5, 0)); same("the server's pointers, memory", (c.r32(c.server + 0x1C) - c.lib, c.r32(c.server + 0x24) - c.lib, c.rooms), (0x3C8E0, 0x3F704, []))
    c.no_flush = False; same('the next time', (a.install(), a.still()), (1, 1))
@story
def install_quick_look():
    """still30: only when both pointers lead to our code. find30: when one of them does. Neither writes anything"""
    c = Car(); a = App(c, DLL); a.wish(); same('before', (a.still(), a.find()), (-1, 0)); same('put in place', a.install(), 1); there, n = a.there, len(c.pokes); same('there', (a.still(), a.find()), (1, there))
    for slot, own in ((0x1C, 0x3C8E0), (0x24, 0x3F704)):
        ours = c.r32(c.server + slot); c.w32(c.server + slot, c.lib + own); same('one is missing', (a.still(), a.find()), (-1, there))
        c.w32(c.server + slot, 0); same('the car is setting it up', (a.still(), a.find()), (0, 0)); c.w32(c.server + slot, ours); same('again', a.still(), 1)
    a.there = there + 0x1000; same('another place', (a.still(), a.find()), (-1, there)); a.there = 0; same('no place', a.still(), -1); a.there = there; c.w32(c.client, 0); same('no server', (a.still(), a.find()), (0, 0)); c.w32(c.client, c.server)
    for k in range(1, 5): c.tries = 0; c.deny = k; same('it cannot be read', a.still(), -1); c.tries = 0; same('nor found', a.find(), 0)
    c.deny = 0; magic = c.r32(there); c.w32(there, magic + 1); same("it is not ours", a.find(), 0); c.w32(there, magic); same('written', len(c.pokes), n); same('at the end', a.still(), 1)
    same('and taken out', (a.remove(), a.still(), a.find()), (1, -1, 0))
@story
def install_old_without_room():
    """what 0.1.1 has left there has the same code, and no room for the map's pictures: the map is not asked for in it, and nothing is written. (`room` and `ring` are the two words in front of `small`)"""
    c = Car(); a = App(c, DLL); a.wish(map=0); same('put in place', a.install(), 1); c.w32(a.there + a.at['small'] - 8, 0, 0); n = len(c.pokes); a.wish(resize=0); same('the map', a.install(), -7); same('nothing is written', len(c.pokes), n); a.wish(map=0); same('the resizing as before', a.install(), 1)
@story
def install_without_the_map():
    """there is room for its pictures all the same: it can be asked for later, in the same memory"""
    c = Car(); a = App(c, DLL); a.wish(map=0); same('put in place', a.install(), 1); same('memory', [n for _, n in c.rooms], [ROOM]); there = a.there
    a.wish(resize=0); same('now the map, without the resizing', a.install(), 1); same('no other memory', (a.there, len(c.rooms)), (there, 1)); a.wish(map=0); same('without it as before', a.install(), 1)
    b = Car(); a = App(b, DLL); a.wish(); a.install(); same('memory with it', [n for _, n in b.rooms], [ROOM])
@story
def install_server_goes_meanwhile():
    """the iPhone is unplugged while our code is being put there: the old server is not written to"""
    c = Car(); a = App(c, DLL); a.wish(); old = c.server; c.on_room = lambda: c.w32(c.client, 0)      # its old place still looks like a server
    same('not yet', a.install(), 0); same('written to the old server', [hex(x) for x, d in c.pokes if old <= x < old + 0x200], []); c.on_room = None; c.w32(c.client, old); same('the next time, in the same memory', (a.install(), len(c.rooms)), (1, 1))
@story
def install_other_library():
    import re
    pieces = [(int(a, 16), int(n)) for a, n in re.findall(r'\{ (0x[0-9A-F]+), (\d+) \}', open(os.path.join(HERE, '..', '..', 'resize', 'known30.h')).read())]; same('pieces', len(pieces) > 50, True); c = Car(); a = App(c, DLL); a.wish()
    for at, n in pieces:
        for w in {at, at + 4 * (n - 1)}:
            old = c.r32(c.lib + w); c.w32(c.lib + w, old ^ 0x100); same('changed at %x' % w, (a.install(), c.pokes, c.rooms), (-1, [], [])); c.w32(c.lib + w, old)
    same('and as it was', a.install(), 1)
@story
def install_someone_else():
    for slot in (0x1C, 0x24): refused(-2, lambda c: c.w32(c.server + slot, c.stub('dipo_told')))
    t = Try(serve=False); c = t.car; one = t.a.there; own = {0x1C: 0x3C8E0, 0x24: 0x3F704}; two = 0x43000000; c.uc.mem_map(two, 0x2000); c.write(two, c.read(one, 0x2000)); [c.w32(two + t.a.at['thunk'] + 16 * i + 8, two) for i in range(6)]
    for slot, to in ((0x24, two + t.a.at['thunk'] + 16), (0x24, one + t.a.at['thunk'] + 32), (0x1C, one + t.a.at['thunk'] + 16)):      # our code twice, and one of our own pointers in the wrong place
        c.w32(c.server + 0x1C, one + t.a.at['thunk']); c.w32(c.server + 0x24, one + t.a.at['thunk'] + 16); c.w32(c.server + slot, to); a = App(c, DLL); a.wish(); same('refused', a.install(), -2); same('the pointers', [x for x, d in c.pokes if x >= HEAP], []); a.gone()
@story
def install_too_early():
    refused(0, lambda c: c.w32(c.client, 0)); refused(0, lambda c: c.w32(c.lib + CLIENT_AT, 0)); refused(0, lambda c: c.w32(c.server + 0x1C, 0)); refused(0, lambda c: c.w32(c.server + 0x24, 0))
@story
def icon_offer():
    """an icon in CarPlay that leads back: its name, that it is to be seen, and the three pictures, byte for byte; with every test, and beside the car's own things"""
    for more in (dict(map=0), dict(resize=0), {}, dict(map=0, button=1)):
        want = with_areas if more.get('map') == 0 else with_map if more.get('resize') == 0 else lambda i: with_map(with_areas(i))
        base = lambda i, f=want, b=more.get('button'): with_button(i) if b else f(i)
        offers(lambda i: with_icon(base(i)), ['viewAreas'] if more.get('map') == 0 else ['altScreen', 'viewAreas'], icon=1, pictures=PICTURES, **more)
    t = Try(icon=1, pictures=PICTURES); t.call(); t.p.info(); same('how often', t.get('icons_offered'), 2); t.end()
@story
def icon_alone():
    """without any test: nothing else is told, neither areas nor a feature"""
    p = plain(); t = Try(resize=0, map=0, icon=1, pictures=PICTURES); t.call(); same('/info', t.info, with_icon(p.info)); same('SETUP', sorted(t.hello), sorted(p.hello)); t.p.good('POST', '/command', {'type': 'requestUI'}); same('a tap', t.get('home_taps', 'error'), (1, 0)); same('no thread of ours', t.get('telling', 'reading'), (0, 0)); t.end()
@story
def icon_not_wanted():
    """without the wish all is the car's own, also the function for a tap; without a picture there is no icon at all"""
    offers(with_areas, ['viewAreas'], map=0, pictures=PICTURES); offers(with_areas, ['viewAreas'], map=0, icon=1)
    t = Try(map=0, pictures=PICTURES); t.call(); c = t.car; same('its own', c.r32(c.r32(c.client + 4) + 0x34) - c.lib, 0x3D440); same('told', t.get('icons_offered', 'error'), (0, 0)); t.end()
@story
def icon_pictures_that_do_not_fit():
    """one that is too large, or has no size, is left out, and the others are there all the same"""
    big = (PNG(1) * 700)[:(64 << 10) + 1], 256; full = (PNG(2) * 700)[:64 << 10], 180
    for pictures, are in (((PICTURES[0], big, PICTURES[2]), (PICTURES[0], PICTURES[2])), ((big,), ()), ((full,), (full,)), ((full, PICTURES[1]), (full,)), ((PICTURES[0], (PICTURES[1][0], 0)), PICTURES[:1])):
        offers(lambda i, a=are: with_icon(with_areas(i), a) if a else with_areas(i), ['viewAreas'], map=0, icon=1, pictures=pictures)
@story
def icon_is_tapped():
    """a tap is noted for the app, the iPhone gets its yes, and the car's own function is not called; when the app does not want taps any more, it is"""
    t = Try(map=0, icon=1, pictures=PICTURES); p = t.call(); own = []; t.car.tap(t.car.lib + 0x3D440, lambda b: own.append(1))
    for n, body in enumerate(({'type': 'requestUI'}, {'type': 'requestUI', 'params': {}}, {'type': 'requestUI', 'params': {'url': 'maps:'}}), 1): same('the answer', p.good('POST', '/command', body), plain_answer(body)); same('noted', (t.get('home_taps'), own), (n, []))
    t.a.put('icon_on', 0); p.good('POST', '/command', {'type': 'requestUI'}); same("the car's own", (t.get('home_taps'), len(own)), (3, 1)); same('error', t.get('error'), 0); t.end()
    t = Try(map=0, icon=1, pictures=PICTURES); p = t.call(); own = []; t.car.tap(t.car.lib + 0x3D440, lambda b: own.append(1)); a = App(t.car, DLL); a.there = t.a.there; same('taken out', a.remove(), 1); a.gone()
    p.good('POST', '/command', {'type': 'requestUI'}); same("the car's own", (t.get('home_taps'), len(own)), (0, 1)); t.end()
@story
def install_of_another_version():
    """what another version has left there: its pointers are taken out of the server, and nothing else is written, as its wishes are somewhere else"""
    t = Try(); t.call(); c = t.car; a = App(c, DLL); a.there = t.a.there; same('ours', a.same(), 1); c.w32(a.there + a.at['build'], c.r32(a.there + a.at['build']) + 1); same('another one', a.same(), 0); before, c.pokes[:] = c.read(a.there, FRONT), []
    same('taken out', a.remove(), 1); same('its memory', c.read(a.there, FRONT) == before, True); same("the server's pointers", (c.r32(c.server + 0x1C) - c.lib, c.r32(c.server + 0x24) - c.lib), (0x3C8E0, 0x3F704)); same('what was written', sorted(x - c.server for x, d in c.pokes), [0x1C, 0x24]); a.there = 0x41800000; same('nothing there', a.same(), 0)
NAME = b'Stormbreaker'                                  # the words of the app, resize/install30.c
@story
def install_of_the_other_app():
    """another app with the very same code, and another name for its icon: neither takes the other one's code for its own"""
    with open(DLL, 'rb') as f: d = f.read()
    same('the name is there once', d.count(NAME), 1)
    with tempfile.NamedTemporaryFile(suffix='.dll') as f:
        f.write(d.replace(NAME, NAME[::-1])); f.flush(); t = Try(icon=1, pictures=PICTURES); c = t.car; a = App(c, f.name); a.there = t.a.there; same('not its own', a.same(), 0); a.wish(icon=1, pictures=PICTURES); same('an older one is there', a.install(), -7); same('nothing is written', c.pokes, [])
@story
def icon_wished_later():
    """our code is there from a test without the icon and the dock, and now both are wished for, and then no more: in the same memory, with the pictures that were brought at first"""
    p = plain(); t = Try(map=0, pictures=PICTURES); t.call(); t.end()
    for on, edge in ((1, 1), (0, 0), (1, 2)):
        a = App(t.car, DLL); a.wish(map=0, icon=on, dock=edge, pictures=PICTURES); a.there = t.a.there; same('again', a.install(), 1); a.gone(); t.a = a; t.call(); want = with_areas(p.info)
        for one in want['displays'][0]['viewAreas']: one.update({'viewAreaStatusBarEdge': edge} if edge else {})
        same('/info, %d' % on, t.info, with_icon(want) if on else want); t.end()
@story
def icon_loses_no_memory():
    t = Try(map=0, icon=1, pictures=PICTURES); p = t.call(); used = []
    for _ in range(6): p.info(); p.good('POST', '/command', {'type': 'requestUI'}); used.append((sum(t.car.live.values()), len(t.car.live)))
    same('memory in use', set(used[1:]), {used[1]}); t.end()
@story
def dock_offer():
    """where the dock is to be: the same in both areas, and only if it is one of the places that there are"""
    def beside(info, edge, f):
        d = f(info)
        for a in d['displays'][0]['viewAreas']: a['viewAreaStatusBarEdge'] = edge
        return d
    for edge in (1, 2): offers(lambda i: beside(i, edge, with_areas), ['viewAreas'], map=0, dock=edge); offers(lambda i: beside(i, edge, with_button), ['viewAreas'], map=0, button=1, dock=edge)
    for edge in (0, 3, 2 ** 32 - 1): offers(with_areas, ['viewAreas'], map=0, dock=edge)
    offers(with_map, ['altScreen', 'viewAreas'], resize=0, dock=1)
    for edge in (0, 1, 2): t = Try(map=0, dock=edge); t.call(); same('told', t.get('told_dock'), edge); t.end()
# ---- two fingers ----
TOUCH, SCREEN, DOWN = 0x3B22C, 'Virtual Touch Screen', 1 << 31
def fields(descriptor):
    """what a report has, in its order: (which finger, usage, bits, largest value), as the iPhone reads it. Usage None: bits that say nothing"""
    out, page, usage, size, count, top, depth, finger, i = [], 0, [], 0, 0, 0, 0, -1, 0
    while i < len(descriptor):
        t = descriptor[i]; n = (0, 1, 2, 4)[t & 3]; v = int.from_bytes(descriptor[i + 1:i + 1 + n], 'little'); i += 1 + n; k = t & 0xFC
        if k == 0x04: page = v
        elif k == 0x08: usage.append(page << 16 | v)
        elif k == 0x74: size = v
        elif k == 0x94: count = v
        elif k == 0x24: top = v
        elif k == 0x14: same('smallest value', v, 0)
        elif k == 0xA0: depth += 1; finger += usage == [0xD0022]; usage = []
        elif k == 0xC0: depth -= 1
        elif k == 0x80:
            if v & 1: out.append((finger, None, size * count, 0))
            else: same('one usage for each', len(usage), count); out += [(finger, u, size, top) for u in usage]
            usage = []
        else: raise Wrong('a part of the description that nobody knows: %02x' % t)
    same('all that is begun ends', depth, 0); return out
NUMBER, TIP, X, Y = 0xD0038, 0xD0033, 0x10030, 0x10031
TWO = [f for n in (0, 1) for f in ((n, NUMBER, 8, 1), (n, TIP, 1, 1), (n, None, 7, 0), (n, X, 16, 32767), (n, Y, 16, 32767))]
def screen_of(info): return next(h for h in info['hidDevices'] if h['name'] == SCREEN)
def with_fingers(info): d = copy.deepcopy(info); screen_of(d)['hidDescriptor'] = 'two'; return d
def without(info): d = copy.deepcopy(info); same('what a report has', fields(screen_of(d)['hidDescriptor']), TWO); screen_of(d)['hidDescriptor'] = 'two'; return d
def touch(t, down, x, y):
    """the car passes the first finger on: what the iPhone gets"""
    n = len(t.p.commands); same('dipo_ui_touch_event', t.car.L(TOUCH, t.car.client, down, x, y), 0); t.run(40); got = [c for c in t.p.commands[n:] if c[2]['type'] == 'hidSendReport']; same('one report', len(got), 1); same('of the screen', got[0][2]['uuid'], screen_of(t.info)['uuid']); return got[0][2]['hidReport']
def read(report): same('bytes', len(report), 12); return [struct.unpack_from('<2B2H', report, 6 * i) for i in (0, 1)]
at = lambda x, y: (x * 32767 // 748, y * 32767 // 856)
second = lambda x, y, down=DOWN: down | at(x, y)[1] << 15 | at(x, y)[0]
@story
def bench_touch():
    """the car without us: one finger, as its own description says"""
    t = plain_open(); same('what a report has', fields(screen_of(t.info)['hidDescriptor']), [(0, TIP, 1, 1), (0, None, 7, 0), (0, X, 16, 32767), (0, Y, 16, 32767)])
    for d, x, y in ((1, 374, 428), (1, 0, 0), (0, 748, 856)): same('a finger', touch(t, d, x, y), struct.pack('<B2H', d, *at(x, y)))
    t.end()
def plain_open(**wish): t = Try(app=bool(wish), **wish); t.call(); return t
@story
def fingers_offer():
    """the screen is described with two fingers, all else stays: alone, and with all that there is besides"""
    p = plain()
    for wish, want in ((dict(resize=0, map=0), lambda i: i), (dict(map=0), with_areas), (dict(), lambda i: with_map(with_areas(i)))):
        t = Try(fingers=1, **wish); t.call(); same('/info', without(t.info), with_fingers(want(p.info))); same('/info once more', t.p.info(), t.info); same('told, error', t.get('fingers', 'error'), (2, 0)); t.end()
@story
def fingers_one():
    """a single finger is what it was, in the new form"""
    t = plain_open(map=0, fingers=1)
    for d, x, y in ((1, 374, 428), (1, 0, 0), (1, 748, 856), (0, 748, 856)): same('a finger', read(touch(t, d, x, y)), [(0, d, *at(x, y)), (1, 0, 0, 0)])
    same('none with two', t.get('second_reports'), 0); t.end()
@story
def fingers_two():
    """a pinch: the second finger comes, moves and goes. It is reported up where it was last, not in a corner"""
    t = plain_open(map=0, fingers=1); a = t.a; same('the first one', read(touch(t, 1, 300, 400))[1], (1, 0, 0, 0))
    a.put('second', second(400, 500)); same('both', read(touch(t, 1, 300, 400)), [(0, 1, *at(300, 400)), (1, 1, *at(400, 500))]); a.put('second', second(748, 856)); same('both move', read(touch(t, 1, 200, 300)), [(0, 1, *at(200, 300)), (1, 1, 32767, 32767)])
    a.put('second', second(10, 20, 0)); same('the second one is up', read(touch(t, 1, 200, 300)), [(0, 1, *at(200, 300)), (1, 0, 32767, 32767)]); a.put('second', second(100, 100)); same('and down again', read(touch(t, 1, 200, 300))[1], (1, 1, *at(100, 100)))
    same('the first one goes: both are up', read(touch(t, 0, 210, 310)), [(0, 0, *at(210, 310)), (1, 0, *at(100, 100))]); same('with two', t.get('second_reports'), 3); t.end()
@story
def fingers_not_for_ever():
    """the app has ended with the second finger down, or is late: the next touch is one finger"""
    t = plain_open(map=0, fingers=1); touch(t, 1, 300, 400); t.a.put('second', second(400, 500)); touch(t, 1, 300, 400); touch(t, 0, 300, 400); t.a.put('second', second(400, 500))
    same('a new touch', read(touch(t, 1, 10, 10)), [(0, 1, *at(10, 10)), (1, 0, *at(400, 500))]); same('and it stays so', read(touch(t, 1, 11, 11))[1][1], 0); touch(t, 0, 11, 11); t.end()
@story
def fingers_not_wished():
    """without the wish all is the car's: the description, the report and the pointer; and a wish that comes later counts from the next connection"""
    p = plain(); t = plain_open(map=0); device = lambda: t.car.r32(t.car.r32(t.car.client + 0x28) + 0x14) - t.car.lib; same('/info', t.info, with_areas(p.info)); t.a.put('second', second(1, 1)); same('a finger', touch(t, 1, 374, 428), struct.pack('<B2H', 1, *at(374, 428))); same('the pointer', device(), 0x1910)
    t.a.put('fingers_on', 1); same('/info now', t.p.info(), t.info); same('a finger now', len(touch(t, 0, 374, 428)), 5); t.end(); t.call(); same('/info after', without(t.info), with_fingers(with_areas(p.info))); same('a finger after', len(touch(t, 1, 1, 1)), 12)
    t.a.put('fingers_on', 0); same('taken back: this iPhone goes on with two', len(touch(t, 0, 1, 1)), 12); t.end(); t.call(); same('and the next one has the car\'s own', t.info, with_areas(p.info)); same('a finger', len(touch(t, 1, 1, 1)), 5); same('the pointer', device(), 0x1910); t.end()
@story
def fingers_again():
    """an app that comes back finds its code, and its wish gets there; one that has ended leaves the car's own to the next iPhone, and the one that is there goes on"""
    p = plain(); t = Try(map=0); t.call(); t.end(); a = App(t.car, DLL); a.wish(map=0, fingers=1); a.there = t.a.there; same('again', a.install(), 1); t.a = a; t.call(); same('/info', without(t.info), with_fingers(with_areas(p.info)))
    same('it ends', a.remove(), 1); a.gone(); same('a finger', read(touch(t, 1, 5, 5)), [(0, 1, *at(5, 5)), (1, 0, 0, 0)]); touch(t, 0, 5, 5); t.end(); t.call(); same('/info of the next one', t.info, p.info); same('its finger', len(touch(t, 1, 5, 5)), 5); t.end()
@story
def fingers_without_a_screen():
    """the library has no touch screen, or another one has its pointer: the iPhone is told nothing new, and that is noted"""
    p = plain(); t = Try(map=0, fingers=1); c = t.car; other = c.stub('dipo_told')
    c.tap(c.lib + 0x100014A0 - 0x10000000, lambda b: c.w32(c.r32(c.client + 0x28) + 0x14, other)); t.call(); same('/info', t.info, with_areas(p.info)); same('noted', t.get('fingers', 'error'), (3, 16)); same('left as it is', c.r32(c.r32(c.client + 0x28) + 0x14), other)
@story
def fingers_short_of_memory():
    """a second /info for which there is too little memory: whether the iPhone hears of one finger then or of two, what a finger sends has that form"""
    seen, n = set(), 1
    while True:
        t = plain_open(resize=0, map=0, fingers=1); c = t.car; count, inside = [0], [None]
        def give(b):
            if inside[0] and b.now['name'] == inside[0]: count[0] += 1; return count[0] == n
        c.tap(t.a.there + t.a.hook('inside_info'), lambda b: inside.__setitem__(0, b.now['name'])); t.a.leaves('inside_info', lambda: inside.__setitem__(0, None))
        c.short = give; info = t.p.info(); c.short = None; seen.add((len(screen_of(info)['hidDescriptor']), len(touch(t, 1, 5, 5)))); t.end()
        if count[0] < n: break
        n += 1
    same('requests tried', n > 1, True); same('the forms fit each other, and both were there', seen, {(119, 12), (62, 5)})
@story
def fingers_lose_no_memory():
    t = plain_open(map=0, fingers=1); used = []
    for _ in range(6):
        t.p.info(); touch(t, 1, 5, 5); t.a.put('second', second(9, 9)); touch(t, 1, 6, 6); touch(t, 0, 6, 6); used.append((sum(t.car.live.values()), len(t.car.live)))
    same('memory in use', set(used[1:]), {used[1]}); t.end()
@story
def install_bad_wishes():
    for small in ((0, 0, 749, 428), (0, 0, 748, 857), (1, 0, 748, 428), (0, 429, 748, 428), (0, 0, 0, 428), (0, 0, 748, 0), (748, 0, 1, 1), (0, 0, 2 ** 32 - 1, 1), (2, 0, 2 ** 32 - 2, 1)): refused(-6, small=small)
    refused(-6, inner=(0, 0, 640, 385)); refused(-6, inner=(1, 0, 640, 384)); refused(-6, inner=(0, 0, 0, 384)); refused(-6, safe=(96, 40, 448, 352)); refused(-6, size=(0, 0, 115, 69)); refused(-6, fps=0); refused(-6, size=(640, 384, 0, 69))
    for wish in (dict(resize=0, small=(0, 0, 0, 0)), dict(map=0, fps=0)): Try(serve=False, **wish)

USUAL = bench.SLICE, bench.LIMIT
def run(name):
    start = time.time(); bench.SLICE, bench.LIMIT = USUAL      # a story may change them, and the next one runs in the same process
    try: STORIES[name](); return name, None, time.time() - start
    except Wrong as e: return name, str(e), 0
    except BenchError as e: return name, 'it stops: %s\n%s' % (e, ''.join(traceback.format_exc().splitlines(True)[-14:-2])), 0
    except Exception: return name, traceback.format_exc(), 0
def main(names):
    with ProcessPoolExecutor() as pool: got = list(pool.map(run, names))
    bad = [(n, e) for n, e, _ in got if e]
    for n, e, s in got: print('%-34s %s' % (n, 'WRONG\n   ' + e if e else 'as it must be   %.1f s' % s))
    print('%d of %d stories are as they must be' % (len(got) - len(bad), len(got)))
    return bad
def first():                                            # for mutate.py: until something is wrong, the long stories last
    with ProcessPoolExecutor(2) as pool:
        for done in as_completed([pool.submit(run, n) for n in sorted(STORIES, key=lambda n: n.startswith('memory') or 'after' in n or 'round' in n)]):
            n, e, _ = done.result()
            if e: print(n, 'WRONG', e); pool.shutdown(cancel_futures=True); return 1
    print('all as they must be'); return 0
if __name__ == '__main__':
    args = sys.argv[1:]
    if args == ['--first']: sys.exit(first())
    sys.exit(bool(main(args or list(STORIES))))
