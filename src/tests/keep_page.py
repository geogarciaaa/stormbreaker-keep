"""keep_page.py - what this version adds to the page: the map that begins by itself, its speed, Odinforce, and the settings page. test_page.py runs this at its end."""
place(4); tell(car=1, live=0, size=2, mapping=0, pictureHeight=0, dim=0, planeMode=0, chip=0, damaged=False, keepMap=0, direct=-1, hold=0, mapRate=15); commands.clear(); tap("settings"); did("the settings: nothing is asked for")
ROWS = "mapKeep", "largeMap", "speed", "direct", "dock", "view", "arrival", "compass", "night"
label_is = lambda n: part(n).property("label")
check("keep: off at first", label_is("mapKeep") == "Start map with the car: off"); check("no word of Odinforce where the unit has none", not seen("direct"))
tap("mapKeep"); did("keep: a tap asks for it", (21, 1)); tell(keepMap=1); check("keep: and it says so", label_is("mapKeep") == "Start map with the car: on"); commands.clear(); tap("mapKeep"); did("keep: another tap ends it", (21, 0)); tell(keepMap=0); commands.clear()
tell(direct=0); look("settings, all"); check("solvind: off", seen("direct") and label_is("direct") == "Smoother CarPlay: off" and part("direct").property("sub") == "Solvind")
tap("direct"); did("odinforce: a tap asks for it", (22, 1)); tell(direct=1); check("odinforce: on", label_is("direct") == "Smoother CarPlay: on"); commands.clear(); tap("direct"); did("odinforce: another tap ends it", (22, 0))
tell(direct=2); look("settings, odinforce failed"); check("odinforce: it did not go well", label_is("direct") == "Smoother CarPlay: Failed"); commands.clear(); tap("direct"); did("odinforce: a tap tries it again", (22, 1))
for rate in (15, 20, 25, 30, 60): commands.clear(); tap("rate%d" % rate); did("speed: %d" % rate, (23, rate)); tell(mapRate=rate); check("speed: only that one is marked", [part("rate%d" % r).property("strong") for r in (15, 20, 25, 30, 60)] == [r == rate for r in (15, 20, 25, 30, 60)])
check("speed: 60 is a trial", part("speedSays").property("text").startswith("Trial")); look("settings, 60"); tell(direct=0); check("solvind rests with it", "Rests" in part("direct").property("sub") and part("direct").property("free") > 12, part("direct").property("free"))
check("speed: the words end before the keys", edge("speedSays").right() + 12 < edge("rate15").left(), (edge("speedSays").right(), edge("rate15").left()))
tell(mapping=6, refused=1, keepMap=1, mapRate=30); tap("back"); look("main, adapter refuses"); check("adapter: said", "wireless adapters" in says(), says()); tell(mapping=0, refused=0, keepMap=0); tap("settings"); commands.clear()
tell(mapRate=15); rows = [edge(n) for n in ROWS]; check("nothing lies over anything else, and the note is below", all(a.bottom() < b.top() for a, b in zip(rows, rows[1:])) and rows[-1].bottom() < edge("note").top() and edge("back").bottom() < rows[0].top(), rows)
for dock in (0, 1, 2):
    for what in (0, 1, 2): tell(dock=dock, view=what); check("the words end before the state, %d %d" % (dock, what), all(part(n).property("free") > 12 for n in ROWS if n != "speed"), [(n, part(n).property("free")) for n in ROWS])
tell(dock=0, view=0, direct=0); check("fingers: each is at least 56 high", all(edge(n).height() >= 56 for n in ROWS + ("rate15", "back")))
for n, word in ((1, "Light"), (2, "Dark"), (0, "Auto")): commands.clear(); tap("night"); did("light or dark: " + word, (27, n)); check("light or dark: it says " + word, label_is("night") == "Light or dark: " + word and part("night").property("free") > 12, part("night").property("free"))
look("settings, light or dark"); tap("back"); check("back on the main page", seen("main") and seen("mapTest") and not seen("mapKeep")); tell(car=2); look("main, iPhone"); check("CarPlay is the largest, and the one to tap", edge("carplay").height() > edge("mapTest").height() and part("carplay").property("strong")); check("main: the words end before the state", part("mapTest").property("free") > 12, part("mapTest").property("free"))
tell(mapping=4); look("main, map"); check("main: the same with the map", part("mapTest").property("free") > 12); tell(mapping=0, live=0, car=1); commands.clear()

# the iPhone's own button for the size
def room_for():
    """the words of the two switches on the main page end before their state"""
    check("the words end before the state: " + ", ".join(part(n).property("sub") for n in ("mapTest", "sizeButton") if seen(n)), all(part(n).property("free") > 12 for n in ("mapTest", "sizeButton") if seen(n)), [part(n).property("free") for n in ("mapTest", "sizeButton")])


tell(car=2, resizing=0, live=0, mapping=0); room_for(); look("main, off"); tell(mapping=2); room_for(); tell(mapping=4); room_for()
tell(car=1, resizing=0, live=0, mapping=0); commands.clear(); check("size: its key is on the main page, off", part("sizeButton").property("label") == "Size button: off" and seen("sizeButton")); tap("sizeButton"); did("size: a tap asks for the iPhone's button", (6, 2)); tell(resizing=1); did("size: CarPlay opens with the next iPhone", (2, 2)); look("size, connect"); room_for(); check("size: what to do is said", "button with two arrows" in says(), says())
check("size: not together with the map", not part("mapTest").isEnabled()); check("size: in its place is what the space below is for", seen("fills") and not seen("mapTest") and part("fills").property("on")); tap("fills"); did("size: a tap leaves it black", (24, 0)); tell(fills=0); check("size: and says so", not part("fills").property("on")); tap("fills"); did("size: another tap", (24, 1)); tell(fills=1)
tap("sizeButton"); did("size: another tap ends it", (6, 0)); tell(resizing=0); did("size: ended before an iPhone came, so CarPlay is not wanted", (2, 0))
tell(mapping=2); check("map: not together with the size button", not part("sizeButton").isEnabled()); commands.clear(); tap("sizeButton"); did("map: a tap there does nothing"); look("size, map on"); tell(mapping=0); commands.clear()
tell(car=2, resizing=1); look("size, connect again"); check("size: this iPhone was not told, so CarPlay cannot be opened yet", not seen("carplay") and "Disconnect your iPhone. Then connect it again." in says()); tell(resizing=2); look("size, ready"); check("size: ready", seen("carplay") and "is ready" in says(), says())
tell(live=2, pictureHeight=856, planeMode=1); commands.clear(); check("size: large: nothing of ours over CarPlay", not seen("below") and not part("testState").isVisible()); tap("touch"); did("size: fingers are the iPhone's", (3, 1))
tell(resizing=4); look("size, small"); check("size: small: what is below is ours", seen("below") and edge("below").top() == 56 + 480 and not part("again").isVisible(), edge("below")); commands.clear(); tap("below"); did("size: a tap below makes it large again", (7, 0)); check("size: the two keys there", seen("larger") and seen("menu") and edge("larger").right() < edge("menu").left() and edge("stripSays").bottom() < edge("larger").top() and edge("menu").bottom() < edge("box").bottom()); tap("larger"); did("size: the large one", (7, 0))
tap("menu"); did("size: back to the page", (2, 0)); tell(fills=0); check("size: where nobody can see them there are no keys", not seen("larger") and not seen("menu")); tap("below"); did("size: a tap still makes it large", (7, 0)); tell(fills=1)
tell(resizing=3); check("size: on its way", not seen("below")); tell(resizing=2); tell(live=0, pictureHeight=0, planeMode=0); commands.clear()
tell(resizing=2, live=0, pictureHeight=0, planeMode=0); commands.clear()
for how in (5, 6, 7, *range(-7, 0), -13): tell(resizing=how); look("size, %d" % how); check("size: %d is said" % how, says() not in ("", None) and "driver display" not in says() or how in (-2, -4, -6, -7), says())
tell(resizing=0, car=1); commands.clear()
# how it goes
tell(car=2, live=0, mapping=0, resizing=0, direct=1, smooth=0, carBest=0); check("readout: nothing before CarPlay was open", not seen("readout")); text = lambda n: part(n).property("text")
for smooth, direct, words in ((0, 0, "is off"), (0, 1, "starts when you open it"), (1, 1, "the next time"), (2, 1, "did not start"), (3, 1, "was active"), (4, 1, "half speed"), (3, 2, "failed")):
    tell(carBest=52, smooth=smooth, direct=direct); look("readout, %d %d" % (smooth, direct)); check("readout: " + words, seen("readout") and text("carRate") == "CarPlay: up to 52 pictures a second" and words in text("carSmooth"), text("carSmooth"))
tell(smooth=3, direct=1, mapping=4, mapTold=25, mapNow=0, mapBest=0); check("map: before the first seconds are over", part("mapTest").property("sub") == "Your iPhone is between the gauges"); tell(mapNow=19, mapBest=24); look("readout, map"); room_for(); check("map: its speed", part("mapTest").property("sub") == "Now 19 a second. Best 24, asked for 25", part("mapTest").property("sub"))
for why in (*range(-13, 0), 2, 3, 5, 6): tell(mapping=why); look("readout, map %d" % why)
tell(mapping=0)
for what in (5, 6, 7, -5, -13): tell(resizing=what); part("sizeButton"); look("readout, size %d" % what)
tell(resizing=0, mapping=1, keepMap=1); check("readout: not where the page has to say more", not seen("readout")); tell(mapping=0, keepMap=0, carBest=0, smooth=0, direct=0, car=1); commands.clear()
# a phone call takes the screen
returns = root.findChild(QObject, "returns"); returns.setProperty("interval", 100)
def in_use(): place(4); tell(car=2, size=2, live=0, call=0, hold=0, mapping=0, resizing=0); tap("carplay"); tell(live=1); tell(live=2, pictureHeight=856); commands.clear(); full.clear()
for order in ("call first", "place first"):
    for where in (3, 2):
        in_use()
        if order == "call first": tell(call=1, hold=1); tell(live=1, pictureHeight=0); place(where)
        else: place(where); tell(call=1, hold=1)
        tell(live=0, pictureHeight=0); commands.clear(); QTest.qWait(400); check("call, %s, %d: nothing while it goes on" % (order, where), full == [] and commands == [], (full, commands))
        tell(call=0, hold=0); QTest.qWait(160); check("call, %s, %d: after it full view is asked for" % (order, where), len(full) >= 1, full); place(4); did("call, %s, %d: and CarPlay opens again" % (order, where), (4, 0), (2, 1)) if (4, 0) in commands else did("call, %s, %d: and CarPlay opens again" % (order, where), (2, 1)); full.clear(); QTest.qWait(500); check("call: once", full == [], full); tell(live=2); tell(live=0)
in_use(); tell(call=1, hold=1); place(3); tell(live=0); tell(call=0); QTest.qWait(350); check("call: the camera still has the screen: not over it", full == [], full); tell(hold=0); QTest.qWait(200); check("call: then it comes", len(full) >= 1); place(4); commands.clear(); full.clear(); tell(live=2); tell(live=0)
in_use(); tell(call=1, hold=1); place(3); tell(live=0); full.clear(); tell(call=0, hold=0); QTest.qWait(1200); check("call: the unit does not want it: three times, and then no more", len(full) == 3, full); full.clear(); QTest.qWait(300); check("call: really", full == [])
in_use(); tell(call=1); tell(call=0); QTest.qWait(300); check("call: full view was never left: nothing", full == [] and commands == [], (full, commands)); tell(live=0)
in_use(); place(3); tell(live=0); QTest.qWait(300); check("no call: after the home button the page stays away", full == []); tell(call=1); tell(call=0); QTest.qWait(300); full.clear(); place(4); tell(live=0, call=0)
tell(car=2, live=0); commands.clear(); tell(call=1); place(3); tell(call=0); QTest.qWait(300); check("call: CarPlay was not in use: the page stays away", full == [], full); returns.setProperty("interval", 1500); place(4); tell(car=1, live=0); commands.clear(); full.clear()
faces = {f.property("name") for f in root.findChildren(QObject) if f.metaObject().className() == "QQuickFontLoader"}
check("the page's own font" if not os.environ.get("NO_FONT") else "without the font: in the font of the unit", bool(faces) and all(faces) if not os.environ.get("NO_FONT") else not any(faces), faces)
