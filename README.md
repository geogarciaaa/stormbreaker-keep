# Nordlys for the IHU 3.1 and 3.2

CarPlay in full view on a Volvo Sensus head unit, and your iPhone's map on the driver display, with the look of [Nordlys for the IHU 3.0](https://github.com/mortymortmort/Nordlys/tree/stable).

> [!CAUTION]
> **A first version, for people who like to test.** Nobody has run this app in a car. The part below its page, [CarPlay Core](https://github.com/nis057489/Sensus-CarPlay-Core), has run in one car, a 2019 XC40 with an IHU 3.2. Unofficial software can damage your head unit. You use it at your own risk. Try it while parked, and look at the reversing camera first.

| Head unit | |
|---|---|
| **IHU 3.2** | CarPlay in full view, and the driver map. Only with the CarPlay programs `4971FD1F` and `0F5D5C05` (the app looks by itself) |
| **IHU 3.1** | **May work.** Owners told the makers of CarPlay Core that it runs on a 3.1. Nobody has said so of this app yet. If your car's CarPlay program is not a known one, the app changes nothing and shows its number: send that |
| **IHU 3.0** | Take the other one: `mortymortmort/Nordlys@stable` |

## Install

In [Homebrew](https://github.com/aaayd/SPAppstore), add the repository `mortymortmort/Nordlys@ihu32`, install **Nordlys**, and restart the head unit without your iPhone. Open Nordlys, and connect your iPhone. Uninstall Lysview and other full-view CarPlay apps first: only one can run.

On the home screen the tile has the settings. **Open CarPlay** goes to full view. For the map between the gauges, show the car's own map there first, and turn on **Driver map**.

## What is new in 0.2.0

- The newest CarPlay Core, of 31 December 2026: the driver map also with the CarPlay program `0F5D5C05`, a picture that goes to the decoder as soon as it is whole, touches that have their place from the first moment, and a log that says how the map's connection ended.
- The slide with two fingers is gone, as in the core.

## Whose work this is

`src/` is CarPlay Core by nis057489 and contributors, GPL 2.0, unchanged at its commit b2b2334. New is [src/nordlys](src/nordlys): the page, its settings and its test. See [NOTICE](src/nordlys/NOTICE.txt) and [src/NOTICE.txt](src/NOTICE.txt). The build tools in `src/ihu` are under the [PolyForm Noncommercial License](src/ihu/LICENSE.md): nothing of this may be sold. Not affiliated with Volvo or Apple.
