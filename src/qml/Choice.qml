// Nordlys - a few words side by side, of which one counts. What marks it slides from one to the other.
import QtQuick 2.0

Rectangle {
    id: choice
    property var words: []
    property var names: []                        // of the keys, for tests/test_page.py
    property int at: 0
    property int size: 24
    signal chosen(int which)
    radius: height / 2; color: plane.c.card; border.width: 1; border.color: plane.c.edge
    Rectangle {
        y: 4; height: parent.height - 8; radius: height / 2; color: plane.c.primary
        width: (parent.width - 8) / Math.max(1, choice.words.length); x: 4 + choice.at * width
        Behavior on x { NumberAnimation { duration: 160; easing.type: Easing.OutQuad } }
    }
    Repeater {
        model: choice.words.length
        Item {
            property string label: choice.words[index]
            property bool strong: choice.at === index
            objectName: choice.names[index] || ""
            x: 4 + index * width; y: 0; width: (choice.width - 8) / choice.words.length; height: choice.height
            Words { anchors.centerIn: parent; text: parent.label; strong: parent.strong; color: parent.strong ? plane.c.onPrimary : plane.c.text; font.pixelSize: choice.size }
            MouseArea { anchors.fill: parent; onClicked: choice.chosen(index) }
        }
    }
}
