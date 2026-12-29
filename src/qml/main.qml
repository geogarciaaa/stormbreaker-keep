// Stormbreaker's page, while the iPhone's picture is not there: how things stand, the five tests, and the button for CarPlay.
//
// Unlike Mjolnir's, it never opens CarPlay by itself, so that the tests can be reached with an iPhone connected, too. The exception is a test with the iPhone: there CarPlay opens when the iPhone
// is connected again, as the test needs its picture. When such a test is over, CarPlay goes and the page is here again, with the question: whether a button over CarPlay can be reached is not certain.
//
// The window covers all 768 x 1024 pixels, see-through; view/shell.cpp sets the properties below. 748 x 856 of it are the app's in
// full view. The iPhone's picture lies on the unit's video plane under this page, or view/screen.c draws it over it.
import QtQuick 2.0
import "Theme.js" as T

Item {
    id: plane
    width: 768; height: 1024

    property int safeX: 0
    property int safeY: 0
    property int safeWidth: 0
    property int safeHeight: 0
    property int freeY: 0                         // on the home screen a banner of the unit covers what is above
    property int layoutState: 0                   // 3: a place on the home screen, 4: full view
    property int planeMode: 0                     // 1: DirectShow draws CarPlay on the unit's video plane
    property int car: 0                           // the car's CarPlay program. -3: another CarPlay app has it, -2: another one than we know, -1: out of reach, 0: not found yet, 1: there, 2: with an iPhone
    property int size: 0                          // 0: the car's own, 1: full once the iPhone is unplugged, 2: full
    property int live: 0                          // 0: no, 1: the iPhone is asked, 2: its picture is there, 3: it connects once more for the full size, below 0: why it ended
    property int pictureHeight: 0                 // of the iPhone's picture while it is on the screen
    property int hold: 0                          // why full view does not come by itself. 1: the camera or a call has the screen, 2: the last start ended badly
    // The iPhone's map between the gauges, view/resize.c. 0: off; 1: on, the iPhone has not been told yet; 2: it was told of the driver display; 3: its map comes; 4: it is between the gauges; 5: over; 6: over, none came.
    // Below 0: it has ended by itself, for this reason
    property int mapping: 0
    property int mapPictures: 0
    property int direct: -1                       // direct drawing, view/direct.c. -1: not on this unit, 0: off, 1: on, 2: off again, as it did not go well
    property int keepMap: 0                       // 1: the map begins with the app, and comes back by itself after a failure, view/keep.h
    property bool mapOn: mapping > 0 && mapping < 5
    onMappingChanged: if (mapping === 4 && showing) labelTime.restart()
    // How the map from the iPhone is to be, view/look.c. view: 0 the map with the next turn, 1 the map, 2 the next turn. largeMap and dock count from the next time that the map is turned on
    property int view: 0
    property bool arrival: true
    property bool compass: false
    property bool largeMap: false
    property int mapRate: 15                      // pictures a second that the iPhone is asked for, view/rate.h. It too counts from the next time
    property int homeTaps: 0                      // our icon in CarPlay was tapped: this page comes, as after the home button and Open full view. The map goes on
    onHomeTapsChanged: if (showing) close()
    property int dock: 0                          // where CarPlay has its bar of icons. 0: where the iPhone puts it, 1: at the bottom, 2: at the driver's side
    // Nothing of this page was to be seen over CarPlay in the car (the owner, 28 December 2026), though a finger reached it there: so the keys for the map are on the page itself. This label is there for a moment, for
    // view/gauge.c to look for it in the display's memory. It takes no finger
    property bool labelled: showing && mapOn && labelTime.running
    onLabelledChanged: command(19, labelled ? 1 : 0)
    onShowingChanged: if (showing && mapOn) labelTime.restart()
    Timer { id: labelTime; objectName: "labelTime"; interval: 10000 }
    property bool over: false                     // the map has ended while CarPlay had the screen: the page comes back
    property int dim: 0                           // view/dim.c. -7: an earlier run of the app was cut off, and the car's map could not be put back
    property int chip: 0                          // view/chip.h. -8: an earlier version of the app was cut off in its video test, and the unit was not restarted since: CarPlay gets no decoder before that
    property bool tapped: false                   // the map's key: before that there is nothing to say about it

    function ended(why) {                         // the map, by itself
        return why === -1 ? "The driver display function cannot operate in your car. The app made no changes."
             : why === -2 ? "A different app changed CarPlay in your car. Restart your head unit."
             : why === -3 ? "The driver display function did not start. The app made no changes. To try again, restart your head unit."
             : why === -4 ? "The app cannot change CarPlay now. Restart your head unit."
             : why === -5 ? "The driver display function stopped, because your iPhone did not send a picture. Turn it on again."
             : why === -6 ? "An older version of the app is in the memory. Restart your head unit."
             : why === -7 ? "CarPlay in your car stopped. Restart your head unit."
             : why === -9 ? "The app could not show your iPhone on the driver display. The map of your car is there again. Turn on the function again."
             : why === -10 ? "The app did not find the map of your car on the driver display. Make it visible. Then try again."
             : why === -11 ? "The app cannot use the driver display now. The map of your car is there again. Turn on the function again. If you see this text again, restart your head unit."
             : why === -12 ? "The app cannot show the map of your car again. Restart your head unit." : ""
    }
    property string reconnect: car === 2 ? "Disconnect your iPhone. Then connect it again. CarPlay opens automatically." : "Connect your iPhone now. CarPlay opens automatically."
    property bool damaged: false                  // the car's CarPlay program had settings that were no settings any more: see resize.c
    property string mapSays: mapping === 1 ? reconnect + " Then look at the driver display. To change it, tap the Stormbreaker icon in CarPlay. If there is no icon, push the home button."
                           : mapping === 2 ? "The driver display waits for your iPhone."
                           : mapping === 3 ? "Your iPhone sent " + mapPictures + " pictures. The app prepares the driver display."
                           : mapping === 4 ? "Your iPhone is on the driver display."
                           : mapping === 5 ? "The map of your car is on the driver display again."
                           : mapping === 6 ? "Your iPhone did not send a picture for the driver display. Open Maps in CarPlay." + (largeMap ? " Set Large text to off." : "") + " Then turn on the driver display again." : ended(mapping)
    property string says: damaged ? "Restart your head unit before you use CarPlay again. This corrects a problem in its memory."
                        : chip === -8 ? "The app stopped during a video test. Restart your head unit before you use CarPlay again."
                        : (tapped || keepMap) && mapSays !== "" ? mapSays : dim === -7 ? ended(-12) : "Stormbreaker shows Maps from your iPhone on the driver display (DIM). Use it only when you are parked."
    signal fullScreenAsked()
    signal command(int what, int value)           // 1: the full size, from the iPhone's next connection on; 2: show CarPlay, 1 for a tap, 2 without one, 0 ends it; 3: a finger comes down on it; 4: its last picture stays; 11: the iPhone's map between the gauges, 1 on, 0 off; 14: the scale of the map from the iPhone, 1 larger, 0 smaller; 15 to 18: view, arrival, compass, largeMap; 19: the label over CarPlay is there (1) or gone (0); 20: the dock's place, 0 the iPhone's, 1 at the bottom, 2 at the driver's side. The numbers in between are tests that this page no longer has (view/shell.cpp)
    property bool large: size === 1 || size === 2 // what is wanted
    property bool leftAlone: hold === 2 && !large      // carplay.c has left the size alone, until a tap says that it may be tried again
    property bool full: layoutState === 4
    property bool showing: full && live === 2
    property bool back: false                     // the picture was there and is asked for again, as after the reversing camera: the last one stays until then. If there is none, the screen is plain
    onBackChanged: command(4, back ? 1 : 0)
    property int liveBefore: 0
    onLiveChanged: { back = full && live === 1 && (back || liveBefore === 2); liveBefore = live; if (live === 2) asked = false; leave() }

    // The app has just been opened: full view comes by itself, as the keys are there. Only once: after the key for the home screen the app stays there.
    property bool fresh: true                     // it has not been in full view since it was opened
    property bool opening: false
    onLayoutStateChanged: {
        if (layoutState === 3) { if (fresh && !opening) { opening = true; patience.restart(); straight() }; return }
        opening = false
        if (layoutState === 2) fresh = true; else if (layoutState === 4) fresh = false
    }
    onHoldChanged: straight()
    function mayGo() { return opening && layoutState === 3 && car !== 0 && hold !== 1 }
    function straight() { if (mayGo()) goFull.restart() }
    Timer { id: goFull; interval: 1000; onTriggered: if (plane.mayGo()) { plane.opening = false; plane.fullScreenAsked() } }      // the unit is still moving the tile
    Timer { id: patience; objectName: "patience"; interval: 120000; onTriggered: plane.opening = false }      // much later it does not take the screen

    // CarPlay: only by a tap, or for the map. If no iPhone is connected then, it opens with the next one: for the map that is the one which has been told of it
    property bool asked: false                    // by a tap, and its picture has not been there yet
    function next() { if (full && car === 1 && (mapOn || asked)) command(2, 2) }
    onMapOnChanged: { over = full && !mapOn && !keepMap; if (mapOn) next(); else leave() }
    // Not while CarPlay is on its way: after the camera, or when it has only just been asked for. Closed halfway, the iPhone's stream begins after that, and what the car itself shows of it was a black part of the screen (in the car,
    // 28 December 2026). So its picture comes first, for a moment, and then it is closed as always; if none comes, it is closed all the same
    function leave() {
        if (!over || !full || asked) return
        if (live === 1 || live === 3) { if (!back && !halfway.running) halfway.start(); return }
        close()
    }
    function close() { halfway.stop(); over = false; command(2, 0) }
    Timer { id: halfway; objectName: "halfway"; interval: 10000; onTriggered: if (plane.over && plane.full && !plane.asked && !plane.back) plane.close() }
    onFullChanged: {
        if (full) { next(); return }
        back = false; asked = false; close()
    }
    onCarChanged: { next(); straight() }

    property string why: live === -1 ? "Stormbreaker cannot find CarPlay in your car. Tap Try again." : live === -2 ? "CarPlay in your car did not answer. Tap Try again."
                       : live === -3 ? "Your iPhone did not send a picture. Tap Try again." : live === -4 ? "Your car cannot show the picture now. Tap Try again. If this does not help, restart your head unit." : ""
    property string stands: {
        if (car === -3) return "Stormbreaker is taking over CarPlay. This can take a few seconds."
        if (car === -2) return "Stormbreaker does not operate with the CarPlay version in your car. It made no changes."
        if (car === -1) return "Stormbreaker cannot connect to CarPlay in your car. It made no changes."
        if (live === 3) return "Your iPhone connects again to get full view. This can take 30 seconds."
        if (live === -5) return "Your iPhone did not send a picture. Disconnect your iPhone. Then connect it again."
        if (full && live === 0 && car > 0 && leftAlone) return "Your head unit stopped soon after the last start. To try full view again, tap Open CarPlay."
        if (full && live === 1) return "Stormbreaker waits for the picture from your iPhone."
        if (car === 0) return "Stormbreaker looks for CarPlay in your car."
        if (car === 1) return full && mapOn ? "Your iPhone is not connected." : "Connect your iPhone."
        return full && live < 0 ? why : "Your iPhone is connected."
    }

    Rectangle {
        id: box
        objectName: "box"
        visible: plane.safeWidth > 0
        x: plane.safeX; y: plane.freeY
        width: plane.safeWidth; height: plane.safeY + plane.safeHeight - plane.freeY
        clip: true
        color: plane.showing && plane.planeMode ? "transparent" : T.surface

        // After a minute without a picture the page below says how things stand, for as long as the camera or a call has the screen. Without them carplay.c gives up earlier.
        // CarPlay stays asked for: ended here, the car would open its own page after the camera or the call, see lent_end()
        Timer { id: late; objectName: "late"; interval: 60000; running: plane.back; onTriggered: plane.back = false }

        Item {
            objectName: "page"
            anchors.fill: parent
            visible: !plane.showing && !plane.back
            Image {
                x: 28; y: 20; width: 104; height: width
                source: "axe.png"; smooth: true
            }
            Text {
                objectName: "heading"
                x: 152; y: 48
                text: "STORMBREAKER"; color: T.text; font.pixelSize: 40; font.bold: true; font.letterSpacing: 6
            }
            Text {
                objectName: "stands"
                x: 36; y: 140; width: parent.width - 72
                text: plane.stands; color: T.text2; font.pixelSize: 28; wrapMode: Text.WordWrap
            }
            Key {
                objectName: "open"
                visible: !plane.full
                x: 36; width: parent.width - 72
                anchors.bottom: parent.bottom; anchors.bottomMargin: 36
                label: "Open full view"; strong: true; onTapped: plane.fullScreenAsked()
            }
            Text {
                objectName: "says"
                visible: plane.full
                x: 36; y: 262; width: parent.width - 72
                text: plane.says; color: T.text; font.pixelSize: 28; wrapMode: Text.WordWrap
            }
            Column {
                visible: plane.full
                x: 36; width: parent.width - 72; spacing: 16
                anchors.bottom: parent.bottom; anchors.bottomMargin: 36
                Column {                          // the map between the gauges cannot be touched, and the iPhone has no keys for this
                    objectName: "optionKeys"
                    visible: plane.mapping === 4
                    width: parent.width; spacing: 12
                    Row {
                        width: parent.width; spacing: 12
                        Key { objectName: "zoomIn"; width: (parent.width - parent.spacing) / 2; height: 76; label: "Zoom in"; onTapped: plane.command(14, 1) }
                        Key { objectName: "zoomOut"; width: (parent.width - parent.spacing) / 2; height: 76; label: "Zoom out"; onTapped: plane.command(14, 0) }
                    }
                    Key {
                        objectName: "view"
                        width: parent.width; height: 76
                        label: plane.view === 0 ? "View: map and turn" : plane.view === 1 ? "View: map only" : "View: turn only"
                        onTapped: { plane.view = (plane.view + 1) % 3; plane.command(15, plane.view) }
                    }
                    Row {
                        width: parent.width; spacing: 12
                        Key {
                            objectName: "arrival"
                            width: (parent.width - parent.spacing) / 2; height: 76
                            label: plane.arrival ? "Arrival time: on" : "Arrival time: off"
                            onTapped: { plane.arrival = !plane.arrival; plane.command(16, plane.arrival ? 1 : 0) }
                        }
                        Key {
                            objectName: "compass"
                            width: (parent.width - parent.spacing) / 2; height: 76
                            label: plane.compass ? "Compass: on" : "Compass: off"
                            onTapped: { plane.compass = !plane.compass; plane.command(17, plane.compass ? 1 : 0) }
                        }
                    }
                }
                Row {
                    visible: plane.car > 0 && (plane.mapOn || plane.live < 1)
                    width: parent.width; spacing: 16
                    Key {
                        objectName: "mapTest"
                        width: plane.mapOn ? parent.width : parent.width - parent.spacing - 220
                        label: plane.mapOn ? "Driver display: on" : "Driver display: off"
                        onTapped: { plane.tapped = true; plane.command(11, plane.mapOn ? 0 : 1) }
                    }
                    Key {                         // pictures a second, view/rate.h. It goes down by itself if the unit cannot keep up
                        objectName: "mapRate"
                        visible: !plane.mapOn
                        width: 220
                        label: "Map: " + plane.mapRate + "/s"
                        onTapped: plane.command(23, plane.mapRate === 15 ? 20 : plane.mapRate === 20 ? 25 : 15)
                    }
                }
                Row {
                    visible: plane.car > 0 && !plane.mapOn && plane.live < 1
                    width: parent.width; height: 76; spacing: 16
                    Key {
                        objectName: "mapKeep"
                        width: plane.direct < 0 ? parent.width : (parent.width - parent.spacing) / 2; height: 76
                        label: plane.keepMap ? "Keep on: yes" : "Keep on: no"
                        onTapped: { plane.tapped = true; plane.command(21, plane.keepMap ? 0 : 1) }
                    }
                    Key {                         // CarPlay moves more smoothly, view/direct.c. Mjolnir's name for it
                        objectName: "direct"
                        visible: plane.direct >= 0
                        width: (parent.width - parent.spacing) / 2; height: 76
                        label: plane.direct === 1 ? "Odinforce: on" : plane.direct === 2 ? "Odinforce: failed" : "Odinforce: off"
                        onTapped: plane.command(22, plane.direct === 1 ? 0 : 1)
                    }
                }
                Row {                             // the iPhone hears of these two when it connects, so not while the map is on
                    objectName: "before"
                    visible: plane.car > 0 && !plane.mapOn && plane.live < 1
                    width: parent.width; spacing: 16
                    Key {
                        objectName: "largeMap"
                        width: (parent.width - parent.spacing) / 2
                        label: plane.largeMap ? "Large text: on" : "Large text: off"
                        onTapped: { plane.largeMap = !plane.largeMap; plane.command(18, plane.largeMap ? 1 : 0) }
                    }
                    Key {
                        objectName: "dock"
                        width: (parent.width - parent.spacing) / 2
                        label: plane.dock === 0 ? "Icon bar: auto" : plane.dock === 1 ? "Icon bar: bottom" : "Icon bar: side"
                        onTapped: { plane.dock = (plane.dock + 1) % 3; plane.command(20, plane.dock) }
                    }
                }
                Key {
                    objectName: "carplay"
                    visible: plane.car > 0 && (plane.mapping !== 1 || plane.keepMap === 1) && (plane.live === 1 || (plane.live !== 3 && (plane.car === 2 || plane.leftAlone)))      // else there is nothing that a tap could do
                    width: parent.width
                    label: plane.live === 1 ? "Stop" : plane.live < 0 ? "Try again" : "Open CarPlay"
                    onTapped: {
                        plane.asked = plane.live !== 1
                        if (!plane.asked) { plane.command(2, 0); return }
                        if (!plane.large) plane.command(1, 1)
                        plane.command(2, 1)
                    }
                }
            }
        }

        Text {
            objectName: "again"
            x: 40; width: parent.width - 80
            anchors.bottom: parent.bottom; anchors.bottomMargin: 36
            visible: plane.showing && plane.large && plane.pictureHeight > 0 && plane.pictureHeight < 600
            color: T.text2; font.pixelSize: 24; wrapMode: Text.WordWrap
            text: "To get full view, disconnect your iPhone. Then connect it again."
        }
        MouseArea { objectName: "touch"; anchors.fill: parent; enabled: plane.showing; onPressed: plane.command(3, 1) }

        // ---- over the iPhone's picture ----
        Rectangle {
            objectName: "testState"
            visible: plane.labelled
            x: 506; y: 12; width: 230; height: 76; radius: 10
            color: T.surface
            Text {
                objectName: "testSays"
                anchors.centerIn: parent
                color: T.text; font.pixelSize: 26; horizontalAlignment: Text.AlignHCenter
                text: plane.mapping === 4 ? "Display: on" : "Display: wait"
            }
        }
    }
}
