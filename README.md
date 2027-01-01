# Nordlys

Full-screen CarPlay **and your iPhone's map on the driver display**, for Volvo cars with Sensus (IHU 3.0, 3.1 and 3.2). Made and tested with a 2017 XC90 (IHU 3.0).

![The driver display, an illustration](pictures/nordlys-driver-display.png)

> [!CAUTION]
> Unofficial test software, at your own risk. Try each new version while parked. Before you drive, check that the reversing camera still comes up. If it does not, close the app, restart the head unit, and do not drive with it.

## Pick your version

| | Add this in Homebrew | Head unit |
|---|---|---|
| **[Stable](https://github.com/mortymortmort/Nordlys/tree/stable)** | `mortymortmort/Nordlys@stable` | **3.0, 3.1 and 3.2**. Homebrew offers the one that fits your car. On the 3.0: every feature, without the two newest ways to draw |
| **[Beta](https://github.com/mortymortmort/Nordlys/tree/beta)** | `mortymortmort/Nordlys@beta` | **3.0**. Also the newest ways to draw, for a smoother map and CarPlay, still being tested |

No car has run this app on an IHU 3.1 or 3.2 yet. On a 3.2 its core has. If your car is not a known one, it changes nothing and shows a number.

Always type the part after the `@`. Without it you get an old version. The latest builds have passed their tests on a computer, and are not confirmed in a car yet.

## Install

1. Get [Homebrew (SPAppstore)](https://github.com/aaayd/SPAppstore#install) on your car.
2. In Homebrew, open **Repositories**, tap **Add repository**, and enter the line for your version.
3. Install **Nordlys**, unplug your iPhone, and restart the head unit.
4. Show the car's own map between the gauges. Open Nordlys, turn on **Driver map**, and connect your iPhone.

Only one CarPlay app can run at a time. Close or uninstall the others first.

## Features

- **Seen in a car (IHU 3.0):** full-screen CarPlay, Apple Maps on the 12.3" driver display at about 30 pictures a second, the song line under the map, the CarPlay size button
- **In both versions, not confirmed in a car yet:** up to 60 pictures a second, a mirror of CarPlay on the driver display (also for Waze and Google Maps), High resolution, a song line with progress bar and "Up next", who is calling, a map speed gauge, range and fuel use, 8 themes, sound for music, start with the car, wireless CarPlay adapters

![The app](pictures/nordlys-app.png)

![Themes](pictures/nordlys-themes.png)

The pictures are the app's real pages with sample numbers. They are not photos from a car.

Each version's own page has the details, and what changed.

## Credits and licence

A changed version of [mazzarin's Stormbreaker](https://github.com/mazzarin/sensus-apps). The IHU 3.2 version is built on [CarPlay Core](https://github.com/nis057489/Sensus-CarPlay-Core) by nis057489 and contributors. With work by aaayd ([SPAppstore](https://github.com/aaayd/SPAppstore)), kaamo5 ([Lysview](https://github.com/kaamo5/lysviewv2.0)) and others, who are named on each version's page and in `src/`. [GPL 2.0](LICENSE); the build tools in `src/ihu` may not be used commercially. Not affiliated with Volvo or Apple.
