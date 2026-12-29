"""dim_stories.py - the test picture on the driver display (view/dim.c) in the real app, with a stand-in for the unit's display driver and for its memory. test_unit.py runs these stories; it is not a program of its own.

The stand-in knows what the car's own GraphicsLib.dll does with DTD1: which calls there are, their sizes, and the driver's version. What the registers hold is from the log of this car, 28 December 2026.
Anything else that the app would ask or do ends the story: any other call, any register but the two addresses of the map's layer, any memory but the pictures of the map's layer and of one that no output shows.
So this shows what the app does with the car, and that it puts all back. It does not show that the car's driver takes the write call from an app, or that the layer is the map between the gauges."""
import struct as st

VERSION_CALL, READ_CALL, WRITE_CALL = 0x12090003, 0x8000000C, 0x80000008
RULE, ORDER_A, ORDER_B, STATUS, LAYER_1, NEXT = 0x272, 0x273, 0x274, 0x172, 0x197, 22
LOOKS, SHOWS, ASKS, NO_DRIVER, OTHER_DRIVER, NO_ANSWER, STUCK, NO_PLACE, NO_MEMORY, LEFT = 1, 2, 3, -1, -2, -3, -4, -5, -6, -7
MAP_LAYER, SPARE, PICTURE_BYTES, HOLD = 2, 7, 640 * 480 * 4, 10000
WINDOW, NOTE_FILE = 0x80000000, HOME + "data\\dim-led"
ADDRESSES = [LAYER_1 + NEXT * (MAP_LAYER - 1) + 7 + i for i in (0, 1)]


class Screens:
    """the display driver, the registers behind it, and the memory of its pictures"""
    reg, opens, closed, reads, writes, missing, version, refuses, no_write, deaf, slow = {}, 0, 0, [], [], False, "11.37", None, False, False, None
    memory, mapped, let_go, first_way, second_way, unreadable, no_library = {}, {}, 0, True, True, False, False
    on_write, on_read, own = None, None, []                                  # own: the memory that the app was given by the unit's library
    def close(s): Screens.closed += 1


def layer(n, w, h, mode, first, second, row=None):
    Screens.reg.update({LAYER_1 + NEXT * (n - 1) + i: x for i, x in enumerate((mode, row or w, 0, w, h, 0, 0, first, second, 0, 0, 0))})      # MR MWR ALPHAR DSXR DSYR DPXR DPYR DSA0R DSA1R DSA2R SPXR SPYR


Screens.reg = {n: 0 for n in (RULE, ORDER_A, ORDER_B, STATUS, *(LAYER_1 + NEXT * n + i for n in range(8) for i in range(12)))}
Screens.reg.update({RULE: 1, ORDER_A: 0x20, ORDER_B: 0x50001})
layer(1, 768, 1024, 0x5001, 0x7A500000, 0x7A800000); layer(2, 640, 480, 0x5001, 0x7B700000, 0x7B82C000); layer(3, 768, 1024, 0x5001, 0x7B958000, 0x7BC58000); layer(4, 748, 856, 0x4031, 0x60000000, 0x60200000, 2048)
layer(5, 768, 1024, 0x5001, 0x7BF58000, 0x7C258000); layer(6, 768, 1024, 0x5001, 0x7C558000, 0x7C858000); layer(7, 768, 1024, 0x5001, 0x7CB58000, 0x7CE58000); layer(8, 768, 1024, 0x11, 0x7D158000, 0x7D158000)
address = lambda n: tuple(Screens.reg[LAYER_1 + NEXT * (n - 1) + i] for i in (7, 8))
AT_HOME = address(MAP_LAYER)
for n, first in enumerate((*AT_HOME, *(at for k in (7, 6, 3) for at in address(k)))): Screens.memory[first] = bytearray(st.pack("<I", 0xFF102030 + n * 0x111111) * (PICTURE_BYTES // 4))
before = {at: bytes(m) for at, m in Screens.memory.items()}
OUR_PICTURE = open(os.path.join(PKG, "driver.bin"), "rb").read()


def opens():
    if wstr(arg(0)) != "DTD1:": return None
    global last_error
    assert (arg(1), arg(2), arg(4)) == (0xC0000000, 0, 3), "the driver is not opened as the car's library does: %x" % arg(1)
    if Screens.missing: last_error = 55; return -1
    Screens.opens += 1; return handle(Screens())


def driver_call():
    global last_error
    assert isinstance(files[arg(0)], Screens), "the call goes to something else"
    what, given, size, out, room, got = (arg(i) for i in range(1, 7)); assert not arg(7)
    if what == VERSION_CALL:
        assert (size, out, room, got) == (12, 0, 0, 0), "not as the library asks"
        last_error = 87; return wstr(given) == Screens.version
    if what == READ_CALL:
        number = u32(given); assert (size, room) == (4, 4) and got and number in Screens.reg, "a register that nobody knows: %x" % number
        if number == Screens.refuses: last_error = 87; return 0
        Screens.reads.append(number); w32(out, Screens.reg[number]); w32(got, 4)
        if Screens.on_read: Screens.on_read(number)
    else:
        assert what == WRITE_CALL and (size, room) == (28, 16) and out and got, "the driver is asked for something else: %x" % what
        count, *rest = st.unpack("<7I", uc.mem_read(given, 28)); pairs = [tuple(rest[i:i + 3]) for i in (0, 3)]
        assert count == 2 and [p[0] for p in pairs] == ADDRESSES and all(p[2] == 0xFFFFFFFF for p in pairs), "it writes other registers: %s" % pairs
        assert all(p[1] in Screens.reg.values() or p[1] in AT_HOME or p[1] in Screens.own for p in pairs), "it leads the layer to memory that is no picture: %s" % pairs
        if Screens.no_write: last_error = 5; return 0
        Screens.writes.append(tuple(p[1] for p in pairs))
        if not Screens.deaf: Screens.reg.update({p[0]: p[1] for p in pairs})
        if Screens.on_write: Screens.on_write()
    if Screens.slow: pause("Sleep", now + Screens.slow, then=lambda: 1)
    return 1


def in_memory(at):
    """the picture that begins here, where the app may look at it"""
    assert at in Screens.memory, "it wants memory that is no picture of the map's layer or of a layer that nobody sees: %x" % at
    va = WINDOW + 0x200000 * list(Screens.memory).index(at)
    if at not in Screens.mapped:
        if va not in seen_windows: uc.mem_map(va, 0x200000); seen_windows.add(va)
        uc.mem_write(va, bytes(Screens.memory[at])); Screens.mapped[at] = va
    return va


seen_windows = set()
def now_there(at): return bytes(uc.mem_read(WINDOW + 0x200000 * list(Screens.memory).index(at), PICTURE_BYTES)) if WINDOW + 0x200000 * list(Screens.memory).index(at) in seen_windows else bytes(Screens.memory[at])
def car_draws(at, colour): uc.mem_write(in_memory(at), st.pack("<I", colour) * (PICTURE_BYTES // 4))


def memory_call():
    global last_error
    assert files[arg(0)] == "PhysicalMemory.dll"; what, given, size, out, room = (arg(i) for i in range(1, 6)); last_error = 87
    if what == 1:
        assert (size, room) == (8, 4) and u32(given + 4) == PICTURE_BYTES, "more than one picture is asked for"
        if not Screens.first_way: return 0
        w32(out, in_memory(u32(given))); return 1
    if what == 3:
        assert (size, room) == (12, 4) and u32(given) == 0x90000000 and u32(given + 8) == 2 << 20
        if not Screens.second_way: return 0
        w32(out, in_memory(u32(given + 4))); return 1
    assert what == 2 and size == 8 and u32(given) in Screens.mapped.values() and not u32(given + 4), "it lets go of something else"
    Screens.let_go += 1; return 1


def reads_itself():
    if arg(0) != 0x42: return read_theirs() if read_theirs else None
    assert arg(3) == 4
    if Screens.unreadable: return 0
    uc.mem_write(arg(2), bytes(uc.mem_read(arg(1), 4))); w32(arg(4), 4); return 1


def reserves(): assert (arg(0), arg(1), arg(2), arg(3)) == (0, 2 << 20, 0x2000, 1); return 0x90000000
def kernel_library(): assert wstr(arg(0)) == "PhysicalMemory.dll"; return 0 if Screens.no_library else handle("PhysicalMemory.dll")


read_theirs = more.get("ReadProcessMemory")
more.update({"CreateFileW": opens, "DeviceIoControl": driver_call, "KernelLibIoControl": memory_call, "LoadKernelLibrary": kernel_library, "ReadProcessMemory": reads_itself, "VirtualAlloc": reserves})
result, way = lambda: props.get("dim"), lambda: props.get("dimWay")
lines = lambda what: [x for x in the_log().splitlines() if "[dim]" in x and what in x]
tap_picture = lambda on=1: press(9, on)
shown_at = lambda: address(MAP_LAYER)
noted = lambda: os.path.exists(real(NOTE_FILE))
over = lambda: Screens.closed == Screens.opens and result() not in (LOOKS, SHOWS)
as_before = lambda: shown_at() == AT_HOME and all(now_there(at) == m for at, m in before.items()) and not noted()


def opened(app=lambda: None):
    start(before=app); place(4); advance(900)


def quits_now(ms=16000):
    timers.clear(); threads.append(gui); gui.wake, gui.then = now, lambda: 0; advance(ms); return "exit 0" in the_log()


def picture_comes(which, ms=4000):
    check("the test picture is on show, way %d" % which, until(lambda: result() == SHOWS, ms) and way() == which, props)


def dimway1():
    """as it should be: the layer is led to our picture for ten seconds, and back"""
    opened(); check("the car's display is left alone until a tap", not Screens.opens and not Screens.mapped and result() == 0, (Screens.opens, props))
    tap_picture(); picture_comes(1); spare = address(SPARE)[0]; check("the map's layer is led to a layer that nobody sees, both of its pictures", shown_at() == (spare, spare) and now_there(spare) == OUR_PICTURE, shown_at())
    check("the map itself is not touched", all(now_there(a) == before[a] for a in AT_HOME)); check("a note is on the disk meanwhile", noted())
    advance(HOLD - 1500); check("it stays", result() == SHOWS and shown_at() == (spare, spare)); check("after ten seconds the page asks", until(lambda: result() == ASKS, 2500), props); check("all is as it was, and the driver is let go", as_before() and over(), (shown_at(), noted()))
    check("the driver was told two things: there, and back", Screens.writes == [(spare, spare), AT_HOME], Screens.writes)
    check("the log has all eight layers before and after", len([x for x in lines("layer ") if ", in the " in x or ", not on show" in x]) == 16 and len(lines("] orders ")) == 2, lines("layer "))
    check("and nothing of what the car's map showed", not lines("|") and not lines("dots in the middle"), lines("|"))
    press(10, 1); advance(300); check("what the owner saw is in the log", len(lines("the owner HAS SEEN the test picture, way 1")) == 1, lines("owner"))
    tap_picture(); picture_comes(1); check("it can be done again", until(lambda: result() == ASKS, 12000) and as_before(), props)


def dimway2():
    """not seen the first time: the second way, over the car's two pictures"""
    opened(); tap_picture(); picture_comes(1); until(lambda: result() == ASKS, 12000); press(10, 0); tap_picture(2); picture_comes(2)
    check("our picture is in both of the map's, and no register is written", all(now_there(a) == OUR_PICTURE for a in AT_HOME) and len(Screens.writes) == 2 and shown_at() == AT_HOME, Screens.writes)
    car_draws(AT_HOME[0], 0xFF00FF00); advance(600); check("the car draws a new map: ours is painted again", now_there(AT_HOME[0]) == OUR_PICTURE)
    check("then the page asks", until(lambda: result() == ASKS, 12000), props); check("all is as it was", as_before() and over()); check("the log says how often the car drew", len(lines("the car had drawn 1 times")) == 1 and lines("NOT seen the test picture, way 1"), lines("car had"))


def dimrefusedwrite():
    """the driver does not take the write call from an app"""
    expected_errors.add(STORY); opened(); Screens.no_write = True; tap_picture(); picture_comes(2); check("the second way comes by itself", until(lambda: result() == ASKS, 12000) and as_before() and over() and not Screens.writes, (props, Screens.writes))


def dimdeaf():
    """it says yes, and nothing changes"""
    opened(); Screens.deaf = True; tap_picture(); picture_comes(2); check("the second way comes by itself", until(lambda: result() == ASKS, 12000) and as_before() and over(), props)


def dimspares():
    """the car uses the layers that nobody saw in December"""
    opened(); Screens.reg[ORDER_B] = 0x57001; tap_picture(); picture_comes(1); check("the next one is taken", shown_at() == (address(6)[0],) * 2, shown_at()); until(lambda: result() == ASKS, 12000); check("all is as it was", as_before())
    Screens.reg[ORDER_B] = 0x57631; tap_picture(); picture_comes(2); check("with none free: the second way", until(lambda: result() == ASKS, 12000) and as_before() and lines("every layer that would do is in use"), props)


def dimneeded():
    """the car wants to show the layer whose memory has our picture"""
    opened(); tap_picture(); picture_comes(1); advance(1000); car_draws(address(SPARE)[0], 0xFF445566); Screens.reg[ORDER_B] = 0x70001; check("it ends at once", until(lambda: result() == ASKS, 700) and shown_at() == AT_HOME and not noted(), (props, shown_at()))
    check("and what the car has drawn there stays", now_there(address(SPARE)[0]) == st.pack("<I", 0xFF445566) * (PICTURE_BYTES // 4))


def dimtaken():
    """the car sets its two addresses itself meanwhile"""
    opened(); tap_picture(); picture_comes(1); new = AT_HOME[::-1]; Screens.reg.update(zip(ADDRESSES, new)); advance(700); check("it is led to our picture again", shown_at() == (address(SPARE)[0],) * 2 and result() == SHOWS, shown_at())
    check("and at the end to what the car wanted last", until(lambda: result() == ASKS, 12000) and shown_at() == new and not noted(), shown_at())


def dimtakes():
    """the car does it again and again: the app gives in"""
    opened(); tap_picture(); picture_comes(1)
    for i in range(12): Screens.reg.update(zip(ADDRESSES, AT_HOME)); advance(400)
    check("it is over before its time, and the car has its layer", result() == ASKS and as_before() and len(Screens.writes) <= 8, (props, len(Screens.writes)))


def dimstop():
    opened(); tap_picture(); picture_comes(1); advance(500); tap_picture(0); check("a tap ends it at once", until(lambda: result() == 0, 700) and as_before() and over(), props)
    tap_picture(2); picture_comes(2); tap_picture(0); check("the second way, too", until(lambda: result() == 0, 700) and as_before() and over(), props)
    n = Screens.opens; tap_picture(); tap_picture(); tap_picture(); advance(900); check("three taps are one test", Screens.opens == n + 1); check("and it ends as ever", until(lambda: result() == ASKS, 12000) and as_before())


def dimquit():
    opened(); tap_picture(); picture_comes(1); check("the app is closed in the middle of it: the car's map is there again first", quits_now() and as_before() and Screens.closed == Screens.opens == 1 and "has not answered yet" not in the_log(), the_log()[-300:])


def dimquit2():
    opened(); tap_picture(2); picture_comes(2); check("closed during the second way: the same", quits_now() and as_before() and Screens.closed == Screens.opens, the_log()[-300:])


def note_of(layer_, was, *at): mark, (a, b) = 0x44494D32, at * 2 if len(at) == 1 else at; return st.pack("<7I", mark, layer_, *was, a, b, (mark ^ layer_ ^ was[0] ^ was[1] * 3 ^ a * 5 ^ b * 7) & 0xFFFFFFFF)


def led_before(note=None):
    spare = address(SPARE)[0]; put(NOTE_FILE, note_of(MAP_LAYER - 1, AT_HOME, spare) if note is None else note); Screens.reg.update(zip(ADDRESSES, (spare, spare)))


def dimrepair():
    """the last start was ended by force while our picture was on show"""
    opened(led_before); check("this one leads the layer back, unasked", shown_at() == AT_HOME and not noted() and Screens.writes == [AT_HOME] and result() == 0, (shown_at(), Screens.writes, props)); check("that is in the log", lines("is led back to 7b700000 and 7b82c000"), lines("earlier"))
    tap_picture(); picture_comes(1); check("and the test can be done", until(lambda: result() == ASKS, 12000) and shown_at() == AT_HOME)


def dimrepaired():
    """the unit was restarted since: the car has set its layer itself"""
    def app(): led_before(); Screens.reg.update(zip(ADDRESSES, AT_HOME))
    opened(app); check("nothing is written, and the note goes", not Screens.writes and not noted() and shown_at() == AT_HOME, Screens.writes)


def dimbadnote():
    opened(lambda: led_before(b"\1" * 28)); check("a note that makes no sense: nothing is written", not Screens.writes and not noted(), Screens.writes)


def dimnorepair():
    """leading back does not work at the next start either"""
    def app(): led_before(); Screens.no_write = True
    expected_errors.add(STORY); opened(app); check("the page says so, unasked", until(lambda: result() == LEFT, 4000), props); check("and the note stays for the start after this one", noted())


def dimleft():
    """the driver takes the way there, and then nothing more"""
    def deaf(): Screens.deaf = True
    expected_errors.add(STORY); opened(); Screens.on_write = deaf; tap_picture(); picture_comes(1); check("the page says that the map is not back", until(lambda: result() == LEFT, 16000), props)
    check("our picture is still in that memory, so that nothing strange is seen, and the note stays", now_there(address(SPARE)[0]) == OUR_PICTURE and noted() and over())


def dimmemory():
    """each way to the memory of pictures, and none"""
    expected_errors.add(STORY); opened(); Screens.first_way = False; tap_picture(); picture_comes(1); check("the second way to the memory", until(lambda: result() == ASKS, 12000) and as_before(), props)
    Screens.second_way = False; tap_picture(); check("no way: said, and no register is written", until(lambda: result() == NO_MEMORY, 3000) and len(Screens.writes) == 2 and as_before() and over(), props)
    Screens.first_way = Screens.unreadable = True; n = Screens.opens; tap_picture(); advance(1500); check("memory that is not there after all: said, and it is not touched", Screens.opens == n + 1 and result() == NO_MEMORY and as_before() and over(), props)


def dimnolibrary():
    expected_errors.add(STORY); opened(); Screens.no_library = True; tap_picture(); check("the library for the memory is not there: said", until(lambda: result() == NO_MEMORY, 3000) and not Screens.writes and over(), props)


def shape(n, w, h):
    """layer n in this size, with all that belongs to it"""
    at = LAYER_1 + NEXT * (n - 1); first = Screens.reg[at + 7]; return {at + 1: w, at + 3: w, at + 4: h, at + 8: first + w * h * 4}


def dimplaces():
    """anything but what was seen in this car: nothing is touched"""
    opened(); keep, base_2 = dict(Screens.reg), LAYER_1 + NEXT
    for what, new in (("the map is off", {ORDER_A: 0}), ("the orders do not count", {RULE: 0}), ("the middle screen is on neither output", {ORDER_B: 0}), ("or on both", {ORDER_A: 1}), ("two layers are there", {ORDER_A: 0x320}), ("two of the same size", {ORDER_A: 0x320, **shape(3, 640, 480)}), ("one that is whole, but wider", shape(2, 800, 480)), ("or higher", shape(2, 640, 600)), ("the layer is on both", {ORDER_B: 0x50021}), ("it has another size", {base_2 + 3: 800}),
                      ("another kind of picture", {base_2: 0x4031}), ("longer rows", {base_2 + 1: 1024}), ("only one picture", {base_2 + 8: AT_HOME[0]}), ("pictures too close for four bytes a dot", {base_2 + 8: AT_HOME[0] + 0x96000}), ("no address", {base_2 + 7: 0}), ("it begins inside its picture", {base_2 + 10: 8})):
        Screens.reg.update(keep); Screens.reg.update(new); n = Screens.opens; tap_picture(); advance(1500); check(what + ": said, and nothing is touched", Screens.opens == n + 1 and result() == NO_PLACE and over() and not Screens.writes and not Screens.mapped, props)
    Screens.reg.update(keep); Screens.reg[ORDER_A], Screens.reg[ORDER_B] = Screens.reg[ORDER_B], Screens.reg[ORDER_A]; tap_picture(); picture_comes(1); check("the two outputs the other way round are the same", until(lambda: result() == ASKS, 12000) and as_before())


def dimother():
    opened(); Screens.version = "12.02"; tap_picture(); advance(1000); check("another driver, as of an IHU 3.2: said, and not one register is read or written", result() == OTHER_DRIVER and not Screens.reads and not Screens.writes and over(), (props, Screens.reads))


def dimnone():
    expected_errors.add(STORY); opened(); Screens.missing = True; tap_picture(); advance(1000); check("no such driver: said", result() == NO_DRIVER, props); Screens.missing = False; tap_picture(); picture_comes(1)


def dimrefused():
    expected_errors.add(STORY); opened(); Screens.refuses = ORDER_B; tap_picture(); advance(1000); check("a register is refused: said, and nothing is written", result() == NO_ANSWER and not Screens.writes and over() and "register 274, error 87" in the_log(), props)
    Screens.refuses = None; tap_picture(); picture_comes(1); Screens.refuses = ORDER_B; check("refused while the picture is on show: the map comes back at once", until(lambda: result() not in (LOOKS, SHOWS), 1500) and as_before() and over(), (props, shown_at()))


def dimstuck():
    """the driver does not come back from a call"""
    expected_errors.add(STORY); opened(); Screens.slow = 60000; tap_picture(); advance(2500); check("for some seconds the page waits", result() == LOOKS, props); check("then it says that there is no answer", until(lambda: result() == STUCK, 1500), props)
    n = Screens.opens; tap_picture(0); tap_picture(); advance(500); check("no second test begins beside it", Screens.opens == n); check("and the app ends all the same", quits_now() and "has not answered yet" in the_log(), the_log()[-300:])


def dimslow():
    opened(); Screens.slow = 30; tap_picture(); check("a slow driver is not said to be stuck, and the picture comes", until(lambda: result() == SHOWS, 12000) and way() == 1 and not any("no answer" in x for x in lines("")), props); Screens.slow = 5; check("and goes", until(lambda: result() == ASKS, 14000) and as_before())


def dimnopicture():
    """the file with the test picture is not in the app"""
    expected_errors.add(STORY); os.remove(real(HOME + "app\\driver.bin")) if os.path.exists(real(HOME + "app\\driver.bin")) else None
    opened(); tap_picture(); check("said, and nothing is touched", until(lambda: result() == NO_MEMORY, 3000) and not Screens.writes and not Screens.mapped and over(), props)


def dimphone():
    """an iPhone that is connected does not matter; its picture does"""
    connected(); check("CarPlay did not open by itself", props["live"] == 0 and props["car"] == 2, props); tap_picture(); picture_comes(1); check("with an iPhone connected it goes as without one", until(lambda: result() == ASKS, 12000) and as_before(), props)
    live(); n = Screens.opens; tap_picture(); advance(1000); check("under CarPlay's picture none begins", Screens.opens == n and props["live"] == 2 and tap(), props)

def dimresize():
    """the test picture while a test with the iPhone waits: they do not know of each other"""
    begins(); press(11, 1); advance(300); map_state = lambda: props.get("mapping"); tap_picture(); picture_comes(1); check("both", map_state() == WAITS); check("the picture ends as ever", until(lambda: result() == ASKS, 12000) and as_before() and map_state() == WAITS, props); quits(); around()


def dimearly():
    """the iPhone was there before the app: it is left alone, so that the tests can be reached"""
    start(before=lambda: (Car.has_code(), Car.connect())); advance(25000); check("on the home screen nothing is asked of it", props["live"] == 0 and Car.phone() and not Car.lib and not Car.stream and Car.says == [], (Car.lib, props))
    place(4); advance(9000); check("nor in full view", props["live"] == 0 and not Car.lib and Car.says == [], (Car.lib, props)); tap_picture(); picture_comes(1); check("the test picture can be shown", until(lambda: result() == ASKS, 12000) and as_before(), props)
    press(2, 1); check("and CarPlay opens with a tap, in full: the iPhone connects once more for that", until(lambda: props["live"] == 2, 30000) and props["pictureHeight"] == 856 and Car.lib == ["stop", "start"], (Car.lib, props))


def dimmoves():
    """the car gives its layer other memory, and shows the spare layer, in the same moment"""
    new = (0x7E000000, 0x7E12C000); opened(); tap_picture(); picture_comes(1); Screens.reg.update(zip(ADDRESSES, new)); Screens.reg[ORDER_B] = 0x70001; advance(700)
    check("what the car has set stays", result() == ASKS and shown_at() == new and not noted() and len(Screens.writes) == 1, (shown_at(), Screens.writes)); Screens.reg[ORDER_B] = 0x50001; Screens.reg.update(zip(ADDRESSES, AT_HOME))
    tap_picture(); picture_comes(1); Screens.reg[ADDRESSES[1]] = new[1]; tap_picture(0); advance(700); check("also if it is only one of the two, and right before a tap ends the test", shown_at() == (AT_HOME[0], new[1]) and not noted() and result() == 0, (shown_at(), Screens.writes))


def dimmoves2():
    """the same in the second way: the memory may be for something else now"""
    opened(); tap_picture(2); picture_comes(2); Screens.reg.update(zip(ADDRESSES, (0x7E000000, 0x7E12C000))); car_draws(AT_HOME[0], 0xFF778899); advance(700)
    check("it ends, and paints there no more", result() == ASKS and now_there(AT_HOME[0]) == st.pack("<I", 0xFF778899) * (PICTURE_BYTES // 4) and now_there(AT_HOME[1]) == before[AT_HOME[1]] and over(), props); Screens.reg.update(zip(ADDRESSES, AT_HOME))
    tap_picture(2); picture_comes(2); Screens.reg[ORDER_A] = 0; advance(700); check("the same when the car takes the layer off the display", result() == ASKS and lines("the car shows something else now: orders 0 and"), props)


def dimnodriver():
    """an earlier start was ended by force, and this one does not get to the driver"""
    def app(): led_before(); Screens.missing = True
    expected_errors.add(STORY); opened(app); check("the page says to restart, and the note stays", result() == LEFT and noted() and not Screens.writes, props)


def dimnoregister():
    """the same, and the driver is there, but does not say where the layer is"""
    def app(): led_before(); Screens.refuses = ADDRESSES[0]
    expected_errors.add(STORY); opened(app); check("the page says to restart, and the note stays", result() == LEFT and noted() and not Screens.writes, props)


def dimhalfrepair():
    """the car has set one of the two addresses since"""
    def app(): led_before(); Screens.reg[ADDRESSES[0]] = 0x7E000000
    opened(app); check("that one stays, and the other is led back", shown_at() == (0x7E000000, AT_HOME[1]) and not noted() and result() == 0, (shown_at(), Screens.writes))
