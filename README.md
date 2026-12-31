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

## What is new in 0.4.0

- **The newest CarPlay Core**, 029a3f5 of 1 January 2027. The map is not turned off for good because a wireless adapter keeps losing the iPhone, and the map's screen says its type, which some adapters need.
- **The driver map stays after the reversing camera**, and comes back by itself if the middle screen has fallen behind for a moment. From two proposals of [neexbeast](https://github.com/neexbeast), [13](https://github.com/nis057489/Sensus-CarPlay-Core/pull/13) and [14](https://github.com/nis057489/Sensus-CarPlay-Core/pull/14). With the first one the map stayed in three of three returns from the camera, in a 2019 XC60 with an IHU 3.2.

## What is new in 0.3.0

From two proposals of [alew3](https://github.com/alew3) for CarPlay Core, [18](https://github.com/nis057489/Sensus-CarPlay-Core/pull/18) and [19](https://github.com/nis057489/Sensus-CarPlay-Core/pull/19), which are not in the core yet. An older form of most of it has run in his car with an IHU 3.2 and a wireless adapter since the end of December. This form has not been in a car.

- **Wireless adapters**: one takes the screen without being asked, and that closed the app. Now it stays open. An adapter also sends up to 91 pictures at once when it connects: now 128 can wait, before it was 24.
- An iPhone that says once more who has the screen does not close the app any more.
- **The car's own CarPlay page works again** while Nordlys is installed: it gets its own size back as soon as it is opened. Unplug the iPhone once after you change from one to the other.

## What is new in 0.2.0

- The newest CarPlay Core, of 31 December 2026: the driver map also with the CarPlay program `0F5D5C05`, a picture that goes to the decoder as soon as it is whole, touches that have their place from the first moment, and a log that says how the map's connection ended.
- The slide with two fingers is gone, as in the core.

## Whose work this is

`src/` is CarPlay Core by nis057489 and contributors, GPL 2.0, at its commit 029a3f5, with the proposals 13 and 14 by neexbeast, and 18 and 19 by alew3. Nothing else is changed but the list of stories in `src/tests/test_unit.py`, which has those of all four. New is [src/nordlys](src/nordlys): the page, its settings and its test. See [NOTICE](src/nordlys/NOTICE.txt) and [src/NOTICE.txt](src/NOTICE.txt). The build tools in `src/ihu` are under the [PolyForm Noncommercial License](src/ihu/LICENSE.md): nothing of this may be sold. Not affiliated with Volvo or Apple.
