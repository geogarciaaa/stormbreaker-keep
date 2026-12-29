# Stormbreaker

> **This is a changed version, 0.4.0 (29 December 2026), of mazzarin's Stormbreaker 0.1.13.** No car has run it yet.
>
> - **An app of its own**: Nordlys (Storm Keep until 0.1.10-look5), number `0x000000EC`. It can be installed beside the original Stormbreaker and has its own folder and log (`logs\Nordlys`). Only one of them can run at a time. The text below still calls it Stormbreaker.
> - **A new page**: one large key for CarPlay, one switch for the driver map, and all the rest behind **Settings**. The text below still uses the old names of the keys.
> - **Start map with the car** (in **Settings**) starts the driver display with the app. If the display fails, only the driver display pauses, for 5 to 60 seconds, and then it comes back. CarPlay stays. It ends after five failures in a row or 30 in all.
> - **Map speed** (pictures of the map a second): 15, 20 or 25, from the next time that you turn the driver display on. If the unit cannot keep up, the next lower number is used the next time. With **Large text** on, there are about half as many pixels to decode. **Large text** is now kept over a restart. No car has tried 20 or 25 yet (`view/rate.c`).
> - **Map speed 30 and 60** use the original's **Smooth display**: the unit's video chips decode and draw the driver map. 60 is a trial, with a shorter rest between two pictures (`dim_quick` in `view/dim.c`). There is no switch with the name Smooth display. **Smoother CarPlay** rests with these two.
> - **Wireless adapters**: if the connection breaks off three times in a row soon after the map was offered, the map is not offered any more (`dropped()` in `view/resize.c`).
> - `view/choices.c` keeps the view, the arrival time, the compass and the icon bar. The original's `view/keep.c` for this is not there: this app has a file of that name with another function.
> - **Not here**: the original's home tile and pinch to zoom are in the code but not on this page. Sending logs (`report.c`, `net.c`, `gate.c`, `pack.c`, `permit.cpp`, `open.c`, BearSSL) was taken out.
> - **Size button** is on the page again (`resize_turn`). While CarPlay is large, every finger is the iPhone's; below a small one, a tap makes it large.
> - **Smoother CarPlay** (Odinforce) and the newer picture code come from Mjolnir 0.1.25. Odinforce is off until the driver turns it on.
> - New: `view/keep.c`, `view/keep.h`, `tests/keep*`; `view/direct.c`, `view/trace.c`, `view/ways.c` and their tests, from Mjolnir. Changed: `view/resize.c`, `view/carplay.c`, `view/graph30.c`, `view/shell.cpp`, `view/unit.h`, `qml/main.qml`, other files that Mjolnir 0.1.25 changed, `app.conf`, this file.

> [!NOTE]
> AI wrote most of the code in this folder.

Stormbreaker is a **test app** for the Volvo Sensus head unit **IHU 3.0**. It shows Maps from your iPhone on the **driver display** (DIM), between the gauges.
When you turn this off, the map of your car comes back.

| Part | Function | Result in one car, on 28 December 2026 |
|---|---|---|
| **Driver display** | Shows Maps from your iPhone between the gauges. | Version 0.1.8: visible for 64 seconds, with 14 to 15 pictures each second. The app asks for 15. It was never late. |
| **Zoom in**, **Zoom out**, **View**, **Arrival time**, **Compass** | Change the driver display while it is on. | Not tested in a car yet. |
| **Large text** | Makes streets and letters larger. You see a smaller area. | Not tested in a car yet. |
| **Icon bar** | Sets the position of the bar with the app icons in CarPlay (the dock): automatic, at the bottom, or at the side of the driver. | Not tested in a car yet. |
| **Stormbreaker icon in CarPlay** | Goes back to the page of Stormbreaker. The driver display stays on. | Not tested in a car yet. |

Until version 0.1.9, the page also had four other tests. They gave their results in one car, on 28 December 2026. Thus version 0.1.10 does not show them. Their code is still in the app.

| Earlier test | Result |
|---|---|
| The test picture on the driver display | The picture was visible. |
| The resize test | CarPlay became smaller and larger two times. A complete picture came after 0.2 to 0.5 seconds. |
| The size button | The iPhone showed its own button with two arrows. Five taps out of five changed the size. |
| The video test | The video decoder decoded two videos in turns. All 80 pictures were correct, and one picture took approximately 6 milliseconds. The driver display does not use this method yet. |

All other functions come from **Mjolnir** (the name was Nemoplay up to version 0.1.13). Mjolnir shows CarPlay in full view, 748 × 856 pixels. Stormbreaker has its own number,
name and folders. Thus you can install the two apps. **Only one of them can operate at a time.**

> [!CAUTION]
> **Use this app only while the car is parked.** You use it at your own risk. Unofficial software can cause permanent damage to the head unit.
>
> The table above shows which parts did not operate in a car yet. Their results come from tests on a computer, with the CarPlay library of the car and a simulated iPhone.
> For the driver display, the app writes into the memory of the CarPlay program of the car. It also writes two values into the display chip.
>
> This project has no relation to Volvo or Apple. It does not include their firmware.

## Before you start

> [!IMPORTANT]
> If a problem occurs, close the app. Then disconnect your iPhone and restart your head unit. The app changes only the memory, and a restart removes all changes.

> [!IMPORTANT]
> The log does not contain pictures of a map. But it contains times and technical data of your car. Do not give the log to persons that you do not know.

- Park the car.
- If a different version of Stormbreaker was open since the last start of your head unit, restart your head unit first.
- Make sure that Mjolnir and Nemoplay are closed.
- Open Stormbreaker. The full view opens automatically. If it does not open, tap **Open full view**.

CarPlay opens when you tap **Open CarPlay**, or when you connect your iPhone while **Driver display** is on.
To go back from CarPlay, tap the **Stormbreaker** icon in CarPlay. It is possibly not on the first page of icons. If you do not find it, push the button for the home screen. Then open the full view again.
The icon stays until you disconnect your iPhone. It goes to Stormbreaker only while **Driver display** is on.

The log is in `\HDD3\homebrew\logs\Stormbreaker`.

## How to use the driver display

1. Make the map of your car visible between the gauges.
2. If you want larger streets and letters, tap **Large text: off**. The text changes to **Large text: on**.
3. If you want a different position for the icons, tap **Icon bar: auto**. The text changes to **Icon bar: bottom** and then to **Icon bar: side**.
4. Tap **Driver display: off**. The text changes to **Driver display: on**.
5. Disconnect your iPhone, if it is connected. Then connect it. CarPlay opens automatically. Your iPhone gets the settings from steps 2 and 3 only when it connects.
6. Open Apple Maps in CarPlay. Start a route, if possible.
7. Look between the gauges.
8. Tap the **Stormbreaker** icon in CarPlay. The page of Stormbreaker has these buttons:
   - **Zoom in** and **Zoom out**: the map changes its scale.
   - **View**: the map with the next turn, only the map, or only the next turn.
   - **Arrival time**: on or off. Apple Maps can ignore this in the view with the map and the next turn. This is known from an Audi.
   - **Compass**: on or off.
9. To stop, tap **Driver display: on** on the same page. The map of your car must come back.

If the driver display shows the full route, change the view of Apple Maps on the center screen. Apple Maps can show the full route on one screen and the next turn on the other one. This is known from an Audi. We did not see it in this car yet.

| Result | Conclusion |
|---|---|
| The map of your car comes back for some seconds, and then the map from your iPhone is there again. | The processor was too slow for a short time. The log has the times. |
| "Your iPhone did not send a picture for the driver display." | Your iPhone knows about the second screen, but it did not send a map. If **Large text** was on, set it to off. Then turn on the driver display again. The log has more data. |
| "The app did not find the map of your car on the driver display." | The map is off, or your car shows it in a different way. |
| "The app cannot show the map of your car again." | Restart your head unit. |
| "Restart your head unit before you use CarPlay again." | The memory of the CarPlay program was damaged. A restart corrects this. |
| CarPlay does not connect, or there is no picture. | The method is not correct. The app stops this automatically after one minute. |

The lines about the driver display start with `[map]`, `[gauge]`, `[icon]` and `[dim]` in the log.

## How the test picture operates

This test is not on the page since version 0.1.10.

The display chip of the head unit has two outputs. Each output shows layers. A layer has a size, a position and two addresses in the memory, one for each of its two pictures.
In a car with the IHU 3.0, the second output showed one layer of 640 × 480 on 28 December 2026. [view/dim.c](view/dim.c) does the test.

- The app asks the display driver for its version and for the data of all layers. If this data is not the same as in that car, the app makes no changes.
- **Method 1:** the app puts its picture into the memory of a layer that no output shows. Then it changes the two addresses of the 640 × 480 layer to this memory.
- **Method 2:** the app puts its picture over the two pictures of the 640 × 480 layer. It does not change addresses.
- After 10 seconds, the app puts back all that was there before. It also does this when you stop the test or close the app.
- During method 1, a small file contains the initial addresses. If the app stops suddenly, the next start puts them back. A restart of the head unit also does this.
- If the car uses the layer or changes the addresses during the test, the car has priority.
- The layer has two pictures, and the car shows them in turns when its own map moves. This is not a reason to stop, because the two addresses go to the picture of the app.

## How the map from the iPhone gets between the gauges

The app uses the same method as in the resize test. But it tells your iPhone about a second screen of 640 × 384 pixels. Then the iPhone sends its map as a second video.
A project for the IHU 3.2, [Sensus-CarPlay-Core](https://github.com/nis057489/Sensus-CarPlay-Core), gets the map of the iPhone in this way.

- [view/resize.c](view/resize.c) gets the video from the program `DiPO.exe`.
- [view/gauge.c](view/gauge.c) decodes each picture on the processor, because the video decoder of the head unit has the large picture of CarPlay. It uses the H.264 decoder of
  [FFmpeg](https://ffmpeg.org) in [third_party/ffmpeg](third_party/ffmpeg). CarPlay has priority. The app asks your iPhone for a maximum of 15 pictures each second.
  If the map is more than 1 second late, the app asks your iPhone for a complete new picture, at most one time in 10 seconds. The map continues, and when the new picture is there, the app goes to it immediately.
  If the map is more than 4 seconds late, the app discards the old pictures. If no complete picture comes in 3 seconds, the map of your car comes back until there is one. The projects mib2q-carplay-rgi and DiPlay use similar rules.
  Your iPhone tells the app how its colors are made. Until version 0.1.7, the app did not read this, and the colors of the map were too strong and too dark.
- [view/load.c](view/load.c) writes into the log which programs use the processor, with and without the map from your iPhone. It does not change these programs. In one car, the program for the map of the car (`Navi.exe`) used only 2 to 6 percent of the processor. Thus there is no reason to stop it.
  The program `NEventWatcher.exe` used the most time. Possibly it only measures how much time is free. The log of version 0.1.9 shows the priority of its threads, and this gives the answer.
- **Zoom in** and **Zoom out** send the command `changeMapZoomLevel` to your iPhone. This comes from a different project, [DiPlay](https://github.com/shihabal3amri/DiPlay). We did not see its effect in this car yet.
- [view/look.c](view/look.c) makes the address that tells your iPhone what to show. **View**, **Arrival time** and **Compass** change this address, and the app sends the command `showUI` again. The iPhone stays connected.
  The addresses come from DiPlay and from [mib2q-carplay-rgi](https://github.com/luka-dev/mib2q-carplay-rgi).
- **Large text** asks your iPhone for a picture of 480 × 288 pixels, and [view/smooth.c](view/smooth.c) makes it larger. Streets and letters are larger, but less sharp. The processor has fewer pixels to decode.
  Your iPhone gets the size when it connects. Thus the button is available only while the driver display is off.
- If your car does not show its map for 3 seconds, the app sends the command `stopUI`. Then your iPhone draws no map, and the processor has less work. When the map of the car is visible again, the app sends `showUI`.
- If a new picture is much lighter or darker than the last one, the app mixes the two pictures for 0.6 seconds. It does not do this if the map is late.
- [view/dim.c](view/dim.c) draws the picture into the memory of a layer that no output shows. If there is no such layer, it uses memory from the library of the car. Then it changes the two addresses of the 640 × 480 layer to this memory, as in method 1 of the test picture.
  The app has two pictures: the display shows one of them while the app draws the other one.
- The app compares each picture with the last one, and draws only the parts that are different. If the map is late, its part of the app gets the same priority as CarPlay.
- If a picture is missing or your iPhone is disconnected, the map of your car comes back. Thus an old map does not stay between the gauges.

[Android Auto+](https://github.com/aaayd/SensusAndroidAutoPlus) shows a live map on an IHU 3.0 with a similar method.

## How the resize test operates

This test is not on the page since version 0.1.10.

The iPhone must get the two areas when it connects. Later, the car must tell the iPhone which area to use. The library `DipoClient.dll` of the car cannot do this.

After a change of the size, the iPhone describes its video again. Then the library discards all pictures until a complete one comes. It asks the iPhone for a complete picture only one time.
Thus the app reads the data of the library, and asks again if the library waits. During this time, the app does not ask for a different size. If it did, the library could release the same memory two times.
Without an animation, one change brings two descriptions. With an animation, it can bring four. Thus the app removes one of the two pointers to the settings while the library waits, and puts it back after that.
If eight requests do not help, the app closes the video of CarPlay and opens it again.

[view/resize.c](view/resize.c) controls the test. [resize/install30.c](resize/install30.c) puts a small quantity of code, [resize/inside30.c](resize/inside30.c), into the
memory of the program `DiPO.exe`. Then two pointers of the library point to this code. The app does not change the code of the library or the files of the car.

The software of the car does the login of the iPhone. The app does not touch the login. If you do not turn on the driver display, the app does not put code into `DiPO.exe`.

## How the size button operates

This test is not on the page since version 0.1.10.

The iPhone gets the same two areas as in the resize test. In addition, each area says that the iPhone can show its button there. An iPhone looks for this data in each area.
This comes from the analysis of iOS 27 by a different project, [mib2q-carplay-rgi](https://github.com/luka-dev/mib2q-carplay-rgi). In this car, the button came with version 0.1.7.

When you tap the button, the iPhone sends the command `requestViewArea`. We learned this from a different project, [xcertplay](https://github.com/shilapi/xcertplay). In this car, the command contains the number of the area as `viewAreaIndex`. The library of the car does not know this command. It only writes the name into its log.
The code in `DiPO.exe` sees the command before the library does, and writes down which area the iPhone wants. It changes nothing. Then the app tells the iPhone to use this area, in the same way as in the resize test.
If the app cannot read which area the iPhone wants, it uses the other one, because there are only two. The log contains the first 192 bytes of the command.

## How the icon and the icon bar operate

When your iPhone connects, the car can tell it about an icon with a name and a picture. CarPlay shows this icon between the other icons. When you tap it, the iPhone sends the command `requestUI`.
The library of the car can do this, but the car does not use it. The library knows only the older form with one picture. Thus the code in `DiPO.exe` adds the newer form with three pictures: 120, 180 and 256 pixels.
This comes from the projects [LIVI](https://github.com/f-io/LIVI) and [DiPlay](https://github.com/shihabal3amri/DiPlay). The code writes down each tap. Then the app closes CarPlay and shows its page.
After you turn off the driver display, the icon stays until you disconnect your iPhone. A tap then goes to the software of the car. We do not know what the car does with it.

The iPhone gets the position of the icon bar with two areas for CarPlay, as in the resize test. Each area contains the value `viewAreaStatusBarEdge`: 1 is the bottom, and 2 is the side of the driver. This comes from DiPlay, which used it in a BYD with iOS 27.
CarPlay stays in the full area. With **Icon bar: auto**, the iPhone gets no areas and no value, as in version 0.1.9.

## How the video test operates

This test is not on the page since version 0.1.10.

The app has three short videos: one with the size of CarPlay, one with the size of the map, and one common video. The common video contains the pictures of two videos in turns. [tests/data/turns.py](tests/data/turns.py) makes it: it writes only the start of each picture again, and does not encode the video again.
The app knows the checksum of each picture.
The decoder writes a picture in blocks of 32 bytes and 16 rows, not row by row. In one car, all pictures were correct with this method. If they are not, the app tries other heights. [view/chip.c](view/chip.c) sends the videos to the decoder
with the same messages as the software of the car. [view/chip_test.c](view/chip_test.c) does these steps:

1. It decodes the first video alone.
2. It decodes the common video, and examines which parts of its memory the decoder uses. If all pictures are correct, the app goes to step 8.
3. It decodes each video alone, and measures how much memory the decoder uses. If the two videos do not fit into the memory together, or if the decoder does not accept its part, the app gives the decoder a larger width for each video.
   In one car, the decoder kept fewer pictures when the size was larger. Thus it possibly uses less memory with a larger width.
4. It decodes the map alone, with only a part of the video memory.
5. It opens the two videos at the same time, and decodes one picture of each in turns.
6. If the memory is not sufficient for this, it finds the minimum memory for one video.
7. It examines if a second program can open the two drivers of the decoder.
8. It decodes the first video alone again, and measures the time to copy one picture.

The test stops if an answer takes more than one second, if you connect your iPhone, or if the camera or a call uses the screen.
The app writes two small files during the test. If the app stops suddenly, the next start tells you to restart the head unit. Version 0.1.10 also does this, if an earlier version stopped.

## How to build and test the app

Install the tools:

```sh
pip install ziglang pillow "unicorn>=2" PySide6
```

| Command | Function |
|---|---|
| `python build.py` | Makes the package folder, `build/pkg`. |
| `python tests/test_package.py` | Examines the package. Run `tests/desk/build.sh` first. |
| `python tests/test_unit.py` | Runs the app in an ARM emulator. Run `tests/desk/build.sh` and `NEMFAKEGRAPH=1 python build.py` first. The tests that start with `resize` and `gauge`, and `dimresize`, also use the library of the car. The tests that start with `chip` use a simulated decoder. |
| `python tests/test_page.py` | Tests the page. |
| `python tests/graph30.py` | Tests the code for the decoder and the video plane. |
| `python tests/desk/test_desk.py` | Tests the code for `DiPO.exe` with the library of the car and a simulated iPhone. Run `tests/desk/build.sh` first. |
| `python tests/desk/mutate.py` | Puts errors into the code for `DiPO.exe`, one at a time. The tests must find them. |
| `python tests/break_resize.py` | Does the same with `view/resize.c`. |
| `python tests/break_dim.py` | Does the same with `view/dim.c`. |
| `python tests/break_gauge.py` | Does the same with the map between the gauges. |
| `python tests/break_chip.py` | Does the same with the video test. |
| `python tests/data/make_map.py` | Makes the videos for the tests of the map. FFmpeg is necessary. |
| `python tests/data/make_chip.py` | Makes the three videos for the video test. FFmpeg is necessary. |

The `resize` tests and the tests in `tests/desk` use the file `DipoClient.dll` of the car. This repository does not include that file.

To use a new version of Mjolnir, run `python from_mjolnir.py <source of Mjolnir> <new folder>`. Then do all tests again.

[PORT-IHU30.md](PORT-IHU30.md) gives the results of Nemoplay in a car. [NOTICE.txt](NOTICE.txt) gives the licences and the credits. The licence of the app is the
[GPL 2.0](LICENSE). The licence of the build tools in `ihu/` is the [PolyForm Noncommercial License](ihu/LICENSE.md).
