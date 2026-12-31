"""display_page.py - the driver display on the page: its key, its options and its messages, what is over the iPhone's picture, the bar of icons, and our icon in CarPlay. test_page.py runs this at its end."""
ON, OFF, RESTART = "Driver map: on", "Driver map: off", "Restart your head unit before you use CarPlay again."
seen = lambda name: bool(part(name)) and part(name).isVisible()
edge = lambda name: part(name).mapRectToScene(part(name).boundingRect())
labels = lambda: [part(n).property("label").replace("Back to CarPlay", "Open CarPlay") for n in ("mapTest", "carplay") if part(n).isVisible()]
def options():
    """on the page behind Settings, if one can get there"""
    if not seen("settings"): return []
    tap("settings"); there = []
    for n in ("largeMap", "dock"):
        turn_to(n)
        if part(n).isVisible() and part(n).isEnabled(): there.append(part(n).property("label"))
    tap("back"); return there


def within(*names):
    """each of them is tapped, on the settings page"""
    tap("settings"); [tap(n) for n in names]; tap("back")


said = lambda: part("says").property("text") if part("says").isVisible() else None
says = lambda: part("says").property("text") if root.property("full") else None      # also what is only there after a tap on the line above it

place(3); tell(car=1, live=0, size=2, mapping=0, pictureHeight=0, dim=0, planeMode=0); check("on the home screen there is nothing of it", labels() == [] and options() == [] and says() is None)
place(4); commands.clear(); look("menu"); check("the menu without an iPhone: the driver display and its two settings", labels() == [OFF] and options() == ["Directions and text: Normal", "CarPlay icon bar: Auto"], (labels(), options())); check("the page says what it is for, and when", says() == "Nordlys shows Maps from your iPhone on the driver display (DIM). Use it only when you are parked.", says())
check("nothing is left of the old tests", not [n for n in ("dimTest", "resizeTest", "buttonTest", "chipTest", "asks", "testStop", "makeSmall", "strip") if part(n)])
tell(car=2); look("menu, iPhone"); check("with an iPhone: CarPlay above it", labels() == [OFF, "Open CarPlay"] and len(options()) == 2, labels()); did("and nothing covers them by itself"); rows = [edge(n) for n in ("says", "carplay", "mapTest")]; check("nothing lies over anything else", all(a.bottom() < b.top() for a, b in zip(rows, rows[1:])), rows)
for car in (0, -1, -2, -3): tell(car=car); check("nothing to tap while the car's program is not there: %d" % car, labels() == [] and options() == [], labels())
tell(car=1); commands.clear(); tap("settings"); look("settings")
for n, what, steps in (("largeMap", 18, ((3, "Directions and text: Medium"), (1, "Directions and text: Large"), (4, "Directions and text: Extra large"), (2, "Directions and text: Small"), (0, "Directions and text: Normal"))), ("dock", 20, ((1, "CarPlay icon bar: Bottom"), (2, "CarPlay icon bar: Side"), (0, "CarPlay icon bar: Auto")))):
    for v, words in steps: tap(n); did("%s: %s" % (n, words), (what, v)); check("and the key says so", part(n).property("label") == words)
tap("back"); did("the way back changes nothing")
tell(damaged=True); check("the memory of the car's CarPlay program was damaged: what to do is said first", says().startswith(RESTART), says()); tell(damaged=False)
tell(dim=-7); check("that the car's map is not back is said, also if nobody has tapped anything", "Restart your head unit" in says(), says()); tell(dim=0, chip=-8); check("nor that 0.1.9 was cut off in its video test, which leaves CarPlay without a decoder", says() == "The app stopped during a video test. Restart your head unit before you use CarPlay again.", says()); tell(chip=0); tell(dim=-1); check("other things of that kind are not", "when you are parked" in says(), says()); tell(dim=0); commands.clear()

# it ends while CarPlay is only asked for
tell(car=2)
for t, on, off in (("mapping", 2, 0), ("mapping", 2, -5)): tell(**{t: on}); tell(live=1); commands.clear(); tell(**{t: off}); did("%s %d: it ends before CarPlay's picture came: it is not closed halfway" % (t, off)); tell(live=0); did("and CarPlay is not wanted any more", (2, 0)); tell(**{t: 0}); commands.clear()
tell(mapping=2, live=1); tell(live=2); commands.clear(); tell(mapping=5); did("it ends with the picture there: CarPlay goes, and the page is there", (2, 0), (19, 0)); tell(mapping=2, live=1); tell(live=2); tell(live=1); commands.clear(); tell(mapping=0); did("while the reversing camera has the screen nothing is asked for"); tell(live=0); commands.clear()

# the whole way
tell(car=1); commands.clear(); tap("mapTest"); did("a tap turns the driver display on", (11, 1)); tell(mapping=1); did("CarPlay opens with the next iPhone", (2, 2)); look("map, connect"); check("the page says what to do", says() == "Connect your iPhone now. CarPlay opens automatically. Then look at the driver display. To change it, tap the Nordlys icon in CarPlay. If there is no icon, push the home button.", says()); check("only its own button is there", labels() == [ON], labels())
tell(mapping=0); did("ended before an iPhone came: CarPlay is not wanted any more", (2, 0)); tell(car=2); tap("mapTest"); did("with an iPhone connected", (11, 1)); tell(mapping=1); did("CarPlay does not open yet: this iPhone was not told"); look("map, connect again"); check("the page says so", "Disconnect your iPhone. Then connect it again." in says(), says())
tell(car=1); did("unplugged: CarPlay opens with the next one", (2, 2)); tell(car=2); did("once"); tell(mapping=2, live=1); look("map, waits"); check("it waits for the map", says() == "The driver display waits for your iPhone.", says())
wait_label = root.findChild(QObject, "labelTime"); state = lambda: part("testSays").property("text") if part("testState").isVisible() else None; ours = lambda: [n for n in ("optionKeys",) if part(n).isVisible()]
commands.clear(); tell(live=2, pictureHeight=856, planeMode=1); did("CarPlay is there: a label over it for a moment, and the program knows", (19, 1)); look("map, over the picture")
check("it says that none has come yet, and there is no key over CarPlay", state() == "Display: wait" and ours() == [], (state(), ours())); QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, edge("testState").center().toPoint()); QTest.qWait(30); did("a finger on the label is for the iPhone", (3, 1)); check("the small picture's note is not there", not part("again").isVisible())
tell(mapping=3, mapPictures=12); check("it comes, and is not to be seen yet", state() == "Display: wait" and "sent 12 pictures" in part("says").property("text"), state()); wait_label.setProperty("interval", 100); commands.clear(); tell(mapping=4); did("the label begins anew, as something new is to be seen", (19, 0), (19, 1)); check("it is between the gauges", state() == "Display: on", state()); look("map, on"); QTest.qWait(200); did("the label goes by itself", (19, 0)); check("and CarPlay is free", state() is None and ours() == [], (state(), ours())); wait_label.setProperty("interval", 10000)
tell(live=0, pictureHeight=0); commands.clear(); label_of = lambda n: part(n).property("label"); look("map, options"); check("the page: what one sees, the keys for it, its end, and CarPlay", says() == "Your iPhone is on the driver display." and ours() == ["optionKeys"] and labels() == [ON, "Open CarPlay"], (says(), ours(), labels()))
below = edge("says").bottom(); rows = [edge(n) for n in ("carplay", "mapTest", "zoomIn")]; check("nothing lies over anything else", below <= rows[0].top() and all(a.bottom() < b.top() for a, b in zip(rows, rows[1:])) and rows[-1].bottom() < edge("box").bottom() and edge("zoomIn").right() < edge("zoomOut").left()  , (below, rows))
tell(damaged=True); check("nor with the longest thing that can be said there", edge("says").bottom() <= rows[0].top(), (edge("says"), rows[0])); tell(damaged=False); tap("zoomIn"); did("larger", (14, 1)); tap("zoomOut"); did("smaller", (14, 0))
tap("settings"); look("settings, map on"); check("what the iPhone only hears when it connects cannot be changed now", not any(part(n).isEnabled() for n in ("mapKeep", "largeMap", "speed", "dock", "direct", "high")) and "turn Driver map off first" in part("note").property("text")); commands.clear(); [tap(n) for n in ("mapKeep", "largeMap", "rate25", "dock")]; did("and a tap there does nothing")
for n, what, steps in (("view", 15, ((1, "Driver map shows: Map only"), (2, "Driver map shows: Turn only"), (0, "Driver map shows: Map and turn"))), ("cardAt", 36, ((1, "Turn and arrival: Top"), (2, "Turn and arrival: Left"), (3, "Turn and arrival: Right"), (0, "Turn and arrival: Automatic"))), ("arrival", 16, ((0, "Arrival time: off"), (1, "Arrival time: on"))), ("compass", 17, ((1, "Compass: on"), (0, "Compass: off")))):
    for v, words in steps: tap(n); did("%s: %s" % (n, words), (what, v)); check("and the key says so", label_of(n) == words, label_of(n))
tap("back"); tap("mapTest"); did("a tap ends it", (11, 0)); tell(live=2, pictureHeight=856); commands.clear(); tell(mapping=5); did("over: the label goes, and CarPlay goes by itself", (2, 0), (19, 0)); check("nothing is over the picture any more", state() is None and ours() == [], (state(), ours())); tell(live=0, pictureHeight=0)
halfway = root.findChild(QObject, "halfway")
tell(mapping=4, live=1); commands.clear(); tell(mapping=-11); did("OVER WHILE CARPLAY IS ON ITS WAY: IT IS NOT CLOSED HALFWAY (a black part of the screen, in the car)"); QTest.qWait(200); did("nor a moment later"); check("the page says why it is over", "driver display" in says(), says())
tell(live=2, pictureHeight=856); did("its picture has come: now it is closed", (2, 0)); check("and nobody waits any more", not halfway.property("running")); tell(live=0, pictureHeight=0); tell(live=1); tell(live=2); did("once"); tell(live=0)
tell(mapping=4, live=1); commands.clear(); tell(mapping=-11); tell(live=3); did("nor while the iPhone connects once more"); tell(live=1); tell(live=2); did("but when its picture is there", (2, 0)); tell(live=0); commands.clear()
tell(mapping=4, live=1); commands.clear(); tell(mapping=-11); tell(live=-3); did("no picture comes, and the app has given up: closed, too", (2, 0)); tell(live=0); commands.clear()
tell(mapping=4, live=1); commands.clear(); halfway.setProperty("interval", 100); tell(mapping=-11); QTest.qWait(200); did("neither for long: closed all the same", (2, 0)); halfway.setProperty("interval", 10000); tell(live=0); commands.clear()
tell(mapping=4, live=1); tell(mapping=-11); place(3); did("the home screen comes meanwhile: closed at once", (2, 0)); check("and nobody waits", not halfway.property("running")); tell(live=0); place(4); commands.clear(); tell(mapping=5)
look("display, over"); check("it is over: no question, and it can be turned on again", says() == "The map of your car is on the driver display again." and labels() == [OFF, "Open CarPlay"], (says(), labels())); tell(mapping=6); check("or that nothing came", "did not send a picture" in says() and "Directions and text" not in says(), says())
within("largeMap"); check("with the larger view on, that may be the reason", "Set Directions and text to Normal." in says(), says()); tell(largeMap=0); commands.clear()
texts = set()
for why in (*range(-12, -8), *range(-7, 0)): tell(mapping=why); look("map, ended %d" % why); texts.add(says()); check("it can be tried again", OFF in labels())
check("each reason has its own words", len(texts) == 11 and not {"", None} & texts, texts)
tell(mapping=1, car=2); place(3); commands.clear(); place(4); did("back in full view in the test, with the same iPhone: nothing opens"); tell(mapping=0, live=3); look("map, once more"); check("while the iPhone connects once more the page says so, and only the tests that do not disturb it could begin", part("carplay").isVisible() is False and labels() == [], labels())
tell(live=0, mapping=0, dim=0)
with open(os.path.join(os.path.dirname(DISPLAY), "..", "view", "dim.c")) as f: spot = [int(n) for n in __import__("re").search(r'"our label", (\d+), (\d+)', f.read()).groups()]
commands.clear(); tell(mapping=2, live=2, pictureHeight=856, planeMode=1); label = edge("testState"); words = edge("testSays"); check("view/dim.c looks for the label where it is, beside its words", label.left() + 5 <= spot[0] and spot[0] + 16 <= words.left() and label.top() + 5 <= spot[1] and spot[1] + 16 <= label.bottom() - 5, (label, words, spot)); tell(mapping=0, live=0, pictureHeight=0, planeMode=0)

# our icon in CarPlay
tell(car=2, mapping=4, live=2, pictureHeight=856, planeMode=1); commands.clear(); tell(homeTaps=1); did("our icon in CarPlay was tapped: CarPlay goes", (2, 0)); tell(live=0, pictureHeight=0, planeMode=0); look("icon, tapped")
check("and the page has the keys for the display, its end and the way back", all(seen(n) for n in ("optionKeys", "zoomIn", "mapTest", "carplay")) and part("carplay").property("label") == "Back to CarPlay"); commands.clear(); tap("carplay"); did("the way back", (2, 1)); tell(live=2, pictureHeight=856, planeMode=1); commands.clear(); tell(homeTaps=2); did("the next tap", (2, 0))
tell(live=0, pictureHeight=0, planeMode=0); commands.clear(); tell(homeTaps=3); did("a tap that is heard late, when the page is there already: nothing"); place(3); commands.clear(); tell(homeTaps=4); did("nor on the home screen"); place(4); tell(mapping=0); commands.clear()

# the settings close by themselves
tell(car=2, live=0, mapping=0); tap("settings"); check("the settings are there, and not the main page", seen("settingsPage") and not seen("main")); tell(live=2, pictureHeight=856); tell(live=0, pictureHeight=0); check("CarPlay came and went: the main page", seen("main") and not seen("settingsPage"))
tap("settings"); place(3); check("the home screen: the main page", seen("main")); place(4); check("and back", seen("main")); tap("settings"); tell(car=0); check("the car's program is gone: the main page says so", seen("main") and "looks for" in stands()); tell(car=1); tap("back") if seen("settingsPage") else None; commands.clear()
