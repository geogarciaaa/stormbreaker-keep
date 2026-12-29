"""keep_page.py - what this version adds to the page: the map that begins by itself, its speed, Odinforce, and the settings page. test_page.py runs this at its end."""
place(4); tell(car=1, live=0, size=2, mapping=0, pictureHeight=0, dim=0, planeMode=0, chip=0, damaged=False, keepMap=0, direct=-1, hold=0, mapRate=15); commands.clear(); tap("settings"); did("the settings: nothing is asked for")
ROWS = "mapKeep", "largeMap", "speed", "direct", "dock", "view", "arrival", "compass"
label_is = lambda n: part(n).property("label")
check("keep: off at first", label_is("mapKeep") == "Start map with the car: off"); check("no word of Odinforce where the unit has none", not seen("direct"))
tap("mapKeep"); did("keep: a tap asks for it", (21, 1)); tell(keepMap=1); check("keep: and it says so", label_is("mapKeep") == "Start map with the car: on"); commands.clear(); tap("mapKeep"); did("keep: another tap ends it", (21, 0)); tell(keepMap=0); commands.clear()
tell(direct=0); look("settings, all"); check("odinforce: off", seen("direct") and label_is("direct") == "Smoother CarPlay: off")
tap("direct"); did("odinforce: a tap asks for it", (22, 1)); tell(direct=1); check("odinforce: on", label_is("direct") == "Smoother CarPlay: on"); commands.clear(); tap("direct"); did("odinforce: another tap ends it", (22, 0))
tell(direct=2); look("settings, odinforce failed"); check("odinforce: it did not go well", label_is("direct") == "Smoother CarPlay: Failed"); commands.clear(); tap("direct"); did("odinforce: a tap tries it again", (22, 1))
for rate in (15, 20, 25): commands.clear(); tap("rate%d" % rate); did("speed: %d" % rate, (23, rate)); tell(mapRate=rate); check("speed: only that one is marked", [part("rate%d" % r).property("strong") for r in (15, 20, 25)] == [r == rate for r in (15, 20, 25)])
tell(mapRate=15); rows = [edge(n) for n in ROWS]; check("nothing lies over anything else, and the note is below", all(a.bottom() < b.top() for a, b in zip(rows, rows[1:])) and rows[-1].bottom() < edge("note").top() and edge("back").bottom() < rows[0].top(), rows)
for dock in (0, 1, 2):
    for what in (0, 1, 2): tell(dock=dock, view=what); check("the words end before the state, %d %d" % (dock, what), all(part(n).property("free") > 12 for n in ROWS if n != "speed"), [(n, part(n).property("free")) for n in ROWS])
tell(dock=0, view=0, direct=0); check("fingers: each is at least 56 high", all(edge(n).height() >= 56 for n in ROWS + ("rate15", "back")))
tap("back"); check("back on the main page", seen("main") and seen("mapTest") and not seen("mapKeep")); tell(car=2); look("main, iPhone"); check("CarPlay is the largest, and the one to tap", edge("carplay").height() > edge("mapTest").height() and part("carplay").property("strong")); check("main: the words end before the state", part("mapTest").property("free") > 12, part("mapTest").property("free"))
tell(mapping=4); look("main, map"); check("main: the same with the map", part("mapTest").property("free") > 12); tell(mapping=0, live=0, car=1); commands.clear()
