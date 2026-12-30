"""boot_stories.py - "Open with the car": the switch on the page (view/boot.c), and NordlysStart.exe, the very program that the unit starts by itself (start/). test_unit.py runs these stories."""
MANIFEST = HOME + "app\\ManifestFile.ini"
letter = lambda: next(l[0] for l in open(real(MANIFEST), "rb").read().decode("utf-16").splitlines() if l[1:].startswith("erviceProcessName1"))
mark = lambda n: os.path.getsize(real(HOME + "data\\" + n)) if os.path.exists(real(HOME + "data\\" + n)) else 0
say = lambda: open(real(HOME + "data\\out\\start.log"), encoding="latin-1", newline="").read()


def bootswitch():
    expected_errors.add(STORY)                           # the map cannot begin here, without the car's own library
    start(); place(4); advance(900); check("as shipped it is off, and the unit starts nothing", letter() == ";" and props["boot"] == 0, (letter(), props))
    press(31, 1); advance(500); check("a tap: on, and the driver map is kept on with it", letter() == "S" and props["boot"] == 1 and props["keepMap"] == 1 and mark("start") == 1, (letter(), props))
    press(31, 0); advance(500); check("another one: off", letter() == ";" and props["boot"] == 0 and not mark("start"), (letter(), props))


def bootbad():
    expected_errors.add(STORY)
    put(HOME + "data\\start", b"1"); put(HOME + "data\\start-try", b"11"); start(); advance(500)
    check("two starts by the unit did not go well: it is off, and the page is told", letter() == ";" and props["boot"] == 2 and not mark("start"), (letter(), props))


asked, app_there = [], [False]
def by_the_unit_itself(at=60000, tries=0, well=False):
    """the unit has started it, so many ms after it was switched on"""
    global now, gui
    for n, size in (("start", 1), ("start-try", tries), ("start-ok", int(well))):
        if size: put(HOME + "data\\" + n, b"1" * size)
    text = open(real(MANIFEST), "rb").read().decode("utf-16").replace(";erviceProcessName1", "ServiceProcessName1"); open(real(MANIFEST), "wb").write(text.encode("utf-16"))
    def event():
        globals()["last_error"] = 183 if arg(3) and wstr(arg(3)) == "NordlysIsOpen" and app_there[0] else 0
    more["CreateEventW"] = event
    more["??0NString@@QAA@PB_W@Z"] = lambda: asked.append(wstr(arg(1))) or arg(0)
    def opens(): soon_done.append((now + 4000, lambda: app_there.__setitem__(0, True))); return 0
    more["?RequestActivateQtApplication@IPI_QtArbiter@@SA?AW4IPI_RESULT@@VNString@@H@Z"] = opens
    cmd = alloc(256); wput(cmd, '0x00000007 0x000000EC'); Car.begin(); now = float(at)
    gui = Thread(base + entry, (1, 0, cmd), "first thread"); check("it starts, and the unit's Qt has its first thread", run(gui) == "exec"); advance(10)


def starter():
    by_the_unit_itself(); check("the line sleeps, and the start is counted", letter() == ";" and mark("start-try") == 1, letter()); advance(13000); check("the home screen is not up yet", not asked, asked)
    advance(3000); check("the app is asked for by its number", asked == ["0x000000ec"], asked); advance(5000); check("it has opened: the line is there again", letter() == "S" and mark("start-ok") == 1, (letter(), say()))
    advance(20000); check("a good start, and nothing is asked for again", not mark("start-try") and len(asked) == 1, (asked, say())); check("the log says all that", "the unit is asked to open the app" in say() and "ERROR" not in say(), say())


def startercamera():
    """backwards out of the garage"""
    Car.lives = True; by_the_unit_itself(well=True); Car.put(Car.STATUS, 0); advance(40000); check("not over the reversing camera", not asked and "waited for" in say(), (asked, say()))
    Car.put(Car.STATUS, Car.OTHER); advance(2000); check("nor right after it", not asked); advance(5000); check("then it is opened", asked == ["0x000000ec"], (asked, say()))


def startercall():
    by_the_unit_itself(well=True); Car.put(Car.STATUS, 1); advance(40000); check("not over a call", not asked); Car.put(Car.STATUS, 2); advance(7000); check("then it is opened", asked == ["0x000000ec"], (asked, say()))


def starterlate(): by_the_unit_itself(400000, well=True); advance(60000); check("the unit starts it because somebody opens the app: it does not ask", not asked and letter() == "S", asked)
def starterbad(): by_the_unit_itself(tries=2); advance(60000); check("two bad starts: it goes off, and does nothing", not asked and letter() == ";" and not mark("start"), (asked, letter()))


def starterstick():
    put("\\UH2\\Nordlys-off.txt", b""); by_the_unit_itself(well=True); advance(60000); check("the stick turns it off", not asked and letter() == ";" and not mark("start"), (asked, letter()))
