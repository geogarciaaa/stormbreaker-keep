"""chip_stories.py - the test with the unit's own video decoder (view/chip.c, view/chip_test.c) in the real app, with a stand-in for its two drivers, for the memory behind them and for the program on
the chip's second processor. test_unit.py runs these stories; it is not a program of its own.   needs: ffmpeg

The stand-in knows what the unit's own DecoderFilterH264.dll asks of CPM1: and VDP1:, and in which shape. Anything else ends the story: another call, another message, a second message before the
first one is answered, input that is not the clip's, byte for byte, a look at memory that has been let go. What comes out of it is what ffmpeg makes of the clips.
So this shows what the app does with each answer, and that it closes what it opened. It does not show what the car's decoder answers: whether it takes a second video is what the test is for."""
import struct as st

OURS, LEFT, RESTART, NO_FILES, NO_RESULT, NO_DRIVER, BUSY, PHONE, NOT_NOW, OFF, RUNS, YES, NO, NO_ROOM, TURNS = range(-9, 6)
BUTTON, WINDOW, FROM, SIZE, MB = 13, 0x90000000, 0x60C00000, 97 << 20, 1 << 20
OPEN, DECODE, CLOSE, PIECE = 0x4104, 0x4105, 0x4107, 0x4108
ANSWER, PIECES = "AVCDECResEvent", ["AVCDECStreamEvent%d" % i for i in range(4)]
TRY, PROVEN, IS_OPEN = HOME + "data\\chip-try", HOME + "data\\chip-two", "\\Temp\\Nemoplay-decoder.open"
HELD, LEFT_ONES = 56, 57                                                  # of tests/fake_graph30.c
MAY_WRITE = re.compile(MAY_WRITE.pattern + r"|\\Temp\\Nemoplay-decoder\.open$", re.I)
ROW, NOTHING, END, BLOCK = 2048, 3, [b"\x0b"], 32      # NOTHING: it wants more input
os.makedirs(real("\\Temp"), exist_ok=True)


def clip(name):
    """the clip as the app has it, and what ffmpeg makes of it: each picture as its rows"""
    d = open(os.path.join(PKG, name), "rb").read(); _, w, h, tw, th, n, _ = st.unpack_from("<7I", d); at, pictures = 28, []
    for _ in range(n):
        units, at, p = st.unpack_from("<I", d, at)[0], at + 12, []
        for _ in range(units): size = st.unpack_from("<I", d, at)[0]; p.append(d[at + 4:at + 4 + size]); at += 4 + (size + 3 & ~3)
        pictures.append(p)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "h264", "-i", "-", "-f", "rawvideo", "-pix_fmt", "nv12", "-"], input=b"".join(b"\0\0\0\1" + u for p in pictures for u in p), stdout=subprocess.PIPE, check=True).stdout
    one = w * h * 3 // 2; assert at == len(d) and len(raw) == n * one
    return {"w": w, "h": h, "told": (tw, th), "in": pictures, "out": [raw[i * one:][:one] for i in range(n)]}


CLIPS = {"main": clip("chip-main.bin"), "map": clip("chip-map.bin"), "both": clip("chip-both.bin")}


class Chip:
    """what the story sets, and what has happened"""
    refuses, two, keeps_part, least_part, main_least, held_back = {(640, 480)}, "takes it", True, 0, 0, 1      # sizes that it refuses; what it does with a second video; whether it keeps to the part; the smallest part that will do, for any video and for CarPlay's; how many pictures it keeps to itself until more comes
    ms = {OPEN: 60, DECODE: 8, CLOSE: 20}
    hangs, slow, refuses_call, refuses_fetch, stuck, no_driver, no_memory, others = None, None, None, None, None, "", None, False      # hangs: (message, the how-manieth); slow: the same, and the ms
    keeps_input, grey = 1, set()      # it lets go of a piece of the input after so many further messages; pictures whose colours are wrong, but not their brightness
    damaged, unwritten, unfinished, bad_answer, on_message = set(), False, 0, {}, None      # damaged: (video, picture)
    drivers, opens, videos, waiting, count, said, mapped, never = [], [], {}, None, {}, [], False, []
    most_open, handles, pieces, ages, shown = 0, 0x100, {}, {}, 0
    keeps, only = 73728, None               # how much it keeps, see shape_for; only(part, size): False: it refuses that
    high, leaves, keeps_last, lost, left = (16, 8), "at the end", False, 0, set()      # how high the blocks of a picture are; when the last pictures come: at the end, with the next empty question, never; the piece that came last is free only with the next one; so many answers say that a picture is lost; events that stay behind
    common, extra = False, None          # whether it gets the common clip right; a place that it writes to besides its pictures: from the beginning of the part, and how many bytes
    lets_in, knocks = "", []             # the drivers that can be opened a second time; which ones that was tried with


RING, UNITS = 0x3C0870, 272
AHEAD, LIST = 0x70000, 0xB00                                                # what is before the first picture, and how long the list after the last one is
def shape_for(size):
    """as in the car: how many pictures it keeps follows the size that it is told. 73728 fits the four sizes that were seen there: 33 for 640x384 and 748x480, 23 for 960x840, 22 for 960x856"""
    rows = size[1] + 31 & ~31; return rows, ROW * rows * 3 // 2 + 0xFFFF & ~0xFFFF, min(33, Chip.keeps // ((size[0] + 15) // 16 * ((size[1] + 15) // 16)))
def takes(size): rows, step, n = shape_for(size); return AHEAD + n * step + LIST + RING
up = lambda n: n + 0xFFFF & ~0xFFFF                                       # as the app counts it


class Video:
    def __init__(v, handle_, part, size):
        v.handle, v.part, v.size, v.clip, v.given, v.shown, v.held, v.ended = handle_, part, size, None, 0, 0, [], False
        v.rows, step, n = shape_for(size); begin = part[0] + AHEAD
        v.at = [begin + i * step for i in range(n)]; v.list = begin + n * step; v.ring, v.ring_bytes = v.list + LIST, RING


class Driver:
    def __init__(d, name): d.name = name; Chip.drivers.append(d)
    def close(d): Chip.drivers.remove(d)


def event_comes(name):
    for h, f in files.items():
        if f == "event " + name: events[h] = True


def makes_event():
    global last_error
    name = wstr(arg(3)) if arg(3) else ""
    if name not in [ANSWER] + PIECES: return None
    assert not arg(1) and not arg(2), "an event of another kind than the unit's filter makes"
    there = Chip.others or "event " + name in files.values() or name in Chip.left; r = handle("event " + name); events[r] = False; last_error = 183 if there else 0; return r


def opens_driver():
    global last_error
    name = wstr(arg(0))
    if name not in ("CPM1:", "VDP1:"): return None
    assert (arg(1), arg(2), arg(4), arg(5)) == (0xC0000000, 0, 3, 0x80), "not opened as the unit's filter does it"
    if name in [d.name for d in Chip.drivers]:
        assert not Chip.videos and not Chip.waiting and len(Chip.drivers) == 2, "opened twice: " + name
        Chip.knocks.append(name)
        if name not in Chip.lets_in: last_error = 32; return -1
    if name == Chip.no_driver: last_error = 55; return -1
    return handle(Driver(name))


def driver_call():
    d, what, given, size, out, room = (arg(i) for i in range(6)); assert not arg(7)
    d = files[d]; assert isinstance(d, Driver), "the call goes to something else"
    if Chip.stuck and Chip.count.get(DECODE, 0) >= Chip.stuck: return pause("Sleep", now + 10 ** 7, then=lambda: 1)
    return memory_call(what, given, size, out, room) if d.name == "VDP1:" else message_call(what, given, size, out, room)


def memory_call(what, given, size, out, room):
    global last_error
    if what == 0x13DE:
        assert Chip.mapped and not (given or size or out or room); Chip.mapped = False; uc.mem_protect(WINDOW, SIZE, 0); return 1
    assert not given and not size and room == 4 and what in (0x13D7, 0x13D8, 0x13DC), "the memory's driver is asked for something else: %x" % what
    if what == Chip.no_memory: last_error = 8; return 0
    if what == 0x13DC:
        assert not Chip.mapped; Chip.mapped = True
        if not Chip.shown: uc.mem_map(WINDOW, SIZE); Chip.shown = 1
        else: uc.mem_protect(WINDOW, SIZE, 3)
    w32(out, {0x13D7: FROM, 0x13D8: SIZE, 0x13DC: WINDOW}[what]); return 1


here = lambda at: WINDOW + at - FROM


def message_call(what, given, size, out, room):
    global last_error
    assert size == 28 and what in (1, 2), "a call that the unit's filter does not know: %d" % what
    task, number, name, one, also, body, n = st.unpack("<7I", uc.mem_read(given, 28)); assert (task, one, also) == (0x41, 1, 1), (task, one, also)
    piece = number - PIECE; assert wstr(name) == (PIECES[piece] if 0 <= piece < 4 else ANSWER), "message %x with the event %s" % (number, wstr(name))
    if what == 2:
        assert room == 24; _, _, _, _, to, most = st.unpack("<6I", uc.mem_read(out, 24))
        if Chip.refuses_fetch == number: last_error = 31; return 0
        if 0 <= piece < 4: assert most == 4 and Chip.pieces.pop(piece) == "free"; w32(to, 0); return 1
        assert Chip.waiting and Chip.waiting[:1] == [number] and Chip.waiting[1] is not None, "an answer is fetched that is not there"
        assert most == len(Chip.waiting[1]); uc.mem_write(to, Chip.waiting[1]); Chip.waiting = None; return 1
    assert not out and not room; nth = Chip.count[number] = Chip.count.get(number, 0) + 1; Chip.said.append(number)
    if Chip.refuses_call == (number, nth): last_error = 5; return 0
    if Chip.on_message: Chip.on_message(number, nth)
    if 0 <= piece < 4:
        assert not body and not n and piece not in Chip.pieces, "piece %d is still waited for" % piece
        Chip.pieces[piece] = "waits"; Chip.ages[piece] = 0; return 1
    assert not Chip.waiting, "a second message before the first one is answered"
    words = st.unpack("<%dI" % (n // 4), uc.mem_read(body, n)); Chip.waiting = [number, None]
    assert (number, len(words)) in ((OPEN, 7), (DECODE, 6), (CLOSE, 2)), "message %x with %d words" % (number, len(words))
    if Chip.hangs == (number, nth): return 1
    if number == CLOSE: gone = closes(words); answer = lambda: gone
    else: answer = {OPEN: opens_video, DECODE: decodes}[number](words)
    def comes(): Chip.waiting[1] = answer(); event_comes(ANSWER)
    soon_done.append((now + (Chip.slow[2] if Chip.slow and Chip.slow[:2] == (number, nth) else Chip.ms[number]), comes)); return 1


def opens_video(words):
    start, bytes_, w, h, a_second, none, mode = words; assert (none, mode) == (0, 1) and a_second and FROM <= start and start + bytes_ <= FROM + SIZE, words
    Chip.opens.append((start, bytes_, w, h)); bad = lambda r: lambda: st.pack("<60I", r & 0xFFFFFFFF, *[0] * 59)
    if (w, h) in Chip.refuses or bytes_ < Chip.least_part or bytes_ < takes((w, h)) or h == 856 and bytes_ < Chip.main_least or Chip.only and not Chip.only((start, bytes_), (w, h)) or (Chip.videos and Chip.two == "refuses"): return bad(-4)
    part = next(iter(Chip.videos.values()))[0].part if Chip.videos and Chip.two == "same place" else (start, bytes_) if Chip.keeps_part else (FROM, SIZE)
    if not (Chip.videos and Chip.two == "same handle"): Chip.handles += 4
    v = Video(Chip.handles, part, (w, h)); Chip.videos[v.handle] = Chip.videos.get(v.handle, []) + [v]; Chip.most_open = max(Chip.most_open, sum(map(len, Chip.videos.values())))
    answer = [0, v.handle, len(v.at), w + 15 & ~15, v.rows, *(v.at + [0] * 33)[:33], UNITS, v.list, v.ring_bytes, v.ring, *[0] * 18]
    for i, x in Chip.bad_answer.items(): answer[i] = x
    return lambda: st.pack("<60I", *answer)


def closes(words):
    handle_, none = words; assert handle_ in Chip.videos and not none, "it closes something else"
    Chip.videos[handle_].pop(); Chip.videos = {k: v for k, v in Chip.videos.items() if v}; return bytes(8)


def writes(v, at, picture):
    """a picture, as the decoder lays it down"""
    c, data = v.clip, v.clip["out"][picture]; w, h = c["w"], c["h"]; name = next(k for k, x in CLIPS.items() if x is c)
    if Chip.unwritten: return
    if name == "both" and Chip.extra: uc.mem_write(here(v.part[0] + Chip.extra[0]), b"\x33" * Chip.extra[1])
    if (name, picture) in Chip.grey or name == "both" and not Chip.common: data = data[:w * h] + b"\x80" * (w * h // 2)
    if (name, picture) in Chip.damaged: data = data[:w * 200] + b"\x80" * w * 16 + data[w * 216:]
    def rows(first, last):
        for r in range(first, last):
            base, y, high = (at, r, Chip.high[0]) if r < h else (at + v.rows * ROW, r - h, Chip.high[1])
            for x in range(0, w, BLOCK): uc.mem_write(here(base) + y // high * high * ROW + x * high + y % high * BLOCK, data[r * w + x:r * w + min(x + BLOCK, w)])
    all_ = h * 3 // 2
    if Chip.unfinished: rows(0, all_ // 2); soon_done.append((now + Chip.unfinished, lambda: Chip.mapped and rows(all_ // 2, all_)))
    else: rows(0, all_)


def decodes(words):
    handle_, piece, n, first, at_once, none = words; assert (at_once, none) == (1, 0) and handle_ in Chip.videos, words
    v, new = Chip.videos[handle_][-1], []; reply = lambda result, code, pictures: lambda: st.pack("<187I", result & 0xFFFFFFFF, len(pictures), *(x for p in (pictures + [None] * 33)[:33] for x in ([p, 0, 0, 0, 0] if p is not None else [0] * 5)), *[0] * 18, code & 0xFFFFFFFF, 0)
    for i in [i for i, x in Chip.pieces.items() if x == "waits" and not (n and i == piece)]:
        Chip.ages[i] += 1
        if Chip.ages[i] >= Chip.keeps_input and not (Chip.keeps_last and not n): let_go(i)
    if n:
        assert Chip.pieces.get(piece) == "waits", "the decoder was not told to say when piece %d is free" % piece
        assert v.list <= first and first + 8 * n <= v.list + UNITS * 8 and not first % 4; got = []
        for i in range(n):
            size, at = u32(here(first) + 8 * i), u32(here(first) + 8 * i + 4); assert v.ring <= at and at + size <= v.ring + v.ring_bytes, "input that is not in the ring: %x" % at
            got.append(bytes(uc.mem_read(here(at), size)))
        assert not v.ended, "input after the end"
        if got == END: v.ended = True
        else:
            if v.clip is None: v.clip = next(c for c in CLIPS.values() if c["in"][0] == got)
            assert got == v.clip["in"][v.given], "not the clip's picture %d" % v.given
            v.held.append(v.given); v.given += 1
        if not Chip.held_back: let_go(piece)
        ready = len(v.held) - (0 if v.ended and Chip.leaves == "at the end" else Chip.held_back)
    else: assert not piece and not first; ready = len(v.held) if v.ended and Chip.leaves == "when asked" else 0
    for _ in range(max(ready, 0)): k = v.held.pop(0); i = (len(v.at) - 1 - v.shown) % len(v.at); v.shown += 1; new.append((i, k))
    if Chip.decode_result and Chip.decode_result(v, v.given): return reply(-5, 77, [])
    says_lost = bool(n and not new and Chip.lost); Chip.lost -= says_lost
    def answer():
        for i, k in new: writes(v, v.at[i], k)
        return reply(LOST if says_lost else NOTHING if not new else 0, 0 if new else -12, [i for i, _ in new])()
    return answer


Chip.decode_result = None
LOST = -2
def let_go(i): Chip.pieces[i] = "free"; soon_done.append((now + 1, lambda: event_comes(PIECES[i])))
def runs_out():
    """what CloseHandle of CPM1: means for messages that nobody waits for any more"""
    if not Chip.drivers: Chip.left |= {PIECES[i] for i in Chip.pieces}; Chip.pieces.clear()


Driver.close = lambda d, was=Driver.close: (was(d), runs_out())
more.update({"CreateEventW": makes_event, "CreateFileW": opens_driver, "DeviceIoControl": driver_call})
says = lambda: props.get("chip")
lines = lambda what: [x for x in the_log().splitlines() if "[chip]" in x and what in x]
tap_chip = lambda on=1: press(BUTTON, on)
marks = lambda: (os.path.exists(real(TRY)), os.path.exists(real(IS_OPEN)))
proven = lambda: os.path.exists(real(PROVEN))
let_go_of_all = lambda: not Chip.drivers and not Chip.mapped and not any(isinstance(f, str) and "AVCDEC" in f for f in files.values())
all_closed = lambda: let_go_of_all() and not Chip.videos and not Chip.waiting
CLEAN, KEPT = (False, False), (True, True)


def over(ms=20000):
    advance(250); return until(lambda: says() not in (RUNS, None), ms)      # the page is told five times a second


def opened(app=lambda: None):
    start(before=app); place(4); advance(900)


def result(what, is_, ms=20000):
    check(what, over(ms) and says() == is_ and all_closed() and marks() == CLEAN and proven() == (is_ == YES), (says(), marks(), Chip.videos, Chip.drivers, lines("")[-12:]))


def quits_now(ms=16000):
    timers.clear(); threads.append(gui); gui.wake, gui.then = now, lambda: 0; advance(ms); return "exit 0" in the_log()


def chipdoors():
    """both drivers can be opened a second time: only the log says so"""
    opened(); Chip.lets_in = "CPM1: VDP1:"; tap_chip(); result("the same answer, and all is closed", YES); check("the log has it", Chip.knocks == ["CPM1:", "VDP1:"] and len(lines("lets in A SECOND ONE")) == 2, lines("lets in"))


def chipyes():
    """the decoder takes both. It keeps one picture to itself until the next one comes, as was seen in this car"""
    opened(); check("the decoder is left alone until a tap", not Chip.drivers and not Chip.said and says() == OFF and marks() == CLEAN, (Chip.said, props)); began = now
    tap_chip(); advance(700); check("the page says that it runs, and the two marks are on the disk", says() == RUNS and marks() == KEPT, (props, marks())); result("two at the same time: yes, and all is closed", YES); took = now - began
    main, small, wide = (960, 856), (640, 384), (1280, 856); part = up(takes(small)) + (SIZE - up(takes(wide)) - up(takes(small))) // 2 & ~(MB - 1); top = FROM + SIZE - part
    check("(as in the car, both do not fit, and told as wider ones they do)", takes(main) + takes(small) > SIZE > takes(wide) + takes(small), (takes(main), takes(small), takes(wide)))
    steps = [(FROM, SIZE, *main), (FROM, SIZE, *main), (FROM, SIZE, *small), (FROM, SIZE, *wide), (FROM, SIZE, 1280, 384), (top, part, *small), (FROM, SIZE - part, *wide), (top, part, *small), (FROM, SIZE, *main)]
    check("the steps: CarPlay's alone, the common clip, which this decoder gets wrong; then each alone, each told as wider, the map in the upper part, CarPlay's in the rest and the map's beside it, CarPlay's alone", Chip.opens == steps, Chip.opens)
    check("the log says how much each takes, and how fast a picture is copied", lines("told 960 x 856: right, %d kB of %d kB, 22 pictures" % (up(takes(main)) >> 10, SIZE >> 10)) and lines("told 1280 x 856: right, %d kB" % (up(takes(wide)) >> 10)) and lines("both together take %d kB" % (up(takes(main)) + up(takes(small)) >> 10)) and len(lines("copied in pieces of 64")) == len(lines("the unit's own memcpy")) == 1, lines("told"))
    check("two were open once, and never more", Chip.most_open == 2, Chip.most_open)
    check("the log says how it went", len(lines("30 pictures given, 30 came, 30 right, 0 wrong, 0 left out")) == 1 and len(lines("44 pictures given, 44 came, 44 right")) == 1 and len(lines("10 pictures given, 10 came, 10 right")) == 6 and lines("THE SECOND VIDEO IS TAKEN") and lines("the decoder's memory: 97 MB (6100000 bytes) from 60c00000") and lines("30 turns in"), lines("given"))
    check("each driver is asked once whether it lets in somebody else as well, and the log has its no", Chip.knocks == ["CPM1:", "VDP1:"] and len(lines("lets in ONE AT A TIME, error 32")) == 2, (Chip.knocks, lines("lets in")))
    check("it is over in good time", took < 10000 and "YES, it takes two" in the_log(), took); print("      the test took %d ms here, with %d ms for each picture" % (took, Chip.ms[DECODE])); n = len(Chip.opens)
    advance(5000); check("and nothing more is asked", len(Chip.opens) == n); tap_chip(); check("it can be done again", over() and says() == YES and all_closed() and len(Chip.opens) == 2 * n, props)


def chipcommon():
    """the common clip comes out right: two videos in one. So nothing else is asked"""
    opened(); Chip.common = True; Chip.extra = 70 * MB + 5000, 9000; began = now; tap_chip(); result("two videos in one, and all is closed", TURNS); took = now - began; main = (960, 856)
    check("three steps: CarPlay's alone, the common one, CarPlay's once more", Chip.opens == [(FROM, SIZE, *main)] * 3 and Chip.most_open == 1, Chip.opens); check("the log says so", lines("TWO VIDEOS IN ONE, IN TURNS: RIGHT") and len(lines("60 pictures given, 60 came, 60 right, 0 wrong, 0 left out")) == 1 and lines("at most 1 behind"), lines("given"))
    kb = lambda n: n // 4096 * 4; rows, step, n = shape_for(main); parts = [tuple(map(int, re.findall(r"(\d+) kB", x))) for x in lines("written to: from")]; last = AHEAD + (n - 1) * step + ROW * (rows + CLIPS["both"]["h"] // 2)
    check("and which pages were written to: the pictures, and what is far behind them, but not its input, which is the app's", parts[0] == (kb(AHEAD), kb(last - 1) + 4) and len(parts) == 2 and parts[-1] == (kb(Chip.extra[0]), kb(sum(Chip.extra) - 1) + 4), parts); check("it is over in good time", took < 9000, took); print("      the test took %d ms here" % took)
    Chip.common = False; tap_chip(); result("another time it may be wrong: then the older question is asked", YES)


def chipcommonone():
    """one picture of the common clip is wrong, or it is refused: that is not a yes"""
    expected_errors.add(STORY); opened(); Chip.common = True; Chip.damaged = {("both", 31)}; tap_chip(); result("the older question", YES); check("the log says which one", lines("TWO VIDEOS IN ONE, IN TURNS: NOT RIGHT") and lines("60 came, 59 right, 1 wrong") and lines("picture 31, at"), lines("wrong"))
    Chip.damaged = set(); Chip.decode_result = lambda v, n: v.clip is CLIPS["both"]; tap_chip(); result("refused: the same", YES)


def chipleast():
    """there is no room for two: the least memory for one is looked for"""
    opened(); Chip.only = lambda part, size: part[0] == FROM; Chip.main_least = 71 * MB + 5; tap_chip(); result("no room", NO_ROOM); line = lines("it opens with")
    check("found, to a sixteenth of a megabyte", len(line) == 1 and [int(x) for x in re.findall(r"with (\d+)", line[0])] == [71 * 1024 + 64, 71 * 1024], line)


def chipleastplace():
    """with less than 80 MB it opens a video, but puts something behind what it was given: that is not one that fits"""
    opened(); Chip.only = lambda part, size: (setattr(Chip, "bad_answer", {41: FROM + SIZE - RING} if part[1] < 80 * MB else {}), part[0] == FROM)[1]; tap_chip(); result("no room", NO_ROOM); line = lines("it opens with")
    check("the least is what it keeps to", len(line) == 1 and [int(x) for x in re.findall(r"with (\d+)", line[0])] == [80 * 1024, 80 * 1024 - 64], line)


def chiplastlook():
    """the map's clip is not right in any way, and after that CarPlay's is not either: the unit has to be restarted, whatever the result would have been"""
    expected_errors.add(STORY); opened(); Chip.decode_result = lambda v, n: v.size[1] != 856 or len(Chip.opens) > 4; tap_chip(); check("the page says to restart", over() and says() == RESTART and lines("the decoder is not as it was before"), (props, lines("")[-5:])); check("both marks stay, and all is closed", marks() == KEPT and all_closed(), marks())


def chipquick():
    """a decoder that gives each picture at once"""
    Chip.held_back = 0; opened(); tap_chip(); result("yes", YES)


def chipblocks():
    """the blocks of the brightness are of another height: each that the car's log allows"""
    opened()
    for n, high in enumerate((32, 24, 48)): Chip.high = high, 8; tap_chip(); result("%d rows" % high, YES); check("the log says so, once", len(lines("A PICTURE IS RIGHT")) == n + 1 and lines("by %d rows, the colours by 8 rows" % high), lines("RIGHT"))


def chiprows():
    """the pictures lie in rows, as every version before 0.1.5 took them to"""
    opened(); Chip.high = 1, 1; tap_chip(); result("yes", YES); check("the log says so", lines("by 1 rows, the colours by 1 rows"), lines("RIGHT"))


def chipshape():
    """they lie in no shape that the app knows: no result, and the log has what one needs to find the shape"""
    opened(); Chip.high = 16, 16; tap_chip(); result("no result", NO_RESULT); check("in good time", "it has taken" not in the_log()); check("no shape is said to be right", not lines("A PICTURE IS RIGHT"))
    w, h, first = CLIPS["main"]["w"], CLIPS["main"]["h"], CLIPS["main"]["out"][0]; lies = {"the brightness at 200": BLOCK, "the brightness at 8000": 16 * w, "the colours at 100": (h + 8) * w}
    bytes_ = lambda what: lines(what + ": ")[0].split(": ")[-1].replace(" ", "")
    for what in ("the brightness at 200", "the brightness at 8000", "the colours at 100"): check("the bytes that tell the shapes apart: " + what, bytes_(what) == first[lies[what]:][:16].hex(), (bytes_(what), first[lies[what]:][:16].hex()))


def chipleaves():
    """a piece of the input stays in the decoder although the video is closed (the car, 28 December 2026: the next step took its event for another program's)"""
    opened(); Chip.keeps_last = True; tap_chip(); result("that is our own: the test goes on", YES); check("the log says so", lines("is there from our own last step") and lines("the decoder has not let go of the pieces") and not lines("another program has the decoder"), lines("event")); check("(it did stay)", Chip.left, Chip.left)
    Chip.keeps_last = False; tap_chip(); result("and a second time", YES); Chip.left.clear(); tap_chip(); result("it is gone", YES); os.remove(real(PROVEN)); Chip.left.add(PIECES[0]); tap_chip(); result("there is one again, and we have left none: that is another program's", BUSY)


def chipfetches():
    """the last answers are fetched before a video is closed, so nothing of ours stays"""
    opened(); Chip.keeps_input = 2; tap_chip(); result("yes", YES); check("nothing has stayed", not Chip.left and not lines("has not let go"), (Chip.left, lines("let go")))


def chiptail():
    """the last picture comes only when it is asked for after the end, or not at all; and an answer says that a picture is lost"""
    opened(); Chip.leaves = "when asked"; tap_chip(); result("asked: yes", YES); check("all came", len(lines("44 pictures given, 44 came, 44 right")) == 1, lines("given")); Chip.leaves = "never"; tap_chip(); result("not at all: yes, as what came was right", YES); check("the log has the number", lines("44 pictures given, 43 came, 43 right"), lines("given"))
    Chip.leaves, Chip.lost = "at the end", 1; tap_chip(); result("lost, it says, and they come all the same", YES); check("counted, once", len(lines("lost, as the decoder says, 1")) == 1, lines("lost, as"))


def chipsecond():
    """a second video is refused. That is the answer which Android Auto+ expects"""
    opened(); Chip.two = "refuses"; tap_chip(); result("no, and all is closed", NO); check("the first one went on, in the lower part and in the upper one", len(lines("14 pictures given, 14 came, 14 right")) == 2 and lines("THE SECOND VIDEO IS NOT TAKEN") and lines("the map's clip, beside it: result -4"), lines("given"))
    Chip.two = "takes it"; tap_chip(); result("another time it may say yes", YES); Chip.two = "refuses"; tap_chip(); result("and no again: then the mark for yes goes", NO)


def chipsame():
    """it says yes, and there is one video all the same"""
    opened(); Chip.two = "same handle"; tap_chip(); result("no", NO); check("nothing is decoded in turns", not lines("turns in") and lines("the two are not apart"), lines(""))


def chipplace():
    """the second one gets the first one's memory"""
    opened(); Chip.two = "same place"; tap_chip(); result("no", NO); check("nothing is decoded in turns", not lines("turns in") and lines("is not in the part from"), lines(""))


def chippart():
    """it does not care which part of the memory it is given"""
    opened(); Chip.keeps_part = False; tap_chip(); result("no room: two would write into each other's pictures", NO_ROOM); check("so a second one is not even opened", Chip.most_open == 1 and len(lines("not in its part of the memory")) > 1, lines("part"))


def chipsmall():
    """the map needs more than what is to spare at first"""
    opened(); Chip.least_part = 47 * MB; tap_chip(); result("both are told as still wider ones, then it gets more, and that is a yes", YES); check("told so", (1920, 856) in [o[2:] for o in Chip.opens] and max(o[1] for o in Chip.opens if o[1] < SIZE and o[3] == 384) >= 47 * MB, Chip.opens)


def chiproom():
    """a decoder that keeps fewer pictures: both fit as they are"""
    opened(); Chip.keeps = 50000; tap_chip(); result("yes", YES); check("no other size is told", {o[2:] for o in Chip.opens} == {(960, 856), (640, 384)}, Chip.opens)


def chiptight():
    """both fit, with a quarter of a megabyte to spare: the parts have to begin at even places all the same"""
    opened(); Chip.keeps = 65000; spare = SIZE - takes((960, 856)) - takes((640, 384)); assert 0 < spare < MB // 2, spare; tap_chip(); result("yes", YES); check("no other size is told, and both parts begin at an even place", {o[2:] for o in Chip.opens} == {(960, 856), (640, 384)} and all(o[0] % 65536 == 0 for o in Chip.opens), Chip.opens)


def chiplower():
    """the map's does not go in the upper part, but in the lower one"""
    opened(); Chip.only = lambda part, size: part[1] == SIZE or (part[0] == FROM) == (size[1] == 384); tap_chip(); result("yes", YES); check("in that order", [o[0] == FROM for o in Chip.opens if o[1] < SIZE] == [False, True, False, True], Chip.opens)


def chipfirst():
    """each video has to begin where the memory begins"""
    opened(); Chip.only = lambda part, size: part[0] == FROM; tap_chip(); result("no room, as a second one was not tried", NO_ROOM); check("not one was opened beside another", Chip.most_open == 1)


def chipnarrow():
    """told as wider ones they are refused: then both do not fit"""
    opened(); Chip.only = lambda part, size: size[0] < 1280; tap_chip(); result("no room", NO_ROOM); check("the log says how much is missing", len(lines("both together take")) == 3 and Chip.most_open == 1, lines("both together"))


def chipwide():
    """told as 1280 wide the pictures are wrong, told as 1920 they are right"""
    opened(); was = Chip.damaged; Chip.on_message = lambda m, n: m == DECODE and setattr(Chip, "damaged", {(c, k) for c in CLIPS for k in range(44)} if Chip.opens[-1][2] == 1280 else set()); tap_chip(); result("yes", YES); check("so that is what they are told", Chip.opens[-2][2] != 1280 and Chip.opens[-3][2] != 1280, Chip.opens); Chip.damaged = was


def chipnoroom():
    """CarPlay's video does not do with less than all of the memory, or the map's does not"""
    expected_errors.add(STORY); opened(); Chip.main_least = SIZE; tap_chip(); result("no room, which is not a no: a second one was not tried", NO_ROOM); check("not one was opened beside another", Chip.most_open == 1 and not lines("THE SECOND VIDEO"), lines("THE SECOND"))
    Chip.main_least, Chip.least_part = 0, SIZE; tap_chip(); result("the same for the map's", NO_ROOM); Chip.least_part = 0; Chip.decode_result = lambda v, n: v.size[1] == 856 and v.part[1] < SIZE; tap_chip(); result("CarPlay's is taken in the rest, and its first picture is refused: the same", NO_ROOM); check("not one was opened beside another", Chip.most_open == 1)


def chipsize():
    """the map's size is refused, as some others were in December"""
    opened(); Chip.refuses = {(640, 384)}; tap_chip(); result("it is told as a size that this car has taken: yes", YES); check("and its rows are kept", {o[3] for o in Chip.opens} == {856, 384, 480} and [o[3] for o in Chip.opens].count(384) == 1, Chip.opens)


def chipnosize():
    opened(); Chip.refuses = {(960, 856)}; tap_chip(); result("CarPlay's own size is refused: no result", NO_RESULT); check("nothing else is asked", len(Chip.opens) == 1 and not Chip.most_open, Chip.opens)


def chipunwritten():
    """it says that there are pictures, and has written none. Those of an earlier test are still in that memory"""
    opened(); tap_chip(); result("first all is well", YES); Chip.unwritten = True; os.remove(real(PROVEN)); tap_chip(); result("old pictures are not taken for new ones", NO_RESULT); check("the log says that nothing was written", lines("in 5 of 5 places the decoder has written nothing"), lines("wrong"))


def chipunfinished():
    """each picture is said to be there 25 ms before it is"""
    opened(); Chip.unfinished = 25; tap_chip(); result("it looks again: yes", YES); check("and the log says how late they were", any(int(x.split("right after ")[1].split()[0]) >= 15 for x in lines("the latest was right after")), lines("latest"))


def chipdamaged():
    """one picture of CarPlay's is wrong while both are open"""
    opened(); Chip.damaged = {("main", 20)}; tap_chip(); result("no", NO); check("the log says which", lines("44 came, 43 right, 1 wrong") and lines("picture 20, at"), lines("wrong"))


def chipgrey():
    """the same, and only its colours are wrong"""
    opened(); Chip.grey = {("map", 20)}; tap_chip(); result("no", NO); check("the log says which", lines("30 came, 29 right, 1 wrong") and lines("picture 20, at"), lines("wrong"))


def chipkeeps():
    """it lets go of a piece of the input only after three more messages, and with two videos each has two pieces"""
    opened(); Chip.keeps_input = 3; tap_chip(); result("it is asked for what it still has until a piece is free: yes", YES)


def chipwrong():
    """not one picture is right: then our way to ask is wrong, not the decoder"""
    opened(); Chip.damaged = {(c, n) for c in CLIPS for n in range(44)}; tap_chip(); result("no result", NO_RESULT); check("it does not go on for long", len(Chip.opens) == 1 and len(lines(" 3 wrong")) == 1, (Chip.opens, lines("given")))


def chipafter():
    """all goes well, and then the decoder is not as it was"""
    expected_errors.add(STORY); opened(); Chip.on_message = lambda m, n: len(Chip.opens) == 8 and Chip.damaged.update({("main", k) for k in range(10)}); tap_chip()
    check("the page says to restart, and CarPlay's picture is kept away until then", over() and says() == RESTART and marks() == KEPT and all_closed(), (props, marks())); n = len(Chip.said); tap_chip(); advance(1500); check("a tap does nothing", len(Chip.said) == n and says() == RESTART)


def no_answer(message, nth, closed):
    expected_errors.add(STORY); opened(); Chip.hangs = message, nth; tap_chip(); check("the page says to restart", over() and says() == RESTART, props); n = len(Chip.said); advance(6000)
    check("nothing more is asked, and the drivers are let go", len(Chip.said) == n and Chip.said[-1] == message and let_go_of_all() and bool(Chip.videos) != closed, (Chip.said[-3:], Chip.videos)); check("both marks stay, so nobody else touches the decoder", marks() == KEPT and not proven())
    tap_chip(); advance(1500); check("a tap does nothing", len(Chip.said) == n and says() == RESTART); check("the app ends as ever, and the marks stay", quits_now() and marks() == KEPT, the_log()[-300:])


def chiphangopen(): no_answer(OPEN, 1, True)
def chiphangsecond(): no_answer(OPEN, 8, False)
def chiphangdecode(): no_answer(DECODE, 60, False)
def chiphangclose(): no_answer(CLOSE, 2, False)


def chipslow():
    """an answer after a second and a half"""
    expected_errors.add(STORY); opened(); Chip.slow = DECODE, 50, 1500; tap_chip(); check("the page says to restart", over() and says() == RESTART and marks() == KEPT, props); check("but all could be closed", all_closed() and lines("it came after 15"), (Chip.videos, lines("after")))


def chippieces():
    """no piece of the input is ever free again"""
    global let_go
    let_go = lambda i: None
    expected_errors.add(STORY); opened(); tap_chip(); check("the page says to restart, and all is closed", over() and says() == RESTART and all_closed() and lines("no piece of the input is free after 1"), (props, lines("")[-5:]))


def chipstuck():
    """a call into the driver does not come back"""
    expected_errors.add(STORY); opened(); Chip.stuck = 30; tap_chip(); advance(3300); check("the page waits for some seconds", says() == RUNS, props); check("and says to restart", until(lambda: says() == RESTART, 3000), props); check("the app ends all the same, and the marks stay", quits_now() and marks() == KEPT and "has to be restarted" in the_log(), the_log()[-300:])


def chipdrivers():
    """a driver, the memory or an event cannot be had"""
    expected_errors.add(STORY); opened()
    for what, name, value in (("no way for messages", "no_driver", "CPM1:"), ("no memory", "no_driver", "VDP1:"), ("no place", "no_memory", 0x13D7), ("it cannot be mapped", "no_memory", 0x13DC), ("no size", "no_memory", 0x13D8)):
        setattr(Chip, name, value); tap_chip(); result(what + ": said, and all is let go", NO_DRIVER); setattr(Chip, name, None); check("the decoder was asked for nothing", not Chip.said)
    Chip.others = True; tap_chip(); result("another program has it: said, and not one driver is opened", BUSY); Chip.others = False; check("asked for nothing", not Chip.said); tap_chip(); result("and later it goes", YES)


def chiprefusals():
    """each kind of message is refused by the driver once, in each step"""
    expected_errors.add(STORY); opened()
    for message, nth in ((OPEN, 1), (OPEN, 2), (OPEN, 3), (OPEN, 5), (OPEN, 6), (OPEN, 7), (DECODE, 1), (DECODE, 40), (DECODE, 90), (PIECE, 1), (PIECE, 9), (PIECE + 2, 9)):
        Chip.count.clear(); Chip.refuses_call = message, nth; tap_chip(); result("message %x, time %d: that says nothing about the decoder, and all is closed" % (message, nth), NO_DRIVER)
    Chip.refuses_call = None; tap_chip(); result("and after that yes", YES)


def chiprefuseclose():
    expected_errors.add(STORY); opened(); Chip.refuses_call = CLOSE, 1; tap_chip(); check("a video that cannot be closed: restart, and the drivers are let go", over() and says() == RESTART and marks() == KEPT and let_go_of_all() and len(Chip.videos) == 1, (props, Chip.videos))


def chipfetch():
    expected_errors.add(STORY); opened(); Chip.refuses_fetch = DECODE; tap_chip(); check("an answer that cannot be fetched: restart", over() and says() == RESTART and marks() == KEPT and let_go_of_all(), props)


def chipresults():
    """decoding is refused by the decoder itself, in each step"""
    expected_errors.add(STORY); opened()
    for what, bad, is_ in (("alone", lambda v, n: n == 5, NO_RESULT), ("the map in its part", lambda v, n: v.part[1] < SIZE and n == 3, NO_ROOM), ("while both are open", lambda v, n: len(Chip.videos) == 2 and v.size[0] == 640 and n == 15, NO)):
        Chip.decode_result = bad; tap_chip(); result(what, is_); check("said in the log", lines("decoding is refused, result -5, code 77") or lines("decoding is refused, result -5, code 4d"), lines("refused"))


def chipnonsense():
    """answers that cannot be"""
    opened()
    for what, bad in (("no pictures", {2: 0}), ("too many", {2: 34}), ("a picture outside", {5: 0x7B700000}), ("one at an odd place", {6: FROM + AHEAD + shape_for((960, 856))[1] + 8}), ("two in one place", {7: FROM + SIZE - 4 * MB, 8: FROM + SIZE - 4 * MB}), ("no ring", {40: 0}), ("a list as long as the world", {38: 0x7FFFFFFF}), ("no rows", {4: 0}), ("rows without an end", {4: 0xFFFFFFF0})):
        Chip.bad_answer = bad; n = Chip.count.get(DECODE, 0); tap_chip(); result(what + ": closed, and nothing is decoded", NO_RESULT); check("not one message to decode", Chip.count.get(DECODE, 0) == n)


def chipquit():
    """the app is closed while both are open"""
    opened(); Chip.on_message = lambda m, n: Chip.never.append(now); tap_chip(); check("both are open", until(lambda: len(Chip.videos) == 2, 9000), Chip.videos); advance(100); t = now
    check("all is closed first, and the marks go", quits_now() and all_closed() and marks() == CLEAN and not proven() and "has to be restarted" not in the_log(), (Chip.videos, marks(), the_log()[-300:])); check("at once", Chip.never[-1] - t < 600, Chip.never[-1] - t)


def chipquithang():
    """the app is closed while the decoder does not answer"""
    expected_errors.add(STORY); opened(); Chip.hangs = DECODE, 60; tap_chip(); until(lambda: Chip.waiting and Chip.count.get(DECODE) == 60, 9000); advance(100); check("the app ends all the same, and the marks stay", quits_now() and marks() == KEPT and let_go_of_all(), (marks(), the_log()[-300:]))


def chiptap():
    opened(); tap_chip(); until(lambda: Chip.videos, 3000); advance(250); check("it runs", says() == RUNS, props); tap_chip(0); check("a tap ends it at once, and all is closed", until(lambda: says() == OFF, 700) and all_closed() and marks() == CLEAN, (props, Chip.videos)); tap_chip(); tap_chip(); tap_chip(); check("three taps are one test", over() and says() == YES and Chip.most_open == 2 and all_closed(), props)


def chipleft():
    """the app was ended by force in the middle of a test"""
    def app(): put(TRY, b"1"); put(IS_OPEN, st.pack("<i", -1))
    expected_errors.add(STORY); opened(app); check("this start says so, unasked", says() == LEFT and lines("an earlier start ended in the test"), props); tap_chip(); advance(1500); check("and there is no test", not Chip.said and not Chip.drivers and says() == LEFT and marks() == KEPT, props)


def chiprestarted():
    """the same, and the unit was restarted: its memory for \\Temp is empty then"""
    opened(lambda: put(TRY, b"1")); check("the test can be done again", says() == OFF and marks() == CLEAN and lines("the unit was restarted since"), props); tap_chip(); result("and it goes", YES)


def chipheld():
    """another app has the decoder open, or has ended with it open"""
    opened(lambda: put(IS_OPEN, st.pack("<i", 2))); tap_chip(); advance(1500); check("said, and nothing is asked", says() == BUSY and not Chip.said and not Chip.drivers, props); check("its mark is not touched", open(real(IS_OPEN), "rb").read() == st.pack("<i", 2) and not os.path.exists(real(TRY)))
    source = lambda f: re.findall(r'L"(\\\\Temp[^"]+)"', open(os.path.join(ROOT, "view", f), encoding="utf-8").read()); check("it is the mark of graph30.c", source("graph30.c")[:1] == source("chip_test.c") == [IS_OPEN.replace("\\", "\\\\")], (source("graph30.c"), source("chip_test.c")))


def chipcamera():
    """the camera comes while both are open"""
    opened(); tap_chip(); until(lambda: len(Chip.videos) == 2, 9000); advance(100); Car.menu(0); t = now; check("it ends at once, and all is closed", until(lambda: says() == NOT_NOW, 1500) and all_closed() and marks() == CLEAN and not proven(), (props, Chip.videos)); print("      closed %d ms after the camera" % (now - t))
    n = len(Chip.said); tap_chip(); advance(1500); check("while it is there none begins", len(Chip.said) == n and says() == NOT_NOW, props); Car.menu(Car.OTHER); advance(1500); tap_chip(); result("after it the test can be done", YES)


def chipcamerabad():
    """the same after a start that ended badly, when the page is told nothing of the camera (the review of 28 Dec)"""
    opened(lambda: put(HOME + "data\\rejoin-try")); Car.menu(0); advance(1500); check("(the page does not know of the camera)", props["hold"] == 2, props); tap_chip(); advance(1500); check("while it is there none begins", not Chip.said and says() == NOT_NOW, props)
    Car.menu(Car.OTHER); advance(1500); tap_chip(); until(lambda: len(Chip.videos) == 2, 9000); advance(100); Car.menu(0); check("it comes in the middle: it ends at once, and all is closed", until(lambda: says() == NOT_NOW, 1500) and all_closed() and marks() == CLEAN, (props, Chip.videos))


def chipours():
    """the unit's filter has left the decoder's events in this app, or another app has them: each has its own words"""
    opened(); Graph.set(HELD, 1); tap_chip(); advance(1500); check("another app", says() == BUSY and not Chip.said, props); Graph.set(LEFT_ONES, 1); tap_chip(); advance(1500); check("this app", says() == OURS and not Chip.said and marks() == CLEAN, props)
    Graph.set(HELD, 0); tap_chip(); result("they are gone: it goes", YES)


def chipphone():
    """with an iPhone the unit may want the decoder itself"""
    connected(); tap_chip(); advance(1500); check("with one connected none begins", says() == PHONE and not Chip.said and not Chip.drivers and marks() == CLEAN, props); live(); tap_chip(); advance(1500); check("nor under CarPlay's picture", says() == NOT_NOW and not Chip.said and props["live"] == 2, props)


def chipphonecomes():
    opened(); tap_chip(); until(lambda: len(Chip.videos) == 2, 9000); Car.connect(); check("one is connected in the middle: it ends at once, and all is closed", until(lambda: says() == PHONE, 2500) and all_closed() and marks() == CLEAN, (props, Chip.videos))
    live(); check("and CarPlay's picture comes as ever", props["live"] == 2, props)


def chipgraph():
    """our own filters are still joined"""
    STATE, READY, NONE = 4, 2, 0
    opened(); Graph.set(STATE, READY); tap_chip(); advance(1500); check("none begins", says() == BUSY and not Chip.said and marks() == CLEAN, props); Graph.set(STATE, NONE); tap_chip(); result("and later it goes", YES)


def chipfiles():
    expected_errors.add(STORY); at = real(HOME + "app\\chip-map.bin"); d = open(at, "rb").read(); opened(); os.remove(at); tap_chip(); result("a clip is not there: said", NO_FILES)
    for what, bad in (("cut off", d[:-400]), ("empty", b""), ("only its beginning", d[:28]), ("another file", b"abcd" + d[4:]), ("a unit without an end", d[:40] + b"\xff\xff\xff\x7f" + d[44:]), ("a unit so long that counting it in words begins at 0 again", d[:40] + b"\xfd\xff\xff\xff" + d[44:]), ("no units", d[:28] + bytes(4) + d[32:]), ("too many pictures", d[:20] + b"\xff\0\0\0" + d[24:])):
        open(at, "wb").write(bad); tap_chip(); result(what + ": said", NO_FILES)
    open(at, "wb").write(st.pack("<7I", 0x31504843, 640, 384, 640, 384, 1, 6) + st.pack("<3I", 2, 1, 1) + st.pack("<I", 0xFFFFFFFD) + st.pack("<2I", 4, 0x65)); tap_chip(); result("two units whose sizes together are small again: said", NO_FILES)
    open(at, "wb").write(st.pack("<7I", 0x31504843, 640, 384, 640, 384, 200, 1000) + st.pack("<5I", 1, 1, 1, 4, 0x65) * 200); tap_chip(); result("more pictures than there is room for, and each of them is there: said", NO_FILES)
    check("the decoder was asked for nothing", not Chip.said); open(at, "wb").write(d); tap_chip(); result("and with the right one it goes", YES)


def chipnomark():
    expected_errors.add(STORY); opened(); no_file.append("Nemoplay-decoder.open"); tap_chip(); check("a mark cannot be written: no test", over() and says() == NO_FILES and not Chip.said and not os.path.exists(real(TRY)), (props, marks())); no_file[:] = ["chip-try"]; tap_chip(); check("the other one: the same", over() and says() == NO_FILES and not Chip.said, props)


def chiplong():
    """a decoder that needs 200 ms for each picture"""
    expected_errors.add(STORY); opened(); Chip.ms[DECODE] = 200; t = now; tap_chip(); result("it is given up in time, and all is closed", NO_RESULT, 30000); check("in time", now - t < 27000, now - t)


def breaks(on_its_thread):
    """the app breaks: log.c's handler is called as Windows would call it"""
    expected_errors.add(STORY); found = []; more["AddVectoredExceptionHandler"] = lambda: found.append(arg(1)) or 1; opened(); info, record, context = (alloc(256) for _ in range(3)); w32(info, record, context); w32(record, 0xC0000005, 0, 0, 0x1234, 0)
    if not on_its_thread: tap_chip(); until(lambda: len(Chip.videos) == 2, 9000); advance(100); born.append((found[0], info)); return
    thunk = 0x700F0000; uc.mem_write(thunk, st.pack("<6H3I", 0x4802, 0x4903, 0x4788, 0x4A03, 0x4710, 0xBF00, info, found[0], BACK | 1)); was = more["DeviceIoControl"]      # calls the handler, and the thread ends
    def then():
        if Chip.count.get(DECODE) != 60 or Chip.waiting or found[1:]: return was()
        found.append(now); uc.reg_write(UC_ARM_REG_LR, thunk | 1); return 1
    more["DeviceIoControl"] = then; tap_chip(); until(lambda: found[1:], 9000)


def chipcrash():
    """the test itself breaks"""
    breaks(True); advance(2500); check("what is open is closed, and the marks stay for the next start", all_closed() and marks() == KEPT and "[crash]" in the_log(), (Chip.videos, Chip.drivers, marks()))


def chipcrash2():
    """something else in the app breaks meanwhile"""
    breaks(False); advance(2500); check("the test ends, and all is closed", all_closed() and marks() == CLEAN and "[crash]" in the_log(), (Chip.videos, Chip.drivers, marks()))
