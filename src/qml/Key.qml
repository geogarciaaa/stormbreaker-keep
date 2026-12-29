// Nordlys - a button; strong: the one to press next, in the colours of the northern lights.
import QtQuick 2.0

Rectangle {
    id: key
    property string label: ""
    property bool strong: false
    property int size: 32
    signal tapped()
    height: 92; radius: 18
    opacity: enabled ? 1 : 0.4
    color: strong ? "transparent" : press.pressed ? plane.c.line : plane.c.card
    border.width: strong ? 0 : 1; border.color: plane.c.edge
    BorderImage {
        anchors.fill: parent; visible: key.strong; opacity: press.pressed ? 0.7 : 1
        source: "glow" + plane.accent + ".png"; border.left: 26; border.right: 26; border.top: 26; border.bottom: 26
    }
    Words { anchors.centerIn: parent; text: key.label; color: key.strong ? plane.c.onPrimary : plane.c.text; font.pixelSize: key.size; strong: key.strong }
    MouseArea { id: press; anchors.fill: parent; onClicked: key.tapped() }
}
