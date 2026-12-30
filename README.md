# Nordlys

Full-screen CarPlay **and your iPhone's map on the driver display**, for Volvo cars with the older Sensus head unit. Made and tested with a 2017 XC90 (IHU 3.0).

> [!CAUTION]
> Unofficial test software, at your own risk. Try each new version while parked. Before you drive, check that the reversing camera still comes up. If it does not, close the app, restart the head unit, and do not drive with it.

## Pick your version

| Head unit | Add this in Homebrew | |
|---|---|---|
| **IHU 3.0** | `mortymortmort/Nordlys@stable` | [Stable](https://github.com/mortymortmort/Nordlys/tree/stable): only features that have been seen in a car |
| **IHU 3.0** | `mortymortmort/Nordlys@more-fps` | [Newest](https://github.com/mortymortmort/Nordlys/tree/more-fps): everything, with what is still being tested |
| **IHU 3.2** | `mortymortmort/Nordlys@ihu32` | [First test version](https://github.com/mortymortmort/Nordlys/tree/ihu32). No car has run it yet |
| **IHU 3.1** | | Not working yet. The `ihu32` version changes nothing there and shows a number that helps to add it |

Always type the part after the `@`. Without it you get an old version. The latest builds have passed their tests on a computer, and are not confirmed in a car yet.

## Install

1. Get [Homebrew (SPAppstore)](https://github.com/aaayd/SPAppstore#install) on your car.
2. In Homebrew, open **Repositories**, tap **Add repository**, and enter the line for your version.
3. Install **Nordlys**, unplug your iPhone, and restart the head unit.
4. Show the car's own map between the gauges. Open Nordlys, turn on **Driver map**, and connect your iPhone.

Only one CarPlay app can run at a time. Close or uninstall the others first.

## Features

- **Seen in a car:** full-screen CarPlay, Apple Maps on the 12.3" driver display at about 30 pictures a second, the song line under the map, the CarPlay size button
- **Being tested:** up to 60 pictures a second, High resolution, sound for music, pinch to zoom, light and dark mode, start with the car, reconnect without unplugging, wireless CarPlay adapters, who is calling and a pop-up for new songs on the driver map

Each version's own page has the details, and what changed.

## Credits and licence

A changed version of [mazzarin's Stormbreaker](https://github.com/mazzarin/sensus-apps). The IHU 3.2 version is built on [CarPlay Core](https://github.com/nis057489/Sensus-CarPlay-Core) by nis057489 and contributors. With work by aaayd ([SPAppstore](https://github.com/aaayd/SPAppstore)), kaamo5 ([Lysview](https://github.com/kaamo5/lysviewv2.0)) and others, who are named on each version's page and in `src/`. [GPL 2.0](LICENSE); the build tools in `src/ihu` may not be used commercially. Not affiliated with Volvo or Apple.
