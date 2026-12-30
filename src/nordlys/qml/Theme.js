// Nordlys - the colours of the whole app, by the role they play: the northern lights over the night, or over a pale morning. Change them here only; build.py draws night.png, day.png and the glow pictures with the same ones.
.pragma library

var accents = [["#5fe0b5", "#43b590"], ["#7be27a", "#55b355"], ["#a99bf5", "#8375d6"], ["#6fcdf2", "#46a3cb"]]      // aurora, green, violet, ice: the one for what is on, and the same while it is pressed
var names = ["Aurora", "Green", "Violet", "Ice"]

function colours(light, accent) {
    var a = accents[accent] || accents[0]
    return light ? {
        surface: "#e9eef8",                       // behind everything
        card: "#e6ffffff",                        // a button that is not the next step; the sky is seen through it a little
        edge: "#b9c4e0",                          // around it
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
        surface: "#0b0f1e", card: "#d91b2342", edge: "#33406e", line: "#3b4880", text: "#ffffff", text2: "#b8c1de",
        primary: a[0], primaryDown: a[1], onPrimary: "#0b0f1e", good: a[0], knob: "#b8c1de", warn: "#f2b84b", bad: "#ff6b6b", sky: "night.png"
    }
}
