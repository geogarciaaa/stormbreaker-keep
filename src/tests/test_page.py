#!/usr/bin/env python3
"""Drives the packaged page on a PC the way view/shell.cpp does on the unit.

  python build.py && python tests/test_page.py [folder for screenshots]

Needs PySide6. A PC has Qt 6, the unit Qt 5.1. test_unit.py runs the program itself."""
import os
import sys
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
from PySide6.QtCore import QObject, QPoint, Qt, QUrl, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQuick import QQuickItem, QQuickView  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

PKG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "pkg")
SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
warnings, failed, commands, full = [], [], [], []


def broken(*what):                                             # else Qt keeps the program alive after an error
    traceback.print_exception(*what); sys.stdout.flush(); os._exit(1)


sys.excepthook = broken


def check(what, ok, seen=""):
    print(("ok    " if ok else "FAILED") + " " + what + ("" if ok else "   " + str(seen)))
    if not ok:
        failed.append(what)


app = QGuiApplication(sys.argv[:1])
qInstallMessageHandler(lambda kind, where, text: warnings.append(text))
view = QQuickView()
view.setResizeMode(QQuickView.SizeRootObjectToView)
view.resize(768, 1024)
view.setSource(QUrl.fromLocalFile(os.path.join(PKG, "qml", "main.qml")))
view.show()
root = view.rootObject()


def part(name, among=None):
    """by its name, also inside a Repeater, which findChild does not see"""
    for item in [root] if among is None else among.childItems():
        found = item if item.objectName() == name else part(name, item)
        if found: return found


root.command.connect(lambda what, value: commands.append((what, value)))
root.fullScreenAsked.connect(lambda: full.append(1))


def tell(**values):
    for k, v in values.items():
        root.setProperty(k, v)
    QTest.qWait(60)


def place(state):
    """what the test car's unit said for the home screen and for full view"""
    x, y, w, h, free = (8, 320, 748, 576, 499) if state == 3 else (10, 56, 748, 856, 56)
    tell(safeX=x, safeY=y, safeWidth=w, safeHeight=h, freeY=free, layoutState=state)


def look(name):
    """a screenshot, and whether every visible text and button is inside the app's place and clear of the others"""
    box, areas = part("box"), []
    inside = box.mapRectToScene(box.boundingRect())

    def walk(item):
        if not item.isVisible():
            return
        text = item.property("text")
        if text or item.property("label"):
            r = item.mapRectToScene(item.boundingRect())
            r.setWidth(min(r.width(), item.property("contentWidth") or r.width()))
            check("%s: inside: %s" % (name, text or item.property("label")), inside.contains(r) and not item.property("truncated"), r)
            areas.append((r, text or item.property("label")))
        if not item.property("label"):
            for c in item.childItems():
                walk(c)
    walk(box)
    for i, (a, s) in enumerate(areas):
        for b, t in areas[i + 1:]:
            if a.intersects(b):
                check("%s: '%s' and '%s' are apart" % (name, s, t), False, (a, b))
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        view.grabWindow().save(os.path.join(SHOTS, name + ".png"))


TABS = {"high": 1, "direct": 1, "pinch": 1, "tile": 1, "dock": 1, "readout": 1, "night": 2, "menuLight": 2, "accent": 2, "boot": 3, "clearLogs": 3, "wireless": 3, "saveLogs": 3, "stickSays": 3, "even": 4, "tone0": 4, "tone1": 4, "tone2": 4, "tone3": 4, "tone4": 4, "wide0": 4, "wide1": 4, "wide2": 4}
TABS.update({n: 0 for n in ("mapKeep", "rate25", "rate30", "rate60", "view", "cardAt", "arrival", "compass", "player", "largeMap")})
TABS.update({n: 2 for n in ("openLine",)})
TABS["mapFirst"] = 1


def turn_to(name):
    """the tab of the settings on which it is"""
    if name in TABS and part("settingsPage").isVisible() and root.property("tab") != TABS[name]:
        tap(("tabMap", "tabCarPlay", "tabLook", "tabCar", "tabSound")[TABS[name]]); QTest.qWait(200)


def tap(name):
    turn_to(name)
    item = part(name)
    QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, item.mapToScene(QPoint(int(item.width() / 2), int(item.height() / 2))).toPoint())
    QTest.qWait(30)



stands = lambda: part("stands").property("text")
key = lambda: part("carplay").property("label").replace("Back to CarPlay", "Open CarPlay") if part("carplay").isVisible() else ""      # which of the two: keep_page.py
page = lambda: part("page").isVisible()
def did(what, *expected):
    """the commands since the last time"""
    check(what, commands == list(expected), commands); commands.clear()


GO_MS = 1100                                                     # the page waits 1000
place(3); look("home"); commands.clear(); QTest.qWait(GO_MS); check("opened, and nothing is known yet: it stays on the home screen", full == [])
tell(hold=1); tell(car=1); QTest.qWait(GO_MS); check("the camera is on: not over it", full == [])
tell(hold=0); check("not at once", full == []); QTest.qWait(GO_MS); check("then full view comes by itself, also without an iPhone: the tests are there", full == [1]); full.clear()
tell(car=2); tell(car=1); QTest.qWait(GO_MS); check("only once", full == [])
place(4); place(3); QTest.qWait(GO_MS); check("and not after the key for the home screen", full == [])
place(2); place(3); QTest.qWait(GO_MS); check("opened again: again", full == [1]); full.clear(); place(4); place(2); tell(hold=2); place(3); QTest.qWait(GO_MS); check("also after a start that ended badly, as CarPlay does not open by itself", full == [1]); full.clear(); tell(hold=0)
place(4); place(2); tell(car=0); place(3); patience = root.findChild(QObject, "patience"); patience.setProperty("interval", 50); QTest.qWait(150); patience.setProperty("interval", 120000); tell(car=1); QTest.qWait(GO_MS); check("the car's program is found much later: the screen is not taken", full == [])
place(4); place(2); place(3); QTest.qWait(100); place(4); QTest.qWait(GO_MS); check("full view was opened by hand meanwhile: nothing more is asked for", full == [])
place(3); tell(car=0); commands.clear()
tap("open"); check("Open full view asks the unit", full == [1])
place(4); did("in full view CarPlay does not open by itself"); look("nothing found yet")
tap("carplay"); did("nothing can be done before the car's program is found"); check("which it says", "looks for" in stands() and not key())
tell(car=1); look("no iPhone"); did("nothing is wanted without an iPhone either"); check("the page says to connect it", stands() == "Connect your iPhone."); check("there is no button for CarPlay", not key())
tell(car=2, size=0); look("ready"); did("an iPhone comes: CarPlay does not cover the tests"); check("ready", key() == "Open CarPlay" and stands() == "Your iPhone is connected."); tap("carplay"); did("a tap sets the size where it was left alone, and opens it", (1, 1), (2, 1)); tell(size=2)
tap("carplay"); did("one tap opens it", (2, 1)); tell(car=1); did("the iPhone is unplugged before its picture came: the next one opens by itself", (2, 2)); tell(car=2); did("once")
tell(live=1); look("asking"); check("while it asks, that is said", "waits for the picture" in stands() and key() == "Stop"); tap("carplay"); did("and a tap stops it", (2, 0))
tell(live=3, size=1); look("once more"); check("while the iPhone connects once more, that is said", "Your iPhone connects again" in stands() and not key())
tell(live=-5, car=1); look("not back"); did("it is waited for", (2, 2)) if root.property("asked") else did("nothing was asked for"); check("what to do if it does not come back", "Disconnect your iPhone. Then connect it again." in stands() and not key()); tell(car=2, size=2); check("and it can be asked once more", "Disconnect your iPhone. Then connect it again." in stands() and key() == "Try again")
tell(live=2, pictureHeight=856); look("live"); check("the page makes room", not page() and not part("again").isVisible())
tap("touch"); did("a finger on the picture is told at once", (3, 1))
tell(planeMode=1); check("on the video plane nothing covers the picture", part("box").property("color").alpha() == 0); tell(planeMode=0); check("else there is a ground under it", part("box").property("color").alpha() == 255)
tell(live=1, pictureHeight=0); look("coming back"); check("the reversing camera comes: no word, and nothing to tap", not page() and not part("again").isVisible() and not key()); did("the last picture is to stay", (4, 1))
QTest.qWait(1100); check("however long it takes", not page())
QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(240, 420)); QTest.qWait(30); did("a tap there does nothing")
tell(live=2, pictureHeight=856); check("the picture is back", not page()); did("the last one goes", (4, 0))
late = root.findChild(QObject, "late"); check("a minute is not yet long", late.property("interval") == 60000); late.setProperty("interval", 80)
tell(live=1, pictureHeight=0); QTest.qWait(150); did("after a long wait the last picture goes, and CarPlay stays asked for", (4, 1), (4, 0)); check("and the page says how things stand", page() and "waits for the picture" in stands() and key() == "Stop")
tell(live=2, pictureHeight=856); check("CarPlay comes back from there, too", not page()); late.setProperty("interval", 60000)
tell(live=1, pictureHeight=0); check("the next time it is as the first time", not page()); tell(live=2); tell(live=0); tell(live=1); check("and an iPhone that is asked for the first time is said", page() and key() == "Stop")
tell(live=2); tell(live=1); tell(live=-3); check("no picture after all: the page says why", page() and "did not send a picture" in stands() and key() == "Try again")
tell(live=2); tell(live=1); tell(live=3); check("the iPhone connects once more: the page says so", page() and "Your iPhone connects again" in stands())
tell(live=2); tell(live=1); place(3); check("full view is left meanwhile: the home screen is as ever", page() and part("open").isVisible() and not key()); commands.clear(); place(4); check("and back in full view the page is there", page()); commands.clear()
tell(live=2, pictureHeight=856); tell(size=1, pictureHeight=480); look("live, small"); check("a small picture says how it gets large", part("again").isVisible() and part("again").property("y") > 188 + 480)
commands.clear(); place(3); did("leaving full view ends it", (2, 0))
tell(live=0, pictureHeight=0); place(4); look("small"); did("back in full view it waits for a tap"); check("and the page is there until then", page() and key() == "Open CarPlay")
tell(live=2, pictureHeight=856); commands.clear(); tell(live=0, pictureHeight=0, car=1); tell(car=2); did("the iPhone was unplugged after its picture: the next one does not cover the tests")
for live, says in ((-1, "cannot find CarPlay"), (-2, "did not answer"), (-3, "did not send a picture"), (-4, "restart your head unit")):
    tell(live=live); look("ended %d" % live); check("why it ended: " + says, says in stands() and key() == "Try again")
tap("carplay"); did("it can be tried again", (2, 1)); tell(car=1); commands.clear(); check("without an iPhone that is no longer of interest", "Connect your iPhone" in stands() and not key())

tell(live=0, size=0)
for car, says in ((-1, "cannot connect to CarPlay"), (-2, "does not operate with the CarPlay version"), (-3, "is taking over CarPlay")):
    tell(car=car); look("car %d" % car); check(says, says in stands() and not key())
    place(3); look("home, car %d" % car); check("on the home screen, too", says in stands()); place(4); commands.clear()
place(3); tell(car=0); look("home, nothing yet"); tell(car=1); look("home, no iPhone"); check("the home screen promises nothing", stands() == "Connect your iPhone."); tell(car=2); look("home, iPhone"); check("an iPhone is there", stands() == "Your iPhone is connected.")
place(4); tell(car=1, size=1, hold=0, live=0); check("no iPhone: the page promises nothing", stands() == "Connect your iPhone."); tell(hold=2); check("nor after a bad start", stands() == "Connect your iPhone.")
place(4); commands.clear(); tell(car=1, size=0, hold=2, live=0); look("size left alone"); check("the size was left alone after a bad start: that is said, and a tap changes it, also without an iPhone", "stopped soon after the last start" in stands() and key() == "Open CarPlay"); tap("carplay"); did("that tap", (1, 1), (2, 1)); tell(size=1); check("then it is as ever", "Connect your iPhone" in stands() and not key()); tell(hold=0, size=2, car=2); place(3); commands.clear()
tell(live=-3); check("why it ended is only for full view", stands() == "Your iPhone is connected."); tell(live=-5); look("home, not back"); check("but not what to do", "Disconnect your iPhone. Then connect it again." in stands()); tell(live=3); look("home, once more")
tell(live=2); check("the picture is only for full view", part("open").isVisible() and page())
tell(freeY=320, live=0); look("home, no banner"); tell(freeY=499)
DISPLAY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "display_page.py")      # the driver display, and what belongs to it
exec(compile(open(DISPLAY).read(), DISPLAY, "exec"))
KEEP = os.path.join(os.path.dirname(DISPLAY), "keep_page.py")                              # "Keep on" and Odinforce
exec(compile(open(KEEP).read(), KEEP, "exec"))
OF_THE_PC = "Injection of parameters", "Populating font family"      # Qt 6 wants another way to write it, which Qt 5.1 does not know; a slow start of the PC's fonts
if os.environ.get("NO_FONT"): OF_THE_PC += "font/text.ttf", "font/strong.ttf"      # they are not there on purpose
warnings = [w for w in warnings if not any(x in w for x in OF_THE_PC)]
check("no warnings from the page", not warnings, warnings)
sys.exit(1 if failed else 0)
