# Nordlys for the IHU 3.2 (and a check for the 3.1)

CarPlay in full view on a Volvo Sensus head unit, and your iPhone's map on the driver display, with the look of [Nordlys for the IHU 3.0](https://github.com/mortymortmort/stormkeep/tree/stable).

> [!CAUTION]
> **A first version, for people who like to test.** Nobody has run this app in a car. The part below its page, [CarPlay Core](https://github.com/nis057489/Sensus-CarPlay-Core), has run in one car, a 2019 XC40 with an IHU 3.2. Unofficial software can damage your head unit. You use it at your own risk. Try it while parked, and look at the reversing camera first.

| Head unit | |
|---|---|
| **IHU 3.2** | CarPlay in full view, and the driver map. Only with the CarPlay programs `4971FD1F` and `0F5D5C05` (the app looks by itself) |
| **IHU 3.1** | **It does not work there yet.** The app opens, changes nothing, and shows the number of your car's CarPlay program. Send that number: it is the first thing that is needed |
| **IHU 3.0** | Take the other one: `mortymortmort/stormkeep@stable` |

## Install

In [Homebrew](https://github.com/aaayd/SPAppstore), add the repository `mortymortmort/stormkeep@ihu32`, install **Nordlys**, and restart the head unit without your iPhone. Open Nordlys, and connect your iPhone. Uninstall Lysview and other full-view CarPlay apps first: only one can run.

On the home screen the tile has the settings. **Open CarPlay** goes to full view. For the map between the gauges, show the car's own map there first, and turn on **Driver map**.

## Whose work this is

`src/` is CarPlay Core by nis057489 and contributors, GPL 2.0, unchanged at its commit 60beb7c. New is [src/nordlys](src/nordlys): the page, its settings and its test. See [NOTICE](src/nordlys/NOTICE.txt) and [src/NOTICE.txt](src/NOTICE.txt). The build tools in `src/ihu` are under the [PolyForm Noncommercial License](src/ihu/LICENSE.md): nothing of this may be sold. Not affiliated with Volvo or Apple.
