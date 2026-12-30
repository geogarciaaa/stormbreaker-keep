#!/usr/bin/env python3
"""Drives Nordlys's page for the IHU 3.2 on a PC the way example/shell.cpp does on the unit:  python build.py --app nordlys && python nordlys/test_page.py [folder for screenshots]"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen"); os.environ.setdefault("QT_QUICK_BACKEND", "software")
from PySide6.QtCore import QPoint, Qt, QUrl, qInstallMessageHandler  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQuick import QQuickView  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

PKG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build", "pkg"); SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
warnings, failed, commands, full = [], [], [], []


def check(what, ok, seen=""):
    print(("ok    " if ok else "FAILED") + " " + what + ("" if ok else "   " + str(seen)))
    if not ok: failed.append(what)


app = QGuiApplication(sys.argv[:1]); qInstallMessageHandler(lambda kind, where, text: warnings.append(text))
view = QQuickView(); view.setResizeMode(QQuickView.SizeRootObjectToView); view.resize(768, 1024); view.setSource(QUrl.fromLocalFile(os.path.join(PKG, "qml", "main.qml"))); view.show(); root = view.rootObject()


def part(name, among=None):
    for item in [root] if among is None else among.childItems():
        found = item if item.objectName() == name else part(name, item)
        if found: return found


root.command.connect(lambda what, value: commands.append((what, value))); root.fullScreenAsked.connect(lambda: full.append(1))


def tell(**values):
    for k, v in values.items(): root.setProperty(k, v)
    QTest.qWait(40)


def tap(name):
    commands.clear(); full.clear(); i = part(name); p = i.mapToScene(i.boundingRect().center()); QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(int(p.x()), int(p.y()))); QTest.qWait(40)


def look(name):
    """each text is inside the app's place, in the part where touches are the app's, and clear of the others"""
    box = part("box"); room = box.mapRectToScene(box.boundingRect()); top = root.property("freeY"); seen = []

    def walk(i):
        if not i.isVisible(): return
        if i.property("text"):
            r = i.mapRectToScene(i.boundingRect()); r.setWidth(min(r.width(), i.property("contentWidth") or r.width())); seen.append((r, i.property("text"))); check("%s: inside: %s" % (name, i.property("text")), room.contains(r) and r.top() >= top - 1 and not i.property("truncated"), r)
        for c in i.childItems(): walk(c)
    walk(box)
    for n, (a, s) in enumerate(seen):
        for b, t in seen[n + 1:]:
            if a.intersects(b): check("%s: '%s' and '%s' are apart" % (name, s, t), False, (a, b))
    if SHOTS: os.makedirs(SHOTS, exist_ok=True); view.grabWindow().save(os.path.join(SHOTS, name + ".png"))


def place(state):
    x, y, w, h, free = (8, 320, 748, 576, 499) if state == 3 else (10, 56, 748, 856, 56)
    tell(safeX=x, safeY=y, safeWidth=w, safeHeight=h, freeY=free, layoutState=state)


check("the page is there", root is not None)
place(3); tell(car=2, size=2); look("tile"); check("the tile asks for no picture", (2, 1) not in commands); tap("open"); check("Open CarPlay: full view is asked for", full == [1])
tap("map"); check("the map is asked for with 60", commands == [(4, 60)], commands); tell(dimRate=60, dim=5); look("tile, map"); tap("map"); check("and turned off", commands == [(4, 0)], commands); tap("speed"); check("30 instead", commands == [(4, 30)], commands); tell(dimRate=30)
tap("way"); check("the chip", commands == [(5, 1)], commands); tell(dimChip=1); tap("way"); check("the processor", commands == [(5, 0)], commands); tell(dim=-5); look("tile, too slow"); tap("map"); check("it gave up: a tap tries again", commands == [(4, 30)], commands); tell(dim=0, dimRate=0)
commands.clear(); place(4); check("full view: the picture is asked for", (2, 1) in commands, commands); tell(live=2, pictureHeight=856); check("over CarPlay there is nothing of ours", not part("list").isVisible())
commands.clear(); QTest.mousePress(view, Qt.LeftButton, Qt.NoModifier, QPoint(300, 500)); QTest.qWait(30); check("a finger is passed on", commands == [(3, 1)], commands); QTest.mouseRelease(view, Qt.LeftButton, Qt.NoModifier, QPoint(300, 500))
commands.clear(); place(3); check("home again: no picture", (2, 0) in commands, commands); place(4); tell(live=0)
for car in range(-3, 3):
    for live in (-5, -1, 0, 1, 3):
        for size in (0, 1, 2): tell(car=car, live=live, size=size, sum=-559038737)
        look("full, car %d, live %d" % (car, live))
tell(car=-2, live=0); check("an unknown CarPlay program: its number is said, and nothing can be turned on", "DEADBEEF" in part("says").property("text") and not part("map").isEnabled() and not part("open").isEnabled()); tap("map"); check("a tap does nothing", not commands, commands); place(3); look("tile, unknown")
place(4); tell(car=2, live=0, size=2)
for dim in range(-5, 6): tell(dim=dim, dimRate=60); look("full, map %d" % dim)
tell(dim=0, dimRate=0); tap("pinch"); check("two fingers", commands == [(6, 2)], commands); tell(pinch=3); tap("pinch"); check("one", commands == [(6, 1)], commands)
check("no word against it from Qt", not [w for w in warnings if "font" not in w.lower() and "propagate" not in w.lower()], warnings[:3])
print("%d failed" % len(failed)); sys.stdout.flush(); os._exit(bool(failed))
