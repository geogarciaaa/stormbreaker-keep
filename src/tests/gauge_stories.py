"""gauge_stories.py - the iPhone's map between the gauges (view/resize.c -> view/gauge.c -> view/dim.c) in the real app. test_unit.py runs these stories; it is not a program of its own.

The iPhone's side is that of resize_stories.py: its map is a second stream, made by tests/desk/test_desk.py, through the car's own library and our code beside it. The display's side is that of dim_stories.py.
In between the app decodes real H.264 here (tests/data/make_map.py), and what is on the display is compared, dot by dot, with what the computer's own ffmpeg has made of it.
Not shown: how long the unit's processor takes for a picture, and how the display takes a new address."""
import base64  # noqa: E402
import zlib  # noqa: E402
from test_desk import MAP_UUID, Stream, noise, with_map  # noqa: E402

MAP_WAITS, MAP_ASKED, MAP_COMES, MAP_SHOWS, MAP_OVER, MAP_NONE = 1, 2, 3, 4, 5, 6
NO_DECODER_, NO_PLACE_, NO_DISPLAY, NOT_BACK = -9, -10, -11, -12
DATA = os.path.join(ROOT, "tests", "data")
WANTED = [int(x, 16) for x in open(os.path.join(DATA, "map.txt")).read().split()]                      # of each picture, on the display
BLACK_ONE = zlib.crc32(b"\0\0\0\xff" * (640 * 480))
with_length = lambda u: len(u).to_bytes(4, "big") + u
record_of = lambda first, second: b"\1" + first[1:4] + b"\xff\xe1" + len(first).to_bytes(2, "big") + first + b"\1" + len(second).to_bytes(2, "big") + second
def film(name):
    """its settings as the iPhone sends them, and its pictures"""
    units = [u for u in re.split(b"\0\0\0?\1", open(os.path.join(DATA, name), "rb").read()) if u]
    return record_of(*units[:2]), [with_length(u) for u in units[2:]]


SETTINGS, CLIP = film("map.h264")
STILL_SETTINGS, STILL = film("still.h264")
TINY = [bytes.fromhex(x) for x in ("6742c00ad9047b011000000300100000030200f1226480", "68cb83cb20", "6588840bf262800095cc9c9c9d75d75d75d75e")]      # one grey picture of 64 x 48
MOVES = 240                                                                 # from this picture of it on; STILL of make_map.py
STILL_WANTED = [int(x, 16) for x in open(os.path.join(DATA, "still.txt")).read().split()]
(LARGE_SETTINGS, LARGE), (NIGHT_SETTINGS, NIGHT) = film("large.h264"), film("night.h264")
LARGE_WANTED, NIGHT_WANTED = ([int(x, 16) for x in open(os.path.join(DATA, name)).read().split()] for name in ("large.txt", "night.txt"))
# CLIP                                                           # the first is a whole one, the others need the one before
map_state, map_lines = lambda: props.get("mapping"), lambda what: [x for x in the_log().splitlines() if ("[map]" in x or "[gauge]" in x) and what in x]
map_tap = lambda on=1: (press(23, Map.smooth), press(11, on), advance(300))      # smooth: by the unit's chips, see second_stories.py. All here is about the processor


class Map: line = stream = None; gap, sent, on, number, clip, smooth = 62, 0, False, 500, CLIP, 0


def map_opens(settings=SETTINGS, clip=CLIP):
    """the iPhone opens the stream and goes on sending, 16 pictures in a second, the clip again and again"""
    Map.number += 1; port = lib.phone.streams((111, Map.number))["streams"][0]["dataPort"]; Map.stream, Map.sent, Map.on, Map.clip = Stream(Map.number), 0, True, clip
    Map.line = lib.phone.send(port, Map.stream.record(1, settings) + Map.stream.picture(clip[0])); Map.sent = 1; soon_done.append((now + Map.gap, map_goes_on))


def map_goes_on():
    if not Map.on or not lib.phone or lib.sockets[Map.line].get("closed"): return
    sends(Map.clip[Map.sent % len(Map.clip)]); Map.sent += 1; soon_done.append((now + Map.gap, map_goes_on))


def sends(picture): desk_windows.arrive(lib, Map.line, Map.stream.picture(picture))


# ---- the unit's library for pictures that are on no screen ----
class Gfx: none, made, ended, crooked = False, {}, [], False


def makes_piece():
    assert (arg(0), arg(1)) == (640, 480) and arg(2), "another picture is asked for"
    if Gfx.none: return 0
    at = 0x7E000000 + 0x200000 * len(Gfx.made) + 0x10 * Gfx.crooked; Screens.memory[at] = bytearray(b"\x77" * PICTURE_BYTES); Screens.own.append(at); it = 0x5000 + len(Gfx.made) * 16; Gfx.made[it] = at; return it


def ends_piece():
    assert arg(0) in Gfx.made and arg(0) not in Gfx.ended, "a picture is given back twice"; assert Gfx.made[arg(0)] not in shown_at(), "the memory is given back while the display shows it"
    Gfx.ended.append(arg(0)); return 1


more.update({"NGFX_CreatePixmapSurface": makes_piece, "NGFX_DeletePixmapSurface": ends_piece, "?GetCurrent3DRenderAddress@NSurface@@QAAKXZ": lambda: Gfx.made[arg(0)]})
now_shown = lambda: zlib.crc32(now_there(shown_at()[0]))
is_map = lambda: shown_at()[0] == shown_at()[1] and shown_at()[0] not in AT_HOME and now_shown() in WANTED
given_back = lambda: as_before() and Screens.closed == Screens.opens and len(Gfx.ended) == len(Gfx.made)


start_first = None                                                          # what is so in the car before the button is tapped


def map_ready():
    begins(); start_first and start_first(); map_tap(); check("the button: on, and it waits for the iPhone", map_state() == WAITS and state() == 0, props); connect(); check("the picture comes", on_screen(), props); advance(300)
    says = Phone.told[-1]; check("the iPhone knows a second screen, and no areas on the first", (len(says["displays"]), says["extendedFeatures"], "viewAreas" in says["displays"][0]) == (2, ["altScreen", "viewAreas"], False) and says["displays"][1] == with_map({"displays": []}, fps=15)["displays"][0], says)
    check("the page waits for the map, and the display is left alone", map_state() == MAP_ASKED and not Screens.opens, props)


def map_shows(**how):
    map_ready(); map_opens(**how); check("the iPhone's map is between the gauges", until(lambda: map_state() == MAP_SHOWS, 4000) and is_map(), (props, [hex(x) for x in shown_at()], map_lines("")[-6:]))


def gauge():
    map_shows(); check("a note is on the disk meanwhile", noted()); check("it is in the memory of a layer that nobody sees, and the car's own map is not touched", shown_at()[0] in address(SPARE) and not Gfx.made and all(now_there(a) == before[a] for a in AT_HOME))
    seen_ones = []
    for _ in range(30): advance(62); assert now_shown() in WANTED, "a picture on the display that nobody has sent"; seen_ones.append(WANTED.index(now_shown()))
    steps = [(b - a) % len(WANTED) for a, b in zip(seen_ones, seen_ones[1:])]; check("each dot is right, and one picture follows the other", len(set(seen_ones)) > 20 and all(0 <= s < 5 for s in steps), seen_ones); check("both pictures of ours are used in turn", len({w[0] for w in Screens.writes}) == 2, Screens.writes[:4])
    check("CarPlay goes on as ever, in full size", props["live"] == 2 and props["pictureHeight"] == 856, props); advance(60000); check("a minute later it is still there", map_state() == MAP_SHOWS and is_map(), props); n = len(map_lines("pictures came")); check("the log has its times, every five seconds", 10 < n < 15 and "decoding took" in map_lines("pictures came")[-1], map_lines("pictures came")[-2:])
    map_tap(0); check("a tap: the car's own map is there again, and the page asks", until(lambda: map_state() == MAP_OVER, 1000) and until(given_back, 1000), (props, shown_at(), noted())); check("CarPlay does not end with it", props["live"] == 2); check("the library's pointers are its own", until(own, 5000), lib.pointers())
    press(12, 1); advance(500); check("the answer is in the log", map_lines("the owner HAS SEEN the iPhone's map between the gauges")); check("what the map showed is not", not map_lines("] picture ") and not base64.b64encode(CLIP[0][:60]).decode()[:40] in the_log()); check("the settings are", len(map_lines("settings 0: ")) == 1)
    writes = len(Screens.writes); advance(3000); check("nothing more is asked of the display", len(Screens.writes) == writes and shown_at() == AT_HOME); Map.on = False; quits(); around()


def gaugeheld():
    """a message from us is on the page: the iPhone comes, and CarPlay waits for the answer, however long that takes (main.qml). The driver display does not take that for a failure"""
    code = int(re.search(r"^Version\s*=\s*(\d+)", open(os.path.join(ROOT, "app.conf")).read(), re.M)[1]); put(HOME + "data\\message", b"%d 1 %d Get it." % (code, code + 1)); begins(); check("the message is on the page", props["newer"] == 1, props); map_tap(); check("the button: on, and it waits for the iPhone", map_state() == WAITS, props)
    lib.start(); lib.serve(); lib.w32(lib.client + 0x5C, 2); Car.put(Car.SESSION, 2); lib.runs = True; soon_done.append((now + Phone.comes_ms, comes)); advance(150000)
    check("two and a half minutes later: the iPhone is there, nothing is asked of it, and nothing has failed", props["car"] == 2 and props["live"] == 0 and map_state() > 0 and "no picture has come" not in the_log(), (props, map_lines("")[-4:]))
    press(24, 32); press(2, 2); check("Later: CarPlay's picture comes, in full size", on_screen() and until(lambda: props["pictureHeight"] == 856, 9000), props); map_opens(); check("and the iPhone's map is between the gauges", until(lambda: map_state() == MAP_SHOWS, 4000) and is_map(), (props, map_lines("")[-6:]))
    check("the message is gone", props["newer"] == 0 and re.match(rb"\d+ \d{8} ", open(real(HOME + "data\\message"), "rb").read()), props); map_tap(0); check("off again", until(given_back, 1500), shown_at()); Map.on = False; quits(); around()


def gaugesame():
    """the iPhone sends the same picture again and again: the display is left alone for most of them. What somebody else has written into our memory goes all the same, and what is new then comes at once"""
    WANTED.extend(STILL_WANTED); map_shows(settings=STILL_SETTINGS, clip=STILL); advance(4500); n, sent = len(Screens.writes), Map.sent; advance(2000); leads = len(Screens.writes) - n
    check("half of them, or fewer, are drawn", Map.sent - sent > 28 and 8 <= leads <= 20, (Map.sent - sent, leads)); check("what is there is right", now_shown() == STILL_WANTED[100], now_shown())
    until(lambda: map_lines("y, u and v at"), 12000); said = [bytes.fromhex(x) for x in map_lines("y, u and v at")[0].split(":")[1].split()]; there = [now_there(shown_at()[0])[4 * (640 * (40 + 64 + 128 * (i // 4)) + 80 + 160 * (i % 4)):][:3] for i in range(12)]
    check("the log says the colours at twelve places as they are on the display", len(said) == 12 and len(set(said)) > 5 and all(abs(max(0, min(255, (y - 16) * 1.164 + 2.018 * (u - 128))) - d[0]) < 4 and abs(max(0, min(255, (y - 16) * 1.164 + 1.596 * (v - 128))) - d[2]) < 4 for (y, u, v), d in zip(said, there)), (said, there))
    for at in {w[0] for w in Screens.writes[-8:]}: uc.mem_write(in_memory(at) + 4 * 640 * 200, b"\x55" * 400)
    check("(spoilt)", not is_map()); check("what is wrong in our memory is gone after some seconds", until(lambda: is_map() and now_shown() == STILL_WANTED[100] and all(now_there(at)[4 * 640 * 200:][:400] != b"\x55" * 400 for at in {w[0] for w in Screens.writes[-8:]}), 4500)); check("the log says how many had nothing new", re.search(r"[1-9]\d* had nothing new", the_log()) and re.search(r"the cores were busy \(\?: not known\): \d+% \d+% \d+% \d+%", the_log()), map_lines("the cores were busy"))
    advance((MOVES - 2 - Map.sent) * Map.gap); shown = []; Screens.on_write = lambda: shown.append(STILL_WANTED.index(now_shown())); until(lambda: Map.sent >= len(STILL) - 2, 4000); Screens.on_write = None
    check("what moves is shown, picture for picture", [i for i in shown if i > MOVES] == list(range(MOVES + 1, MOVES + 1 + len([i for i in shown if i > MOVES]))) and len(shown) > 14, shown); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugehurry():
    """pictures have piled up: this thread is as urgent as CarPlay's until it has caught up, and then less urgent again"""
    map_shows(); own_urgency = lambda: [u for _, th, u in urgencies if th == 65]; check("(not yet)", not own_urgency()); Screens.slow = 12; Map.gap = 20; check("it hurries", until(lambda: own_urgency() == [251], 9000), (own_urgency(), map_lines("in ")[-3:]))
    Screens.slow = None; Map.gap = 62; check("until it has caught up", until(lambda: own_urgency() == [251, 252], 5000), own_urgency()); advance(6000); check("the map is there, and the log knows", map_state() == MAP_SHOWS and is_map() and "hurried 1 times" in the_log(), map_lines("hurried")); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugetwice():
    """on, off, on again: this iPhone still knows, and still sends. It sends no whole picture by itself then"""
    map_shows(); map_tap(0); until(lambda: map_state() == MAP_OVER, 1000); advance(500); n = len(lib.phone.commands); map_tap(); check("a whole one is asked for", until(lambda: len(lib.phone.commands) > n, 3000) and lib.phone.commands[-1][2] == {"type": "forceKeyFrame", "params": {"uuid": MAP_UUID}}, lib.phone.commands)
    check("until it comes the car's map stays", shown_at() == AT_HOME and map_state() in (MAP_ASKED, MAP_COMES), props); check("then the iPhone's is there", until(lambda: map_state() == MAP_SHOWS and is_map(), 6000), (props, map_lines("")[-5:])); check("asked once, not again and again", len(lib.phone.commands) == n + 1, lib.phone.commands); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugequick():
    """off, and on again while the display is still being given back; and then off for good"""
    map_shows(); Screens.slow = 60; press(11, 0); advance(250); press(11, 1); advance(1500); Screens.slow = None; check("the map is there again", until(lambda: map_state() == MAP_SHOWS and is_map(), 15000), (props, map_lines("")[-5:]))
    map_tap(0); check("off: the car's map is there", until(given_back, 3000), (props, shown_at(), noted())); Map.on = False; quits(); check("and the display is let go", given_back() and "has not answered yet" not in the_log(), (Screens.opens, Screens.closed)); around()


NO_LAYER = 0x57631                                                          # the second order, with every layer in it that would do


def gaugeown():
    """no layer is free: the unit's library gives memory, and gets it back afterwards"""
    def app(): Screens.reg[ORDER_B] = NO_LAYER
    global start_first; start_first = app; map_shows(); check("in both pictures of the app's own", until(lambda: {w[0] for w in Screens.writes} == set(Screens.own), 1500), Screens.writes); check("no layer of the car is touched", all(now_there(a) == before[a] for a in before))
    map_tap(0); check("all is as it was", until(lambda: map_state() == MAP_OVER, 1000) and until(given_back, 1500) and len(Gfx.ended) == 2, (props, shown_at())); Map.on = False; quits(); around()


def gaugeneeded():
    """the car wants that layer itself"""
    expected_errors.add(STORY); map_shows(); Screens.reg[ORDER_B] = 0x70001; check("it ends at once, and the page says so", until(lambda: map_state() == NO_DISPLAY, 700) and shown_at() == AT_HOME and not noted(), (props, shown_at())); Map.on = False; quits(); around()


def gaugeidle():
    """the same while nothing moves on the map"""
    expected_errors.add(STORY); map_shows(); Map.on = False; advance(3000); Screens.reg[ORDER_B] = 0x70001; check("it ends at once all the same", until(lambda: map_state() == NO_DISPLAY, 900) and given_back(), (props, shown_at())); quits(); around()


def gaugeshape():
    """the car makes something else of its layer: our pictures would not fit"""
    expected_errors.add(STORY); map_shows(); wide = LAYER_1 + NEXT * (MAP_LAYER - 1) + 3; assert Screens.reg[wide] == 640; Screens.reg[wide] = 768; check("it ends at once, and the page says so", until(lambda: map_state() == NO_DISPLAY, 700) and shown_at() == AT_HOME and not noted(), (props, shown_at())); Map.on = False; quits(); around()


MODE_AT = LAYER_1 + NEXT * (MAP_LAYER - 1)
def car_map_moves(gap=33):
    """the car draws its own map: into the picture that is not on show, and then the display is to show that one. The addresses stay"""
    Screens.reg[MODE_AT] ^= 0x80; Map.turns = Map.turns + 1; soon_done.append((now + gap, lambda: Map.drives and car_map_moves(gap)))


def gaugedrives():
    """the car drives, so its own map moves (in the car, 28 December 2026: that ended the test of 0.1.4)"""
    Map.turns, Map.drives = 0, True; map_shows(); car_map_moves(); seen_ones = []
    for _ in range(100): advance(62); assert now_shown() in WANTED and is_map(), "something else is between the gauges"; seen_ones.append(WANTED.index(now_shown()))
    check("the iPhone's map stays, and goes on", map_state() == MAP_SHOWS and Map.turns > 150 and len(set(seen_ones)) > 20, (props, Map.turns, len(set(seen_ones)))); check("said once, and counted", len(lines("its own map moves")) == 1 and int(re.search(r"its other picture (\d+) times", map_lines("its other picture")[-1])[1]) > 20, map_lines("its other picture"))
    map_tap(0); check("at the end the car's map is there again", until(lambda: map_state() == MAP_OVER, 1000) and until(given_back, 1000), (props, shown_at(), noted())); Map.on = Map.drives = False; quits(); around()


def gaugedrivesfirst():
    """the car shows the other one of its pictures when the test begins"""
    Map.turns, Map.drives = 0, True; Screens.reg[MODE_AT] ^= 0x80; map_shows(); advance(3000); check("that is its own shape, too", map_state() == MAP_SHOWS and is_map() and not lines("its own map moves")); Map.drives = False; car_map_moves(); advance(500); check("and it may change back", map_state() == MAP_SHOWS and is_map() and lines("its own map moves"), props)
    map_tap(0); check("all is the car's own", until(given_back, 1000)); Map.on = False; quits(); around()


def gaugemode():
    """another bit of the same register: that is another kind of layer, and nothing of ours fits into it any more"""
    expected_errors.add(STORY); map_shows(); Screens.reg[MODE_AT] ^= 0x02; check("the map ends, and says why", until(lambda: map_state() == NO_DISPLAY, 1500), props); check("the log has the register", lines("has made something else of layer %d" % MAP_LAYER), lines("")[-4:]); check("the car has its layer back", until(lambda: shown_at() == AT_HOME, 1000), [hex(x) for x in shown_at()]); Map.on = False; quits()


def gaugecrooked():
    """memory that begins somewhere in a page is not used"""
    expected_errors.add(STORY); Gfx.crooked = True; begins(); Screens.reg[ORDER_B] = NO_LAYER; map_tap(); connect(); on_screen(); advance(300); map_opens(); check("said, and nothing was written", until(lambda: map_state() == NO_DISPLAY, 4000) and not Screens.writes and len(Gfx.ended) == 2 and given_back(), (props, Gfx.ended)); Map.on = False; quits(); around()


def gaugemark():
    """an earlier start ended in the unit's library: it is not asked again"""
    expected_errors.add(STORY); put(HOME + "data\\gauge-memory"); begins(); Screens.reg[ORDER_B] = NO_LAYER; map_tap(); connect(); on_screen(); advance(300); map_opens(); check("said, and it was not asked", until(lambda: map_state() == NO_DISPLAY, 4000) and not Gfx.made and not Screens.writes, props); Map.on = False; quits(); around()


def gaugequit():
    map_shows(); quits(); check("the app is closed in the middle of it: the car's map is there again", given_back() and "has not answered yet" not in the_log(), (shown_at(), the_log()[-300:])); around()


def gaugecrash():
    """the app breaks: the car's map comes back at once, before the app is gone"""
    expected_errors.add(STORY); map_shows(); record, context = alloc(64), alloc(80); info = alloc(8); w32(info, record, context); w32(record, 0xC0000005, 0, 0, 0x1234, 2, 0, 0); call(Handler.at, info)
    check("led back by the handler itself", shown_at() == AT_HOME and "[crash] code c0000005" in the_log(), (shown_at(), the_log()[-200:])); check("the note stays, for a start that finds it otherwise", noted())
    writes = len(Screens.writes); advance(2000); check("the map's own thread, which still runs, does not lead it away again", shown_at() == AT_HOME and all(w == AT_HOME for w in Screens.writes[writes:]), (shown_at(), Screens.writes[writes:])); Map.on = False


class Unread: size, reads = 0, more["ReadProcessMemory"]


def reads_or_not():
    global last_error
    if Unread.size and arg(3) == Unread.size: Unread.size = 0; last_error = 299; return 0
    return Unread.reads()


more["ReadProcessMemory"] = reads_or_not


class Handler: at = 0


def handler(): Handler.at = arg(1); return 1


more["AddVectoredExceptionHandler"] = handler


def gaugekilled():
    """the last start was ended by force while the iPhone's map was there"""
    ours_ = (0x7E000000, 0x7E200000)
    def app(): put(NOTE_FILE, note_of(MAP_LAYER - 1, AT_HOME, *ours_)); Screens.own.extend(ours_); Screens.reg.update(zip(ADDRESSES, (ours_[1], ours_[1])))
    opened(app); check("this one leads the layer back, unasked", shown_at() == AT_HOME and not noted() and Screens.writes == [AT_HOME], (shown_at(), Screens.writes))


def gaugeunplugged():
    map_shows(); Map.on = False; unplug(); check("unplugged: the car's map is there at once", until(given_back, 1500) and until(lambda: map_state() == WAITS, 500), (props, shown_at())); advance(5000); connect(); check("connected again", on_screen() and len(Phone.told[-1]["displays"]) == 2, props); map_opens(); check("and the iPhone's map again", until(lambda: map_state() == MAP_SHOWS and is_map(), 4000), props)
    check("two streams are in the log", len(map_lines("a stream from the iPhone has begun")) == 2); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugesmall():
    """out of full view: CarPlay goes, the map stays; and the page can be reached"""
    map_shows(); place(3); advance(3000); check("the map stays on", map_state() == MAP_SHOWS and is_map() and props["live"] != 2, props); place(4); advance(3000); check("back in full view it is on, too", map_state() == MAP_SHOWS and is_map(), props); map_tap(0); check("and ends with a tap", until(given_back, 1500), shown_at()); Map.on = False; quits(); around()


def gaugesilent():
    """nothing moves on the map, so the iPhone sends nothing: its last picture is still right"""
    map_shows(); Map.on = False; advance(30000); check("it stays", map_state() == MAP_SHOWS and is_map()); at = shown_at(); map_tap(0); check("and goes with a tap", until(given_back, 1500), at); quits(); around()


def gaugebusy():
    """the test picture is on show when the first map comes"""
    Map.wait = True; map_ready(); Car.menu(0); until(lambda: props["live"] != 2, 3000); press(2, 0); advance(500); tap_picture(); comes_picture = until(lambda: result() == SHOWS, 3000); map_opens(); advance(3000)
    check("the test picture stays, and the map waits", comes_picture and now_there(shown_at()[0]) == OUR_PICTURE and map_state() == MAP_COMES, props); check("then the map is there", until(lambda: map_state() == MAP_SHOWS and is_map(), 15000), props); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugetaken():
    """the car sets its two addresses itself"""
    map_shows(); new = AT_HOME[::-1]; Screens.reg.update(zip(ADDRESSES, new)); advance(300); check("the iPhone's map is there again", is_map(), shown_at()); map_tap(0); check("at the end the car has what it wanted last", until(lambda: shown_at() == new and not noted(), 1500), shown_at()); Map.on = False; quits(); around()


def gaugemeanwhile():
    """the car sets its two addresses while the app draws, after it has looked: they must not be lost"""
    map_shows(); new = AT_HOME[::-1]; reads = []
    def meanwhile(number):
        reads.append(number)
        if reads.count(ADDRESSES[1]) == 1 and number == ADDRESSES[1]: Screens.reg.update(zip(ADDRESSES, new))
    Screens.on_read = meanwhile; advance(500); check("the iPhone's map goes on", is_map() and len(reads) > 20, shown_at()); map_tap(0); check("at the end the car has what it wanted last", until(lambda: shown_at() == new and not noted(), 1500), shown_at()); Map.on = False; quits(); around()


def gaugetakesidle():
    """the car sets its addresses while nothing moves on the map: the next picture leads the layer away again, and that is one time, not two"""
    map_shows(); Map.on = False
    for i in range(5): advance(600); Screens.reg.update(zip(ADDRESSES, AT_HOME if i % 2 else AT_HOME[::-1])); advance(600); sends(CLIP[Map.sent % len(CLIP)]); Map.sent += 1; advance(300)
    check("five times are not too many", map_state() == MAP_SHOWS and is_map(), (props, shown_at())); map_tap(0); check("the car has what it wanted last", until(lambda: shown_at() == AT_HOME[::-1] and not noted(), 1500), shown_at()); quits(); around()


def gaugetakes():
    """the car does it again and again: the app gives in"""
    expected_errors.add(STORY); map_shows()
    for i in range(12): Screens.reg.update(zip(ADDRESSES, AT_HOME)); advance(400)
    check("the car has its layer, and the page says so", map_state() == NO_DISPLAY and given_back(), (props, shown_at())); Map.on = False; quits(); around()


def gaugehidden():
    """the car takes its map off the driver display for a while"""
    map_shows(); keep = Screens.reg[ORDER_A]; Screens.reg[ORDER_A] = 0; advance(3000); check("that is no reason to end", map_state() == MAP_SHOWS and lines("the car hides its map")); Screens.reg[ORDER_A] = keep; advance(500); check("and it is there again", is_map() and lines("the car shows its map")); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugenoplace():
    """there is no map between the gauges at the beginning"""
    expected_errors.add(STORY); begins(); Screens.reg[ORDER_A] = 0; map_tap(); connect(); on_screen(); advance(300); map_opens(); check("the page says so, and nothing was written", until(lambda: map_state() == NO_PLACE_, 4000) and not Screens.writes and Screens.closed == Screens.opens, props); check("CarPlay goes on", props["live"] == 2 and until(own, 5000)); Map.on = False; quits(); around()


def gaugeother():
    expected_errors.add(STORY); begins(); Screens.version = "12.02"; map_tap(); connect(); on_screen(); advance(300); map_opens(); check("another display driver: said, and no register is read or written", until(lambda: map_state() == NO_DISPLAY, 4000) and not Screens.reads and not Screens.writes, props); Map.on = False; quits(); around()


def gaugenomemory():
    expected_errors.add(STORY); Gfx.none = True; begins(); Screens.reg[ORDER_B] = NO_LAYER; map_tap(); connect(); on_screen(); advance(300); map_opens(); check("no memory anywhere: said, and nothing was written", until(lambda: map_state() == NO_DISPLAY, 4000) and not Screens.writes and Screens.closed == Screens.opens, props); Map.on = False; quits(); around()


def gaugeleft():
    """the driver takes the way there, and then nothing more"""
    expected_errors.add(STORY); map_shows(); Screens.deaf = True; map_tap(0); check("the page says that the car's map is not back", until(lambda: map_state() == NOT_BACK, 5000), props); check("our picture stays in memory that stays ours, and the note, too", noted() and not Gfx.ended and is_map(), (noted(), Gfx.ended))
    map_tap(); check("it does not begin again", until(lambda: map_state() == NOT_BACK, 6000), props); Map.on = False
    Screens.deaf = False; quits(); check("the app is closed: it is tried once more, and the car's map is there", shown_at() == AT_HOME and not noted() and Screens.closed == Screens.opens, (shown_at(), noted()))


ENDLESS = CLIP[:17] + CLIP[17:33] * 60                                        # no whole one after the first. The numbers of its pictures go on without a gap, as there are sixteen
how_late = lambda: [tuple(map(int, x)) for x in re.findall(r"late (\d+) times, (\d+) pictures left out as a whole one was there, (\d+) thrown away", the_log())]


def gaugeslow():
    """each word with the display driver takes a tenth of a second: the pictures pile up. Until 0.1.7 the test ended then (in the car, 28 December 2026). A whole picture comes now and then: the map goes on with it, and never goes black"""
    map_shows(); Screens.slow = 100; asked = lambda: [c[2]["type"] for c in lib.phone.commands].count("forceKeyFrame"); n = asked()
    check("the map is late, and a whole picture is asked for", until(lambda: asked() > n, 40000) and map_lines("ms late: a whole picture is asked for"), (props, map_lines("")[-4:]))
    states, wrong = set(), []; Screens.on_write = lambda: now_shown() in WANTED or wrong.append(now_shown()); until(lambda: states.add((map_state(), shown_at()[0] in AT_HOME)), 60000); Screens.on_write = None
    check("each picture on the display is one that was sent, dot for dot", not wrong, len(wrong)); check("for a minute the map is always between the gauges, and an iPhone is asked every ten seconds at most", states == {(MAP_SHOWS, False)} and asked() - n <= 8, (states, asked() - n))
    ages = [int(x) for x in re.findall(r"the latest was (\d+) ms old", the_log())]; check("nothing older than the time between two whole ones was drawn, and a bit", ages and 1000 < max(ages) < 3600, ages); check("what waited in front of a whole one was left out, and nothing thrown away", sum(c[1] for c in how_late()) > 20 and not sum(c[2] for c in how_late()), how_late())
    Screens.slow = None; check("the display is quick again: the map is there, and stays", until(lambda: map_state() == MAP_SHOWS and is_map(), 14000), (props, map_lines("")[-4:]))
    advance(2000); n = asked(); advance(22000); check("and an iPhone is not asked any more", asked() == n, (n, asked())); check("and nothing more is late", how_late()[-1] == (0, 0, 0) and map_state() == MAP_SHOWS and is_map(), how_late()[-3:]); check("CarPlay goes on", props["live"] == 2); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugeslower():
    """the same, but no whole picture comes: four seconds late is too late. All that waits is thrown away, and the car's map is back until a whole one is there"""
    map_shows(clip=ENDLESS); Screens.slow = 100
    check("what is too old is thrown away", until(lambda: map_lines("the map is too late: a whole picture is needed"), 60000), (props, map_lines("")[-4:])); check("the car's map is back", until(lambda: shown_at() == AT_HOME, 6000), [hex(x) for x in shown_at()]); advance(5500)
    check("the log counts them", sum(c[2] for c in how_late()) > 20 and not sum(c[1] for c in how_late()), how_late()); check("nothing much older was drawn", max(int(x) for x in re.findall(r"the latest was (\d+) ms old", the_log())) < 4900)
    Screens.slow = None; Map.clip, Map.sent = CLIP, 0; check("a whole one comes: our map again", until(lambda: map_state() == MAP_SHOWS and is_map(), 9000), (props, map_lines("")[-4:])); check("CarPlay goes on", props["live"] == 2); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugezoom():
    """the two keys for the scale of the map"""
    map_shows(); n = len(lib.phone.commands); press(14, 1); advance(500); press(14, 0); advance(500); step = lambda to: {"type": "changeMapZoomLevel", "params": {"uuid": MAP_UUID, "zoomDirection": to}}
    check("the iPhone is told, once for each tap: in, then out", [c[2] for c in lib.phone.commands[n:]] == [step(0), step(1)], lib.phone.commands[n:]); check("its answer is in the log", map_lines("for the scale 0"), map_lines("answers")[-1:]); check("the map goes on", map_state() == MAP_SHOWS and is_map())
    map_tap(0); until(lambda: map_state() == MAP_OVER, 1000); press(14, 1); advance(1500); check("without the map nothing is told", len(lib.phone.commands) == n + 2, lib.phone.commands); Map.on = False; quits(); around()


told_of = lambda what, since=0: [c[2]["params"].get("url", True) for c in lib.phone.commands[since:] if c[2]["type"] == what]
FIRST_URL = "maps:/car/instrumentcluster?showETA=yes&maneuverLayout=topAligned"


def gaugelook():
    """what is on the map: the page's three keys. Each counts at once; and the next iPhone hears the last choice first of all"""
    map_shows(); check("at first: the map with the next turn, and the arrival time", told_of("showUI") == [FIRST_URL] == [Phone.told[-1]["displays"][1]["initialURL"]], told_of("showUI")); n = len(lib.phone.commands)
    for what, value, url in ((15, 2, "/instructioncard?showETA=yes&maneuverLayout=topAligned"), (15, 1, "/map?showETA=yes&maneuverLayout=topAligned"), (16, 0, "/map?showETA=no&maneuverLayout=topAligned"), (17, 1, "/map?showETA=no&maneuverLayout=topAligned&showCompass=yes")):
        press(what, value); advance(700); check("told once, and nothing else is asked for: " + url, [c[2]["params"].get("url") for c in lib.phone.commands[n:]] == ["maps:/car/instrumentcluster" + url], lib.phone.commands[n:]); n = len(lib.phone.commands)
    press(17, 1); advance(700); check("the same again: nothing is told", len(lib.phone.commands) == n); press(15, 7); press(15, -1); advance(700); check("a choice that there is not: nothing", len(lib.phone.commands) == n and the_log().count("[look] there is no choice") == 2, the_log()[-600:]); expected_errors.add(STORY)
    check("the map goes on", map_state() == MAP_SHOWS and is_map(), props); Map.on = False; unplug(); advance(1500); press(15, 2); advance(500); connect(); check("connected again", on_screen(), props); check("the next connection begins with the last choice", Phone.told[-1]["displays"][1]["initialURL"] == "maps:/car/instrumentcluster/instructioncard?showETA=no&maneuverLayout=topAligned&showCompass=yes", Phone.told[-1]["displays"][1])
    map_opens(); check("and has it", until(lambda: map_state() == MAP_SHOWS, 4000) and set(told_of("showUI")) == {Phone.told[-1]["displays"][1]["initialURL"]}, told_of("showUI")); map_tap(0); until(given_back, 1500); Map.on = False; unplug(); advance(1000); map_tap(); connect(); check("another test: the picture comes", on_screen(), props); advance(300); check("AND IT BEGINS WITH THE LAST CHOICE, TOO", "/instructioncard?showETA=no" in Phone.told[-1]["displays"][1]["initialURL"], Phone.told[-1]["displays"][1]); quits(); check("all is the car's own", given_back()); around()


def gaugelookbefore():
    """chosen before the test begins"""
    begins(); press(15, 1); press(17, 1); map_tap(); connect(); check("the picture comes", on_screen(), props); advance(300); check("the iPhone hears it when it connects", Phone.told[-1]["displays"][1]["initialURL"] == "maps:/car/instrumentcluster/map?showETA=yes&maneuverLayout=topAligned&showCompass=yes", Phone.told[-1]["displays"][1])
    map_opens(); check("the map is there", until(lambda: map_state() == MAP_SHOWS, 4000) and is_map(), props); check("told once more, as always", len(told_of("showUI")) == 1, told_of("showUI")); Map.on = False; quits(); around()


def gaugelarge():
    """a larger map: the iPhone is asked for three quarters of the dots each way, and they are stretched"""
    WANTED.extend(LARGE_WANTED); begins(); press(18, 1); map_tap(); connect(); check("the picture comes", on_screen(), props); advance(300); d = Phone.told[-1]["displays"][1]
    check("the iPhone is told the smaller size, and what of it can be seen", (d["widthPixels"], d["heightPixels"], d["viewAreas"][0]["safeArea"]) == (480, 288, {"originXPixels": 72, "originYPixels": 12, "widthPixels": 336, "heightPixels": 264}), d)
    map_opens(settings=LARGE_SETTINGS, clip=LARGE); check("the map is there", until(lambda: map_state() == MAP_SHOWS, 4000) and now_shown() in LARGE_WANTED, (props, map_lines("")[-3:])); seen_ones = set()
    for _ in range(30): advance(62); assert now_shown() in LARGE_WANTED, "a picture on the display that nobody has sent"; seen_ones.add(now_shown())
    check("each dot is right, and it moves", len(seen_ones) > 20, len(seen_ones)); check("the size is in the log", "480 x 288; its brightness" in the_log(), the_log()[-900:]); press(18, 0); map_tap(0); until(given_back, 1500); Map.on = False; unplug(); advance(1000); map_tap(); connect(); on_screen(); advance(300)
    d = Phone.told[-1]["displays"][1]; check("the next test without it asks for the usual size", (d["widthPixels"], d["heightPixels"]) == (640, 384), d); map_opens(); check("which is there, too", until(lambda: map_state() == MAP_SHOWS, 4000) and now_shown() in WANTED[:len(CLIP)], props); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugelargeagain():
    """the size is changed while the iPhone stays connected: it knows the old one only, so the page asks for it to be connected again"""
    map_shows(); map_tap(0); until(given_back, 1500); press(18, 1); n, sent = Screens.opens, Map.sent; map_tap(); advance(3000); check("(the iPhone goes on sending its old map)", Map.sent > sent + 20, (sent, Map.sent)); check("NOTHING OF THE OLD SIZE IS SHOWN MEANWHILE: THE DISPLAY IS NOT EVEN OPENED", Screens.opens == n, (n, Screens.opens)); check("THE PAGE ASKS FOR A NEW CONNECTION", map_state() == MAP_WAITS and shown_at() == AT_HOME, (props, shown_at())); check("and it goes on waiting", (advance(8000), map_state())[1] == MAP_WAITS, props)
    Map.on = False; unplug(); advance(1000); connect(); check("connected again", on_screen(), props); advance(300); check("now it is told the new size", Phone.told[-1]["displays"][1]["widthPixels"] == 480, Phone.told[-1]["displays"][1]); WANTED.extend(LARGE_WANTED); map_opens(settings=LARGE_SETTINGS, clip=LARGE); check("and the map is there", until(lambda: map_state() == MAP_SHOWS, 4000) and now_shown() in LARGE_WANTED, props)
    map_tap(0); until(given_back, 1500); map_tap(); check("the same size again: no new connection is needed", until(lambda: map_state() == MAP_SHOWS, 9000), props); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugeothersize():
    """a size that nobody has asked for"""
    expected_errors.add(STORY); map_ready(); map_opens(settings=record_of(*TINY[:2]), clip=[with_length(TINY[2])]); check("said, and nothing is shown", until(lambda: map_state() == NO_DECODER_, 4000) and not Screens.writes and map_lines("that size was not asked for"), (props, map_lines("")[-3:])); Map.on = False; quits(); around()


SPOTS = [(320, 240), (100, 100), (280, 180), (600, 400)]                      # of the display: in the box and outside of it
def spots(): d = now_there(shown_at()[0]); return [d[4 * (640 * y + x) + k] for x, y in SPOTS for k in range(3)]


def gaugefade():
    """the map changes from light to dark: softly, and to its end also if nothing more comes from the iPhone"""
    WANTED.extend(NIGHT_WANTED); map_shows(settings=NIGHT_SETTINGS, clip=NIGHT); light = spots(); seen_ones = []; Screens.on_write = lambda: seen_ones.append((now, spots())); until(lambda: Map.sent >= 23, 3000); Map.on = False; advance(1500); Screens.on_write = None
    changing = [s for s in seen_ones if s[1] != light]; dark = spots(); first, last = changing[0], next(s for s in changing if s[1] == dark); check("it is dark at the end, dot for dot", now_shown() in NIGHT_WANTED[20:], (light, dark)); check("each step, in each color, lies between the last one and the end", all(min(a, e) - 2 <= b <= max(a, e) + 2 for x, y in zip([(0, light), *changing], changing) for a, b, e in zip(x[1], y[1], dark)), changing); check("and it begins where the light one was", all(abs(a - b) < 60 for a, b in zip(light, first[1])), (light, first))
    check("in many small steps, within half a second and a bit", len(changing) >= 8 and 450 <= last[0] - first[0] <= 750 and all(a - b < 60 for x, y in zip(changing, changing[1:]) for a, b in zip(x[1], y[1])), (len(changing), last[0] - first[0], changing)); check("said in the log", len(map_lines("in brightness: softly")) == 1, map_lines("softly"))
    n = len(Screens.writes); advance(3000); check("and then it is quiet", len(Screens.writes) == n); map_tap(0); check("the car's map is there again", until(given_back, 1500)); quits(); around()


def gaugefadeends():
    """the test ends in the middle of a soft change"""
    WANTED.extend(NIGHT_WANTED); map_shows(settings=NIGHT_SETTINGS, clip=NIGHT); check("it changes", until(lambda: map_lines("in brightness: softly"), 4000)); advance(100); press(11, 0); check("the car's map is there at once", until(given_back, 900), (props, shown_at())); n = len(Screens.writes); advance(1500); check("and nothing more is drawn", len(Screens.writes) == n and shown_at() == AT_HOME); Map.on = False; quits(); around()


def gaugefadeslow():
    """the processor cannot keep up: then the map changes at once"""
    WANTED.extend(NIGHT_WANTED); map_shows(settings=NIGHT_SETTINGS, clip=NIGHT[:20]); Screens.slow = 40; Map.gap = 20; check("(it hurries)", until(lambda: any(th == 65 and u == 251 for _, th, u in urgencies), 9000)); bad = []; Screens.on_write = lambda: now_shown() in NIGHT_WANTED or bad.append(spots()); Map.clip, Map.sent = NIGHT, 0; check("a dark one is on the display, whole", until(lambda: now_shown() in NIGHT_WANTED[20:] and shown_at() != AT_HOME, 15000), spots()); Screens.on_write = None
    check("nothing in between is shown", not bad and not map_lines("softly"), bad[:3]); Screens.slow = None; Map.on = False; quits(); around()


def hides(): Screens.kept = Screens.reg[ORDER_A]; Screens.reg[ORDER_A] = 0
def shows_again(): Screens.reg[ORDER_A] = Screens.kept


def gaugepause():
    """the car takes its map off the driver display: the iPhone is told to stop drawing its own, and to go on when it is back"""
    map_shows(); n = len(lib.phone.commands); hides(); advance(1500); shows_again(); advance(3000); check("for a moment: nothing is told", len(lib.phone.commands) == n, lib.phone.commands[n:]); hides(); check("for longer: the iPhone is told to stop", until(lambda: len(lib.phone.commands) > n, 5000) and lib.phone.commands[-1][2] == {"type": "stopUI", "params": {"uuid": MAP_UUID}}, lib.phone.commands[n:])
    Map.on = False; advance(20000); check("once, and nothing else is asked for meanwhile", len(lib.phone.commands) == n + 1 and map_state() == MAP_SHOWS, (lib.phone.commands[n:], props)); check("the display stays ours, so that the end is seen", shown_at() != AT_HOME and Screens.opens != Screens.closed)
    shows_again(); check("the car shows its map again: the iPhone is told to go on, within a second", until(lambda: len(lib.phone.commands) > n + 1, 900) and lib.phone.commands[-1][2] == {"type": "showUI", "params": {"uuid": MAP_UUID, "url": FIRST_URL}}, lib.phone.commands[n:]); Map.on = True; map_goes_on(); advance(1000); check("the map goes on, and no whole picture was needed", map_state() == MAP_SHOWS and is_map() and len(lib.phone.commands) == n + 2, lib.phone.commands[n:])
    check("the log says how long that took", map_lines("the first picture after the pause")); map_tap(0); check("the car's map is there", until(given_back, 1500)); Map.on = False; quits(); around()


def paused(): map_shows(); hides(); check("the iPhone is told to stop", until(lambda: told_of("stopUI"), 5000)); Map.on = False; advance(500)


def gaugepausesilent():
    """after the pause nothing comes: the last picture is old, so it must not stay"""
    paused(); n = len(lib.phone.commands); advance(10000); shows_again(); check("a whole picture is asked for", until(lambda: told_of("forceKeyFrame", n), 4000), lib.phone.commands[n:]); check("the car's map is back", until(lambda: shown_at() == AT_HOME, 3000) and until(given_back, 500), (shown_at(), props))
    Map.clip, Map.sent, Map.on = CLIP, 0, True; map_goes_on(); check("one comes: our map again", until(lambda: map_state() == MAP_SHOWS and is_map(), 3000), props); m = len(told_of("forceKeyFrame")); advance(15000); check("and nothing more is asked for", len(told_of("forceKeyFrame")) == m, told_of("forceKeyFrame")); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugepauselook():
    """another choice during the pause: it counts at its end"""
    paused(); n = len(lib.phone.commands); press(15, 2); advance(2000); check("nothing is told yet", len(lib.phone.commands) == n, lib.phone.commands[n:]); shows_again(); check("then the iPhone hears it, once", until(lambda: len(lib.phone.commands) > n, 1500) and (advance(700) or told_of("showUI", n) == ["maps:/car/instrumentcluster/instructioncard?showETA=yes&maneuverLayout=topAligned"]), lib.phone.commands[n:]); quits(); around()


def gaugepausestop():
    """the test ends in the pause: the iPhone draws again, for the next test"""
    paused(); n = len(lib.phone.commands); map_tap(0); check("it is told to go on", until(lambda: told_of("showUI", n), 1500), lib.phone.commands[n:]); check("the car's own is all there", until(lambda: shown_at() == AT_HOME and not noted(), 1500)); shows_again(); Map.clip, Map.sent, Map.on = CLIP, 0, True; map_goes_on(); map_tap(); check("the next test has the map", until(lambda: map_state() == MAP_SHOWS and is_map(), 9000), props); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugepauseends():
    """an iPhone ends the stream instead of only stopping: that is not tried again with it"""
    paused(); desk_windows.hangs_up(lib, Map.line); check("the car's map is its own again", until(lambda: shown_at() == AT_HOME, 3000), shown_at()); shows_again(); advance(1000); map_opens(); check("a new stream: the map is there", until(lambda: map_state() == MAP_SHOWS and is_map(), 4000), props)
    n = len(told_of("stopUI")); hides(); advance(9000); check("hidden again: the iPhone is left alone", len(told_of("stopUI")) == n and map_lines("no other pause"), told_of("stopUI")); shows_again(); advance(500); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugepauseunplugged():
    """unplugged in the pause: the next connection knows nothing of it"""
    paused(); unplug(); advance(2000); shows_again(); advance(500); connect(); check("connected again", on_screen(), props); map_opens(); check("the map is there, and the iPhone was told of its look only", until(lambda: map_state() == MAP_SHOWS and is_map(), 4000) and not told_of("stopUI"), (props, lib.phone.commands)); hides(); check("AND IT CAN BE TOLD TO STOP AGAIN", until(lambda: told_of("stopUI"), 5000), lib.phone.commands); shows_again(); advance(500); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugeload():
    """the log says which programs have the processor, before the iPhone's map and with it"""
    map_shows(); advance(22000); shares = [x for x in the_log().splitlines() if "[load] in " in x]; name = running[-1]
    check("a line before the map, and one for each ten seconds of it", 2 <= len(shares) <= 5, shares); first = [re.search(r"all (\d+); (\S+) (\d+)", x) for x in shares]; check("the busiest program comes first, with its share of one core", all(m and m[2] == name and 57 <= int(m[3]) <= 64 for m in first), shares)
    first = [re.search(r"started, (\d+) ms.*all (\d+); (\S+) (\d+)", x) for x in the_log().splitlines() if "[load] since the unit started" in x]; check("the first report is about all the time since the unit started", len(first) == 1 and first[0][3] == name and 57 <= int(first[0][4]) <= 64, first)
    check("and the thread in it, with its priority", all(re.search(r"%s/%x \d+ \(%d\)" % (re.escape(name), 0x2000 + 3 * len(running) - 1, 200 + 3 * len(running) - 1), x) for x in the_log().splitlines() if "the busiest threads" in x), [x for x in the_log().splitlines() if "[load]" in x][-3:]); check("the time between two pictures is in the log", all(0 < int(re.search(r"between two on the display (\d+) ms", x)[1]) < 400 for x in map_lines("pictures came")) and map_lines("pictures came"), map_lines("pictures came")); check("one that does not say its time is counted", "1 of them do not say their time" in the_log()); Map.on = False; quits(); around()


def gaugemiddle():
    """CarPlay's own pictures wait: the map gives way for a moment at each picture, and goes on"""
    map_shows(); Graph.set(Graph.WAITING, 12); advance(4000); check("it is still there", map_state() == MAP_SHOWS and is_map(), props); Map.on = False; quits(); around()


def lost_under(over_it):
    map_shows(); big = with_length(b"\x41" + over_it); Map.on = False
    for i in range(5): sends(big); lib.let_run(60)
    n = len(lib.phone.commands); Map.on = True; soon_done.append((now + Map.gap, map_goes_on)); Map.sent = 5; check("the iPhone is asked for one", until(lambda: len(lib.phone.commands) > n, 3000), lib.phone.commands); check("a map that stands still would look as if it were true: the car's comes back", until(lambda: map_state() == MAP_SHOWS or shown_at() == AT_HOME, 5000))
    check("the whole one comes, and the map is right again", until(lambda: map_state() == MAP_SHOWS and is_map(), 6000), (props, map_lines("")[-4:])); check("it was noticed as such, not only because it was late", "[gauge] a picture is missing" in the_log()); check("that is in the log", re.search("not read in time [1-9]", "".join(map_lines("so far"))) or until(lambda: re.search("not read in time [1-9]", "".join(map_lines("so far"))), 6000)); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugelost():
    """the app does not get to read for a while, and the ring goes round: a whole picture is needed"""
    lost_under(noise(300000, 9))


def gaugelostzeros():
    """the same, and what is there now looks like the beginning of a picture"""
    lost_under(bytes(300000))


def gaugestill():
    """a picture is broken, and no whole one comes: after three seconds the car's map is back"""
    map_shows(clip=CLIP[:1] + CLIP[1:20] + [with_length(b"\x41" + noise(900, 3))] + CLIP[21:] * 40); check("the car's map comes back", until(lambda: shown_at() == AT_HOME, 6000) and until(given_back, 500), (props, map_lines("")[-4:])); check("nothing wrong was on show, and the page says that it waits", until(lambda: map_state() == MAP_COMES, 500), props)
    n = [c[2]["type"] for c in lib.phone.commands].count("forceKeyFrame"); advance(20000); m = [c[2]["type"] for c in lib.phone.commands].count("forceKeyFrame"); check("a whole one is asked for, every ten seconds at most", n == 1 and 2 <= m <= 3, (n, m)); sends(CLIP[0]); check("one comes, and the map is there", until(lambda: map_state() == MAP_SHOWS, 2000), props); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugeanew():
    """a new stream begins, and its whole picture is missing: what is left of the last one must not stay"""
    map_shows(); Map.on = False; advance(200); n = len(lib.phone.commands); map_opens(clip=CLIP[1:]); check("the car's map comes back", until(lambda: shown_at() == AT_HOME, 5000) and until(given_back, 500), (props, map_lines("")[-4:])); advance(1500); check("and a whole one is asked for", len(lib.phone.commands) > n and map_state() == MAP_COMES, props)
    sends(CLIP[0]); Map.clip, Map.sent = CLIP, 1; check("one comes, and the map is there", until(lambda: map_state() == MAP_SHOWS and is_map(), 2000), props); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugeunread():
    """the settings cannot be read when they come: our code in DiPO.exe has kept them"""
    map_ready(); Unread.size = len(SETTINGS); map_opens(); check("the map comes all the same", until(lambda: map_state() == MAP_SHOWS and is_map(), 14000) and not Unread.size, (props, Unread.size, map_lines("")[-5:])); expected_errors.add(STORY); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugeempty():
    """a record without a picture in it is no damage"""
    map_shows(); n = len(lib.phone.commands); sends(with_length(b"\x06" + b"\5\4abcd\x80")); advance(1500); check("the map goes on, and nothing is asked for", map_state() == MAP_SHOWS and is_map() and len(lib.phone.commands) == n and not map_lines("is needed"), (props, map_lines("")[-3:])); Map.on = False; quits(); around()


def gaugenever():
    """pictures, and never a whole one"""
    expected_errors.add(STORY); map_ready(); map_opens(clip=CLIP[1:]); advance(55000); check("for a minute it is tried", map_state() == MAP_COMES and not Screens.opens, props); check("then the page says that it cannot be shown", until(lambda: map_state() == NO_DECODER_, 9000) and not Screens.opens, props); Map.on = False; quits(); around()


def gaugesettings():
    """settings that make no sense"""
    expected_errors.add(STORY); map_ready(); map_opens(settings=b"\1\x64\0\x1e\xff\xe1\xff\xff\1\2"); advance(5000); check("nothing is shown, and nothing breaks", map_state() == MAP_COMES and not Screens.opens and map_lines("settings that cannot be read"), props); Map.on = False; quits(); around()


def gaugenone():
    """an iPhone that never sends a map"""
    map_ready(); advance(50000); check("it is waited for", map_state() == MAP_ASKED, props); check("then the page says that none came", until(lambda: map_state() == MAP_NONE, 15000) and props["live"] == 2 and until(own, 5000), props); fps = lambda: Phone.told[-1]["displays"][1]["maxFPS"]; check("it was told 15 pictures a second", fps() == 15, fps()); unplug(); advance(3000); map_tap(); connect(); check("connected again", on_screen(), props); check("the next time it is told 30", fps() == 30, fps()); quits(); around()


def gaugestop():
    """nothing of the page over CarPlay takes a finger in the map test: in the car nobody saw that there was something"""
    swiped = lambda x, y: (Car.touches.clear(), Car.touch(1, *[(10 + x, 56 + y + 5 * i) for i in range(12)]), advance(1500), len(Car.touches))[-1]
    map_shows(); check("ALL OF THE PICTURE IS THE IPHONE'S", all(swiped(x, y) > 5 for x, y in ((320, 20), (720, 20), (320, 100), (720, 190), (500, 380), (200, 20))), Car.touches); map_tap(0); until(lambda: map_state() == MAP_OVER, 1000); check("after the end, too", swiped(320, 20) > 5, Car.touches); Map.on = False; quits(); around()


def gaugemenu():
    """as the owner does it: the home button, back to the page, and there the keys for the map, while CarPlay is not on the screen"""
    map_shows(); place(3); press(2, 0); advance(2000); place(4); advance(1000); check("the page is there, and the map stays", props["live"] < 1 and map_state() == MAP_SHOWS and is_map(), props); n, sent = len(lib.phone.commands), Map.sent
    press(14, 1); advance(500); press(15, 1); advance(700); press(17, 1); advance(700); told = [(c[2]["type"], c[2]["params"].get("url")) for c in lib.phone.commands[n:]]
    check("EACH KEY COUNTS", told == [("changeMapZoomLevel", None), ("showUI", "maps:/car/instrumentcluster/map?showETA=yes&maneuverLayout=topAligned"), ("showUI", "maps:/car/instrumentcluster/map?showETA=yes&maneuverLayout=topAligned&showCompass=yes")], told)
    check("and the map goes on", map_state() == MAP_SHOWS and is_map() and Map.sent > sent + 20, (props, Map.sent)); press(2, 1); check("CarPlay again, from there", on_screen() and is_map(), props); place(3); press(2, 0); advance(1500); place(4); advance(1000); map_tap(0); check("and the end", until(given_back, 1500) and until(lambda: map_state() == MAP_OVER, 1000), props); Map.on = False; quits(); around()


over_lines = lambda: re.findall(r"\[over\] ([^\r\n]*)", the_log())
def page_layer(solid, bar=True):
    """what the unit has made of the page: with the label in it, or not"""
    for at in address(1):
        m = bytearray(PICTURE_BYTES)
        for y in range(PICTURE_BYTES // 4 // 768):
            if bar and y < 56: m[4 * 768 * y:4 * 768 * (y + 1)] = st.pack("<I", 0xFF000000) * 768
            if y >= 156: m[4 * 768 * y:4 * 768 * (y + 1)] = st.pack("<I", 0x00102030) * 768      # see-through, whatever its color
            if solid and 68 <= y < 144: m[4 * (768 * y + 516):4 * (768 * y + 746)] = st.pack("<I", 0xFF131315) * 230
        Screens.memory[at] = Screens.memory.get(at, bytearray()); uc.mem_write(in_memory(at), bytes(m)); Screens.memory[at][:] = m


def gaugelabel():
    """the page's label over CarPlay: the log says whether the display has it"""
    page_layer(True); map_shows(); check("without the label nobody looks", over_lines() == []); press(19, 1); advance(2000); check("not at once: the unit may still be at it", over_lines() == []); advance(2000); said = over_lines()
    check("the order of the layers, and the page's", said[0] == "orders 20 and 50001; layer 1: 768 x 1024 at 0,0, row 768, mode 5001, alpha 0, pictures at 7a500000 and 7a800000", said[:1]); both = ["our label: 256 of 256 dots are not see-through, the first is ff131315", "CarPlay: 0 of 256 dots are not see-through, the first is 00102030", "the unit's own bar: 256 of 256 dots are not see-through, the first is ff000000"]
    check("THE LABEL IS IN ITS MEMORY, CARPLAY'S PLACE IS SEE-THROUGH, THE UNIT'S BAR IS THERE", said[1:] == ["picture %d, %s" % (n, x) for n in (1, 2) for x in both], said[1:]); advance(8000); check("once is enough", over_lines() == said); press(19, 0); advance(500)
    page_layer(False); press(19, 1); advance(4000); check("the next time anew: it is not there", len(over_lines()) == 2 * len(said) and over_lines()[len(said) + 1] == "picture 1, our label: 0 of 256 dots are not see-through, the first is 00000000", over_lines()[len(said):]); press(19, 0); check("nothing was written there", all(now_there(at) == bytes(Screens.memory[at]) for at in address(1)))
    check("the map goes on", map_state() == MAP_SHOWS and is_map(), props); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugelabelkept():
    """memory that can be had only in the way that keeps it: the label is looked for once. Else some times, and then no more"""
    page_layer(True); map_shows(); label = lambda: (press(19, 1), advance(3600), press(19, 0), advance(300)); Screens.first_way = False; label(); check("looked for, in both pictures", len(over_lines()) == 7, over_lines()); label(); label(); check("AND NEVER AGAIN, AS EACH TIME WOULD KEEP MORE", len(over_lines()) == 7, over_lines()); Screens.first_way = True
    check("the map goes on", map_state() == MAP_SHOWS and is_map(), props); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugelabelmany():
    page_layer(True); map_shows()
    for _ in range(9): press(19, 1); advance(3600); press(19, 0); advance(300)
    check("six times, and no more", len([x for x in over_lines() if x.startswith("orders")]) == 6, len(over_lines())); check("each one is given back", not [x for x in over_lines() if "cannot" in x] and map_state() == MAP_SHOWS and is_map(), props); Map.on = False; quits(); around()


def gaugelabelnot():
    """a page that is not where it was: said, and nothing is read"""
    was = {i: Screens.reg[LAYER_1 + i] for i in range(12)}; map_shows(); Screens.reg[LAYER_1 + 3] = 640; press(19, 1); advance(4000); check("another size: said, and that is all", over_lines()[1:] == ["this is not the layer that the page was in"], over_lines()); press(19, 0); advance(500); Screens.reg.update({LAYER_1 + i: x for i, x in was.items()})
    press(19, 1); advance(1000); press(19, 0); advance(4000); check("the label is gone before that: nobody looks", len(over_lines()) == 2, over_lines()); check("the map goes on", map_state() == MAP_SHOWS and is_map(), props); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugeafter():
    """one test after the other, in the same DiPO.exe: each iPhone hears only of the one that is on"""
    ready(); tap(0); check("the resize test ends", until(own, 5000) and state() == 0, props); map_tap(); check("the map test begins; the iPhone that is there was not told of it", map_state() == WAITS and len(Rooms.all) == 1, (props, Rooms.all))
    unplug(); advance(1000); connect(); check("connected again", on_screen() and until(lambda: map_state() == MAP_ASKED, 1500) and len(Phone.told[-1]["displays"]) == 2 and "viewAreas" not in Phone.told[-1]["displays"][0], Phone.told[-1]); map_opens(); check("the map comes", until(lambda: map_state() == MAP_SHOWS, 4000), props)
    tap(1); check("the resize test in the middle of it: the map test ends first, with its question", until(lambda: state() == WAITS, 5000) and map_state() == MAP_OVER and until(given_back, 1500), props); Map.on = False; unplug(); advance(1000); connect(); check("and the next iPhone knows the areas, and no second screen", on_screen() and until(lambda: state() == READY, 1500) and len(Phone.told[-1]["displays"]) == 1, Phone.told[-1])
    before_ = len(re.findall(r"\[resize\] infos", the_log())); advance(3000); check("the log is not flooded", len(re.findall(r"\[resize\] infos", the_log())) - before_ < 3, before_); quits(); around()


def gaugenopicture():
    expected_errors.add(STORY); Phone.stays = False; begins(); map_tap(); connect(); advance(40000); check("the iPhone leaves each time it is told", map_state() in (WAITS, MAP_ASKED), props); check("then the test ends by itself, and says so", until(lambda: map_state() == NO_PICTURE, 40000), props); Phone.stays = True
    check("the next time it hears nothing of it, and stays", until(own, 1500) and on_screen() and len(Phone.told[-1]["displays"]) == 1, props); quits(); around()


def gaugeended():
    """the car's CarPlay program ends"""
    expected_errors.add(STORY); map_shows(); Map.on = False; Car.lives = False; running.remove("DiPO.exe"); check("the page of the map test says so, not that of the other", until(lambda: map_state() == ENDED, 9000) and state() == 0, props); check("and the car's map is there", until(given_back, 1500), shown_at())


def gaugelooknew():
    """a choice, and then the car's CarPlay program starts anew: our new code in it does not know the choice until it is told again"""
    expected_errors.add(STORY); map_shows(); press(15, 2); advance(700); check("chosen", "/instructioncard?" in told_of("showUI")[-1], told_of("showUI")); unplug(); Map.on = False; advance(1500); Car.lives = False; running.remove("DiPO.exe"); check("the program ends", until(lambda: map_state() == ENDED, 9000), props)
    old = lib.pointers()[0]; lib.w32(lib.server + 0x1C, lib.lib + OWN_INFO, lib.r32(lib.server + 0x20), lib.lib + OWN_SESSION)      # a new one: the library's own functions, and nothing of ours in its memory
    for a, n in Rooms.all.items(): lib.uc.mem_write(a, bytes(n))
    Car.lives = True; running.insert(2, "DiPO.exe"); Car.stop(); begin_again(); advance(1500); map_tap(); connect(); check("the picture comes", on_screen(), props); advance(300); check("THE IPHONE HEARS THE CHOICE WHEN IT CONNECTS", "/instructioncard?" in Phone.told[-1]["displays"][1]["initialURL"], Phone.told[-1]["displays"][1]); quits(); around()


def gaugewaits():
    """unplugged before a map came: the next connection has a whole minute again"""
    map_ready(); advance(40000); unplug(); advance(30000); check("nobody is there: it waits, and does not say that none came", map_state() == WAITS, props); connect(); check("connected again", on_screen(), props); advance(40000); check("it is waited for", map_state() == MAP_ASKED, props)
    check("a minute in all, then it says so", until(lambda: map_state() == MAP_NONE, 25000), props); quits(); around()


def gaugeround():
    """pictures that lie at the end of the ring and, with their other half, at the beginning: some hundred seconds of map"""
    map_shows(); advance(90000 if len(CLIP) else 0); check("each was read whole", map_state() == MAP_SHOWS and is_map() and "not read in time 0 times" in map_lines("so far")[-1] and not map_lines("is needed"), (map_lines("so far")[-1], map_lines("is needed"))); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugeicon():
    """our icon in CarPlay is tapped while the iPhone's map is between the gauges: CarPlay goes, the page with its keys comes, and the map stays; then CarPlay again"""
    map_shows(); check("the iPhone knows the icon beside its second screen", knows_icon() == (True, "Nordlys", OUR_ICON), Phone.told[-1].keys())
    for n in (1, 2):
        check("tapped", taps_icon() and props["homeTaps"] == n, props); press(2, 0); check("CarPlay goes", until(lambda: props["live"] == 0, 3000), props); advance(4000); check("the map stays", map_state() == MAP_SHOWS and is_map(), props)
        Car.menu(Car.OTHER); press(2, 1); check("CarPlay is back", on_screen(), props); advance(1000); check("and the map is still there", map_state() == MAP_SHOWS and is_map(), props)
    Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugedock():
    """the owner's place for the icon bar, with the driver display. Without one the iPhone hears of no areas; a new place counts from the next connection, and so does its end"""
    dock_of = lambda: [a.get("viewAreaStatusBarEdge") for a in Phone.told[-1]["displays"][0].get("viewAreas", [])]
    both = lambda: until(lambda: map_state() == MAP_SHOWS, 4000) and is_map()
    def off(): map_tap(0); check("off: the car's map is there", until(given_back, 1500), shown_at())
    def anew(): Map.on = False; unplug(); advance(1000); connect(); check("connected again", on_screen() and until(lambda: map_state() == MAP_ASKED, 1500), props); map_opens()
    map_shows(); check("by itself: no word about areas", dock_of() == [], dock_of()); off()
    press(20, 2); map_tap(); advance(3000); check("THE IPHONE KNOWS NO PLACE: IT HAS TO CONNECT AGAIN", map_state() == MAP_WAITS and shown_at() == AT_HOME, props)
    anew(); check("both areas say it, beside the second screen", dock_of() == [2] * 2 and len(Phone.told[-1]["displays"]) == 2, Phone.told[-1]["displays"]); check("CarPlay begins in the full one", Phone.told[-1]["displays"][0]["initialViewArea"] == 0, Phone.told[-1]["displays"][0])
    check("AND THE MAP COMES", both(), props); advance(12000); check("it stays, and nobody makes CarPlay smaller", both() and state() == 0 and not told_of("updateViewArea"), (props, told_of("updateViewArea"))); check("the log has it", "dock is to be at the driver's side" in the_log())
    check("the car's own size of the picture", props["pictureHeight"] == 856, props); check("our icon operates", taps_icon()); off()
    press(20, 1); map_tap(); advance(3000); check("another place: connect again", map_state() == MAP_WAITS, props); anew(); check("the new one", dock_of() == [1] * 2 and both(), dock_of()); off()
    press(20, 0); map_tap(); advance(3000); check("no wish any more: connect again", map_state() == MAP_WAITS, props); anew(); check("and nothing is said about areas", dock_of() == [] and both(), dock_of())
    Map.on = False; quits(); check("all is the car's own", given_back()); around()


def gaugenoareas():
    """a place for the icon bar is wished for, and the car's library cannot be told of the areas: the map comes all the same, and nobody is asked to connect again and again"""
    expected_errors.add(STORY); begins(); press(20, 2); map_tap(); connect(); check("the first connection", on_screen(), props); at = desk.App(desk.Car(), os.path.join(ROOT, "tests", "desk", "app.dll")).at["small"]
    unplug(); advance(1000); lib.tap(lib.lib + 0x12134, lambda b: ours() and lib.w32(ours() + at + 8, 0))      # while /info is made, just before our code makes the areas: one without a width is refused
    connect(); check("the picture comes", on_screen() and until(lambda: map_state() == MAP_ASKED, 1500), props); check("(no areas, and the second screen)", len(Phone.told[-1]["displays"]) == 2 and "viewAreas" not in Phone.told[-1]["displays"][0], Phone.told[-1]["displays"])
    map_opens(); check("THE MAP COMES WITHOUT IT", until(lambda: map_state() == MAP_SHOWS, 4000) and is_map(), props); advance(8000); check("and stays", map_state() == MAP_SHOWS and is_map(), props); check("the log says so once", the_log().count("could not be told where the dock is to be") == 1, the_log()[-600:])
    Map.on = False; quits(); check("all is the car's own", given_back()); around()


# ---- view/keep.c: what was chosen is still so at the next start
CHOICES, AUTO, AUTO_AGAIN = HOME + "data\\choices", HOME + "data\\auto-try", HOME + "data\\auto-try-2"
chosen = lambda: open(real(CHOICES)).read() if os.path.exists(real(CHOICES)) else None
marks_there = lambda: (os.path.exists(real(AUTO)), os.path.exists(real(AUTO_AGAIN)))
def begins_with(choices, *marks):
    """an earlier start has left these files"""
    os.makedirs(os.path.dirname(real(CHOICES)), exist_ok=True)
    if choices is not None: open(real(CHOICES), "w").write(choices)
    for name in marks: open(real(name), "w").write("1")
    begins()


def gaugekept():
    """it was on when the app ended, and some other things were chosen: all of that is so again, without a tap"""
    begins_with("11101020"); check("it is on by itself, and waits for the iPhone", map_state() == WAITS, props); check("the page's keys show what is on, and it says what to do", [int(props[k]) for k in ("view", "arrival", "compass", "largeMap", "dock", "smooth", "last")] == [1, 0, 1, 0, 2, 0, 1], props); check("a mark is there from the start", marks_there() == (True, False), marks_there()); advance(21000); check("and goes, as it waits well", marks_there() == (False, False), marks_there())
    connect(); check("CarPlay is there", on_screen(), props); advance(300); told = Phone.told[-1]["displays"]; check("the iPhone is told of it as it was chosen", told[1]["initialURL"] == "maps:/car/instrumentcluster/map?showETA=no&maneuverLayout=topAlignedYes&showCompass=yes".replace("Yes", "") and told[1]["widthPixels"] == 640, told); check("a mark is there while it is new", marks_there() == (True, False), marks_there()); map_opens()
    check("the map is there", until(lambda: map_state() == MAP_SHOWS, 4000) and is_map(), props); check("the mark goes after a minute", until(lambda: marks_there() == (False, False), 61000) and map_state() == MAP_SHOWS, marks_there()); check("nothing was written meanwhile", chosen() == "11101020", chosen()); press(11, 0); check("a tap turns it off, for the next start as well", until(lambda: map_state() == MAP_OVER, 1000) and chosen() == "10101020", chosen()); Map.on = False; quits(); around()


def gaugekeptfirst():
    """the very first start: it is off, and what is tapped for is kept at once"""
    begins(); check("it is off", map_state() == OFF and not int(props.get("last", 0)) and chosen() is None, (props, chosen())); press(18, 1); check("a choice is kept", chosen() == "10010101", chosen()); after = [(press(k, v), chosen())[1] for k, v in ((18, 0), (17, 1), (20, 1), (23, 0), (15, 2), (16, 0), (16, 1))]; check("each of them, at once", after == ["10010001", "10011001", "10011011", "10011010", "10211010", "10201010", "10211010"], after)
    press(15, 0); press(17, 0); press(20, 0); press(11, 1); advance(300); check("and that it is on", chosen() == "11010000", chosen()); connect(); check("CarPlay is there", on_screen(), props); map_opens(); check("the map is there", until(lambda: map_state() == MAP_SHOWS, 4000) and is_map(), props); check("a mark is there", marks_there() == (True, False)); Map.on = False; quits(); check("the app was closed in that minute: no mark stays", marks_there() == (False, False), marks_there()); check("the next start begins with it on", chosen() == "11010000", chosen()); around()


def gaugekeptunplugged():
    """the iPhone is unplugged in the first minute, and then the ignition is turned off"""
    begins_with("11010000"); connect(); on_screen(); map_opens(); check("the map is there", until(lambda: map_state() == MAP_SHOWS, 4000), props); Map.on = False; unplug(); check("no mark stays", until(lambda: marks_there() == (False, False), 3000), marks_there()); quits(); around()


def gaugekeptonce():
    """the last start died with it: one may have been the ignition, so it is on, with another mark"""
    begins_with("11010000", AUTO); check("it is on", map_state() == WAITS, props); connect(); on_screen(); map_opens(); check("the map is there", until(lambda: map_state() == MAP_SHOWS, 4000), props); check("the other mark", marks_there() == (True, True), marks_there()); check("it goes well: both are gone", until(lambda: marks_there() == (False, False), 61000), marks_there()); Map.on = False; quits(); around()


def gaugekepttwice():
    """the last two starts died with it"""
    expected_errors.add(STORY); begins_with("11010000", AUTO, AUTO_AGAIN); check("it is off, and stays off at the next start", map_state() == OFF and chosen() == "10010000" and marks_there() == (False, False), (props, chosen(), marks_there())); connect(); advance(3000); check("the iPhone is told of nothing", len(Phone.told[-1]["displays"]) == 1, Phone.told[-1]); unplug(); advance(1000)
    press(11, 1); advance(300); check("a tap turns it on", map_state() == WAITS and chosen() == "11010000", (props, chosen())); quits(); around()


def gaugekeptcut(): expected_errors.add(STORY); begins_with("11"); check("a file that is cut off: as at the first start", map_state() == OFF and [int(props[k]) for k in ("arrival", "smooth")] == [1, 1], props); quits(); around()
def gaugekeptother(): expected_errors.add(STORY); begins_with("21010000"); check("a file of another version: as at the first start", map_state() == OFF and int(props["smooth"]) == 1, props); quits(); around()
def gaugekeptwrong(): expected_errors.add(STORY); begins_with("11970000"); check("choices that do not exist are left out, the others count", map_state() == WAITS and [int(props[k]) for k in ("view", "arrival", "smooth")] == [0, 1, 0], props); quits(); around()
def gaugesound():
    """who has the sound is in the log each time that it changes: for a driver whose music stops when voice control speaks"""
    begins(); Car.put(0xC9100, 2); connect(); check("CarPlay is there", on_screen(), props); said_ = lambda: [x.split("says that ")[1] for x in the_log().splitlines() if "has the sound" in x]; n = len(said_())
    for who in (1, 2, 1): Car.put(0xC9100, who); advance(500)
    check("each change once", said_()[n:] == ["it has the sound", "the car has the sound", "it has the sound"], said_()); quits(); around()


def gaugekeptwaiting():
    """the app is closed while the iPhone has been asked for its map and has not sent one yet"""
    begins_with("11010000"); connect(); check("CarPlay is there", on_screen(), props); advance(1000); check("a mark is there", marks_there() == (True, False), (marks_there(), props)); quits(); check("no mark stays", marks_there() == (False, False), marks_there()); around()


def gaugekeptdies():
    """the last start died before there was an iPhone, and this one does too: the marks say so at once"""
    begins_with("11010000", AUTO); check("the second mark is there before anything else", marks_there() == (True, True), marks_there()); advance(21000); check("it waits well: only its own mark goes", marks_there() == (True, False), marks_there()); connect(); check("with the iPhone it is there again", until(lambda: marks_there() == (True, True), 2000), marks_there()); quits(); check("closed as it should: that is a good start", marks_there() == (False, False), marks_there()); around()


def gaugekeptold():
    """an old mark, and a start without the driver display that ends as it should"""
    begins_with("10010000", AUTO); check("it is off, and the old mark is still there", map_state() == OFF and marks_there() == (True, False), marks_there()); quits(); check("the old mark is gone", marks_there() == (False, False), marks_there()); around()


def gaugekeptoldoff():
    """an old mark, and the owner turns it off by hand"""
    begins_with("11010000", AUTO); press(11, 0); advance(1000); check("no mark stays", marks_there() == (False, False) and chosen() == "10010000", (marks_there(), chosen())); quits(); around()


def gaugekeptcarends():
    """the car's CarPlay program dies while the map is new: that counts, also if the app is closed as it should afterwards"""
    expected_errors.add(STORY); begins_with("11010000"); connect(); on_screen(); map_opens(); check("the map is there", until(lambda: map_state() == MAP_SHOWS, 4000), props); Map.on = False; Car.lives = False; running.remove("DiPO.exe"); check("it says so", until(lambda: map_state() == ENDED, 9000), props); check("and that is noted at once, as the app may be closed now", "has ended while the driver display was new" in the_log()); Car.lives = True; running.insert(2, "DiPO.exe"); advance(61000); check("the mark stays, and so does the choice", marks_there() == (True, False) and chosen() == "11010000", (marks_there(), chosen())); quits(); check("also when it is closed as it should", marks_there() == (True, False), marks_there()); around()


def gaugekeptcannot():
    """a car whose CarPlay library is another one: it can never go, so it is not tried at each start"""
    expected_errors.add(STORY); lib.text; at = lib.lib + 0x3C8E0; keep = lib.read(at, 4); lib.w32(at, lib.r32(at) ^ 1); begins_with("11010000"); check("it says so", until(lambda: map_state() == OTHER_CAR, 9000), props); check("off at the next start", until(lambda: chosen() == "10010000", 1000) and marks_there() == (False, False), (chosen(), marks_there())); lib.write(at, keep); quits(); around()


def gaugekeptnomap():
    """no map comes, as no map app is open: it ends by itself, and is tried again at the next start"""
    begins_with("11010000"); connect(); on_screen(); check("it ends by itself", until(lambda: map_state() == MAP_NONE, 90000), props); advance(1000); check("no mark stays, and the choice does", marks_there() == (False, False) and chosen() == "11010000", (marks_there(), chosen())); press(21, 1); check("the home tile in its place: off at the next start", until(lambda: chosen() == "10010000", 1000), chosen()); quits(); around()
