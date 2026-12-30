// Nordlys for the IHU 3.2 - on the home screen the tile is the app's own page: Open CarPlay, and the settings. In full view there is CarPlay, or how things stand while there is none.
//
// The window covers all 768 x 1024 pixels, see-through. example/shell.cpp of CarPlay Core sets the properties below, and the core draws the picture over this page.
import QtQuick 2.0
import "Theme.js" as T

Item {
    id: plane
    width: 768; height: 1024

    property int safeX: 0                         // the app's place on the screen
    property int safeY: 0
    property int safeWidth: 0
    property int safeHeight: 0
    property int freeY: 0                         // on the home screen the unit takes the touches above this
    property int layoutState: 0                   // 2: closed on the home screen, 3: open there, 4: full view
    property int car: 0                           // carplay_link in core/carplay_core.h
    property int sum: 0                           // carplay_sum, with car -2: the number of a CarPlay program that is not known
    property int size: 0                          // carplay_size
    property int live: 0                          // carplay_live
    property int pictureHeight: 0
    property int dim: 0                           // dim_state
    property int dimRate: 0                       // 0: off, 30 or 60
    property int dimChip: 0                       // 1: the video chip decodes the map, 0: the processor
    property int route: 0
    property int lent: 0
    property int pinch: 0                         // pinch_state
    signal fullScreenAsked()
    signal command(int what, int value)           // 1: carplay_resize, 2: carplay_show(value), 3: carplay_press, 4: dim_map(value), 5: dim_way(value), 6: carplay_fingers(value)

    property int accent: 0                        // Key.qml
    property var c: T.colours(false, accent)
    property bool full: layoutState === 4
    property bool shown: full                     // CarPlay is only for full view: the tile is for the settings
    property bool showing: shown && live === 2
    property bool known: car > -2                 // this unit has a CarPlay program that the core knows
    property int rate: 60                         // what Driver map asks for when it is turned on
    onDimRateChanged: if (dimRate > 0) rate = dimRate
    onShownChanged: command(2, shown ? 1 : 0)
    onCarChanged: if (car === 2 && shown) command(2, 1)      // after an iPhone was unplugged

    // how things stand, in one line
    property string says: car === -3 ? "Another CarPlay app is running. Close it first."
        : car === -2 ? "This car has a CarPlay program that Nordlys does not know. Nothing was changed. Its number: " + (sum >>> 0).toString(16).toUpperCase()
        : car === -1 ? "The car's CarPlay cannot be reached. Restart your head unit." : car === 0 ? "Looking for the car's CarPlay"
        : live === -5 ? "Your iPhone did not come back. Unplug it, and connect it again." : live === 3 ? "Your iPhone connects again. This takes about 10 seconds."
        : car === 1 ? "Connect your iPhone with the cable" : live < 0 ? "CarPlay did not open. Tap to try again. (" + live + ")"
        : live === 1 ? "Opening CarPlay" : size === 1 ? "Unplug your iPhone once, and connect it again, for the full size" : "Your iPhone is ready"
    property string dimSays: dim === -5 ? "Off: CarPlay fell behind. Unplug your iPhone to try again" : dim === -4 ? "The map cannot be decoded here" : dim === -3 || !known ? "Not in this car: its programs are not known"
        : dim === -2 ? "The car's CarPlay cannot be reached" : dim === -1 ? "It did not go well. Tap to try again" : dimRate === 0 ? "Your iPhone's map between the gauges"
        : dim === 2 ? "Unplug your iPhone once, and connect it again" : dim === 4 ? "This iPhone sends no map" : dim === 5 ? "It is on your driver display" : car === 2 ? "Show the car's own map between the gauges first" : "Waits for your iPhone"

    Rectangle {
        id: box
        objectName: "box"
        visible: plane.safeWidth > 0
        x: plane.safeX; y: plane.safeY; width: plane.safeWidth; height: plane.safeHeight; clip: true
        color: plane.c.surface
        Image { source: plane.c.sky; anchors.fill: parent; fillMode: Image.PreserveAspectCrop; visible: !plane.showing }
        MouseArea {                               // over CarPlay: the core finds out itself where the finger is
            objectName: "touch"
            anchors.fill: parent; enabled: plane.full
            onPressed: if (plane.showing) plane.command(3, 1)
        }
        Column {
            id: list
            objectName: "list"
            visible: !plane.showing
            property bool roomy: plane.full
            x: 36; y: roomy ? 60 : Math.max(0, plane.freeY - plane.safeY) + 8; width: parent.width - 72
            Words { objectName: "name"; visible: list.roomy; text: "Nordlys"; color: plane.c.text; font.pixelSize: 52; strong: true }
            Item { width: 1; height: 24; visible: list.roomy }
            Words { objectName: "says"; width: parent.width; wrapMode: Text.WordWrap; text: plane.says; color: plane.car < 0 || plane.live < 0 ? plane.c.warn : plane.c.text2; font.pixelSize: list.roomy ? 28 : 22; maximumLineCount: list.roomy ? 4 : 2 }
            Item { width: 1; height: list.roomy ? 28 : 10 }
            Key {
                objectName: "open"
                width: parent.width; height: list.roomy ? 96 : 76; strong: true; label: plane.live < 0 ? "Try again" : "Open CarPlay"; enabled: plane.car > 0
                onTapped: { if (plane.car === 2 && plane.size === 0) plane.command(1, 1); if (plane.full) plane.command(2, 1); else plane.fullScreenAsked() }
            }
            Item { width: 1; height: list.roomy ? 28 : 8 }
            Option {
                objectName: "map"
                width: parent.width; height: list.roomy ? 80 : 66; title: "Driver map"; sub: plane.dimSays; on: plane.dimRate > 0; enabled: plane.known && plane.dim !== -3
                onTapped: plane.command(4, plane.dimRate > 0 && plane.dim >= 0 ? 0 : plane.rate)
            }
            Option {
                objectName: "speed"
                width: parent.width; height: list.roomy ? 80 : 66; title: "Map speed"; sub: plane.rate === 60 ? "As many pictures as your iPhone sends" : "30 a second, less work for the head unit"; value: plane.rate === 60 ? "Smoother" : "Smooth"; enabled: plane.known
                onTapped: { plane.rate = plane.rate === 60 ? 30 : 60; if (plane.dimRate > 0) plane.command(4, plane.rate) }
            }
            Option {
                objectName: "way"
                width: parent.width; height: list.roomy ? 80 : 66; title: "Map is drawn by"; sub: plane.dimChip ? "Smoother, and CarPlay shares the chip with it" : "CarPlay has the video chip for itself"; value: plane.dimChip ? "Video chip" : "Processor"; enabled: plane.known
                lastOne: !list.roomy
                onTapped: plane.command(5, plane.dimChip ? 0 : 1)
            }
            Option {
                objectName: "pinch"
                visible: list.roomy
                width: parent.width; height: 80; title: "Pinch to zoom"; on: plane.pinch > 0; enabled: plane.known && plane.pinch !== -1; lastOne: true
                sub: plane.pinch === -1 ? "Not in this car" : plane.pinch === -2 ? "Your iPhone did not take it" : plane.pinch === 2 ? "Unplug your iPhone once, and connect it again" : "Two fingers in Apple Maps. Needs iOS 26"
                onTapped: plane.command(6, plane.pinch > 0 ? 1 : 2)
            }
        }
    }
}
