// Nordlys - a button; strong: the one to press next, in the colours of the northern lights.
import QtQuick 2.0
import "Theme.js" as T

Rectangle {
    id: key
    property string label: ""
    property bool strong: false
    property int size: 32
    signal tapped()
    height: 92; radius: 18
    opacity: enabled ? 1 : 0.4
    color: strong ? "transparent" : press.pressed ? T.line : T.card
    border.width: strong ? 0 : 1; border.color: T.edge
    BorderImage {
        anchors.fill: parent; visible: key.strong; opacity: press.pressed ? 0.7 : 1
        source: "glow.png"; border.left: 26; border.right: 26; border.top: 26; border.bottom: 26
    }
    Words { anchors.centerIn: parent; text: key.label; color: key.strong ? T.onPrimary : T.text; font.pixelSize: key.size; strong: key.strong }
    MouseArea { id: press; anchors.fill: parent; onClicked: key.tapped() }
}
