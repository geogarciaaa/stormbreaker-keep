// Nordlys - the colours of the whole app, by the role they play: the northern lights over the night, or over a pale morning. Change them here only; build.py draws night.png, day.png and the glow pictures with the same ones.
.pragma library

var accents = [["#5fe0b5", "#43b590"], ["#7be27a", "#55b355"], ["#a99bf5", "#8375d6"], ["#6fcdf2", "#46a3cb"], ["#ffb454", "#d08a2c"], ["#ff8fa3", "#d9637a"], ["#e8d36a", "#b8a23f"], ["#dce4f2", "#9fabc4"]]      // aurora, green, violet, ice, sunset, rose, gold, silver; view/player.c has the same ones for the driver display: the one for what is on, and the same while it is pressed
var names = ["Aurora", "Green", "Violet", "Ice", "Sunset", "Rose", "Gold", "Silver"]
var deep = ["#0e8f68", "#2c8a2b", "#6353c4", "#1779a3", "#b06a08", "#c4405a", "#8a7610", "#4a5878"]      // the same on light

function part(c, i) { return parseInt(c.substr(1 + 2 * i, 2), 16) }
function hex(v) { v = Math.round(v).toString(16); return v.length < 2 ? "0" + v : v }
function mix(a, b, k) { return "#" + hex(part(a, 0) * (1 - k) + part(b, 0) * k) + hex(part(a, 1) * (1 - k) + part(b, 1) * k) + hex(part(a, 2) * (1 - k) + part(b, 2) * k) }
// the driver display's line: 0 dark, 1 light, 2 the colour itself
function line(style, accent) {
    var a = (accents[accent] || accents[0])[0]
    return style === 1 ? { ground: "#f2f5fa", words: "#0b1220", soft: "#47556f", edge: deep[accent] || deep[0], track: "#c6d0e2" }
         : style === 2 ? { ground: a, words: "#0b1220", soft: "#0b1220", edge: "#0b1220", track: mix(a, "#0b1220", 0.28) }
         : { ground: "#101626", words: "#ffffff", soft: "#a9b4d6", edge: a, track: "#33436b" }
}

function colours(light, accent) {
    var a = accents[accent] || accents[0], t = accent ? 1 : 0      // aurora is as it was; the others colour what is behind a little as well
    return light ? {
        surface: mix("#e9eef8", a[0], 0.10 * t),                       // behind everything
        card: "#e6ffffff",                        // a button that is not the next step; the sky is seen through it a little
        edge: mix("#b9c4e0", a[1], 0.25 * t),                          // around it
        line: "#cdd7ee",                          // the same while it is pressed, and what is off
        text: "#10162c",
        text2: "#46527a",                         // less important text
        primary: a[0],                            // the button to press next, and what is on
        primaryDown: a[1],
        onPrimary: "#0b0f1e",
        good: a[1],                               // the iPhone is there
        knob: "#ffffff",                          // of a switch that is off
        warn: "#c77700", bad: "#c4303a",          // what waits for something, and what went wrong
        sky: "day.png"
    } : {
        surface: mix("#0b0f1e", a[1], 0.07 * t), card: "#d9" + mix("#1b2342", a[1], 0.10 * t).substr(1), edge: mix("#33406e", a[1], 0.30 * t), line: mix("#3b4880", a[1], 0.22 * t), text: "#ffffff", text2: "#b8c1de",
        primary: a[0], primaryDown: a[1], onPrimary: "#0b0f1e", good: a[0], knob: "#b8c1de", warn: "#f2b84b", bad: "#ff6b6b", sky: "night.png"
    }
}
