// Nordlys - one line of the settings: what it is, a few words about it, and how it stands. A tap anywhere on it changes it.
import QtQuick 2.0

Rectangle {
    id: option
    property string title: ""
    property string sub: ""
    property bool on: false
    property string value: ""                     // for what has more than on and off
    property string label: title + ": " + (value !== "" ? value : on ? "on" : "off")      // tests/test_page.py reads it
    property real free: pill.x - words.x - Math.max(name.width, more.visible ? more.width : 0)      // between the words and the state
    signal tapped()
    height: 76; radius: 16
    opacity: enabled ? 1 : 0.4
    color: press.pressed ? plane.c.line : plane.c.card
    border.width: 1; border.color: plane.c.edge
    Column {
        id: words
        x: 22; anchors.verticalCenter: parent.verticalCenter
        Words { id: name; text: option.title; color: plane.c.text; font.pixelSize: 28 }
        Words { id: more; visible: option.sub !== ""; text: option.sub; color: plane.c.text2; font.pixelSize: 20 }
    }
    Rectangle {
        id: pill
        anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
        width: Math.max(104, stands.width + 40); height: 50; radius: 25
        color: option.on && option.value === "" ? plane.c.primary : plane.c.line
        Words { id: stands; anchors.centerIn: parent; text: option.value !== "" ? option.value : option.on ? "On" : "Off"; color: option.on && option.value === "" ? plane.c.onPrimary : plane.c.text; font.pixelSize: 26 }
    }
    MouseArea { id: press; anchors.fill: parent; onClicked: option.tapped() }
}
