// Stormbreaker Keep - all the words on the page: in our own font (DM Sans, see licenses). If the unit does not load it, they come in the unit's font.
import QtQuick 2.0

Text {
    property bool strong: false
    font.family: face.name
    FontLoader { id: face; source: strong ? "font/strong.ttf" : "font/text.ttf" }
}
