"""second_stories.py - the driver display by the unit's own decoder and scaler (view/second.c, scaler.c) in the real app. test_unit.py runs these stories; it is not a program of its own.

The iPhone's side and the display's are those of gauge_stories.py. The unit's decoder is the one of tests/fake_graph30.c, which only notes what it gets (that both videos can be put into one stream is shown by turns_test.py, and
that they are taken apart again by graph30_test.c). The scaler is here: it reads the order that the app gives, all 41 words of it, and draws the part that the order names, coloured by the computer's own ffmpeg and a
little brighter. So each picture on the display tells who has drawn it.
Not shown: that the car's scaler does with such an order what this one does. The app looks at that itself, in the car, before anybody sees a picture of it."""
import subprocess  # noqa: E402

RUN, TWO, GIVEN_, WHOLE_, LAG, BAD, RENDERER, USED, STALLS, REFUSES, NEVER, ASKED, EVENT_, PLACE_ = range(14)
word_ = lambda i, v=None: u32(0x71000800 + 4 * i) if v is None else w32(0x71000800 + 4 * i, v)
WIDE, HIGH_, PART, PART_LARGE, LINE_, LUMA_ROWS = 748, 856, (48, 240, 640, 384), (128, 288, 480, 288), 0x800, 864
(WIDE_SETTINGS, WIDE_CLIP), (WIDE_LARGE_SETTINGS, WIDE_LARGE), (WIDE_NIGHT_SETTINGS, WIDE_NIGHT) = film("wide.h264"), film("widelarge.h264"), film("widenight.h264")
BY_US, BY_US_LARGE, BY_US_NIGHT = ([int(x, 16) for x in open(os.path.join(DATA, name)).read().split()] for name in ("wide.txt", "widelarge.txt", "widenight.txt"))      # what the processor draws of each picture
OBJECT_, DLL_ = 0x72000000, 0x72010000
BRIGHTER = 5
VERSION_NAME = re.search(r"^VersionName\s*=\s*([0-9.]+)", open(os.path.join(ROOT, "app.conf")).read(), re.M)[1]
mark_ = lambda name: HOME + "data\\" + name
there_ = lambda name: os.path.exists(real(mark_(name)))
REFUSED_, PROVEN_ = "two-no-" + VERSION_NAME, "two-ok-" + VERSION_NAME
said = lambda what: [x for x in the_log().splitlines() if "[second]" in x and what in x]
Map.smooth, Map.clip, Map.film = 1, WIDE_CLIP, "wide.h264"


class Scaler:
    """what it does with an order. crossed: the orders of the bytes with which it exchanges red and blue; clear: it leaves the fourth byte at 0; says_no: it refuses; lazy: it says yes and draws nothing; shifted: it draws another part"""
    orders, crossed, clear, says_no, lazy, shifted, meanwhile, drawn, films, left = [], (), False, 0, False, 0, None, [], {}, {}      # left: when the display went on from a picture


def film_of(name):
    if name not in Scaler.films:
        raw = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", os.path.join(DATA, name), "-vf", "lutyuv=y=clip(val+(%d)\\,0\\,255),scale=in_range=full:in_color_matrix=bt601:out_range=full,format=bgra" % BRIGHTER, "-f", "rawvideo", "-pix_fmt", "bgra", "-"], check=True, stdout=subprocess.PIPE).stdout
        Scaler.films[name] = [raw[i:i + WIDE * HIGH_ * 4] for i in range(0, len(raw), WIDE * HIGH_ * 4)]
    return Scaler.films[name]


def number_of_place(k):
    """which picture of the clip lies there"""
    at = 0x71000800 + 4 * PLACE_ + 16 * k; n, tail = u32(at + 4), bytes(uc.mem_read(at + 8, 8)); found = [i for i, p in enumerate(Map.clip) if len(p) == n and p[-8:] == tail]; assert len(found) == 1, (k, n, tail, found); return found[0]


def scales():
    global last_error
    given, size, out, room, got = (arg(i) for i in range(2, 7)); assert (arg(1), size, room) == (0x1509, 41 * 4, 4) and got and out, "the scaler is asked for something else"
    assert events.get(Scaler.guard) is False, "an order without the guard"
    o = st.unpack("<41I", uc.mem_read(given, size)); Scaler.orders.append(o); w32(got, 4)
    if Scaler.says_no: Scaler.says_no -= 1; last_error = 31; return 0
    luma, chroma, to, order, rows, columns, to_rows, to_columns = o[0], o[1], o[9], o[13], o[5], o[6], o[14], o[15]
    known = {0: luma, 1: chroma, 3: 0x99, 4: 0xF, 5: rows, 6: columns, 7: LINE_, 8: 0x42, 9: to, 13: order, 14: to_rows, 15: to_columns, 16: to_columns, 17: 0x13, 21: 1, 36: 1, 37: rows, 38: columns}
    assert o == tuple(known.get(i, 0) for i in range(41)), "an order with something else in it: %s" % [hex(x) for x in o]
    k, off = divmod(luma - 0x60000000, 0x200000); y, x = divmod(off, LINE_); assert k < 16 and chroma == luma - off + LUMA_ROWS * LINE_ + y // 2 * LINE_ + x, "luma and chroma are not of the same place"
    assert x + columns <= WIDE and y + rows <= HIGH_ and (to_columns, to_rows) == (640, 384) and order in (0xC, 0xF)
    base = to - 40 * 640 * 4; va = in_memory(base) + 40 * 640 * 4; assert base not in shown_at() and now - Scaler.left.get(base, -99) > 16, "IT DRAWS INTO THE PICTURE THAT IS ON SHOW, OR WAS JUST NOW"
    if Scaler.lazy: return 1
    i = number_of_place(k); key = i, x, y, columns, rows, order in Scaler.crossed, Scaler.clear, Scaler.shifted, id(Map.clip)
    if key not in Scaler.pictures:
        whole = film_of(Map.film)[i]; x0 = x + Scaler.shifted; p = b"".join(whole[4 * ((y + r) * WIDE + x0):][:4 * columns] for r in range(rows))
        if (columns, rows) != (640, 384): p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", "%dx%d" % (columns, rows), "-i", "-", "-vf", "scale=640:384:flags=bilinear", "-f", "rawvideo", "-pix_fmt", "bgra", "-"], input=p, check=True, stdout=subprocess.PIPE).stdout
        p = bytearray(p)
        if order in Scaler.crossed: p[0::4], p[2::4] = p[2::4], p[0::4]
        p[3::4] = (b"\0" if Scaler.clear else b"\xff") * (len(p) // 4); Scaler.pictures[key] = bytes(p)
    uc.mem_write(va, Scaler.pictures[key]); Scaler.drawn.append(i); p = bytearray(Scaler.pictures[key]); p[3::4] = b"\xff" * (len(p) // 4); by_chip[zlib.crc32(b"\0\0\0\xff" * 640 * 40 + bytes(p) + b"\0\0\0\xff" * 640 * 56)] = i
    if Scaler.meanwhile: Scaler.meanwhile()
    return 1


Scaler.pictures, by_chip = {}, {}
own_driver = more["DeviceIoControl"]
def drives():
    was = shown_at(); r = own_driver()
    if shown_at() != was: Scaler.left.update({a: now for a in was})
    return r
def releases(): assert arg(0) == Scaler.guard and arg(1) == 1 and events.get(Scaler.guard) is False, "the guard is given back twice"; events[Scaler.guard] = True; return 1
more.update({"DeviceIoControl": lambda: scales() if arg(0) == Scaler.handle else drives(), "ReleaseSemaphore": releases})


def renderer(other=False):
    """as it lies in the memory of the app: what scaler.c looks at"""
    text = open(os.path.join(ROOT, "view", "scaler.c")).read(); functions = [int(x, 16) for x in re.search(r"drawing\[30\] = \{.*?\n(.*?)\}", text, re.S)[1].replace("\n", " ").split(",")]; assert len(functions) == 30
    uc.mem_map(OBJECT_, 0x20000); Scaler.handle, Scaler.guard = handle("scaler"), handle("event guard"); events[Scaler.guard] = True
    w32(OBJECT_, DLL_ + 0x540); w32(OBJECT_ + 0xC, DLL_ + 0x620); w32(OBJECT_ + 0x3A0, DLL_ + 0x820); w32(OBJECT_ + 0x8B4, Scaler.guard); d = OBJECT_ + 0x3A0
    w32(d + 0x3C, Scaler.handle); w32(d + 0x148, WIDE, HIGH_); w32(d + 0x298, 0x99); w32(DLL_ + 0x820, *[DLL_ + f + 4 * (other and i == 7) for i, f in enumerate(functions)])
    word_(RENDERER, OBJECT_ + 0xC)


def second_ready(run=1, **how):
    """the driver display is turned on, the iPhone comes, and CarPlay is on the screen"""
    begins(); renderer(**how); start_first and start_first(); map_tap(); check("the button: on, and it waits for the iPhone", map_state() == WAITS, props); connect(); check("CarPlay is there", on_screen(), props); word_(RUN, run); advance(300)


def told_wide(part=PART, fps=30, mm=(134, 154)):
    d = Phone.told[-1]["displays"][1]; a = d["viewAreas"][0]; return (d["widthPixels"], d["heightPixels"], d["maxFPS"], d["widthPhysical"], d["heightPhysical"]) == (WIDE, HIGH_, fps, *mm) and tuple(a[k] for k in ("originXPixels", "originYPixels", "widthPixels", "heightPixels")) == part


ours_, chips_ = lambda: now_shown() in Map.by_us, lambda: now_shown() in by_chip
runs_ = lambda: bool(said("THE UNIT'S CHIPS DRAW"))
Map.by_us = BY_US


def second_shows(settings=WIDE_SETTINGS, clip=WIDE_CLIP, **how):
    second_ready(**how); map_opens(settings=settings, clip=clip); check("the iPhone's map is between the gauges, by the processor", until(lambda: map_state() == MAP_SHOWS, 4000) and ours_(), (props, map_lines("")[-5:], said("")))


def chips_run(ms=9000): return until(lambda: runs_() and chips_(), ms)
def follows(pictures=30):
    """each picture on the display is one of the chips', and one follows the other"""
    seen_ones = []
    for _ in range(pictures):
        advance(Map.gap)
        if not chips_(): return None
        seen_ones.append(by_chip[now_shown()])
    steps = [(b - a) % len(Map.clip) for a, b in zip(seen_ones, seen_ones[1:])]; return len(set(seen_ones)) > pictures // 2 and all(0 <= s < 4 for s in steps)


def second():
    """as it should be: the processor begins, the chips are looked at beside it, and then they draw"""
    second_ready(); check("the iPhone is told of a picture as large as CarPlay's, of the part in its middle, and of 30 a second", told_wide() and Phone.told[-1]["displays"][1]["viewAreas"][0]["safeArea"] == {"originXPixels": 144, "originYPixels": 256, "widthPixels": 448, "heightPixels": 352}, Phone.told[-1]["displays"][1])
    check("the decoder was opened for two", word_(TWO) == 1); map_opens(settings=WIDE_SETTINGS, clip=WIDE_CLIP); check("at first the processor draws, and each dot is right", until(lambda: map_state() == MAP_SHOWS, 4000) and ours_(), (props, map_lines("")[-4:]))
    seen_ones = []; Screens.on_write = lambda: seen_ones.append((now_shown() in BY_US, now_shown() in by_chip, len(Scaler.orders))); check("the chips take over", chips_run(), (said(""), props)); Screens.on_write = None
    check("that is still on trial", there_("two-try") and not there_(PROVEN_), os.listdir(real(HOME + "data"))); check("until then nothing of theirs was on the display, and no wrong picture", len(seen_ones) > 20 and all((a or b) and (c > 5 or not b) for a, b, c in seen_ones), seen_ones[-5:]); check("five were compared, and all were right", len(said("beside ours: right")) == 5 and not said("WRONG"), said("beside"))
    check("each picture is by the chips, one after the other", follows(), said("")[-3:]); sent, drawn = Map.sent, len(Scaler.drawn); advance(5000); check("all that come are drawn, and none twice", abs((Map.sent - sent) - (len(Scaler.drawn) - drawn)) <= 2, (Map.sent - sent, len(Scaler.drawn) - drawn))
    advance(6000); line = map_lines("decoding took")[-1]; check("the processor decodes none of them", " decoding took 0 ms each, at most 0;" in line and " 0 drawn" not in line and said("went into the unit's decoder"), line); check("both pictures of ours are used in turn", len({w[0] for w in Screens.writes[-4:]}) == 2)
    check("the marks: it has gone well, and nothing is on trial", until(lambda: there_(PROVEN_) and not there_("two-try") and not there_("two-try-2") and not there_(REFUSED_), 21000), os.listdir(real(HOME + "data"))); check("CarPlay goes on as ever", props["live"] == 2, props)
    map_tap(0); check("off: all is as it was, also in the memory that the chips drew into", until(lambda: map_state() == MAP_OVER, 1000) and until(given_back, 1500), (props, shown_at(), noted())); n = len(Scaler.orders); advance(2000); check("and the scaler is left alone", len(Scaler.orders) == n and events[Scaler.guard]); Map.on = False; quits(); around()


def leaves_mark(name):
    """an earlier start has left it"""
    global start_first; start_first = lambda: open(real(mark_(name)), "w").write("1")


def secondagain():
    """this version knows that it goes: two pictures are compared, no more"""
    leaves_mark(PROVEN_); second_shows(); check("the chips take over", chips_run() and until(lambda: said("CHIPS DRAW"), 500) and len(said("beside ours: right")) == 2, said("")); check("no mark is needed", not there_("two-try")); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondclear():
    """the scaler leaves the fourth byte of each dot at 0, and the display would show what is behind it"""
    Scaler.clear = True; second_shows(); check("the chips take over", chips_run(), said("")); check("no dot can be seen through", follows() and all(set(now_there(at)[3::4]) == {255} for at in shown_at())); check("the log says so", said("the fourth bytes are set by the processor")); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondorder():
    """red and blue are exchanged with the first order of the bytes"""
    Scaler.crossed = (0xC,); second_shows(); check("the chips take over, with the second one", chips_run() and Scaler.orders[-1][13] == 0xF and len(said("WRONG")) == 2, said("beside")); check("each picture is right", follows()); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def refused_story(why, lines=1, bad=0):
    seen_ones = []; Screens.on_write = lambda: seen_ones.append(now_shown() in Map.by_us); check("it is given up", until(lambda: there_(REFUSED_) and said(why), 40000) and len(said(why)) == lines, said("")[-6:]); check("the mark for the trial is gone", not there_("two-try")); check("CarPlay begins anew, alone" if bad else "CarPlay is left alone", word_(BAD) == bad)
    n = len(Scaler.orders); advance(4000); Screens.on_write = None; check("the processor has drawn all the time, and nothing wrong was to be seen", len(seen_ones) > 20 and all(seen_ones) and not runs_() and map_state() == MAP_SHOWS and ours_(), (seen_ones.count(False), len(seen_ones))); check("the chips are left alone from then on", len(Scaler.orders) == n)
    map_tap(0); until(lambda: map_state() == MAP_OVER, 1000); until(given_back, 1500); Map.on = False; unplug(); advance(1000); map_tap(); connect(); on_screen(); advance(300); d = Phone.told[-1]["displays"][1]; check("the next connection: the small map, and 15 a second", (d["widthPixels"], d["heightPixels"], d["maxFPS"]) == (640, 384, 15), d)
    Map.by_us = WANTED; map_opens(); check("which is there", until(lambda: map_state() == MAP_SHOWS, 4000) and is_map(), props); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondcrossed(): expected_errors.add(STORY); Scaler.crossed = (0xC, 0xF); second_shows(); refused_story("their pictures are not like ours", bad=1)
def secondshifted(): expected_errors.add(STORY); Scaler.shifted = -32; second_shows(); refused_story("their pictures are not like ours", bad=1)
def seconddark(): global BRIGHTER; expected_errors.add(STORY); BRIGHTER = -60; second_shows(); refused_story("their pictures are not like ours", bad=1)
def secondlazy(): expected_errors.add(STORY); Scaler.lazy = True; second_shows(); check("what it has not drawn is counted, although a picture of ours was there before", until(lambda: said("WRONG"), 9000) and all(int(re.search(r"(\d+) were not drawn", x)[1]) == 640 * 384 // 4 for x in said("WRONG")), said("WRONG")); refused_story("their pictures are not like ours", bad=1)
def secondsaysno(): expected_errors.add(STORY); Scaler.says_no = 10 ** 6; second_shows(); refused_story("the scaler does not take our orders")
def secondotherrenderer(): expected_errors.add(STORY); second_shows(other=True); refused_story("the scaler does not take our orders"); check("no order was given", not Scaler.orders)
def secondstalls(): expected_errors.add(STORY); second_shows(); word_(STALLS, 1); refused_story("do not come out of the decoder in time")


def secondsometimesno():
    """the scaler refuses now and then, while the chips draw: that picture is left out"""
    expected_errors.add(STORY); second_shows(); check("the chips draw", chips_run())
    for _ in range(6): Scaler.says_no = 2; advance(700)
    check("they still do", chips_() and not there_(REFUSED_) and until(chips_, 200) and follows(), said("")[-3:]); n, seen_ones = len(lib.phone.commands), []; Screens.on_write = lambda: seen_ones.append(now_shown() in BY_US or now_shown() in by_chip); Scaler.says_no = 10 ** 6; check("it refuses for good: the processor goes on, with a whole picture, which is asked for at once", until(lambda: there_(REFUSED_), 3000) and until(lambda: len(lib.phone.commands) > n, 100) and until(ours_, 9000), (said("")[-3:], map_lines("")[-4:])); check("nothing wrong was to be seen", all(seen_ones), seen_ones.count(False)); Screens.on_write = None; check("CarPlay is left alone", word_(BAD) == 0)
    Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondgone():
    """CarPlay's decoder is let go while the chips draw, as for the reversing camera, and is there again later"""
    second_shows(); check("the chips draw", chips_run()); n, seen_ones = len(lib.phone.commands), []; Screens.on_write = lambda: seen_ones.append(now_shown() in BY_US or now_shown() in by_chip); word_(RUN, 0)
    check("a whole picture is asked for", until(lambda: len(lib.phone.commands) > n, 1500) and lib.phone.commands[n][2]["type"] == "forceKeyFrame", lib.phone.commands[n:]); check("the processor goes on with it", until(ours_, 4000), map_lines("")[-4:]); check("(for a while)", (advance(3000), ours_() and map_state() == MAP_SHOWS)[1], props)
    looked = len(said("beside ours: right")); word_(RUN, 2); check("the decoder is there again: the chips are compared again, and draw", until(lambda: len(said("THE UNIT'S CHIPS DRAW")) == 2 and chips_(), 25000) and len(said("beside ours: right")) == looked + 5, said("")[-6:]); check("each picture is right", follows()); Screens.on_write = None; check("nothing wrong was to be seen", all(seen_ones), seen_ones.count(False))
    Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondtells():
    """a picture that comes out of the decoder a little later is drawn at once, not with the next one"""
    second_shows(); check("the chips draw", chips_run()); word_(LAG, 1); advance(500); n = word_(GIVEN_); until(lambda: word_(GIVEN_) > n, 200); advance(22); drawn = len(Scaler.drawn); word_(LAG, 0); events[word_(EVENT_)] = True; advance(24); check("it is drawn", len(Scaler.drawn) == drawn + 1, len(Scaler.drawn) - drawn); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondburst():
    """the pictures come faster than the display takes them, while they are compared: the display has always let go of a picture before the scaler draws there"""
    second_shows(); Map.gap = 5; check("the chips take over", chips_run() and len(said("beside ours: right")) == 5, said("")[-3:]); Map.gap = 62; check("each picture is right", follows()); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondasks():
    """the processor draws, and the decoder can only begin with a whole picture: an iPhone sends none by itself, so it is asked for one"""
    second_shows(run=0); advance(2000); n = len(lib.phone.commands); advance(3000); check("(nothing is asked for while it cannot be taken)", len(lib.phone.commands) == n, lib.phone.commands[n:]); word_(RUN, 1)
    check("it can: a whole one is asked for", until(lambda: len(lib.phone.commands) > n, 11000) and lib.phone.commands[n][2]["type"] == "forceKeyFrame", lib.phone.commands[n:]); check("and the chips draw", chips_run(12000), said("")[-3:]); n = len(lib.phone.commands); advance(12000); check("then none is asked for any more", len(lib.phone.commands) == n, lib.phone.commands[n:]); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondonagain():
    """the driver display is turned off while the chips draw, and on again; CarPlay stays"""
    second_shows(); check("the chips draw", chips_run()); map_tap(0); check("off", until(lambda: map_state() == MAP_OVER, 1000) and until(given_back, 1500), props); Map.on = False; desk_windows.hangs_up(lib, Map.line); advance(2000); seen_ones = []; Screens.on_write = lambda: seen_ones.append(shown_at()); map_tap(); advance(3000)
    check("on again: nothing old is shown", all(x == AT_HOME for x in seen_ones) and shown_at() == AT_HOME, seen_ones[:3]); Screens.on_write = None; map_opens(settings=WIDE_SETTINGS, clip=WIDE_CLIP); check("the iPhone's map comes: by the processor, and then by the chips", until(lambda: map_state() == MAP_SHOWS and ours_(), 5000) and until(chips_, 12000), (props, said("")[-4:])); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondgonestill():
    """the same while nothing moves on the iPhone's map, so that nothing comes: a whole picture is asked for all the same"""
    second_shows(); check("the chips draw", chips_run()); Map.on = False; advance(1500); check("(nothing comes, and the last one stays)", chips_() and map_state() == MAP_SHOWS); n = len(lib.phone.commands); word_(RUN, 0); check("a whole picture is asked for", until(lambda: len(lib.phone.commands) > n, 1500) and lib.phone.commands[n][2]["type"] == "forceKeyFrame", lib.phone.commands[n:])
    check("none comes: the car's own map is back before long", until(lambda: shown_at() == AT_HOME, 5000), shown_at()); quits(); check("all is the car's own", given_back()); around()


def secondgonetwice():
    """the reversing camera comes and goes and comes again within ten seconds: CarPlay has no picture of its own then that asking could harm, so each time a whole one is asked for at once"""
    second_shows(); check("the chips draw", chips_run()); keys = lambda: [c[2]["type"] for c in lib.phone.commands].count("forceKeyFrame"); word_(RUN, 0); n = keys(); check("a whole picture is asked for", until(lambda: keys() > n, 1500)); check("the processor goes on with it", until(ours_, 4000), map_lines("")[-3:])
    word_(RUN, 2); check("the decoder is there again, and the chips draw", until(lambda: len(said("THE UNIT'S CHIPS DRAW")) == 2 and chips_(), 25000), said("")[-3:]); asked = now; n = keys(); word_(RUN, 0); check("it goes again soon after: asked for at once", until(lambda: keys() > n, 1500), (now - asked, keys() - n)); seen_ones = []; Screens.on_write = lambda: seen_ones.append(shown_at() != AT_HOME); check("and the map goes on without the car's own in between", until(ours_, 2500) and all(seen_ones), seen_ones)
    Screens.on_write = None; n = keys(); advance(9000); check("once for each time", keys() == n, keys() - n); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondmissedone():
    """a picture is left out while CarPlay goes on: no more than one whole picture in ten seconds is asked for, as before"""
    second_shows(); check("the chips draw", chips_run()); keys = lambda: [c[2]["type"] for c in lib.phone.commands].count("forceKeyFrame"); times, n = [], keys()
    for k in range(2, 6):
        word_(REFUSES, 1)
        for _ in range(500):
            advance(50)
            if keys() > n: times.append(now); n = keys()
            if len(said("THE UNIT'S CHIPS DRAW")) == k and chips_(): break
        else: check("the chips draw again", False, said("")[-3:])
    check("not more often", all(b - a >= 9000 for a, b in zip(times, times[1:])) and len(times) < 4, times); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def second_nights():
    """a map that goes from light to dark and back all the time, drawn by the chips"""
    Map.film, Map.by_us = "widenight.h264", BY_US_NIGHT; second_shows(settings=WIDE_NIGHT_SETTINGS, clip=WIDE_NIGHT); check("the chips take over", chips_run(20000), said("")[-4:])
softly = lambda: [x for x in the_log().splitlines() if "[dim] the map changes from" in x and "softly" in x]
def watched(ms):
    """what is on the display after each change of it: when, some dots, and whether it is one of the chips' pictures"""
    seen_ones = []; Screens.on_write = lambda: seen_ones.append((now, spots(), chips_())); advance(ms); Screens.on_write = None; return seen_ones
def fades_in(seen_ones):
    """the soft changes: (the picture before, the steps between, the picture at the end)"""
    out, i = [], 0
    while i < len(seen_ones):
        if seen_ones[i][2]: i += 1; continue
        j = i
        while j < len(seen_ones) and not seen_ones[j][2]: j += 1
        if 0 < i and j < len(seen_ones): out.append((seen_ones[i - 1], seen_ones[i:j], seen_ones[j]))
        i = j
    return out


def secondfade():
    """from light to dark and back while the chips draw: softly, and then the map goes on"""
    second_nights(); n = len(softly()); seen_ones = watched(9000); found = fades_in(seen_ones); check("both ways", len({sum(end[1]) > sum(before_[1]) for before_, _, end in found}) == 2 and len(softly()) - n in (len(found), len(found) + 1), (len(found), softly()))
    for before_, steps, end in found:
        chain = [before_, *steps, end]; check("in small steps, within half a second and a bit", 7 <= len(steps) <= 14 and 450 <= end[0] - steps[0][0] <= 750, (len(steps), end[0] - steps[0][0])); check("each lies between the last one and the end", all(min(a, e) - 2 <= b <= max(a, e) + 2 for x, y in zip(chain, chain[1:]) for a, b, e in zip(x[1], y[1], end[1])), chain); check("none is a jump", all(abs(a - b) <= 50 for x, y in zip(chain, chain[1:]) for a, b in zip(x[1], y[1])), chain)
        after = [x for x in seen_ones if x[0] > end[0]][:5]; check("the map goes on at once", not after or (after[0][2] and after[0][0] - end[0] < 100), after[:2])
    check("no more than the usual was given up", chips_run() and not there_(REFUSED_)); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondfadealone():
    """nothing more comes from the iPhone in the middle of it: it goes to its end"""
    second_nights(); n = len(softly()); check("it changes", until(lambda: len(softly()) > n, 6000)); Map.on = False; advance(1000); check("to the end", chips_(), spots()); w = len(Screens.writes); advance(2000); check("and then it is quiet", len(Screens.writes) == w, len(Screens.writes) - w); quits(); check("all is the car's own", given_back()); around()


def secondfadegone():
    """the camera comes in the middle of it, or the driver display is turned off"""
    second_nights(); n = len(softly()); check("it changes", until(lambda: len(softly()) > n, 6000)); advance(150); word_(RUN, 0); Map.sent = 0; check("a whole picture comes at once: the processor goes on with it", until(ours_, 300), (map_lines("")[-3:], spots())); seen_ones = []; Screens.on_write = lambda: seen_ones.append(ours_()); advance(900); Screens.on_write = None; check("and nothing is drawn over that", len(seen_ones) > 8 and all(seen_ones), seen_ones); word_(RUN, 2); check("the chips again", until(lambda: len(said("THE UNIT'S CHIPS DRAW")) == 2 and chips_(), 40000), said("")[-3:])
    n = len(softly()); check("it changes again", until(lambda: len(softly()) > n, 6000)); advance(150); map_tap(0); check("turned off: the car's map at once", until(given_back, 900), shown_at()); w = len(Screens.writes); advance(1500); check("and nothing more is drawn", len(Screens.writes) == w); Map.on = False; quits(); around()


def secondfadeslow():
    """the display's memory is too slow to read in this car: the map changes at once, and it is not tried again"""
    second_nights(); reads = [0]
    def slows(*_): reads[0] += 1; GPU.lost += reads[0] % 200 == 0
    hook = uc.hook_add(1 << 10, slows, begin=WINDOW, end=WINDOW + 0x200000 * len(Screens.memory)); check("it is said", until(lambda: "too slow for a soft change" in the_log(), 9000)); uc.hook_del(hook); n = len(softly()); r = watched(6000); check("each picture is whole, and one of the chips'", len(r) > 50 and all(x[2] for x in r), [x for x in r if not x[2]][:3]); check("it is not tried again", len(softly()) == n and the_log().count("too slow for a soft change") == 1); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondanew():
    """the common stream has begun anew: with the next whole picture, and not before"""
    second_shows(); check("the chips draw", chips_run()); seen_ones = []; Screens.on_write = lambda: seen_ones.append(now_shown() in BY_US or now_shown() in by_chip); word_(RUN, 2); check("the processor goes on meanwhile", until(ours_, 5000), said("")[-3:]); check("and the chips again, after some that are right", until(lambda: len(said("THE UNIT'S CHIPS DRAW")) == 2 and chips_(), 25000), said("")[-4:])
    word_(REFUSES, 1); check("one picture is not taken: the same", until(ours_, 5000) and until(lambda: len(said("THE UNIT'S CHIPS DRAW")) == 3 and chips_(), 25000), said("")[-4:]); Screens.on_write = None; check("nothing wrong was to be seen", all(seen_ones), seen_ones.count(False)); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondreplaced():
    """the decoder uses the place of a picture again while the scaler still reads it"""
    second_shows(); check("the chips draw", chips_run()); drawn = Scaler.drawn; n = len(Screens.writes); Scaler.meanwhile = lambda: word_(GIVEN_, word_(GIVEN_) + 3); advance(400); check("such a picture is not shown", len(Screens.writes) == n, len(Screens.writes) - n); Scaler.meanwhile = None; Map.on = False; quits(); check("the log says it", said(" pictures were replaced meanwhile")); check("all is the car's own", given_back()); around()


def secondbehind():
    """the decoder is two pictures behind"""
    second_shows(); word_(LAG, 2); advance(8000); check("no picture is there in time to be compared with ours, so nothing changes", not runs_() and ours_(), said("")); word_(LAG, 0); check("when it has caught up the chips draw", chips_run(12000), said("")[-3:]); word_(LAG, 1); check("one behind: that does no harm then", follows()); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def seconddull():
    """one plain colour says nothing: neither about the place nor about the colours"""
    second_shows(settings=WIDE_SETTINGS, clip=WIDE_CLIP[:1]); advance(12000); check("nothing changes, and nothing is given up", not runs_() and ours_() and not there_(REFUSED_) and said("too little in it") and len(said("too little in it")) < 4, said("")); check("the trial is over all the same", until(lambda: not there_("two-try"), 21000)); Map.clip = WIDE_CLIP; check("with more in it the chips draw", chips_run(12000), said("")[-3:]); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondlarge():
    """large text: a smaller part, which the scaler makes larger"""
    Map.by_us, Map.film = BY_US_LARGE, "widelarge.h264"; begins(); renderer(); press(18, 1); map_tap(); connect(); check("CarPlay is there", on_screen(), props); word_(RUN, 1); advance(300); check("the iPhone is told the smaller part, and as many dots in a millimetre", told_wide(PART_LARGE, mm=(179, 205)), Phone.told[-1]["displays"][1])
    map_opens(settings=WIDE_LARGE_SETTINGS, clip=WIDE_LARGE); check("the processor draws it", until(lambda: map_state() == MAP_SHOWS, 4000) and ours_(), (props, map_lines("")[-3:])); check("the chips take over", chips_run(), said("")); check("each picture is right", follows()); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondoff():
    """"Smooth: off" on the page"""
    Map.smooth, Map.by_us = 0, WANTED; second_ready(); d = Phone.told[-1]["displays"][1]; check("the small map, and 15 a second", (d["widthPixels"], d["maxFPS"]) == (640, 15), d); check("the decoder was opened for CarPlay alone", word_(TWO) == 0); map_opens(); check("the map is there", until(lambda: map_state() == MAP_SHOWS, 4000) and is_map(), props); advance(6000); check("the chips are left alone", not Scaler.orders and not said("") and not there_("two-try")); Map.on = False; quits(); around()


def seconddied():
    """two starts have ended while it was new"""
    expected_errors.add(STORY)
    leaves_mark("two-try-2"); Map.by_us = WANTED; second_ready(); d = Phone.told[-1]["displays"][1]; check("it is given up: the small map, and 15 a second", (d["widthPixels"], d["maxFPS"]) == (640, 15) and there_(REFUSED_) and not there_("two-try-2") and said("two starts have ended"), (d, said(""))); check("the decoder was opened for CarPlay alone", word_(TWO) == 0)
    map_opens(); check("the map is there", until(lambda: map_state() == MAP_SHOWS, 4000) and is_map(), props); Map.on = False; quits(); around()


def seconddiedonce():
    """one start has ended while it was new: that may have been the ignition"""
    leaves_mark("two-try"); second_shows(); check("it is tried again, with another mark", there_("two-try-2") and not there_(REFUSED_)); check("and goes well: both are gone", chips_run() and until(lambda: not there_("two-try") and not there_("two-try-2"), 45000), os.listdir(real(HOME + "data"))); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondnochain():
    """the decoder never takes a second video: the processor shows its part of the large picture, as long as need be"""
    second_shows(run=0); advance(9000); seen_ones = set()
    for _ in range(30): advance(62); assert now_shown() in BY_US, "a picture on the display that nobody has sent"; seen_ones.add(now_shown())
    check("each dot is right, and it moves", len(seen_ones) > 20, len(seen_ones)); check("nothing is given up", not said("do not draw") and not there_(REFUSED_)); check("what is around the part is in the log", map_lines("around the part 48,240 640x384 of 748 x 856 the brightness is between")); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondnomap():
    """an iPhone that is told of the large picture sends no map: the next test tells it of the small one"""
    second_ready(); check("after a minute it is over", until(lambda: map_state() == MAP_NONE, 65000), props); unplug(); advance(1000); map_tap(); connect(); on_screen(); advance(300); d = Phone.told[-1]["displays"][1]; check("the small one", (d["widthPixels"], d["maxFPS"]) == (640, 15), d); check("nothing is noted for good", not there_(REFUSED_)); map_opens(); check("the map is there", until(lambda: map_state() == MAP_SHOWS, 4000) and is_map(), props); Map.on = False; quits(); around()


def secondrest():
    """the iPhone ends its map while the chips draw, and begins it again"""
    second_shows(); check("the chips draw", chips_run()); Map.on = False; desk_windows.hangs_up(lib, Map.line); check("the car's map is back", until(lambda: shown_at() == AT_HOME, 6000), props); check("and the memory is given back", until(given_back, 1000)); map_opens(settings=WIDE_SETTINGS, clip=WIDE_CLIP); check("again: the map is there, and by the chips at last", until(lambda: map_state() == MAP_SHOWS and (ours_() or chips_()), 5000) and until(chips_, 12000), (props, said("")[-4:]))
    check("each picture is right", follows()); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondwanted():
    """the car sets its layer's addresses anew while the chips draw, and then wants the layer whose memory is used"""
    expected_errors.add(STORY); second_shows(); check("the chips draw", chips_run()); Screens.reg.update(dict(zip(ADDRESSES, AT_HOME))); check("ours is there again", until(chips_, 500) and follows(), shown_at()); Screens.reg[ORDER_A] = 0x20 | SPARE << 4 * 2 | 0; advance(600); check("it wants the layer: ours is away, and the page says it", until(lambda: map_state() == NO_DISPLAY, 1500) and shown_at() == AT_HOME, (props, shown_at())); Map.on = False; quits(); around()


def secondnever():
    """the decoder does not take two videos: noted, and CarPlay goes on"""
    expected_errors.add(STORY); second_shows(); word_(NEVER, 1); refused_story("the decoder does not take two videos")


def secondneveragain():
    """the same in a version that has done it before: only until the app is opened anew"""
    expected_errors.add(STORY); leaves_mark(PROVEN_); second_shows(); check("the chips draw", chips_run()); seen_ones = []; Screens.on_write = lambda: seen_ones.append(now_shown() in BY_US or now_shown() in by_chip); word_(NEVER, 1); check("the processor goes on", until(ours_, 5000), said("")[-3:]); advance(2000); Screens.on_write = None; check("with a whole picture: nothing wrong was to be seen", len(seen_ones) > 20 and all(seen_ones), seen_ones.count(False)); check("it is not noted for good", there_(PROVEN_) and not there_(REFUSED_)); Map.on = False; unplug(); advance(1000); map_tap(0); advance(500); map_tap(); connect(); on_screen(); advance(300)
    d = Phone.told[-1]["displays"][1]; check("but in this run the iPhone is asked for the small map", (d["widthPixels"], d["maxFPS"]) == (640, 15), d); quits(); around()


def secondended():
    """the car's CarPlay program ends while the chips draw: nothing of it is left for the next opening"""
    expected_errors.add(STORY); second_shows(); check("the chips draw", chips_run()); Map.on = False; Car.lives = False; running.remove("DiPO.exe"); check("the page says it", until(lambda: map_state() == ENDED, 6000), props); check("the display is the car's", until(given_back, 6000)); Car.lives = True; running.insert(2, "DiPO.exe"); advance(3000)
    opened = Graph.opened(); connect(); check("CarPlay comes again, alone", until(lambda: Graph.opened() > opened, 9000) and word_(TWO) == 0, (Graph.opened(), opened, word_(TWO), props)); quits(); around()


def secondstands():
    """while the chips draw nothing comes out of the decoder any more, and nobody says so"""
    expected_errors.add(STORY); second_shows(); check("the chips draw", chips_run()); word_(STALLS, 1); check("the processor goes on, with a whole picture", until(ours_, 12000) and "the unit's chips do not draw any more" in the_log(), said("")[-3:]); advance(4000); check("and the map goes on", ours_() and map_state() == MAP_SHOWS); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondnotnow():
    """while the chips draw the renderer cannot be had: one attempt for each picture, and then the processor goes on"""
    expected_errors.add(STORY); second_shows(); check("the chips draw", chips_run()); word_(RENDERER, 0); asked, sent = word_(ASKED), Map.sent; advance(1500); tries, came = word_(ASKED) - asked, Map.sent - sent; check("it does not ask again and again: with each picture, and when one is decoded", 10 < tries <= 4 * came, (tries, came)); check("the processor goes on", until(ours_, 12000), said("")[-3:])
    asked, sent = word_(ASKED), Map.sent; word_(RENDERER, OBJECT_ + 0xC); check("it can be had again: so do the chips", chips_run(25000) and until(lambda: len(said("CHIPS DRAW")) == 2, 25000), said("")[-3:]); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondshort():
    """the driver display is turned off while the trial goes on, and CarPlay stays: the mark must not stay as well"""
    second_shows(); advance(1000); check("(a trial)", there_("two-try")); map_tap(0); check("off", until(lambda: map_state() == MAP_OVER, 1000)); Map.on = False; check("the mark goes by itself", until(lambda: not there_("two-try"), 22000) and not there_(PROVEN_)); quits(); around()


def secondlatetrial():
    """for a long time the pictures say nothing, so the first trial is over; the chips then draw for the first time, and that is a trial, too"""
    second_shows(settings=WIDE_SETTINGS, clip=WIDE_CLIP[:1]); check("the first trial ends", until(lambda: not there_("two-try"), 25000)); Map.clip = WIDE_CLIP; check("the chips draw: a mark is there again", chips_run(12000) and there_("two-try") and not there_(PROVEN_), said("")[-3:]); check("when it has gone well for a while that is noted", until(lambda: there_(PROVEN_) and not there_("two-try"), 25000)); Map.on = False; quits(); check("all is the car's own", given_back()); around()


def secondonce():
    """now and then one picture is wrong, and the others are right"""
    second_shows(); n = 0
    while n < 3:
        k = len(said("beside ours: right")); assert until(lambda: len(said("beside ours: right")) >= k + 2 or runs_(), 5000) and not runs_(); Scaler.shifted, w = -32, len(said("WRONG")); assert until(lambda: len(said("WRONG")) > w, 5000); Scaler.shifted = 0; n += 1
    check("that is not given up", not there_(REFUSED_) and chips_run() and Scaler.orders[-1][13] == 0xC, said("")[-4:]); Map.on = False; quits(); check("all is the car's own", given_back()); around()
