"""resize_stories.py - the resize test (view/resize.c) in the real app, with the car's own DipoClient.dll and a stand-in iPhone. test_unit.py runs these stories; it is not a program of its own.

The app runs in test_unit.py's processor. The library runs in another one, that of tests/desk, as DiPO.exe is another program: the app only gets there through Read- and WriteProcessMemory
and the three functions it asks DiPO.exe's memory with. DiPO.exe itself, its menu and its player are test_unit.py's stand-ins as in all other stories; the picture's bytes come from there, too.
What is shown: the app and the library do together what they should. Not shown: what a real iPhone says to it, and how Windows CE does what is asked of it here."""
sys.path.insert(0, os.path.join(ROOT, "tests", "desk"))
import car as desk, windows as desk_windows  # noqa: E402, E401
from bench import BenchError  # noqa: E402
from test_desk import Stream  # noqa: E402

OFF, WAITS, READY, SWITCHING, SMALL, NO, MUTE, OVER = range(8)
ENDED, OLD, NO_PICTURE, NO_ACCESS, NO_ROOM, SOMEONE_ELSE, OTHER_CAR = range(-7, 0)
FROZEN = -13
SMALL_AREA, PHONE_COMES_MS, LOOK_MS = (0, 0, 748, 480), 300, 10         # an iPhone needs more than a second after the server is there
OWN_INFO, OWN_SESSION, CLIENT_AT = 0x3C8E0, 0x3F704, 0x5A0D4
box_of = lambda x, y, w, h: dict(originXPixels=x, originYPixels=y, widthPixels=w, heightPixels=h)
AREAS = [dict(box_of(*a), safeArea=dict(box_of(*a), drawUIOutsideSafeArea=True)) for a in ((0, 0, 748, 856), SMALL_AREA)]


class Lib(desk.Car):
    """the car's library, and what DiPO.exe has it do when an iPhone comes and goes"""
    quiet, phone, info, server, runs, rooms, flushed = True, None, None, 0, False, [], []
    def start(s): s.quiet or super().start()
    def pointers(s): return tuple(s.r32(s.server + at) - s.lib for at in (0x1C, 0x24))
    def has(s, a, n):
        try: s.read(a, n); return a >= 0x300000
        except UcError: return False


lib = Lib(*Car.UNIT[:2], fps=60)
lib.w32(lib.cfg + 0x60, *Car.UNIT); lib.w32(lib.client + 0x5C, 0); lib.quiet = False
state = lambda: props.get("resizing")
last_command = lambda: lib.phone.commands[-1] if lib.phone.commands else None


class Phone:
    """how the iPhone is in this story"""
    says, answers, stays, told, comes_ms = 0, True, True, [], PHONE_COMES_MS


def command(area):               # without a transition
    main = Phone.told[-1]["displays"][0]["uuid"]
    return ("POST /command RTSP/1.0", "application/x-apple-binary-plist", {"type": "updateViewArea", "params": {"uuid": main, "viewAreaIndex": area, "animationDurationMillis": 0, "adjacentViewAreas": [1 - area]}})




class Freeze:
    """What the iPhone and the car's library did after a change of the size in the car on 28 December 2026: new settings without a whole picture, and when one is asked for, the same settings again and the whole picture.
    The library here is the car's own, and what it passes on decides whether pictures come (Car.held). on: how many changes go like that; deaf: how many times a whole picture is asked for in vain;
    silent: the iPhone itself sends nothing, so the library does not wait; again: how many whole pictures have other new settings behind them, right away or gap ms later; beats: a silent iPhone sends its other kind of record once a second;
    dead: when the stream is begun anew, nothing comes in it; moves: new settings once more so many ms after the first, as when the iPhone moves CarPlay from one size to the other in steps"""
    ANSWERS_MS = 60
    on, deaf, silent, stream, seen, asked, clock, due, again, gap, hold, beats, dead, moves = 0, 0, False, None, 0, [], 0, [], 0, 0, False, False, False, 0


def feeds(*what):
    """S: new settings; K: a whole picture; n: one that needs the one before; 2: a record of kind 2, without anything in it"""
    avcc = bytes.fromhex("0164001fffe100042764001f01000428ee3cb0"); out = b""
    for x in what:
        if x == "2": out += struct.pack("<IB", 0, 2).ljust(8, b"\0") + struct.pack("<Q", int(now)).ljust(120, b"\0")
        elif x == "S": r = bytearray(struct.pack("<IB", len(avcc), 1).ljust(128, b"\0") + avcc); r[16:24] = struct.pack("<2f", 748, 856); out += bytes(r)
        else: Freeze.clock += 1; d = struct.pack(">I", 40) + bytes([0x25 if x == "K" else 0x21]) + bytes(39); out += struct.pack("<IBxxxQ", len(d), 0, Freeze.clock).ljust(128, b"\0") + Freeze.stream.crypt(d)
    desk_windows.arrive(lib, lib.phone.picture, out)


def settings_anew():
    Car.held = True; feeds("S"); Freeze.due.append((now + LOOK_MS, lambda: feeds("n")))


def whole_comes():
    n = len(lib.pictures); feeds("S", "K", "n"); lib.let_run(5); assert len(lib.pictures) == n + 2, "the library does not pass the whole picture on"
    if Car.held: Car.held, Car.anew = False, True
    if Freeze.again > 0:
        Freeze.again -= 1
        if Freeze.gap: Freeze.due.append((now + Freeze.gap, settings_anew))
        else: settings_anew(); lib.let_run(5); Car.held, Freeze.hold = False, True      # before the app can look. The whole picture is still on its way to the app


def freezes():
    """after each look of the library: the iPhone's side of it"""
    p = lib.phone; new, Freeze.seen = [c[2] for c in p.commands[Freeze.seen:]], len(p.commands)
    for c in new:
        assert c["type"] != "updateViewArea" or Freeze.silent or not Car.held, "another size is asked for while the library waits: it would give the same memory back twice"
        if c["type"] == "updateViewArea" and Freeze.on > 0:
            Freeze.on -= 1; assert c["params"]["animationDurationMillis"] == 0, "the change takes time"
            if Freeze.silent: Car.held = True; continue
            settings_anew()
            if Freeze.moves: Freeze.due.append((now + Freeze.moves, settings_anew))
        elif c["type"] == "forceKeyFrame":
            Freeze.asked.append((now, "params" in c))
            if Freeze.deaf > 0: Freeze.deaf -= 1
            else: Freeze.due.append((now + Freeze.ANSWERS_MS, whole_comes))
    if Freeze.hold and not Car.anew: Car.held, Freeze.hold = True, False
    for one in [x for x in Freeze.due if x[0] <= now]: Freeze.due.remove(one); one[1]()
    if not Freeze.silent and now % 100 < LOOK_MS: feeds("n")
    if Freeze.beats and now % 1000 < LOOK_MS: feeds("2")


def whole_ones():
    """in the car each change of the size brings a whole picture (28 December 2026); and one comes when it is asked for"""
    p = lib.phone
    if p is not Whole.phone: Whole.phone, Whole.seen = p, 0
    for c in p.commands[Whole.seen:]:
        if c[2]["type"] == "forceKeyFrame": Whole.asked += 1
        if c[2]["type"] == "forceKeyFrame" or (Whole.by_itself and c[2]["type"] == "updateViewArea"): soon_done.append((now + 60, lambda: setattr(Car, "anew", True)))
    Whole.seen = len(p.commands)


class Whole: phone, seen, asked, by_itself = None, 0, 0, True


def runs():
    lib.let_run(LOOK_MS)
    if Freeze.stream and lib.phone and Car.stream: freezes()
    elif lib.phone and Car.stream: whole_ones()
    soon_done.append((now + LOOK_MS, runs))


def connect():
    """the cable goes in: the car makes a server, and the iPhone finds it. The page wants CarPlay by itself, as main.qml does"""
    press(2, 2)
    lib.start(); lib.serve(); lib.w32(lib.client + 0x5C, 2); Car.put(Car.SESSION, 2); lib.runs = True
    soon_done.append((now + Phone.comes_ms, comes))


def comes():
    if not lib.runs: return
    p = lib.phone = desk.iPhone(lib); p.says, p.answers = Phone.says, Phone.answers
    Phone.told.append(p.info()); p.hello(); Phone.told[-1] = p.info(); Car.size = tuple(Phone.told[-1]["displays"][0][k] for k in ("widthPixels", "heightPixels"))
    if not Phone.stays: desk_windows.hangs_up(lib, p.line); lib.phone = None; lib.let_run(100); soon_done.append((now + 2000, comes)); return
    p.record(); Car.never = True; Car.put(Car.SCREEN + 8, 1, 500, 1000, 500, 0); Car.put(Car.SESSION, 4)


def unplug():
    if lib.phone: desk_windows.hangs_up(lib, lib.phone.line); lib.let_run(400)
    lib.phone, lib.runs = None, False; lib.end_server(); lib.w32(lib.client + 0x5C, 0)
    for at in list(lib.taps): lib.untap(at)
    Car.put(Car.SESSION, 1); Car.put(Car.SCREEN + 0x1C, 0); Car.stop()


takes, stops = Car.phone_takes, Car.stop


def phone_takes():
    before = Car.stream; takes()
    if not Car.stream or before: return
    number = len(Phone.told) << 32 | 77; p = lib.phone; port = p.streams((110, number))["streams"][0]["dataPort"]; p.picture = p.send(port); Car.held = False
    if Freeze.dead: Freeze.stream, Car.held = None, True
    elif Freeze.on or Freeze.stream: Freeze.stream, Freeze.seen, Freeze.due = Stream(number), len(p.commands), []; feeds("S", "K")


def car_stops():
    if Car.stream and lib.phone: lib.phone.teardown(streams=[{"type": 110}])
    stops()


def read_there():
    a, n = arg(1), arg(3); assert files[arg(0)] == "DiPO.exe"
    if not Car.lives: return 0
    if Car.LOW <= a and a + n <= Car.HIGH: data = bytes(Car.mem[a:a + n])
    elif lib.has(a, n) and not (denied and denied(a, n)): data = lib.read(a, n)
    else: return 0
    uc.mem_write(arg(2), data); w32(arg(4), n); return 1


def write_there():
    a, n = arg(1), arg(3); data = bytes(uc.mem_read(arg(2), n)); assert files[arg(0)] == "DiPO.exe"
    assert not (lib.lib <= a < lib.lib + 0x59000), "it writes into the library: %x" % a
    if not Car.lives: return 0
    if Car.LOW <= a and a + n <= Car.HIGH: assert a >= 0xB8000, "it writes into the code: %x" % a; Car.mem[a:a + n] = data
    elif lib.has(a, n): lib.write(a, data)
    else: return 0
    Car.written.append((a, n)); w32(arg(4), n); return 1


def room_there():
    assert files[arg(0)] == "DiPO.exe" and not arg(1) and (arg(3), arg(4)) == (0x3000, 0x40)
    if Rooms.none: return 0
    a, n = 0x41000000 + 0x200000 * len(Rooms.all), arg(2); lib.uc.mem_map(a, n + 4095 & ~4095); Rooms.all[a] = n
    if Rooms.used: lib.w32(a + n - 8, 1)
    return a


def free_there(): assert files[arg(0)] == "DiPO.exe" and (arg(2), arg(3)) == (0, 0x8000); a = arg(1); lib.uc.mem_unmap(a, Rooms.all[a] + 4095 & ~4095); Rooms.freed.append(a); return 1
def flush_there(): assert files[arg(0)] == "DiPO.exe"; Rooms.flushed.append((arg(1), arg(2))); return not Rooms.no_flush


class Rooms: all, freed, flushed, none, used, no_flush = {}, [], [], False, False, False


denied = None
functions = {"VirtualAllocEx": room_there, "VirtualFreeEx": free_there, "FlushInstructionCache": flush_there}
more.update({"ReadProcessMemory": read_there, "WriteProcessMemory": write_there, **functions})
Car.connect, Car.unplug, Car.phone_takes, Car.stop = connect, unplug, phone_takes, car_stops
ours = lambda: next((a for a in Rooms.all if a not in Rooms.freed), 0)
own = lambda: lib.pointers() == (OWN_INFO, OWN_SESSION)
size_there = lambda: tuple(lib.r32(lib.cfg + 0x60 + 4 * i) for i in range(2))


def begins(before=lambda: None):
    Decoder.none, Car.every = True, 16                                                # as in the car: a 3.0 has no OpenMAX, and shows the pictures on the video plane
    def there():
        Car.put(Car.GLOBALS, lib.client); Car.put(0xB810C, lib.lib + 0x3B644); Car.put(Car.KEY, lib.lib + 0x3B480); lib.server = 0; before()
    start(before=there); soon_done.append((now, runs)); place(4); advance(600)


def tap(on=1): press(6, on); advance(300)
def on_screen(): return until(lambda: props["live"] == 2, 9000)
def around():
    """at the end of each story: the library's code is untouched, and nothing was freed that is in use"""
    check("the library's own code is as it was", lib.read(lib.lib + 0x1000, 0x42670) == lib.text)


def ready(**phone):
    """the test is on, an iPhone is connected, and its picture is there"""
    for k, v in phone.items(): setattr(Phone, k, v)
    begins(); tap(); check("the button: on, and it waits for the iPhone", state() == WAITS, props)
    connect(); check("the picture comes", on_screen(), props); advance(300)
    check("the iPhone knows both areas", state() == READY and Phone.told[-1]["displays"][0]["viewAreas"] == AREAS, (state(), Phone.told[-1]))


by_hand = lambda: press(7, 0)                                                      # the test's own steps end with the first size by hand: the stories that need another order


def small():
    press(7, 1); check("the small area is on", until(lambda: state() == SMALL, 2000) and last_command() == command(1), (state(), last_command()))


def quits():
    """the app is closed"""
    timers.clear(); threads.append(gui); gui.wake, gui.then = now, lambda: 0; advance(16000)
    check("the app has ended, and the unit has its own size again", "exit 0" in the_log() and size_there() == Car.UNIT[:2], (size_there(), the_log()[-300:]))


def resize():
    ready(); main = Phone.told[-1]["displays"][0]
    check("all that is said about them", (main["initialViewArea"], main["adjacentViewAreas"], main["viewAreaTransitionControl"], Phone.told[-1]["extendedFeatures"], (main["widthPixels"], main["heightPixels"])) == (0, [1], True, ["viewAreas"], (748, 856)), Phone.told[-1])
    check("nothing is said to the iPhone unasked", not lib.phone.commands, lib.phone.commands)
    n = len(Car.sent); small(); took = re.findall(r"the iPhone has answered, (\d+) ms", the_log()); check("the log says how long that took", took and int(took[-1]) < 300, took)
    check("the picture goes on meanwhile, whole", until(lambda: len(Car.sent) > n + 60, 6000) and props["live"] == 2 and props["pictureHeight"] == 856, props)
    press(7, 0); check("and all of it again", until(lambda: state() == READY, 2000) and last_command() == command(0) and len(lib.phone.commands) == 2, (state(), lib.phone.commands))
    small()
    press(7, 0); advance(500); unplug(); advance(1500); check("unplugged: it waits for the next one", state() == WAITS, state())
    connect(); check("which is told as well, by the same code", on_screen() and until(lambda: state() == READY, 1000) and Phone.told[-1]["displays"][0]["viewAreas"] == AREAS and len(Rooms.all) == 1, (props, Rooms.all))
    small(); quits(); check("closed while it is small: the iPhone is told the full area", last_command() == command(0), last_command())
    check("the library's pointers are its own", own(), lib.pointers()); around()


def steps_seen(): return [c[2]["params"]["viewAreaIndex"] for c in lib.phone.commands]


def resizesteps():
    """nobody touches anything: small, full, small, full, ten seconds each, and the page asks"""
    ready(); advance(4000); check("for five seconds nothing is asked of the iPhone", state() == READY and not lib.phone.commands, lib.phone.commands); check("then the small size", until(lambda: state() == SMALL, 2500) and steps_seen() == [1], (state(), steps_seen()))
    advance(9000); check("it stays for ten seconds", state() == SMALL); check("full again", until(lambda: state() == READY, 2000) and steps_seen() == [1, 0], steps_seen()); check("small once more", until(lambda: state() == SMALL, 11500) and steps_seen() == [1, 0, 1], steps_seen()); check("and full", until(lambda: state() == READY, 11500) and steps_seen() == [1, 0, 1, 0], steps_seen())
    check("after that the page asks", until(lambda: state() == OVER, 11500) and until(own, 1500), (state(), lib.pointers())); check("the picture has not gone for a moment", props["live"] == 2 and the_log().count("a new stream") <= 1, props)
    check("each step is in the log, with the size of the picture", re.findall(r"step (\d) of 4; CarPlay's picture is (\d+ x \d+)", the_log()) == [(str(i), "748 x 856") for i in (1, 2, 3, 4)], re.findall("step .*", the_log()))
    press(8, 1); press(2, 0); advance(500); check("so is the answer", "the owner HAS SEEN CarPlay become small and large again" in the_log()); advance(3000); check("and it is over", len(steps_seen()) == 4 and state() == OVER, (state(), steps_seen()))
    tap(1); check("it can be done again: this iPhone still knows both", state() in (WAITS, READY), state()); quits(); around()


def resizestepsmute():
    """an iPhone that does not answer is told all steps all the same: what it does then is what one wants to see"""
    ready(answers=False); check("told", until(lambda: state() == SWITCHING, 7000)); check("no answer", until(lambda: state() == MUTE, 6000), state()); check("it goes on to the end", until(lambda: state() == OVER, 90000), state()); check("and all is the car's own", until(own, 4000), lib.pointers()); quits(); around()


def resizestepsno():
    ready(says=-6705); check("the iPhone says no", until(lambda: state() == NO, 7000), state()); check("it is asked again at the third step, and then it is over", until(lambda: state() == OVER, 60000) and steps_seen() == [1, 1], (state(), steps_seen())); quits(); around()


def told():
    """what the iPhone was told, in order: F and S for the areas, K for a whole picture"""
    return "".join("K" if c[2]["type"] == "forceKeyFrame" else "FS"[c[2]["params"]["viewAreaIndex"]] for c in lib.phone.commands)
times = lambda: [c[2]["params"]["animationDurationMillis"] for c in lib.phone.commands if c[2]["type"] == "updateViewArea"]
def freeze_ready(**how):
    for k, v in how.items(): setattr(Freeze, k, v)
    ready()


def resizefreeze():
    """as in the car with a transition: the library asks for a whole picture once, and then no more. The app does, and after a moment the picture goes on"""
    freeze_ready(on=4, moves=300); check("small", until(lambda: "S" in told(), 7000), told()); at = now; check("the library asks the first time, the app the second", until(lambda: told() == "SKK", 700), told()); check("the picture stands for moments only", until(lambda: not Car.held, 200), now - at)
    n = len(Car.sent); advance(2000); check("and goes on", len(Car.sent) > n + 20 and props["live"] == 2 and told() == "SKK", (len(Car.sent) - n, told()))
    check("all four steps", until(lambda: state() == OVER, 50000) and told() == "SKKFKKSKKFKK", (state(), told())); check("none of them with a transition", times() == [0, 0, 0, 0], times())
    check("the first way of asking is the library's own", not any(named for _, named in Freeze.asked), Freeze.asked); check("the log has it", the_log().count("pictures come again") == 7 and the_log().count("the library waits for a whole picture:") == 7 and the_log().count("the end of this step") == 4, the_log().count("pictures come again")); quits(); around()


def resizefreezecar():
    """as in the car without a transition: one request is enough, and the picture is back in a third of a second"""
    freeze_ready(on=4); stood = []
    for area in "SFSF":
        n = len(told()); check("told: " + area, until(lambda: len(told()) > n and told()[n] == area, 12000), told()); at = now; until(lambda: Car.held, 300); check("the picture is back", until(lambda: not Car.held, 400), now - at); stood.append(now - at)
    check("soon each time", max(stood) < 350, stood); advance(2000); check("each time one request was enough", told() == "SKFKSKFK" and props["live"] == 2, told()); check("and nothing is damaged", props["damaged"] == 0 and "these are no settings" not in the_log(), props)
    check("it goes on to its end", until(lambda: state() == OVER, 15000), state()); quits(); around()


def resizefreezedamaged():
    """the library's memory with the settings that wait is somebody else's by now (in the car, 28 December 2026, once): the page has to say so"""
    global settings_anew
    good = settings_anew
    def settings_anew(): good(); lib.let_run(5); lib.write(kept(), b"\x40\x12\xab\x7f" * 4)
    expected_errors.add(STORY); freeze_ready(on=1); check("told", until(lambda: "S" in told(), 7000)); check("the page knows", until(lambda: props["damaged"] == 1, 1500), props); check("the log has why, once", the_log().count("these are no settings") == 1, the_log().count("these are no settings"))
    settings_anew = good; check("the test goes on to its end", until(lambda: state() == OVER, 50000), state()); check("and it stays known", props["damaged"] == 1); quits()


def resizefreezeagain():
    """an iPhone that does not hear the library's request, nor the app's first two: once a second, both ways in turn"""
    freeze_ready(on=1, deaf=3); until(lambda: "S" in told(), 7000); check("the app's third one brings it", until(lambda: not Car.held, 4000) and told() == "SKKKK", told()); check("in both ways", [named for _, named in Freeze.asked[1:]] == [False, True, False], Freeze.asked)
    gaps = [b[0] - a[0] for a, b in zip(Freeze.asked[1:], Freeze.asked[2:])]; check("a second apart", all(900 <= g <= 1300 for g in gaps), gaps); check("and the steps go on to their end", until(lambda: state() == OVER, 50000) and told() == "SKKKKFSF", (state(), told())); quits(); around()


SETS = "000000042764001f0000000428ee3cb0"
def kept(): return lib.r32(lib.r32(lib.lib + 0x5A0D4) + 0x60)      # the library's second pointer to its settings
def resizefreezeboth():
    """both descriptions of one change come before any whole picture. The library would give the memory of the second one's settings back at once, and the decoder would get other bytes as its settings"""
    freeze_ready(on=1, deaf=2, moves=300); until(lambda: "S" in told(), 7000); check("(the library waits)", until(lambda: Car.held, 300)); advance(LOOK_MS); check("its second pointer is taken out", kept() == 0, hex(kept())); n = len(lib.pictures)
    check("the app's second request brings the picture", until(lambda: not Car.held, 3000) and told() == "SKKK", told()); check("with the settings as the iPhone has sent them", lib.pictures[n][:16].hex() == SETS, lib.pictures[n][:16].hex())
    advance(100); check("the pointer is there again, and what it leads to", lib.live.get(kept()) and lib.read(kept(), 16).hex() == SETS, hex(kept())); log = the_log()
    check("the log has both descriptions", log.count("A DESCRIPTION, 19 bytes, 1; the picture 748 x 856") >= 2 and "settings wait in the library, 16 bytes, the same as before" in log, log.count("A DESCRIPTION")); check("and the steps go on to their end", until(lambda: state() == OVER, 50000), (state(), told())); quits(); around()


def resizefreezeanew():
    """another description comes right behind the whole picture that was asked for: it is asked again at once, not after a second"""
    freeze_ready(on=1, again=2); until(lambda: "S" in told(), 7000); at = now; check("and that is over soon", until(lambda: told() == "SKKK", 900) and until(lambda: not Car.held, 200), (told(), now - at)); advance(3000); check("without more", told() == "SKKK", told())
    check("always as the library does it", not any(named for _, named in Freeze.asked), Freeze.asked); check("and the steps go on to their end", until(lambda: state() == OVER, 50000), (state(), told())); quits(); around()


def resizefreezeeach():
    """each whole picture has another description right behind it: that has an end too"""
    expected_errors.add(STORY); freeze_ready(on=1, again=99); until(lambda: "S" in told(), 7000); check("the stream is begun anew", until(lambda: "its stream is let go" in the_log(), 5000), told()); check("after eight requests by the app", told().count("K") in (8, 9), told()); Freeze.again = 0
    check("the picture is there again", until(lambda: state() == FROZEN, 12000) and props["live"] == 2, (state(), props["live"])); quits(); around()


def resizefreezeeachlater():
    """the same with a moment between them, in which pictures come"""
    expected_errors.add(STORY); freeze_ready(on=1, again=99, gap=200); until(lambda: "S" in told(), 7000); check("the stream is begun anew", until(lambda: "its stream is let go" in the_log(), 9000), told()); check("after eight requests by the app", told().count("K") in (8, 9), told()); quits(); around()


ALL_ASKED = "S" + "K" * 9
def resizefreezeforever():
    """no whole picture comes at all: one request by the library, eight by the app. Then the stream is begun anew, as a tap on the button did in the car. No other size is asked for while the library waits"""
    expected_errors.add(STORY); freeze_ready(on=1, deaf=99); until(lambda: "S" in told(), 7000); check("eight requests, no other size", until(lambda: "its stream is let go" in the_log(), 12000) and told() == ALL_ASKED, told())
    check("CarPlay is let go", until(lambda: not Car.stream, 1000)); check("the page says to wait", until(lambda: state() == 3, 100), state()); check("it comes again by itself", on_screen(), props); check("the full area counts, at once", told()[len(ALL_ASKED):][:1] == "F" and times()[-1] == 0, (told(), times()))
    check("the test is over, and the page has its words", until(lambda: state() == FROZEN, 5000), state()); check("with the picture there", props["live"] == 2 and not Car.held, props); check("the pointers are the library's own", until(own, 4000), lib.pointers()); n = told(); advance(3000); check("nothing more is said to the iPhone", told() == n, told()); quits(); around()


def resizefreezestuckcamera():
    """the camera comes just when the stream is to begin anew: it begins anew with the picture after that, and not once more"""
    expected_errors.add(STORY); freeze_ready(on=1, deaf=99); until(lambda: "S" in told(), 7000); until(lambda: state() == 3 and told() == ALL_ASKED and now - Freeze.asked[-1][0] > 900, 12000); Car.menu(0); until(lambda: props["live"] != 2, 3000); advance(25000); check("the test waits for the end of that", state() == 3, state()); Car.menu(Car.OTHER)
    check("the picture is there again", on_screen(), props); check("the test is over", until(lambda: state() == FROZEN, 9000), (state(), told())); check("the stream has begun anew once, not twice", the_log().count("once more: it stands still") <= 1 and props["live"] == 2, the_log().count("once more:")); quits(); around()


def resizefreezestuckcovered():
    """something has the display just then, and only the display says so: the stream begins anew after that, however long it takes"""
    expected_errors.add(STORY); freeze_ready(on=1, deaf=99); until(lambda: "S" in told(), 7000); advance(6000); Graph.set(Graph.COVERED, 1); advance(25000); check("the test waits for the end of that", state() == 3 and told().startswith(ALL_ASKED), (state(), told())); Graph.set(Graph.COVERED, 0)
    until(lambda: props["live"] != 2, 3000); check("the picture is there again", on_screen(), props); check("the test is over", until(lambda: state() == FROZEN, 9000), (state(), told())); quits(); around()


def resizefreezelost():
    """others come while settings wait, and right then the iPhone is unplugged, all between two looks: the first ones are gone, and nothing may lead to them any more. Where the session was there is other memory by now, all zeros"""
    freeze_ready(on=1, deaf=99); until(lambda: "S" in told(), 7000); advance(1500); check("(one pointer is out)", Car.held and kept() == 0, hex(kept())); second = lib.r32(lib.lib + 0x5A0D4) + 0x60; n = len(Car.written)
    for _ in range(400): len(Car.written) > n or advance(4)
    check("(right after a look: the next request)", len(Car.written) > n); n = len(Car.written); session = next(a for a, size in lib.live.items() if size > 0x1334 and lib.r32(a + 0x1334) in lib.live and lib.r32(lib.r32(a + 0x1334) + 0x100) in lib.live); size = lib.live[session]
    feeds("S"); lib.let_run(5); check("(others are there)", kept() != 0); unplug(); check("(the session is gone)", session not in lib.live); lib.write(session, bytes(size)); check("(the library has tidied up)", lib.r32(second) == 0, hex(lib.r32(second))); advance(3000); check("nothing is put back", not [a for a, _ in Car.written[n:] if a == second] and lib.r32(second) == 0, hex(lib.r32(second)))
    Freeze.on, Freeze.deaf, Freeze.stream, Freeze.due = 0, 0, None, []; connect(); check("the next connection is as ever", on_screen(), props); quits(); around()


def resizefreezepulled():
    """the iPhone is unplugged while its stream begins anew: with the next connection the steps begin from the start, and the page does not say that a picture came back"""
    expected_errors.add(STORY); freeze_ready(on=1, deaf=99); until(lambda: "S" in told(), 7000); check("the stream is begun anew", until(lambda: "its stream is let go" in the_log(), 12000), told()); until(lambda: not Car.stream, 2000); unplug(); advance(25000); check("it waits for the iPhone", state() == 1, state())
    Freeze.on, Freeze.deaf, Freeze.stream, Freeze.due = 0, 0, None, []; connect(); check("the picture is there", on_screen(), props); check("all four steps", until(lambda: state() == OVER, 60000) and steps_seen() == [1, 0, 1, 0], (state(), steps_seen())); quits(); around()


def resizefreezehome():
    """the home screen comes while the stream begins anew, for longer than the picture may take"""
    expected_errors.add(STORY); freeze_ready(on=1, deaf=99); until(lambda: "S" in told(), 7000); check("the stream is begun anew", until(lambda: "its stream is let go" in the_log(), 12000), told()); place(3); advance(25000); check("the test goes on", state() == 3, state())
    place(4); check("the picture is there", on_screen(), props); check("then it is over", until(lambda: state() == FROZEN, 6000), state()); quits(); around()


def resizefreezeback():
    """the same, and soon after its beginning the new stream has two descriptions without a whole picture as well"""
    expected_errors.add(STORY); freeze_ready(on=1, deaf=99); until(lambda: "S" in told(), 7000); check("the stream is begun anew", until(lambda: "its stream is let go" in the_log(), 12000) and told() == ALL_ASKED, told())
    until(lambda: props["live"] != 2, 3000); check("the picture is there again", on_screen(), props); Freeze.deaf = 0; Freeze.due += [(now + 1500, settings_anew), (now + 2700, settings_anew)]
    check("the test is over", until(lambda: state() == FROZEN, 12000), (state(), told())); check("only when the picture goes on", props["live"] == 2 and not Car.held and told() == ALL_ASKED + "FKK", (told(), props["live"])); quits(); around()


def resizefreezedead():
    """nothing comes in the new stream either"""
    expected_errors.add(STORY); freeze_ready(on=1, deaf=99); Freeze.dead = True; until(lambda: "S" in told(), 7000); check("the stream is begun anew", until(lambda: "its stream is let go" in the_log(), 12000), told()); at = now; check("it has an end", until(lambda: state() == -5, 25000), state()); check("after twenty seconds", 19000 <= now - at <= 22000, now - at)
    check("the pointers are the library's own", until(own, 5000), lib.pointers()); quits(); around()


def resizefreezestop():
    """stopped by a tap while the library waits"""
    freeze_ready(on=1, deaf=99); until(lambda: "S" in told(), 7000); advance(1500); check("(one pointer is out)", kept() == 0, hex(kept())); tap(0); check("it is off", state() == OFF, state()); check("soon", until(own, 2500), lib.pointers()); check("without another size", set(told()[1:]) == {"K"}, told()); check("the library has both pointers again, and what they lead to", lib.live.get(kept()) and lib.read(kept(), 16).hex() == SETS, hex(kept())); quits(); around()


def resizefreezestopfull():
    """the same after the change back to the full area"""
    freeze_ready(on=1); until(lambda: "S" in told(), 7000); advance(3000); Freeze.on, Freeze.deaf = 1, 99; check("the second step", until(lambda: "F" in told(), 9000), told()); advance(1500); check("(one pointer is out)", Car.held and kept() == 0, hex(kept()))
    tap(0); check("soon", until(own, 2500), lib.pointers()); check("the library has both pointers again, and what they lead to", lib.live.get(kept()) and lib.read(kept(), 16).hex() == SETS, hex(kept())); quits(); around()


def resizefreezestopearly():
    """stopped right after a change, before its new settings are there: the full area is told only when they must have come"""
    freeze_ready(on=1); Freeze.on = 0; until(lambda: "S" in told(), 7000); at = now; tap(0); check("the full area comes", until(lambda: told() == "SF", 2500), told()); check("a second after the small one", now - at >= 850, now - at); check("then all is the car's own", until(own, 2500), lib.pointers()); quits(); around()


def resizefreezelate():
    """new settings come just before the next step, and no whole picture for seconds: the step waits until it is there"""
    freeze_ready(on=1); Freeze.on = 0; until(lambda: "S" in told(), 7000); Freeze.deaf = 4; Freeze.due.append((now + 9700, settings_anew)); check("(the library waits)", until(lambda: Car.held, 10500), now); advance(1500); check("the step is due, and is not taken", Car.held and set(told()[1:]) == {"K"}, told())
    check("the picture comes", until(lambda: not Car.held, 4000), told()); check("and then the step", until(lambda: told()[-1] == "F", 1500), told()); quits(); around()


def resizefreezetap():
    """a size is tapped while the library waits: it is asked for when that is over, and not forgotten"""
    freeze_ready(on=1, deaf=4); until(lambda: "S" in told(), 7000); advance(600); press(7, 0); advance(1000); check("not yet", Car.held and set(told()[1:]) == {"K"}, told()); check("the picture comes", until(lambda: not Car.held, 4000), told()); check("then the full size", until(lambda: told()[-1] == "F", 1500), told()); quits(); around()


def resizefreezesilent():
    """the iPhone itself sends nothing after the change: it is asked for a whole picture after a while"""
    freeze_ready(on=1, silent=True); until(lambda: "S" in told(), 7000); advance(1200); check("not at once", told() == "S", told()); check("then it is asked", until(lambda: "K" in told(), 1500), told()); check("the log knows that the library does not wait", "no picture comes after the change" in the_log())
    check("and the picture is there again", until(lambda: not Car.held, 1000), told()); check("the steps go on", until(lambda: state() == OVER, 50000) and told() == "SKFSF", (state(), told())); quits(); around()


def resizefreezecalm():
    """nothing moves on the iPhone's screen, so it sends nothing, and does not hear the request either: that is no reason to end the test"""
    freeze_ready(on=1, silent=True, deaf=99); until(lambda: "S" in told(), 7000); check("the next step comes all the same", until(lambda: "F" in told(), 13000), told()); check("without an end", state() not in (FROZEN, OVER) and "nothing at all reaches the library: the iPhone may have nothing new to show" in the_log(), state()); quits(); around()


def resizefreezebeats():
    """the same, and the iPhone sends its other records meanwhile: the log knows the difference"""
    freeze_ready(on=1, silent=True, deaf=99, beats=True); until(lambda: "S" in told(), 7000); check("the next step comes all the same", until(lambda: "F" in told(), 13000), told()); check("the log has it", "the iPhone sends something, but no pictures" in the_log(), state()); quits(); around()


def resizefreezecamera():
    """the camera comes while a whole picture is waited for: with the new stream all is forgotten"""
    freeze_ready(on=1, deaf=99); until(lambda: "S" in told(), 7000); advance(1500); Car.menu(0); until(lambda: props["live"] != 2, 3000); Freeze.stream = None; advance(3000); n = told().count("K"); Car.menu(Car.OTHER); check("the picture is back", on_screen(), props); advance(4000)
    check("no whole picture is asked for any more", told().count("K") == n and state() == READY, (told(), state())); quits(); around()


def resizestepscamera():
    """the camera in the middle of a step: the steps begin anew with the picture"""
    ready(); until(lambda: state() == SMALL, 7000); Car.menu(0); until(lambda: props["live"] != 2, 3000); advance(20000); n = len(steps_seen()); check("nothing goes on without a picture, and the full size counts", steps_seen() == [1, 0], steps_seen())
    Car.menu(Car.OTHER); check("the picture is back", on_screen(), props); advance(3500); check("five seconds again", len(steps_seen()) == n, steps_seen()); check("then all four", until(lambda: state() == OVER, 60000) and steps_seen()[n:] == [1, 0, 1, 0], steps_seen()); quits(); around()


def resizestepscut():
    """the picture goes away in each first step: it is not begun anew for ever"""
    ready()
    for i in range(3): check("step 1, time %d" % (i + 1), until(lambda: state() == SMALL, 9000), state()); Car.menu(0); until(lambda: props["live"] != 2, 3000); advance(3000); Car.menu(Car.OTHER); on_screen()
    check("after the third time the page asks", until(lambda: state() == OVER, 3000) and steps_seen().count(1) == 3 and until(own, 5000), (state(), steps_seen())); quits(); around()


def resizestepsstop():
    ready(); until(lambda: state() == SMALL, 7000); tap(0); check("a tap ends it: full first, then the pointers", state() == OFF and until(own, 1500) and last_command() == command(0), (state(), lib.pointers())); advance(20000); check("and no step comes after that", steps_seen() == [1, 0], steps_seen()); quits(); around()


def resizeoff():
    begins(); connect(); check("the picture comes", on_screen() and state() == OFF, props); advance(2000); press(7, 1); advance(1000)
    check("the iPhone hears nothing of areas, and nothing is asked of it", "viewAreas" not in Phone.told[-1]["displays"][0] and "extendedFeatures" not in Phone.told[-1] and not lib.phone.commands, Phone.told[-1])
    inside = [(hex(a), n) for a, n in Car.written if a >= Car.HIGH]; cfg, first = lib.cfg + 0x60, {a for a, n in Car.written if a >= Car.HIGH}
    check("nothing is put into DiPO.exe but the size, as ever", not Rooms.all and not Rooms.flushed and own() and len(first) <= 3 and cfg in first, inside)
    quits(); around()


def resizeno():
    ready(says=-6705); press(7, 1); check("the iPhone says no: all stays", until(lambda: state() == NO, 2000) and props["live"] == 2 and len(lib.phone.commands) == 1, (state(), lib.phone.commands))
    unplug(); advance(1000); Phone.says = 0; connect(); check("of that the next iPhone knows nothing", on_screen() and until(lambda: state() == READY, 1000), props); small(); quits(); check("all is the car's own", own()); around()


def resizemute():
    ready(answers=False); press(7, 1); check("it is told", until(lambda: state() == SWITCHING and lib.phone.commands, 1000), props); advance(3500); check("for some seconds it may think", state() == SWITCHING, state())
    advance(2500); check("then the page says that there is no answer", state() == MUTE, state())
    press(7, 0); check("the full area can be asked for all the same. The library keeps that until the iPhone has answered the one before", until(lambda: state() == READY, 1000) and len(lib.phone.commands) == 1, (state(), lib.phone.commands))
    lib.phone.answers = True; desk_windows.arrive(lib, lib.phone.heard[0][0], lib.phone.answer(0)); check("then it goes out", until(lambda: last_command() == command(0) and state() == READY, 1500), (state(), lib.phone.commands))
    lib.phone.answers = False; small_unanswered(); quits(); check("the app ends all the same", own(), lib.pointers()); around()


def small_unanswered(): press(7, 1); advance(500)


def asks_for(*view):
    """the iPhone's own button for the size is tapped: view is what it says about the area, if it says anything"""
    n = the_log().count("THE IPHONE'S BUTTON"); assert lib.phone.good("POST", "/command", {"type": "requestViewArea", "params": {"displayUUID": Phone.told[-1]["displays"][0]["uuid"], **({"viewArea": view[0]} if view else {})}}) == {}
    return until(lambda: the_log().count("THE IPHONE'S BUTTON") == n + 1, 300)
WITH_BUTTON = [dict(a, viewAreaTransitionControl=True) for a in AREAS]
def button_ready():
    begins(); tap(2); check("the size button: on, and it waits for the iPhone", state() == WAITS, props); connect(); check("the picture comes", on_screen(), props); advance(300)
    check("the iPhone is asked for its button, in each area", state() == READY and Phone.told[-1]["displays"][0]["viewAreas"] == WITH_BUTTON, (state(), Phone.told[-1]))


def resizetap():
    """the iPhone's button makes CarPlay small and large. The picture itself stays as large as ever, as in the car"""
    button_ready(); advance(20000); check("nothing happens by itself: there are no steps", state() == READY and not lib.phone.commands, lib.phone.commands)
    for n in range(2):
        check("tapped: small", asks_for(1) and until(lambda: state() == SMALL, 1000) and last_command() == command(1), (state(), lib.phone.commands)); advance(15000); check("it stays", state() == SMALL and props["live"] == 2 and props["pictureHeight"] == 856, props)
        check("tapped again: large", asks_for(0) and until(lambda: state() == READY, 1000) and last_command() == command(0), (state(), lib.phone.commands)); advance(3000)
    check("one command for each tap", told() == "SFSF", told()); check("the log has what the iPhone sent", len(re.findall(r"its request, \d+ bytes", the_log())) == 4 and "as a number; that is the small area" in the_log(), re.findall("BUTTON .*", the_log()))
    tap(0); check("the test is stopped: the page asks, and all is the car's own", state() == OVER and until(own, 1500), (state(), lib.pointers())); press(8, 1); advance(100); check("the answer is in the log", "the owner HAS SEEN the iPhone's button for the size" in the_log()); quits(); around()


def resizetapnames():
    """the iPhone's request holds the screen's name, which in the car was the address of a radio: it is not written down, whole or cut off"""
    def requests(): return [bytes.fromhex("".join(re.findall(r"its request \d+: ([0-9a-f ]+)", x)).replace(" ", "")) for x in the_log().split("its request, ")[1:]]
    named_ = rb"[0-9A-Fa-f]{2}[:-][0-9A-Fa-f]"; button_ready(); own = Phone.told[-1]["displays"][0]["uuid"].encode()
    check("tapped", asks_for({"name": "02:Ab:22:33:44:5f"}) and until(lambda: "its request 0" in the_log(), 500)); check("neither the address nor the screen's own name", not re.search(named_, requests()[0]) and own[:8] not in requests()[0] and requests()[0].count(b"x" * 17) == 3, (own, requests()))
    check("the rest is there to be read", b"displayUUID" in requests()[0] and b"viewArea" in requests()[0], requests()); n = len(requests())
    for more_ in range(17): advance(700); asks_for({"name": "y" * (60 + more_) + "z02:Ab:22:33:44:5f" * 6})
    check("cut off anywhere", len(requests()) >= n + 15 and all(len(r) == 192 and not re.search(named_, r) for r in requests()[n:]) and any(r.endswith(b"xxxx") for r in requests()), [r[-24:] for r in requests()]); quits(); around()


def resizetapways():
    """whichever way the iPhone says it; and if it says it in none that we know, it is the other size"""
    button_ready(); check("the index in an area", asks_for({"viewAreaIndex": 1}) and until(lambda: state() == SMALL, 1000), state()); check("the one that is there: nothing", asks_for({"viewAreaIndex": 1}) and (advance(1000), told())[1] == "S", told())
    check("nothing that we know: the other one", asks_for({"name": "wide"}) and until(lambda: state() == READY, 1000), state()); check("and back", asks_for() and until(lambda: state() == SMALL, 1000), state()); check("an area that there is not", asks_for(7) and until(lambda: state() == READY, 1000), state())
    check("told once each time", told() == "SFSF", told()); check("a long one is cut off in the log", asks_for({"name": "x" * 400}) and "that was only the beginning" in the_log()); quits(); around()


def resizetapown():
    """our own two keys beside it, and both kinds one after the other"""
    button_ready(); small(); press(7, 0); check("full", until(lambda: state() == READY, 1500), state()); small(); check("back by the iPhone's", asks_for(0) and until(lambda: state() == READY, 1000), state()); check("told", told() == "SFSF", told())
    asks_for(1); asks_for(0); asks_for(1); advance(2000); check("tapped quickly: the last one counts", state() == SMALL and told()[-1] == "S", (state(), told())); quits(); check("closed while it is small: the iPhone is told the full area", last_command() == command(0), last_command()); around()


def resizetapfreeze():
    """as in the car: after each change the library waits for a whole picture. A tap meanwhile is kept, and nothing else is said to the iPhone before that"""
    Freeze.on, Freeze.deaf = 9, 3; button_ready(); asks_for(1); check("the library waits", until(lambda: Car.held and told()[:1] == "S", 500), told()); asks_for(0); advance(500); check("so the other size has to wait", Car.held and "F" not in told(), told())
    check("the picture comes first, and then the other size", until(lambda: "F" in told(), 5000) and re.fullmatch("SK+F", told()), told()); check("the picture is there again", until(lambda: not Car.held and state() == READY, 1500), (state(), told())); advance(3000)
    check("no more than that", re.fullmatch("SK+FK", told()) and props["damaged"] == 0 and "these are no settings" not in the_log(), told()); quits(); around()


def resizetapcamera():
    """the reversing camera comes while CarPlay is small: after it, it is large, and the button works as before"""
    button_ready(); asks_for(1); until(lambda: state() == SMALL, 1000); Car.menu(0); check("the picture goes", until(lambda: props["live"] != 2, 3000), props); check("the full area counts again", until(lambda: last_command() == command(0), 1500), told()); advance(3000)
    Car.menu(Car.OTHER); check("CarPlay is back, large", on_screen() and until(lambda: state() == READY, 1500), (state(), props)); check("and the button works", asks_for(1) and until(lambda: state() == SMALL, 1000), state()); quits(); around()


def resizetapother():
    """in the resize test an iPhone gets no button. If it asks all the same, the log has it, and the steps go on"""
    ready(); check("it is in the log", asks_for(1) and "this test has its own steps, so nothing is changed" in the_log()); advance(1000); check("nothing is changed", state() == READY and not lib.phone.commands, lib.phone.commands); check("the steps go on", until(lambda: state() == OVER, 60000) and told() == "SFSF", (state(), told()))
    unplug(); advance(1000); tap(2); connect(); check("then the button's test, by the same code", on_screen() and until(lambda: state() == READY, 1000) and Phone.told[-1]["displays"][0]["viewAreas"] == WITH_BUTTON and len(Rooms.all) == 1, Phone.told[-1]); tap(0); advance(1500)
    unplug(); advance(1000); tap(1); connect(); check("and the resize test again, without it", on_screen() and until(lambda: state() == READY, 1000) and Phone.told[-1]["displays"][0]["viewAreas"] == AREAS, Phone.told[-1]); quits(); around()


def resizetapsame():
    """the resize test was on, and its iPhone stays connected: it knows both areas, but was never asked for its button. So the page has to ask for a new connection, and not say that it is ready"""
    ready(); tap(0); check("the resize test is over", state() == OFF and until(own, 1500), (state(), lib.pointers())); tap(2); advance(3000); check("this iPhone does not do for the button", state() == WAITS and props["live"] == 2, (state(), props)); n = len(lib.phone.commands)
    press(7, 1); advance(1000); check("nothing is asked of it", len(lib.phone.commands) == n, lib.phone.commands); advance(70000); check("and it may take its time", state() == WAITS, state()); press(7, 0)
    unplug(); advance(1000); connect(); check("connected again it does", on_screen() and until(lambda: state() == READY, 1000) and Phone.told[-1]["displays"][0]["viewAreas"] == WITH_BUTTON, (state(), Phone.told[-1])); check("nothing is done that was tapped before", not lib.phone.commands, lib.phone.commands); quits(); around()


def resizetapmute():
    """the iPhone does not answer: the car's library holds back all that is said after that, so another tap does not help. The page says so each time, nothing hangs, and the test can be stopped"""
    button_ready(); small(); lib.phone.answers = False; press(7, 0); check("no answer", until(lambda: state() == MUTE, 7000), state()); press(7, 1); check("the page has its lower part again: the small size is the last one that the iPhone said yes to", until(lambda: state() == SMALL, 7000), (state(), told()))
    press(7, 0); check("and once more no answer", until(lambda: state() == MUTE, 7000) and told() == "SF", (state(), told())); check("the picture is still there", props["live"] == 2, props); tap(0); check("the test can be stopped: the page asks, and all is the car's own", state() == OVER and until(own, 5000), (state(), lib.pointers()))
    unplug(); advance(1000); tap(2); connect(); check("with a new connection it works again", on_screen() and until(lambda: state() == READY, 1000) and asks_for(1), state()); check("small", until(lambda: Phone.answers and state() == SMALL, 1500), state()); quits(); around()


def resizetapstop():
    """stopped before an iPhone was there: there is nothing to ask"""
    begins(); tap(2); check("on", state() == WAITS); tap(0); check("off, and nothing was put into DiPO.exe", state() == OFF and not Rooms.all, (state(), Rooms.all)); quits(); around()


def resizetapswipes():
    """a finger on what is ours is not for the iPhone: both keys over the large picture, and all of the strip below the small one"""
    swiped = lambda x, y: (Car.touches.clear(), Car.touch(1, *[(10 + x, 56 + y + 5 * i) for i in range(12)]), advance(1500), len(Car.touches))[-1]
    button_ready(); check("large: on the two keys", swiped(320, 20) == 0 and swiped(700, 20) == 0, Car.touches); check("beside them", swiped(200, 20) > 5 and swiped(742, 20) > 5 and swiped(400, 120) > 5 and swiped(300, 700) > 5, Car.touches)
    asks_for(1); until(lambda: state() == SMALL, 1000); check("small: on the strip", swiped(300, 700) == 0 and swiped(20, 484) == 0 and swiped(740, 780) == 0, Car.touches); check("on all of CarPlay, where the keys were, too", swiped(320, 20) > 5 and swiped(700, 20) > 5 and swiped(300, 300) > 5, Car.touches); quits(); around()


def resizestuck():
    """small, and then the iPhone does not answer any more"""
    ready(); small(); lib.phone.answers = False; tap(0); check("the pointers stay for up to two seconds, so that the change before is through and it is told before its picture goes", not own() and state() == OFF, lib.pointers()); check("but no longer", until(own, 2500), lib.pointers())
    tap(1); quits(); check("the app does not wait for ever for the full area", own() and "has not said yes to the full area" in the_log(), lib.pointers()); around()


def resizequick():
    ready(); press(7, 1); press(7, 0); advance(1500); check("there and back before anything is sent: nothing, or both", state() == READY and last_command() in (None, command(0)), (state(), lib.phone.commands))
    press(7, 1); until(lambda: last_command() == command(1), 500); press(7, 0); check("back right after it was sent: full in the end", until(lambda: state() == READY and last_command() == command(0), 1500), (state(), lib.phone.commands)); quits(); around()


def resizecamera():
    ready(); small(); Car.menu(0); check("the camera comes: the picture goes", until(lambda: props["live"] != 2, 3000), props)
    check("and the full area counts again", until(lambda: last_command() == command(0), 1500), lib.phone.commands); advance(3000); n = len(lib.phone.commands)
    Car.menu(Car.OTHER); check("after it the picture is back, in the full area", on_screen() and until(lambda: state() == READY, 1500) and len(lib.phone.commands) == n, (props, lib.phone.commands[n:]))
    small(); quits(); check("all is the car's own", own()); around()


def resizehome():
    ready(); small(); place(3); check("out of full view: the full area", until(lambda: last_command() == command(0), 2000), lib.phone.commands); advance(2000)
    place(4); check("back in full view", on_screen() and until(lambda: state() == READY, 1500), props); quits(); around()


def resizebutton():
    ready(); small(); at = ours(); tap(0); check("off by the button while it is small: full first, then the pointers", state() == OFF and until(own, 1500) and last_command() == command(0), (state(), lib.pointers()))
    press(7, 1); advance(500); check("then the button does nothing", len(lib.phone.commands) == 2, lib.phone.commands)
    tap(1); check("on again: this iPhone still knows both", state() == READY, state()); small(); press(7, 0); advance(500); unplug(); advance(1000); connect(); check("in the same memory", on_screen() and until(lambda: state() == READY, 1000) and list(Rooms.all) == [at], (props, Rooms.all))
    tap(0); advance(1500); unplug(); advance(1000); connect(); on_screen(); check("off: the next iPhone hears nothing of areas", "viewAreas" not in Phone.told[-1]["displays"][0], Phone.told[-1]); quits(); around()


def resizebefore():
    begins(); connect(); check("an iPhone is there before the test", on_screen(), props); tap(); advance(3000)
    check("it stays as it is, and the page waits", state() == WAITS and props["live"] == 2 and not lib.phone.commands, props); press(7, 1); advance(500); check("the button does nothing yet", not lib.phone.commands)
    unplug(); advance(1000); connect(); check("connected again it knows both", on_screen() and until(lambda: state() == READY, 1000), props); check("and nothing is done that was tapped before", not lib.phone.commands, lib.phone.commands); quits(); around()


def resizesoon():
    """the shortest time between the car's server and the iPhone's question that the app still makes it in, whenever that is"""
    Phone.comes_ms = 80; ready()
    for later in (0, 60, 120, 180): unplug(); advance(1000 + later); connect(); advance(400); check("asked %d ms later" % later, Phone.told[-1]["displays"][0].get("viewAreas") == AREAS and len(Phone.told) > 1, Phone.told[-1])
    quits(); around()


def resizelong():
    """the picture has come: that the test then stays on for more than a minute is no reason to end it"""
    ready(); by_hand(); advance(63000); check("it is still on, and works", state() == READY and props["live"] == 2, props); small(); quits(); around()


def resizepulled():
    """told, and unplugged before the picture came: an hour without an iPhone is not a minute without a picture"""
    begins(); tap(); connect(); advance(700); check("(told, no picture yet)", len(Phone.told) == 1 and props["live"] != 2, props); unplug(); advance(90000); check("it still waits", state() == WAITS, state())
    connect(); check("and goes on", on_screen() and until(lambda: state() == READY, 1000), props); quits(); around()


def resizecareful():
    """the last start ended badly: nothing is done unasked, but the test is asked for, and its safety net is there"""
    expected_errors.add(STORY); put(HOME + "data\\full-try"); Phone.stays = False; begins(); check("(careful)", (props["hold"], props["size"]) == (2, 0), props); tap(); advance(300); check("the test sets the full size", props["size"] == 2 and state() == WAITS, props)
    connect(); press(2, 1); check("no picture: it ends by itself here, too", until(lambda: state() == NO_PICTURE, 80000) and until(own, 1500), (state(), len(Phone.told))); quits(); around()


def resizerefuses():
    """the iPhone refuses the full area while its picture is away: it is not asked again and again"""
    ready(); small(); lib.phone.says = -6705; Car.menu(0); until(lambda: props["live"] != 2, 3000); advance(5000); n = [c[2]["params"]["viewAreaIndex"] for c in lib.phone.commands]
    check("it was asked once", n == [1, 0], n); lib.phone.says = 0; Car.menu(Car.OTHER); check("the picture is back, small, and the page says so", on_screen() and until(lambda: state() == SMALL, 1500), (state(), props))
    press(7, 0); check("then a tap brings the full one", until(lambda: state() == READY, 2000), state()); small(); Car.menu(0); until(lambda: props["live"] != 2, 3000); check("and the next time it is asked again", until(lambda: last_command() == command(0), 1500), lib.phone.commands); quits(); around()


def resizeswipes():
    """a finger on the test's buttons is not for the iPhone, a swipe beside them is"""
    swiped = lambda x, y: (Car.touches.clear(), Car.touch(1, *[(10 + x, 56 + y + 5 * i) for i in range(12)]), advance(1500), len(Car.touches))[-1]
    begins(); connect(); check("a picture, and no test", on_screen() and swiped(320, 20) > 5, Car.touches); tap(); check("the test waits: its button is there", state() == WAITS and swiped(320, 20) == 0 and swiped(700, 20) > 5, (state(), Car.touches))
    unplug(); advance(1000); connect(); check("connected again", on_screen() and until(lambda: state() == READY, 1500), props); by_hand()
    check("beside the button", swiped(200, 20) > 5 and swiped(400, 120) > 5 and swiped(700, 20) > 5 and swiped(300, 700) > 5, Car.touches); check("on it", swiped(320, 20) == 0, Car.touches)
    small(); check("the same in the small size", swiped(320, 20) == 0 and swiped(300, 700) > 5 and swiped(300, 300) > 5, Car.touches); quits(); around()


def resizegone():
    expected_errors.add(STORY); ready(); small(); Car.lives = False; running.remove("DiPO.exe"); advance(1500)
    check("DiPO.exe has ended: the page says it", state() == ENDED, state()); n = len(Car.written); advance(3000); check("nothing more is written", len(Car.written) == n)
    Car.lives = True; running.insert(2, "DiPO.exe"); Car.stop(); begin_again(); check("a new one is there: it is looked whether its pointers are its own", until(own, 3000) and "an earlier run has left" in the_log(), lib.pointers())
    tap(1); check("and the test can be begun again. The iPhone is still there, and knows both", state() == READY, state())


def begin_again(): Car.begin(); Car.put(Car.GLOBALS, lib.client); Car.put(0xB810C, lib.lib + 0x3B644); Car.put(Car.KEY, lib.lib + 0x3B480)      # with the pointers as they were: as if somebody had put them there


def resizenoroom():
    expected_errors.add(STORY); Rooms.none = True; begins(); tap(); connect(); check("no memory: said, and nothing is changed", until(lambda: state() == NO_ROOM, 2500) and own(), (state(), lib.pointers()))
    check("CarPlay comes as ever", on_screen() and "viewAreas" not in Phone.told[-1]["displays"][0], props); quits(); around()


def resizeused():
    expected_errors.add(STORY); Rooms.used = True; begins(); tap(); connect(); check("memory that is not empty: given back", until(lambda: state() == NO_ROOM, 2500) and own() and Rooms.freed == list(Rooms.all), (state(), Rooms.all, Rooms.freed)); quits(); around()


def resizenofunction():
    expected_errors.add(STORY)
    more["GetProcAddressW"] = lambda: 0 if wstr(arg(1)) == "VirtualAllocEx" else stub(wstr(arg(1)))
    begins(); tap(); check("Windows does not have the function: said at once", state() == NO_ROOM and not Rooms.all, state()); connect(); check("CarPlay comes as ever", on_screen() and own(), props); quits(); around()


def resizenoflush():
    expected_errors.add(STORY); Rooms.no_flush = True; begins(); tap(); connect(); check("the processor cannot be told of new code: nothing leads there", until(lambda: state() == NO_ACCESS, 4000) and own() and Rooms.freed == list(Rooms.all), (state(), lib.pointers())); quits(); around()


def resizeother():
    expected_errors.add(STORY); lib.text; at = lib.lib + 0x3C8E0; keep = lib.read(at, 4); lib.w32(at, lib.r32(at) ^ 1); begins(); n = len(Car.written); tap()
    check("another library: said at once, and nothing is written", state() == OTHER_CAR and not Rooms.all and all(a < Car.HIGH or a == lib.cfg + 0x60 for a, _ in Car.written[n:]), (state(), Car.written[n:])); lib.write(at, keep); quits(); around()


def resizesomeone():
    expected_errors.add(STORY); begins(); tap(); lib.start(); lib.w32(lib.server + 0x1C, lib.lib + 0x1234); lib.w32(lib.client + 0x5C, 1); advance(800); check("for a moment that may be", state() == WAITS, state())
    advance(1500); check("somebody else's pointer: left alone, and said", state() == SOMEONE_ELSE and lib.pointers() == (0x1234, OWN_SESSION) and not Rooms.all, (state(), lib.pointers()))


def resizenopicture():
    expected_errors.add(STORY); Phone.stays = False; begins(); tap(); connect(); advance(40000); check("the iPhone leaves each time it is told: for a while it is tried", state() == WAITS or state() == READY, state())
    check("then it ends by itself, and says so", until(lambda: state() == NO_PICTURE, 40000) and len(Phone.told) > 10, (state(), len(Phone.told))); Phone.stays = True
    check("the next time it hears nothing of areas, and stays", until(own, 1500) and on_screen() and "viewAreas" not in Phone.told[-1]["displays"][0], (props, lib.pointers())); quits(); around()


def resizeunplugged():
    ready(); unplug(); advance(90000); check("unplugged for long: the test waits", state() == WAITS, state()); connect(); check("and goes on", on_screen() and until(lambda: state() == READY, 1000), props); quits(); around()


def resizeleft():
    """an earlier run of the app ended without tidying up: its code is still in use"""
    expected_errors.add(STORY); lib.start(); a = desk.App(lib, os.path.join(ROOT, "tests", "desk", "app.dll")); a.wish(map=0, small=SMALL_AREA); check("(it is there)", a.install() == 1 and not own()); a.put("area_wanted", 1); a.gone(); server = lib.server
    begins(before=lambda: setattr(lib, "server", server)); check("it is taken out before anything else", own() and a.get("resize_on") == 0 and a.get("area_wanted") == 0 and state() == OFF, (lib.pointers(), state()))
    lib.serve(); lib.w32(lib.client + 0x5C, 2); Car.put(Car.SESSION, 2); lib.runs = True; press(2, 2); comes(); check("CarPlay comes as ever", on_screen() and "viewAreas" not in Phone.told[-1]["displays"][0], props); quits(); around()


def resizeleftsmall():
    """the same, and the iPhone is still connected, with CarPlay small: it is told the full area before the code is taken out"""
    expected_errors.add(STORY); lib.start(); a = desk.App(lib, os.path.join(ROOT, "tests", "desk", "app.dll")); a.wish(map=0, small=SMALL_AREA); check("(it is there)", a.install() == 1 and not own()); server = lib.server
    order = []
    def looks(): order.append((own(), a.get("area_now"))); len(order) < 100 and soon_done.append((now + 5, looks))
    def as_left():
        lib.server = server; lib.serve(); lib.w32(lib.client + 0x5C, 2); Car.put(Car.SESSION, 2); lib.runs = True; comes(); p = lib.phone; p.picture = p.send(p.streams((110, 77))["streams"][0]["dataPort"]); a.put("area_wanted", 1); lib.let_run(500); a.gone(); soon_done.append((now, runs)); looks()      # the iPhone answers while the app starts
    begins(before=as_left); check("(it was small)", last_command() and steps_seen()[0] == 1, lib.phone.commands); check("the full area", until(own, 1500) and steps_seen() == [1, 0] and state() == OFF, (steps_seen(), lib.pointers(), state()))
    check("and only then it is taken out", (False, 1) in order and (True, 1) not in order, order)
    check("the iPhone has said yes before that", "has not said yes" not in the_log()); quits(); around()


def resizesame():
    """the code that the app puts into DiPO.exe is, byte for byte, the one that tests/desk has tested"""
    ready(); there = ours(); b = desk.Car(); a = desk.App(b, os.path.join(ROOT, "tests", "desk", "app.dll")); a.wish(map=0, small=SMALL_AREA); a.install()
    data = a.at["size"] + 15 & ~15; n = max(Rooms.flushed[0][1], b.flushed[0][1]) - data; code, tested = lib.read(there + data, n), b.read(a.there + data, n)
    check("the same code", code == tested and len(code.rstrip(b"\0")) > 5000, (len(code), next((hex(i) for i in range(n) if code[i] != tested[i]), None)))
    check("all of it was made known to the processor", Rooms.flushed == [(there, data + n)], Rooms.flushed); quits(); around()


def resizerejoin():
    """an iPhone was there before the app, with the unit's size: the app has it connect once more without the cable. Turned on meanwhile, the test is part of that connection"""
    Car.BUTTON, Car.STOP, Car.START = (lib.lib + at for at in (0x3B480, 0x3E950, 0x40254)); client = lambda v: lib.w32(lib.client + 0x5C, v); there = lambda v: lib.w32(lib.lib + CLIENT_AT, v)      # the library has no client between the two

    def stops():
        if lib.r32(lib.client + 0x5C) == 3: return
        client(3)

        def gone():
            desk_windows.hangs_up(lib, lib.phone.line); lib.let_run(400); lib.phone, lib.runs = None, False; lib.end_server(); Car.put(Car.SESSION, 2); Car.put(Car.SCREEN + 0x1C, 0); Car.stop()
            for at in list(lib.taps): lib.untap(at)
            client(0); there(0); Car.ended_at = now
            if Car.by_itself: starts()
        soon_done.append((now + Car.stop_ms, gone))

    def starts():
        if lib.r32(lib.client + 0x5C): return
        there(lib.client); lib.start(); lib.serve(); client(2); lib.runs = True; soon_done.append((now + 1500, comes))
    Car.lib_stop, Car.lib_start = stops, starts
    begins(before=lambda: (connect_now(), Car.put(Car.SESSION, 4)))
    check("the iPhone has the unit's size", Phone.told[-1]["displays"][0]["heightPixels"] == 480 and "viewAreas" not in Phone.told[-1]["displays"][0], Phone.told[-1]); press(2, 2)
    check("the app has it connect once more", until(lambda: props["live"] == 3, 4000), props); press(6, 1)
    check("it comes back in full size, and knows both areas", on_screen() and until(lambda: state() == READY, 1500) and Phone.told[-1]["displays"][0].get("viewAreas") == AREAS and Car.lib == ["stop", "start"], (props, Car.lib, Phone.told[-1]))
    small(); quits(); check("all is the car's own", own()); around()


def connect_now(): lib.start(); lib.serve(); lib.w32(lib.client + 0x5C, 2); Car.put(Car.SESSION, 2); lib.runs = True; comes()


def resizenosize():
    """the full size cannot be set, as the unit's own is another one than we know: nothing is put anywhere, and that is said"""
    expected_errors.add(STORY); begins(before=lambda: lib.w32(lib.cfg + 0x60, 800, 480)); check("(the size is left alone)", props["size"] == 0, props); tap(); advance(3000); check("for some seconds it waits", state() == WAITS and not Rooms.all, state())
    connect(); check("then it ends, and nothing was put into DiPO.exe", until(lambda: state() == NO_ACCESS, 4000) and own() and not Rooms.all and "viewAreas" not in Phone.told[-1]["displays"][0], (state(), Rooms.all)); around()


def resizecovered():
    """after a bad start, too, the time of the camera does not count as time without a picture"""
    expected_errors.add(STORY); put(HOME + "data\\full-try"); begins(); tap(); connect(); advance(700); Car.menu(0); press(2, 1); advance(70000)
    check("told, and more than a minute of the camera: the test is still on", Phone.told and state() in (WAITS, READY), (state(), props)); Car.menu(Car.OTHER); press(2, 1); check("then the picture comes", on_screen(), props); quits(); around()


drawn_at = lambda: tuple(Graph.get(Graph.W + 6 + i) for i in range(4))
player_waits = lambda: Car.played == 0 and Car.player == "waits"
touch_place = lambda: tuple(Car.get(Car.INPUT + 0xC + 4 * i) for i in range(4))      # where DiPO.exe believes the iPhone's picture to be. It scales a finger from there to the size that the iPhone was told
GRAPH_HIGH = Graph.W + 5                               # tests/fake_graph30.c: w, h, from, wide, pw, ph
def streams(high):
    """the iPhone begins a new stream, as high as that, without an end of the old one"""
    Car.size, Car.anew = (748, high), True
    return until(lambda: (Graph.get(Graph.W + 1), Graph.get(GRAPH_HIGH), props["pictureHeight"], props["live"]) == (high, high, high, 2), 6000)


def resizestream():
    """the iPhone answers with a stream of the small size, instead of drawing smaller in the same one: it is shown at the top as it is, and nothing of the app takes that for an iPhone that was never told the full size"""
    ready(); Graph.set(Graph.OPEN_MS, 900); n = Graph.opened()
    for again in range(2):
        small(); check("the small picture is at the top, and not stretched", streams(480) and drawn_at() == (10, 56, 748, 480), (props, drawn_at())); advance(6000)
        check("it stays, and nobody is asked for anything", state() == SMALL and props["live"] == 2 and lib.phone.commands and last_command() == command(1) and not Car.lib and size_there() == (748, 856), (props, Car.lib, size_there()))
        check("the unit's own player gets nothing of it", player_waits(), (Car.played, Car.player))
        check("a finger still counts on the whole screen that the iPhone was told, one to one", touch_place() == (10, 56, 748, 856), touch_place())
        press(7, 0); check("and back", until(lambda: state() == READY, 2000) and streams(856) and drawn_at() == (10, 56, 748, 856), (state(), props, drawn_at())); advance(1500)
    check("the decoder was opened once for each of them", Graph.opened() - n == 4, Graph.opened() - n); quits(); check("all is the car's own", own() and not Car.lib, Car.lib); around()


def resizestreamstop():
    """the test is stopped, and then the app closed, while the iPhone's stream has the small size and stays like that"""
    ready(); small(); check("small", streams(480)); tap(0); advance(5000); check("the test has ended, and the iPhone is not made to connect once more", state() == OFF and own() and not Car.lib and props["live"] == 2, (state(), Car.lib, props))
    unplug(); advance(1500); connect(); check("the next iPhone: its size counts again, and it is the full one", on_screen() and Car.size == (748, 856) and "viewAreas" not in Phone.told[-1]["displays"][0], (props, Car.size))
    Car.BUTTON, Car.STOP, Car.START = (lib.lib + at for at in (0x3B480, 0x3E950, 0x40254)); Car.lib_stop = lambda: None; Car.size, Car.anew = (748, 480), True
    check("if that one's picture has the unit's size, it is made to connect once more, as ever", until(lambda: Car.lib == ["stop"], 4000), (Car.lib, props)); around()


def resizestreamend():
    """the iPhone ends its stream, and begins the small one a moment later by itself"""
    ready(); small(); Car.stop(); advance(700); Car.size = (748, 480); Car.phone_takes()
    check("the small picture comes to the top", until(lambda: (Graph.get(GRAPH_HIGH), props["pictureHeight"], props["live"]) == (480, 480, 2), 4000) and drawn_at() == (10, 56, 748, 480), (props, drawn_at())); advance(4000)
    check("nobody has asked the iPhone for anything meanwhile", state() == SMALL and last_command() == command(1) and "once more" not in the_log() and not Car.lib, (state(), Car.lib))
    check("the unit's own player gets nothing of it", player_waits(), (Car.played, Car.player)); quits(); check("all is the car's own", own()); around()


def resizestreamlost():
    """it ends its stream, and no other one comes: after three seconds the app begins anew, with the full size"""
    expected_errors.add(STORY); ready(); small(); Car.stop(); advance(2000); check("for some seconds it waits", "once more" not in the_log() and state() == SMALL, state())
    check("then the picture comes back, in full", until(lambda: "once more" in the_log(), 2500) and until(lambda: state() == READY and props["live"] == 2 and props["pictureHeight"] == 856, 9000) and last_command() == command(0), (state(), props))
    advance(4000); n = the_log().count("once more"); Car.stop(); advance(500); check("a stream that ends without a tap is not waited for", the_log().count("once more") == n + 1, the_log()[-600:]); check("and it comes back", on_screen()); quits(); check("all is the car's own", own()); around()


def resizestreamslow():
    """the same, and the pause, and the decoder's opening, take as long as they may: nothing is begun anew for that"""
    ready(); by_hand(); advance(30000); small(); Car.stop(); advance(2500);      # after OPENING_MOST_MS of carplay.c
    Graph.set(Graph.OPEN_MS, 4000); Car.size = (748, 480); Car.phone_takes()
    check("the small picture comes to the top", until(lambda: (Graph.get(GRAPH_HIGH), props["pictureHeight"], props["live"]) == (480, 480, 2) and Graph.get(Graph.GIVEN) > 200, 12000) and drawn_at() == (10, 56, 748, 480), (props, drawn_at()))
    check("nobody has asked the iPhone for anything meanwhile", state() == SMALL and last_command() == command(1) and "once more" not in the_log() and not Car.lib, (state(), [l for l in the_log().split("\n") if "once more" in l])); quits(); check("all is the car's own", own()); around()


def resizegoneold():
    """DiPO.exe ends, and in the new one there is an iPhone already that was told the unit's size: that one knows only this size"""
    expected_errors.add(STORY); ready(); small(); Car.lives = False; running.remove("DiPO.exe"); advance(1500)
    Car.BUTTON, Car.STOP, Car.START = (lib.lib + at for at in (0x3B480, 0x3E950, 0x40254)); Car.lib_stop = lambda: None
    Car.lives = True; running.insert(2, "DiPO.exe"); Car.stop(); begin_again(); lib.w32(lib.cfg + 0x60, *Car.UNIT); Car.put(Car.SESSION, 4); Car.size = (748, 480); press(1, 1); press(2, 1)      # the page asks for the full size, as it does when DiPO.exe is there again
    check("it is made to connect once more, for the full size", until(lambda: Car.lib == ["stop"], 6000), (Car.lib, props, size_there())); around()


OUR_ICON = [dict(imageData=open(os.path.join(PKG, "carplay-%d.png" % side), "rb").read(), widthPixels=side, heightPixels=side, prerendered=True) for side in (120, 180, 256)]
knows_icon = lambda: tuple(Phone.told[-1].get(k) for k in ("oemIconVisible", "oemIconLabel", "oemIcons"))
def taps_icon():
    """our icon in CarPlay is tapped: as LIVI and DiPlay have it, the iPhone says "requestUI" then"""
    n = props["homeTaps"]; assert lib.phone.good("POST", "/command", {"type": "requestUI"}) == {}; return until(lambda: props["homeTaps"] == n + 1, 600)
def listens(): own = []; lib.tap(lib.lib + 0x3D440, lambda b: own.append(1)); return own      # the car's own function for that tap


def resizeicon():
    """our icon is in CarPlay, with the dock where the owner wants it. A tap brings the page, a key there brings CarPlay back, and the test goes on"""
    own = listens(); button_ready_with(2); check("the iPhone knows the icon, its name and its pictures", knows_icon() == (True, "Nordlys", OUR_ICON), Phone.told[-1].keys()); check("the log has it", "the iPhone was told of our icon" in the_log())
    check("a tap: the page hears of it, and the car's own function does not", taps_icon() and not own and "OUR ICON IN CARPLAY WAS TAPPED, number 1" in the_log(), (props, own)); press(2, 0); check("the page ends CarPlay", until(lambda: props["live"] == 0, 3000), props); advance(5000)
    Car.menu(Car.OTHER); press(2, 1); check("and brings it back", on_screen() and until(lambda: state() == READY, 1500), (state(), props)); check("the size button works", asks_for(1) and until(lambda: state() == SMALL, 1000), state()); asks_for(0); until(lambda: state() == READY, 1000)
    tap(0); check("the test ends", until(own_again, 1500), lib.pointers()); assert lib.phone.good("POST", "/command", {"type": "requestUI"}) == {}; advance(500); check("a tap on what is left of the icon goes to the car's own function", (len(own), props["homeTaps"]) == (1, 1), (own, props)); quits(); around()
def button_ready_with(edge):
    begins(); press(20, edge); tap(2); connect(); check("the picture comes", on_screen(), props); advance(300); check("both areas say where the dock is to be", [a.get("viewAreaStatusBarEdge") for a in Phone.told[-1]["displays"][0]["viewAreas"]] == [edge] * 2, Phone.told[-1]["displays"][0])
own_again = own


def resizeiconlost():
    """one of the pictures is not in the package, or none: the test goes on with what is there"""
    expected_errors.add(STORY); os.remove(real(HOME + "app\\carplay-180.png")); begins(); tap(2); connect(); check("the picture comes", on_screen(), props); advance(300)
    check("the iPhone knows the other two", knows_icon() == (True, "Nordlys", [OUR_ICON[0], OUR_ICON[2]]) and "carplay-180.png cannot be read" in the_log(), knows_icon()[:2]); check("and the areas, without a word about the dock", Phone.told[-1]["displays"][0]["viewAreas"] == WITH_BUTTON); quits(); around()
def resizeiconnone():
    expected_errors.add(STORY); [os.remove(real(HOME + "app\\carplay-%d.png" % side)) for side in (120, 180, 256)]
    begins(); tap(1); connect(); check("the picture comes", on_screen(), props); advance(300); check("no icon, and nothing about one that is not the car's own", "oemIcons" not in Phone.told[-1] and Phone.told[-1].get("oemIconLabel") != "Stormbreaker" and "told of our icon" not in the_log(), Phone.told[-1].keys())
    check("the test goes on", until(lambda: state() == READY, 1000), state()); quits(); around()


def resizedock():
    """the dock's place is changed while the iPhone stays connected: it knows the old one only, so the page asks for it to be connected again"""
    edges = lambda: [a.get("viewAreaStatusBarEdge") for a in Phone.told[-1]["displays"][0]["viewAreas"]]
    button_ready(); check("without a wish nothing is said about it", edges() == [None] * 2, edges()); tap(0); until(own, 1500); press(20, 1); tap(2); advance(3000); check("THE IPHONE HAS TO CONNECT AGAIN", state() == WAITS, state())
    unplug(); advance(1000); connect(); check("the picture comes", on_screen() and until(lambda: state() == READY, 1500), (state(), props)); check("now it knows the place", edges() == [1] * 2, edges()); check("the size button works", asks_for(1) and until(lambda: state() == SMALL, 1000), state()); quits(); around()


def resizeoldversion():
    """another version of the app has left its code in DiPO.exe, with an iPhone connected: its pointers are taken out, and nothing else is written there, as its notes and wishes are somewhere else"""
    expected_errors.add(STORY); ready(); small(); there = lib.r32(lib.server + 0x1C); there = lib.r32(there + 8); size = lib.r32(there + 4); lib.w32(there + 4, size ^ 0x5A5A)
    Car.lives = False; running.remove("DiPO.exe"); check("DiPO.exe has ended", until(lambda: state() == ENDED, 6000), state()); advance(1500); before_ = lib.read(there, 12288)
    Car.lives = True; running.insert(2, "DiPO.exe"); Car.stop(); begin_again(); check("the pointers are the car's own", until(own, 9000), lib.pointers()); advance(500); check("the log says it", ", of another version: it is taken out" in the_log()); check("nothing is written to its memory", lib.read(there, 12288) == before_)
    tap(2); check("the test cannot begin: the head unit has to be restarted", until(lambda: state() == OLD, 3000), state()); advance(1000); check("and still nothing is written there", own() and lib.read(there, 12288) == before_, lib.pointers()); quits(); around()


# ---- CarPlay in the open tile of the home screen ----
IN_TILE, IN_FULL = (8, 500, 748, 396), (10, 56, 748, 856)
PLACE_AT = Graph.W + 6                                 # tests/fake_graph30.c: placed_x, placed_y, placed_w, placed_h
plane_at = lambda: tuple(Graph.get(PLACE_AT + i) for i in range(4))
fingers_at = lambda: struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC)
tile_tap = lambda on=1: (press(21, on), advance(300))
drawn_for = lambda: last_command()[2]["params"]["viewAreaIndex"] if last_command() else 0


def tile_ready(**phone):
    """the function is on, the iPhone knows the tile's size, and CarPlay is in full view"""
    for k, v in phone.items(): setattr(Phone, k, v)
    begins(); tile_tap(); check("the button: on, and it waits for the iPhone", state() == WAITS and props["tileOn"] == 1, props); connect(); check("the picture comes", on_screen(), props); advance(300)
    check("the iPhone knows full view and the tile", state() == READY and [a["widthPixels"] * 10000 + a["heightPixels"] for a in Phone.told[-1]["displays"][0]["viewAreas"]] == [7480856, 7480396], Phone.told[-1]["displays"][0]); check("CarPlay is in full view as ever", plane_at() == IN_FULL and not lib.phone.commands, (plane_at(), lib.phone.commands))


def into_tile():
    place(3); check("CarPlay goes into the tile", until(lambda: plane_at() == IN_TILE, 3000) and drawn_for() == 1 and props["live"] == 2 and props["pictureHeight"] == 856, (plane_at(), last_command(), props))


def into_full():
    place(4); check("and back into full view", until(lambda: plane_at() == IN_FULL, 3000) and drawn_for() == 0 and props["live"] == 2 and props["pictureHeight"] == 856, (plane_at(), last_command(), props))


def resizetile():
    """CarPlay goes with the app from full view into the tile and back, three times: the stream and the decoder stay, and the picture is only there when it is drawn for its place"""
    tile_ready(); opened, asked, seen = Graph.opened(), len(Car.says), []
    for n in range(3):
        emit("notifyWillSetWidgetState()"); check("the app begins to move: the picture leaves the screen at once", plane_at()[2] == 0 and not props["pictureUp"], (plane_at(), props["pictureUp"])); into_tile(); advance(4000); check("it stays there", plane_at() == IN_TILE and props["live"] == 2, (plane_at(), props))
        into_full(); advance(2000); check("and there", plane_at() == IN_FULL and props["pictureUp"] == 1 and state() == READY, (plane_at(), state()))
    check("the decoder was not opened anew, and the menu was asked nothing", Graph.opened() == opened and len(Car.says) == asked, (Graph.opened(), opened, Car.says[asked:])); check("six changes, one for each move", len(lib.phone.commands) == 6, lib.phone.commands)
    quits(); check("all is the car's own", own()); around()


def resizetileblack():
    """the plane is up and black, as the next picture takes its time: the page keeps its own picture until there is one"""
    tile_ready(); check("in full view it is there", props["pictureUp"] == 1); emit("notifyWillSetWidgetState()"); advance(100); Car.every = 700; into_tile(); up = []
    until(lambda: up.append((plane_at() == IN_TILE, props["pictureUp"])) or props["pictureUp"], 3000); check("first the plane, and only with its picture the page gives way", (True, 0) in up and up[-1] == (True, 1), up[-3:]); Car.every = 16; advance(500)
    quits(); check("all is the car's own", own()); around()


def resizetiletouch():
    """fingers in the tile: they count from the picture's corner there; what begins beside it or below it is the unit's"""
    tile_ready(); into_tile(); advance(500); check("DiPO.exe has the picture's place, in its whole size", fingers_at() == (8, 500, 748, 856), fingers_at()); named = lambda: len(Car.fingers)
    Car.touches.clear(); n = named(); Car.touch(6, (300, 700), (300, 700)); advance(3); press(3, 1); advance(300); check("a tap in it", named() == n + 1 and Car.touches[0] == (1, 292, 200), Car.touches)
    n = named(); Car.touch(7, *[(100 + 6 * i, 950) for i in range(20)]); advance(400); check("a swipe below the tile is not CarPlay's", named() == n, Car.touches[-3:]); Car.touch(8, *[(761, 600 + 5 * i) for i in range(20)]); advance(400); check("nor one beside the picture", named() == n, Car.touches[-3:])
    into_full(); advance(500); check("in full view as ever", fingers_at() == IN_FULL, fingers_at()); quits(); around()


def resizetileno():
    """the iPhone does not take the tile's size: nothing is shown in the tile, full view is as ever, and nobody waits for long"""
    tile_ready(says=-6705); place(3); advance(3000); check("nothing in the tile", plane_at()[2] == 0 and props["pictureHeight"] == 0 and state() == NO, (plane_at(), state())); check("and it was asked once", len(lib.phone.commands) == 1, len(lib.phone.commands)); place(4); check("full view is there again", until(lambda: plane_at() == IN_FULL, 7000) and props["pictureHeight"] == 856, (plane_at(), props)); quits(); around()


def resizetilemute():
    """the iPhone says yes to the tile, and nothing any more when it is to go back: full view shows what there is after some seconds"""
    tile_ready(); into_tile(); lib.phone.answers = False; place(4); advance(1500); check("full view waits for its picture", plane_at()[2] == 0, plane_at()); check("but not for ever", until(lambda: plane_at() == IN_FULL, 6000), plane_at()); quits(); around()


def resizetileaway():
    """another tile is opened, or another app comes: CarPlay gives the screen back"""
    tile_ready(); into_tile(); place(2); press(2, 0); check("gone", until(lambda: props["live"] == 0, 4000) and plane_at()[2] == 0, (props, plane_at())); place(4); press(2, 1); check("and it can come again, in full view", on_screen() and until(lambda: plane_at() == IN_FULL, 3000), (plane_at(), props)); quits(); check("all is the car's own", own()); around()


def resizetilecamera():
    """the reversing camera while CarPlay is in the tile"""
    tile_ready(); into_tile(); Car.menu(0); advance(3000); check("the picture is gone", props["live"] == 1 and props["pictureHeight"] == 0, props); Car.menu(Car.OTHER); check("and comes back into the tile", until(lambda: props["live"] == 2 and plane_at() == IN_TILE, 15000), (plane_at(), props)); quits(); check("all is the car's own", own()); around()


def resizetileunplug():
    """unplugged while CarPlay is in the tile, and plugged in again: it comes back there, by itself"""
    tile_ready(); into_tile(); advance(1000); unplug(); advance(3000); check("gone", props["live"] < 2 and props["pictureHeight"] == 0, props); connect(); check("back in the tile", until(lambda: props["live"] == 2 and plane_at() == IN_TILE and props["pictureUp"], 20000), (plane_at(), props))
    advance(3000); check("and it stays", plane_at() == IN_TILE and props["live"] == 2 and "once more" not in the_log(), (plane_at(), props)); quits(); check("all is the car's own", own()); around()


def resizetilefirst():
    """the home button before the first picture is there: the picture comes in the tile"""
    begins(); tile_tap(); connect(); check("on its way", until(lambda: props["live"] == 1, 9000), props); place(3); check("it comes in the tile", until(lambda: props["live"] == 2 and plane_at() == IN_TILE and props["pictureUp"], 20000), (plane_at(), props))
    check("the picture for full view was not shown there", "once more" not in the_log()); into_full(); quits(); check("all is the car's own", own()); around()


def resizetilenoplane():
    """the unit's renderer takes no picture, and the app draws them itself: the tile cannot do that. CarPlay ends with the home button as without the function, and does not begin again and again"""
    begins(); tile_tap(); Graph.set(Graph.CAPTURE, 1); connect(); advance(6000); place(3); advance(4000); opened = Graph.opened(); check("CarPlay has ended", props["live"] == 0 and plane_at()[2] == 0, (props, plane_at())); advance(15000); check("and is left alone", Graph.opened() == opened and props["live"] == 0, props); quits(); around()


def resizetilelong():
    """an iPhone that refuses, half a minute in the tile while the map moves: CarPlay is not given up, and is there again in full view"""
    tile_ready(says=-6705); opened = Graph.opened(); place(3); advance(48000); check("the display is not switched to 30 a second for it", "from the next connection on" not in the_log() and marks() != "30ok", marks()); check("nothing in the tile, and that is said", plane_at()[2] == 0 and state() == NO and props["live"] == 2, (plane_at(), state(), props)); check("nothing was begun anew", Graph.opened() == opened and "once more" not in the_log())
    n = len(Car.fingers); Car.touch(9, *[(100 + 10 * i, 600) for i in range(30)]); advance(500); check("a swipe on what is not to be seen is not CarPlay's", len(Car.fingers) == n, Car.fingers); place(4); check("full view", until(lambda: plane_at() == IN_FULL and props["pictureUp"], 7000), (plane_at(), props)); quits(); around()


def resizetilewhole():
    """an iPhone that sends no whole picture with a change of the size: it is asked for one, and the stream is not begun anew"""
    Whole.by_itself = False; tile_ready(); opened = Graph.opened()
    for n in range(2): into_tile(); check("the picture comes in the tile", until(lambda: props["pictureUp"], 2500), props); into_full(); check("and in full view", until(lambda: props["pictureUp"], 2500), props)
    check("by asking for it, once for each move", Whole.asked == 4 and Graph.opened() == opened and "once more" not in the_log(), (Whole.asked, Graph.opened(), opened)); Car.menu(0); advance(2000); place(3); Car.menu(Car.OTHER)
    check("also when the camera goes while the home screen is there", until(lambda: plane_at() == IN_TILE and props["pictureUp"], 15000), (plane_at(), props)); quits(); check("all is the car's own", own()); around()


def resizetilequick():
    """home and back before the iPhone was asked for anything"""
    tile_ready(); emit("notifyWillSetWidgetState()"); advance(5); place(4); check("the picture is there again, with a whole one that was asked for", until(lambda: plane_at() == IN_FULL, 3000) and props["live"] == 2, (plane_at(), props)); check("which was asked for", until(lambda: "[tile] no whole picture has come since the move: it is asked for" in the_log(), 1500), lib.phone.commands); quits(); around()


def resizetileoff():
    """turned off, and on while the other function is on: one at a time"""
    tile_ready(); into_tile(); place(4); advance(600); press(21, 0); advance(300); check("off", until(own, 6000) and props["tileOn"] == 0 and state() == 0, props); place(3); press(2, 0); check("then the home screen has no CarPlay, as before", until(lambda: props["live"] == 0, 4000) and plane_at()[2] == 0, (plane_at(), props))
    place(4); press(21, 1); advance(300); check("on again: this iPhone knows the size already", until(lambda: state() == READY or state() == WAITS, 3000), state()); press(11, 1); check("the driver display instead", until(lambda: props["mapping"] == 1, 6000) and props["tileOn"] == 0, props); quits(); check("all is the car's own", own()); around()


def resizetilebutton():
    """the iPhone's own button for the size, in the tile: full view comes. It is there only, as an app cannot go to the home screen by itself; an iPhone that shows it in full view too gets nothing for a tap"""
    tile_ready(); check("the iPhone is asked for its button in the tile, not in full view", [a.get("viewAreaTransitionControl") for a in Phone.told[-1]["displays"][0]["viewAreas"]] == [None, True], Phone.told[-1]["displays"][0]["viewAreas"])
    check("a tap in full view, if there is one: nothing", asks_for(1) and not until(lambda: lib.phone.commands or props["fullTaps"] or props["homeTaps"], 800) and state() == READY, (props, lib.phone.commands)); into_tile(); n = len(lib.phone.commands)
    check("a tap in the tile: the page is to ask for full view", asks_for(0) and until(lambda: props["fullTaps"] == 1, 300) and props["homeTaps"] == 0, props); check("the iPhone is not told of it before the app has moved", len(lib.phone.commands) == n and plane_at() == IN_TILE, (lib.phone.commands[n:], plane_at()))
    check("twice, before it has come", asks_for(0) and until(lambda: props["fullTaps"] == 2, 300) and props["homeTaps"] == 0, props); check("one that says the tile, there", asks_for(1) and not until(lambda: props["fullTaps"] > 2, 400), props); into_full(); quits(); check("all is the car's own", own()); around()


def resizetileother():
    """an iPhone that was told of two other areas, for the place of the dock with the driver display: it does not know the tile's, so it has to connect again"""
    begins(); press(20, 1); press(11, 1); connect(); check("the picture comes", on_screen(), props); advance(500); check("(it knows two areas, and not the tile's)", [a["heightPixels"] for a in Phone.told[-1]["displays"][0]["viewAreas"]] == [856, 480], Phone.told[-1]["displays"][0]["viewAreas"])
    tile_tap(); advance(2500); check("the tile waits for the next connection", state() == WAITS and not [c for c in lib.phone.commands if c[2]["type"] == "updateViewArea" and c[2]["params"]["viewAreaIndex"]], (state(), lib.phone.commands)); unplug(); advance(800); connect(); check("which knows it", on_screen() and until(lambda: state() == READY, 1500), (state(), props))
    into_tile(); quits(); check("all is the car's own", own()); around()


# ---- two fingers: the app says where the second one is, and the car's own library sends both ----
DIPO_TOUCH, MOST = 0x3B22C, 32767
place_in = lambda x, y: (x * MOST // 748, y * MOST // 856)


def note(name):
    """what our code in DiPO.exe has under this name"""
    global offsets
    try: offsets
    except NameError: offsets = desk.App(desk.Car(), os.path.join(ROOT, "tests", "desk", "app.dll")).at
    return lib.r32(ours() + offsets[name])


def second_is(): v = note("second"); return v >> 31, v & MOST, v >> 15 & MOST


def reported(down, x, y):
    """DiPO.exe passes the first finger on: what the iPhone gets, a tuple for each finger, or the bytes of the car's own report"""
    n = len(lib.phone.commands); assert lib.L(DIPO_TOUCH, lib.client, down, x, y) == 0; lib.let_run(40)
    r = [c[2]["hidReport"] for c in lib.phone.commands[n:] if c[2]["type"] == "hidSendReport"][-1]
    return [struct.unpack_from("<2B2H", r, 6 * i) for i in (0, 1)] if len(r) == 12 else r


def pinch_ready(on=1):
    begins(); press(22, on); tile_tap(); connect(); check("the picture comes", on_screen(), props); advance(300); Car.touches.clear(); Car.fingers.clear()


def resizepinch():
    """a pinch: the second finger gets into the first one's report; after that its rest is no touch of its own"""
    pinch_ready(); check("the iPhone was told of two fingers", note("fingers") == 2 and state() == READY and len(next(h for h in Phone.told[-1]["hidDevices"] if "Touch" in h["name"])["hidDescriptor"]) == 119, (note("fingers"), state()))
    Car.touch(1, *[(300 - 2 * i, 500) for i in range(50)]); advance(12); press(3, 1); advance(60); check("the first finger is passed on", Car.fingers == [1] and second_is()[0] == 0, (Car.fingers, second_is())); reported(1, 290, 444)
    Car.touch(2, *[(400 + 4 * i, 600) for i in range(20)]); advance(100); v = second_is(); check("the second one is where it is, not later than two looks", v[0] == 1 and place_in(400 + 4 * 6 - 10, 0)[0] <= v[1] <= place_in(400 + 4 * 10 - 10, 0)[0] and v[2] == place_in(0, 544)[1], v)
    r = reported(1, 270, 444); check("the iPhone gets both", r == [(0, 1, *place_in(270, 444)), (1, 1, *v[1:])], (r, v)); advance(160); v = second_is(); check("it is up, where it was last", v[0] == 0 and v[1] == place_in(400 + 4 * 18 - 10, 0)[0], v)
    r = reported(1, 250, 444); check("which the iPhone hears", r[1][:2] == (1, 0) and r[1][3] == place_in(0, 544)[1], r); advance(500); check("nothing of it was passed on by itself", Car.fingers == [1], Car.fingers); check("the log says how it was, and is not filled with it", "[touch] two fingers: the second one from" in the_log() and the_log().count("reports with two") < 12, the_log().count("reports with two"))
    quits(); check("all is the car's own", own()); around()


def resizepinchrest():
    """the first finger goes first: what the second one still does is no swipe, and the next touch is one as ever"""
    pinch_ready(); Car.touch(1, *[(300, 500 - i) for i in range(20)]); advance(12); press(3, 1); advance(40); Car.touch(2, *[(400, 600 - 6 * i) for i in range(70)]); advance(100); reported(1, 290, 440); advance(20); check("both", second_is()[0] == 1, second_is()); advance(150); reported(0, 290, 430)
    check("both are up for the iPhone, whatever the second one does", second_is()[0] == 0); n = len(lib.phone.commands); advance(700); check("the rest of the second finger is left out", Car.fingers == [1], Car.fingers); advance(300)
    Car.touches.clear(); Car.touch(2, *[(600 - 10 * i, 500) for i in range(40)]); advance(1000); check("a new swipe of the same finger is passed on, whole", Car.fingers == [1, 2] and len(Car.touches) == 40, (Car.fingers, len(Car.touches))); quits(); check("all is the car's own", own()); around()


def resizepinchthree():
    """a third finger is none, while the second one is down"""
    pinch_ready(); Car.touch(1, *[(300, 500)] * 60); advance(12); press(3, 1); advance(40); Car.touch(2, *[(400, 600)] * 40); advance(64); Car.touch(3, *[(600, 700)] * 20); seen = set()
    for _ in range(12): advance(10); seen.add(second_is())
    check("the second one stays where it is", seen == {(1, *place_in(390, 544))}, seen); advance(900); quits(); check("all is the car's own", own()); around()


def resizepinchoutside():
    """a second finger beside the picture, or below the tile, is none; one that leaves it is up"""
    pinch_ready(); into_tile(); advance(400); Car.touch(1, *[(100, 600)] * 60); advance(12); press(3, 1); advance(60); reported(1, 92, 100)
    Car.touch(2, *[(761, 600)] * 8); advance(50); check("beside the tile's picture: none", second_is()[0] == 0, second_is()); advance(60); Car.touch(3, *[(400 + 40 * i, 700) for i in range(12)]); advance(55); check("one in it", second_is()[0] == 1, second_is()); advance(80); check("it leaves the picture: up", second_is()[0] == 0, second_is())
    advance(600); quits(); check("all is the car's own", own()); around()


def resizepinchoff():
    """without the wish: the car's own report, and nothing is written; the wish that comes later needs a new connection"""
    pinch_ready(0); check("this iPhone has one finger", note("fingers") == 0 and state() == READY, (note("fingers"), state())); Car.touch(1, *[(300, 500)] * 30); advance(12); press(3, 1); advance(60); r = reported(1, 290, 444); check("the car's own report", len(r) == 5, r)
    Car.touch(2, *[(400, 600)] * 10); advance(100); check("nobody looks at the second one", note("second") == 0, note("second")); advance(500); tile_tap(0); check("off", until(own, 6000)); press(2, 0); advance(500); press(22, 1); tile_tap(); check("now the iPhone has to connect again, and that is said", until(lambda: state() == WAITS, 1500), state())
    unplug(); advance(800); connect(); check("it knows two fingers", on_screen() and until(lambda: note("fingers") == 2 and state() == READY, 1500), (state(), props)); check("and touches have the new form", len(reported(1, 5, 5)) == 2); quits(); check("all is the car's own", own()); around()


def resizepinchnone():
    """the library's touch screen is not as expected: one finger as before, the function goes on, and nobody is asked to connect again and again"""
    expected_errors.add(STORY); lib.tap(lib.lib + 0x14A0, lambda b: b.w32(b.r32(b.client + 0x28) + 0x14, b.lib + 0x1914)); pinch_ready(); check("the tile goes on", state() == READY and note("fingers") == 3, (state(), note("fingers"))); check("the log says it", "the library's touch screen is not as expected" in the_log()); into_tile(); quits(); around()


# ---- the pinch by itself, while neither the driver display nor the tile is on ----
pinching = lambda: (props["pinch"], props["pinching"])
reports_of_two = lambda: len(reported(1, 5, 5)) == 2


def alone_ready(on=1):
    begins(); press(22, on); advance(300); check("the key: on, and it waits for the iPhone", pinching() == (1, WAITS), pinching()); connect(); check("the picture comes", on_screen(), props); advance(300); Car.touches.clear(); Car.fingers.clear()


def resizepinchalone():
    """in full view, with nothing else on: the iPhone hears of two fingers and of our icon, and of no area and no second screen"""
    alone_ready(); info = Phone.told[-1]; check("the iPhone was told of two fingers, and that is all", pinching() == (1, READY) and note("fingers") == 2 and not {"viewAreas", "initialViewArea"} & set(info["displays"][0]) and len(info["displays"]) == 1 and "extendedFeatures" not in info, (pinching(), info))
    check("the other functions are off", state() == 0 and props["tileOn"] == 0 and props["mapping"] == 0 and plane_at() == IN_FULL, props); Car.touch(1, *[(300 - 2 * i, 500) for i in range(50)]); advance(12); press(3, 1); advance(60); reported(1, 290, 444)
    Car.touch(2, *[(400 + 4 * i, 600) for i in range(20)]); advance(100); v = second_is(); r = reported(1, 270, 444); check("a pinch: the iPhone gets both", v[0] == 1 and r == [(0, 1, *place_in(270, 444)), (1, 1, *v[1:])], (r, v)); advance(700)
    check("our icon in CarPlay brings the page", lib.phone.good("POST", "/command", {"type": "requestUI"}) is not None and until(lambda: props["homeTaps"] == 1, 300), props); n = len([c for c in lib.phone.commands if c[2]["type"] != "hidSendReport"]); check("the iPhone was told nothing on its way", n == 0, lib.phone.commands)
    place(3); advance(500); check("the tile on the home screen is as it was: no CarPlay", plane_at()[2] == 0, plane_at()); place(4); press(22, 0); check("off", until(lambda: own() and pinching() == (0, 0), 6000), pinching()); check("this iPhone goes on with two, as it was told", reports_of_two()); quits(); check("all is the car's own", own()); around()


def resizepinchlater():
    """wished for with an iPhone that is there: it has to connect again; and it may take its time"""
    begins(); connect(); check("the picture comes", on_screen(), props); press(22, 1); advance(2000); check("it waits for a new connection", pinching() == (1, WAITS), pinching()); advance(90000); check("for long, too", pinching() == (1, WAITS) and props["live"] == 2, props)
    unplug(); advance(800); check("unplugged", pinching() == (1, WAITS), pinching()); connect(); check("now it knows", on_screen() and until(lambda: pinching() == (1, READY), 1500) and reports_of_two(), pinching()); unplug(); advance(1500); check("the next one is waited for", pinching() == (1, WAITS), pinching())
    quits(); around()


def resizepinchwith():
    """the tile is turned on and off while the pinch is on: the pinch goes on after it, with the same iPhone"""
    alone_ready(); tile_tap(); check("the tile, and this iPhone does not know it", until(lambda: state() == WAITS, 6000) and props["tileOn"] == 1 and pinching() == (1, 0), (props, pinching())); unplug(); advance(800); connect(); check("it knows both", on_screen() and until(lambda: state() == READY, 1500) and note("fingers") == 2, (state(), props))
    into_tile(); into_full(); tile_tap(0); check("the tile is off, and the pinch goes on without a new connection", until(lambda: pinching() == (1, READY), 6000) and state() == 0 and props["tileOn"] == 0 and props["live"] == 2, (pinching(), props)); advance(1000); check("our code is in use", not own() and pinching() == (1, READY), lib.pointers())
    Car.touch(1, *[(300, 500)] * 40); advance(12); press(3, 1); advance(60); reported(1, 290, 444); Car.touch(2, *[(400, 600)] * 20); advance(100); check("and two fingers get there", second_is()[0] == 1, second_is()); advance(700); place(3); advance(500); check("no CarPlay in the tile any more", plane_at()[2] == 0, plane_at())
    press(22, 0); check("off, too", until(lambda: own() and pinching() == (0, 0), 6000), pinching()); quits(); around()


def resizepinchmap():
    """the driver display ends by itself, as the iPhone sends no map: the pinch goes on"""
    alone_ready(); press(11, 1); advance(300); check("the driver display", until(lambda: props["mapping"] == WAITS, 6000) and pinching() == (1, 0), (props, pinching())); unplug(); advance(800); connect(); check("both", on_screen() and until(lambda: props["mapping"] == 2, 1500) and note("fingers") == 2, props)
    check("no map comes", until(lambda: props["mapping"] == 6, 90000), props); check("the pinch is on", until(lambda: pinching() == (1, READY), 6000) and not own(), (pinching(), lib.pointers())); quits(); check("all is the car's own", own()); around()


def resizepinchcannot():
    """the library's touch screen is not as expected: it ends by itself and says so, CarPlay goes on with one finger, and nothing of it is left on"""
    expected_errors.add(STORY); lib.tap(lib.lib + 0x14A0, lambda b: b.w32(b.r32(b.client + 0x28) + 0x14, b.lib + 0x1914)); begins(); press(22, 1); connect(); check("the picture comes", on_screen(), props); check("the pinch has ended", until(lambda: pinching() == (0, OTHER_CAR), 6000) and until(own, 6000), pinching())
    check("CarPlay goes on", props["live"] == 2 and plane_at() == IN_FULL, (props, plane_at())); tile_tap(); advance(1500); check("the tile begins without it", state() in (WAITS, READY) and note("fingers_on") == 0, (state(), note("fingers_on"))); quits(); check("all is the car's own", own()); around()


def resizepinchblack():
    """an iPhone that was told of two fingers sends no picture: the pinch ends by itself"""
    expected_errors.add(STORY); Phone.stays = False; begins(); press(22, 1); connect(); press(2, 1); check("no picture: it ends by itself", until(lambda: pinching() == (0, NO_PICTURE), 80000) and until(own, 1500), pinching()); quits(); around()


def resizepinchafter():
    """the tile ends, as CarPlay had no picture: that was before the pinch was alone, so it goes on; and once CarPlay is asked for again, no picture counts"""
    expected_errors.add(STORY); Car.phone_sends = False; begins(); press(22, 1); tile_tap(); connect(); check("no picture: the tile ends by itself", until(lambda: state() == NO_PICTURE, 90000) and props["live"] < 0, (state(), props)); advance(20000)
    check("the pinch goes on, as this iPhone knows it", pinching() == (1, READY), pinching()); Car.phone_sends = True; press(2, 1); check("and CarPlay comes, with two fingers", on_screen() and reports_of_two() and pinching() == (1, READY), (props, pinching())); quits(); check("all is the car's own", own()); around()


def resizepinchgone():
    """DiPO.exe ends, and our code with it: the pinch is off, and says why"""
    expected_errors.add(STORY); alone_ready(); Car.lives = False; running.remove("DiPO.exe"); check("DiPO.exe has ended", until(lambda: pinching() == (0, ENDED), 6000), pinching()); Car.lives = True; running.insert(2, "DiPO.exe"); Car.stop(); begin_again(); advance(3000); check("in the next one nothing is put", own() and pinching()[0] == 0, lib.pointers())
    quits(); around()
