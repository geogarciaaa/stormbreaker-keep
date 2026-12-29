# Storm Keep

A changed version of [mazzarin's Stormbreaker](https://github.com/mazzarin/sensus-apps) 0.1.10 for the Volvo Sensus head unit **IHU 3.0**. It shows Maps from your iPhone on the driver display and tries to keep it there.

> [!CAUTION]
> **An earlier version (look3) showed CarPlay and the driver map in one car. This version has not been in a car yet.** It was tested on a computer only. Try it while parked, at your own risk, and check that your reversing camera still appears before you drive.

> This is the branch **new-look**. In Homebrew, add it as `geogarciaaa/stormkeep@new-look`, or choose the branch on the **Repositories** tab. The branch `main` has the version without the new page.

## Install

1. In Homebrew, open **Repositories**, tap **Add repository**, and enter this repository as `user/name`.
2. Install **Storm Keep**. The original Stormbreaker stays, because this app has a number and folders of its own.
3. Restart the head unit. Close Stormbreaker, Mjolnir and Nemoplay: only one of these apps can run at a time.

To go back, uninstall it.

## What is different

- **A new page**: one large key for CarPlay, one switch for the driver map, and all the rest behind **Settings**.
- **Start map with the car** (in **Settings**) starts the driver display with the app. If the display fails, it comes back after 5 to 60 seconds, and CarPlay stays open. It stops after five failures in a row or 30 in all.
- **Map speed** (pictures of the map a second): 15, 20 or 25. If the head unit cannot keep up, the next lower number is used the next time. Turn on **Large text** with 20 or 25: there are then about half as many pixels to decode.
- **Size button**: your iPhone shows its own button with two arrows, which makes CarPlay smaller or larger. It cannot be on together with the driver map. In the car of the original author, five taps of five changed the size. This version has not been in a car.
- **Smoother CarPlay** (Odinforce, from Mjolnir 0.1.25) draws CarPlay more smoothly. It is off at first. Try it after everything else works.
- **How it goes**: the page says how many pictures a second the map has now, and how many CarPlay had while it was open last. It also says whether **Smoother CarPlay** was active.
- **After a phone call**, full view and CarPlay come back by themselves, if CarPlay was in use when the call began.
- **Driver map shows**: from "Turn only" back to "Map and turn" the app now goes by way of "Map only". Before, the iPhone did not go back.

`src/` has the full source. GitHub builds the package and publishes it only if the tests pass. The logs are in the branch `ci-logs-new-look`.

## Licence and credits

GPL-2.0, see `LICENSE`, `src/NOTICE.txt` and `src/licenses`. By mazzarin, with work by kaamo5, Nemoview, Lystic317, aaayd, Salru13, nis057489, sls13n, OpenIHU and FFmpeg. AI wrote most of the code and these changes. No relation to Volvo or Apple.
