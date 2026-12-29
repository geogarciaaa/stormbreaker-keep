# Mjolnir on an IHU 3.0

Mjolnir comes from [Lystic317's Lysview](https://github.com/Lystic317/lysviewv2.0), made for an IHU 3.2. It takes the screen for the iPhone the way
[kaamo5's fork](https://github.com/kaamo5/lysviewv2.0) does, and shows the picture through the hardware path of Zephyre195's Nemoview, whose filters and tests are
from [Android Auto+](https://github.com/aaayd/SensusAndroidAutoPlus). This file says what is different on a 3.0, and what has been seen in a car.

## What is different

- **Processor:** built for `cortex_a9` with `vfpv3-d16` and a division in software. The build looks for instructions the A9 does not have.
- **Picture:** the OpenMAX library that a 3.2 decodes with could not be loaded in the car (error 126). The stream goes to the unit's own `DecoderFilterH264`, then to a small filter of the app, then to
  `DTDVideoRenderer`, which draws on the video plane. The window is see-through there. The processor does not touch the pictures.
- **Drawing:** the renderer keeps whoever gives it a picture until that is on the screen. Up to 0.1.13 that was the decoder. Now the small filter only lays the picture down, and a thread of the app gives it to the renderer.
- **DiPO.exe:** its code from `0x1E000` on, `0x1A000` bytes, has to have the FNV-1a sum `0xD9E75D0D`. With any other sum nothing is written.
- **Screen:** the app notes "the phone" as the owner of the screen, asks for the phone's picture, and makes the menu's own call "CarPlay is on the screen".
  No thread is started or borrowed in DiPO.exe.
- **An iPhone that was connected first** was told the unit's own size. DiPO.exe's pointer for a released key leads for a moment to `DipoClient.dll`'s own
  end (`+0x3E950`), and after a pause to its begin (`+0x40254`), for the session. Both are checked by a sum first. The iPhone then connects once more, without the cable.

| What | Address in DiPO.exe |
|---|---:|
| what the menu last said is on the screen | `0xBBA60` |
| client; `+0x34` leads to the settings, with the size at `+0x60` | `0xC9150` |
| session | `0xC9154` |
| what to open on the phone | `0xC915C` |
| screen; `+0x1C` is whose it is | `0xC916C` |
| touches; `+0x08` the thread, `+0x0C` the place of the picture, `+0x38` wanted | `0xC9170` |
| ask the phone; but do not; a stream runs | `0xC917D`, `0xC9180`, `0xC91B1` |
| pointer for a released key | `0xB8120` |

All of it is in memory. A restart of the unit undoes it.

## What has been seen in a car

One car, IHU 3.0, December 2026, versions 0.1.7 to 0.1.13.

| | |
|---|---|
| Full view, 748 x 856, on the hardware decoder | works, also on a long drive and with a phone call |
| FM while CarPlay is on the screen | keeps playing |
| After the reversing camera | the picture is back after about 2 seconds |
| Home while the camera is on | the app stays open |
| iPhone connected before the app was opened | connects once more by itself with a pause of 3, 3.5, 4 or 6 seconds, also when CarPlay had been on the screen before. With 3 seconds the picture was there 9 seconds after the start |
| The same with a pause of 0.04 or 2.5 seconds | the iPhone stayed silent, and longer pauses after that did not help. Pulling the cable did. So it seems that an iPhone that has gone silent once stays so until then |
| Pictures a second | asked for 60, the iPhone sends 31 to 36 with a map, and 45 to 60 while something is scrolled. The decoder keeps up. The display shows 30.0 at most, also when it is told 60, and then 12 to 29, as pictures are left out. The likely reason, from the times in the logs: decoding takes some 8 ms and drawing some 13, one after the other, and then the renderer waits for the next refresh of the screen. So each picture takes two refreshes |
| The last picture as a still during the pause after the camera | the unit does not let the app read it, so the screen is plain |

**New in 0.1.14 and 0.1.15. These functions have only run on a PC, with a simulation of the head unit:**

* A separate thread draws the pictures, and the app asks for 60 pictures each second again. Only a car can show if the display then shows more than 30.
* The app contains only CarPlay. The browser, the news and the game are not in the app now.
* 0.1.15 corrects small faults in the test of the new method. A failure that has a different cause does not stop the new method now.

## Tests

See [README.md](README.md#tests). `test_unit.py` has the programs' places and sums, not the programs: no vehicle software is included.
