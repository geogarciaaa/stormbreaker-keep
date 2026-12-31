// Nordlys - what the driver display will show, small: the map between two gauges, with what is chosen on the page beside it. A drawing, not the iPhone's map.
import QtQuick 2.0
import "Theme.js" as T

Item {
    id: preview
    property bool dark: plane.night !== 1
    property color ground: dark ? "#1b2433" : "#e6e9dd"
    property color street: dark ? "#42506b" : "#ffffff"
    property real big: plane.largeMap ? 1.3 : 1
    Rectangle { anchors.fill: parent; radius: 20; color: "#05070d"; border.width: 1; border.color: plane.c.edge }
    Repeater {                                    // the gauges
        model: 2
        Rectangle {
            width: 124; height: width; radius: 62; color: "transparent"; border.width: 3; border.color: "#3a4256"
            anchors.verticalCenter: parent.verticalCenter; x: index ? preview.width - width - 24 : 24
            Rectangle { width: 3; height: 46; radius: 1; color: plane.c.primary; x: 60; y: 16; transformOrigin: Item.Bottom; rotation: index ? 40 : -50 }
        }
    }
    Rectangle {
        anchors.centerIn: parent; width: 300; height: 136; radius: 8; clip: true
        color: plane.view === 2 ? "#0c1220" : preview.ground
        Item {
            visible: plane.view !== 2; anchors.fill: parent
            Rectangle { x: -40; y: 58 * preview.big; width: 400; height: 12 * preview.big; color: preview.street; rotation: -12 }
            Rectangle { x: 60; y: -40; width: 10 * preview.big; height: 240; color: preview.street; rotation: 20 }
            Rectangle { x: 226; y: -40; width: 8 * preview.big; height: 240; color: preview.street; rotation: -8 }
            Rectangle { x: 144; y: 66; width: 12 * preview.big; height: 100; color: "#3b8cff"; rotation: 0 }
            Rectangle { x: 140; y: 84; width: 20 * preview.big; height: width; radius: width / 2; color: "#ffffff"; border.width: 4; border.color: "#1478e6" }
            Rectangle { visible: plane.compass; x: 264; y: 8; width: 28; height: 28; radius: 14; color: "#cc0b0f1e"; Words { anchors.centerIn: parent; text: "N"; color: "#ffffff"; font.pixelSize: 16; strong: true } }
            Rectangle { visible: plane.arrival; x: 8; y: plane.player ? 78 : 104; width: 76; height: 24; radius: 6; color: "#cc0b0f1e"; Words { anchors.centerIn: parent; text: "8:15 PM"; color: "#ffffff"; font.pixelSize: 15 } }
        }
        Rectangle {                               // the next turn
            visible: plane.view !== 1
            x: plane.view === 2 ? 50 : 60; y: plane.view === 2 ? 34 : 6; width: plane.view === 2 ? 200 : 170; height: plane.view === 2 ? 60 : 34; radius: 8; color: "#28823c"
            Words { anchors.centerIn: parent; text: "500 ft   Main St"; color: "#ffffff"; font.pixelSize: plane.view === 2 ? 24 : 18; strong: true }
        }
        Rectangle {                               // the song
            visible: plane.player; width: parent.width; height: 28; anchors.bottom: parent.bottom; color: look.ground; property var look: T.line(plane.lineStyle, plane.accent)
            Rectangle { width: parent.width; height: 3; color: plane.bar ? parent.look.track : parent.look.edge }
            Rectangle { objectName: "previewBar"; visible: plane.bar; width: parent.width * 0.4; height: 3; color: parent.look.edge }
            Words { x: 12; anchors.verticalCenter: parent.verticalCenter; text: "Song " + "\u2013" + " Artist"; color: parent.look.words; font.pixelSize: 16 }
            Words { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; text: (plane.gauge ? "60    " : "") + "1:24"; color: parent.look.soft; font.pixelSize: 16 }
        }
    }
}
