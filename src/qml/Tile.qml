// Nordlys - a tile of the main page: a sign, what it is and how it stands. A tap changes it; held, it leads to its settings.
import QtQuick 2.0

Rectangle {
    id: tile
    property string title: ""
    property string sub: ""
    property string sign: ""                      // sign-<this>-dark.png and -light.png, made by build.py
    property bool on: false
    property string value: ""
    property string label: title + ": " + (value !== "" ? value : on ? "on" : "off")      // tests/test_page.py reads it
    property real free: width - 40 - Math.max(name.width, more.width)
    signal tapped()
    signal held()
    radius: 20
    opacity: enabled ? 1 : 0.45
    color: press.pressed ? plane.c.line : plane.c.card
    border.width: on ? 2 : 1; border.color: on ? plane.c.primary : plane.c.edge
    Behavior on border.color { ColorAnimation { duration: 160 } }
    Rectangle {
        x: 20; y: 16; width: 50; height: width; radius: 25
        color: tile.on ? plane.c.primary : plane.c.line
        Behavior on color { ColorAnimation { duration: 160 } }
        Image { anchors.centerIn: parent; width: 30; height: 30; smooth: true; source: "sign-" + tile.sign + (tile.on || plane.menu === 1 ? "-dark.png" : "-light.png") }
    }
    Words { x: 84; anchors.verticalCenter: undefined; y: 27; text: tile.value !== "" ? tile.value : tile.on ? "On" : "Off"; color: tile.on ? plane.c.good : plane.c.text2; font.pixelSize: 24; strong: true }
    Column {
        x: 20; anchors.bottom: parent.bottom; anchors.bottomMargin: 14
        Words { id: name; text: tile.title; color: plane.c.text; font.pixelSize: 28; strong: true }
        Words { id: more; text: tile.sub; color: plane.c.text2; font.pixelSize: 20 }
    }
    MouseArea { id: press; anchors.fill: parent; onClicked: tile.tapped(); onPressAndHold: tile.held() }
}
