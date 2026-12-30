// Nordlys - one line of the settings: what it is, a few words about it, and how it stands. A tap anywhere on it changes it. A thin line below it, and no box around it.
import QtQuick 2.0

Item {
    id: option
    property string title: ""
    property string sub: ""
    property bool on: false
    property string value: ""                     // for what has more than on and off
    property bool lastOne: false                  // of its list: no line below it
    property string label: title + ": " + (value !== "" ? value : on ? "on" : "off")      // tests/test_page.py reads it
    property real free: state_.x - words.x - Math.max(name.width, more.visible ? more.width : 0)      // between the words and the state
    signal tapped()
    height: 74
    opacity: enabled ? 1 : 0.45
    Rectangle { anchors.fill: parent; radius: 12; color: plane.c.line; opacity: press.pressed ? 0.6 : 0 }
    Rectangle { visible: !option.lastOne; width: parent.width; height: 1; anchors.bottom: parent.bottom; color: plane.c.edge; opacity: 0.7 }
    Column {
        id: words
        x: 8; anchors.verticalCenter: parent.verticalCenter
        Words { id: name; text: option.title; color: plane.c.text; font.pixelSize: 28 }
        Words { id: more; visible: option.sub !== ""; text: option.sub; color: plane.c.text2; font.pixelSize: 20 }
    }
    Item {
        id: state_
        anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
        width: option.value !== "" ? stands.width : 84; height: 46
        Words { id: stands; visible: option.value !== ""; anchors.verticalCenter: parent.verticalCenter; text: option.value; color: plane.c.good; font.pixelSize: 26; strong: true }
        Rectangle {                               // the switch
            visible: option.value === ""
            anchors.fill: parent; radius: 23
            color: option.on ? plane.c.primary : plane.c.line
            Behavior on color { ColorAnimation { duration: 140 } }
            Rectangle {
                y: 5; width: 36; height: width; radius: 18
                x: option.on ? parent.width - width - 5 : 5
                color: option.on ? plane.c.onPrimary : plane.c.knob
                Behavior on x { NumberAnimation { duration: 140; easing.type: Easing.OutQuad } }
            }
        }
    }
    MouseArea { id: press; anchors.fill: parent; onClicked: option.tapped() }
}
