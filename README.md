# Nordlys

Full-screen CarPlay **and your iPhone's map between the gauges**, on a Volvo with the older Sensus head unit (**IHU 3.0**). Tested on a 2017 XC90.

Nordlys (Norwegian for *northern lights*, called Storm Keep before 0.2.0) is a changed version of [mazzarin's Stormbreaker](https://github.com/mazzarin/sensus-apps) 0.1.10. It has its own app number, so **it installs next to the original** and does not replace it.

> [!CAUTION]
> This is unofficial test software, and you use it at your own risk. Try each new version while parked. Before you drive, check that the reversing camera still comes up. If it does not, close the app, restart the head unit, and do not drive with it.

## What it does

| Feature | What it does | Seen in a car |
|---|---|---|
| CarPlay in full view | 748 × 856 pixels, not the car's 748 × 480 | Yes |
| Driver map | Maps from your iPhone between the gauges | Yes |
| Start map with the car | The map starts with the app, and comes back by itself if it stops | Not confirmed |
| Map speed | 15, 20 or 25 pictures a second. It goes down one step if the head unit cannot keep up | Not confirmed |
| Smoother CarPlay | Called Solvind here: the "Odinforce" drawing of Mjolnir. It is off at first | Not confirmed here. In the Mjolnir author's car: about 55 pictures a second while scrolling, not 30 |
| Size button | Your iPhone's own two-arrow button for a smaller or larger CarPlay. It cannot be on together with the driver map | Yes |
| Live numbers | The page shows how many pictures a second the map and CarPlay really get | Not yet |
| Back after a phone call | Full view and CarPlay come back by themselves after a call | Not yet |

## Install

1. In Homebrew on the car's screen, open **Repositories**, tap **Add repository**, and enter `mortymortmort/stormkeep`.
2. Install **Nordlys** (northern lights). If Storm Keep is installed, Homebrew warns that both have the same ID. Tap **Replace**: only Storm Keep goes, with its settings.
3. Restart the head unit.

Leave **Stormbreaker Keep** (blue axe) alone. It is an old version that takes the place of the original Stormbreaker.

Only one of these apps can run at a time: Nordlys, Stormbreaker, Mjolnir or Nemoplay. Close the others first.

## First start

1. Show the car's own map between the gauges.
2. Open Nordlys and turn on **Driver map**.
3. Connect your iPhone. If it is connected already, unplug it and plug it in again. CarPlay opens by itself.

**Map speed** and **Large text** count from the next time that you turn the driver map on *and* connect the iPhone again. **Smoother CarPlay** counts from the next time that you open CarPlay.

## What was changed

**0.5.0** (on the branch `more-features` only, no car has run it)
- **Map speed 60** makes pictures of its own between those of the iPhone. An iPhone sends about 26 of its map in a second. The app measures how the map moves, flat or tilted, and has the head unit's scaler draw the newest picture again, moved on to where the map is by then. The card with the next turn and the arrow stay where they are. On the computer: 48 to 56 a second on straight roads and in bends that are wide, and only the iPhone's own in turns. Before it goes on with that, the app compares its first pictures with the iPhone's, dot by dot. If they are not right, or if it takes too long, it stops by itself.
- A third picture in the memory that the app borrows for the driver display, so that up to 58 a second fit in.
- New page **More**: **Pinch to zoom** and **CarPlay on home screen** (both by mazzarin, Stormbreaker 0.1.11 to 0.1.13), a light menu, four accent colors, and **Save logs to USB**.

**0.4.0** (on the branch `smooth-map` only, no car has run it)
- **Map speed** has two new choices. **30** has the head unit's video chip decode and draw the driver map, by the method of mazzarin's Stormbreaker 0.1.13. If the chip refuses, the processor goes on with 15. **60** asks the iPhone for 60 as a trial, and has room for about 45 on the driver display. Apple Maps is not known to draw more than about 30 for a driver display.
- The log has a line with `SPEED`: how many pictures came, how many were shown, and how evenly.
- **Wireless adapters**: if one ends the connection each time that the map is offered, CarPlay goes on without the map, and the page says so.
- **Light or dark**: Auto, Light or Dark for CarPlay and the driver map together, by the command that the car itself uses. Auto follows the car. It works while Driver map or Size button is on.
- The view, the arrival time, the compass, the icon bar and light or dark are kept over a restart.
- The corrections of Stormbreaker 0.1.11 to 0.1.13 for the reversing camera and calls.

**0.3.1**
- The smoother way of drawing CarPlay is called **Solvind** here, the solar wind that makes the northern lights. It is Mjolnir's Odinforce, by mazzarin.

**0.3.0**
- A new look: the northern lights behind the page, and in the buttons.
- The space below a small CarPlay belongs to Nordlys now, with a key for the large size and one for the menu. It was black before. No car has confirmed this yet. It can be turned off (**Fill the space below**).

**0.2.0**
- A new name and a new icon. Nothing else is different from 0.1.10-look5.

**0.1.10-look5**
- After a phone call, full view and CarPlay should come back by themselves. No car has confirmed it yet.
- **Driver map shows**: "Map and turn" should work again after "Turn only". No car has confirmed it yet.

**0.1.10-look4**
- The page shows the real pictures a second, and whether Smoother CarPlay was active.

**0.1.10-look3**
- An app of its own: a new number, name, icon, folder and log.
- This is the first version that ran in a car.

**0.1.10-look1 and look2**
- A simpler page with one large CarPlay button and a settings page, in a modern font (DM Sans).
- The iPhone's size button is back.

**0.1.10-keep2 and keep3**
- The driver map can stay on: after a failure it comes back in 5 to 60 seconds, and CarPlay stays open.
- The newer picture code and Odinforce came over from Mjolnir 0.1.25.
- Map speed: 15, 20 or 25.

## How it is tested

GitHub builds each version and publishes it only if these tests pass:

- the app itself in an ARM emulator: 370 scenarios, with the reversing camera and phone calls;
- 999 checks of the page and its buttons;
- 93 checks of the rules for the map, its speed and the size button;
- the video and drawing code, as x86 and as ARM code.

157 more scenarios need a file of Volvo's that cannot be published, so they do not run. They are about the driver map and the size button. A computer also cannot show how the car itself reacts.

## If something goes wrong

Close the app, unplug the iPhone and restart the head unit. The log is in `\HDD3\homebrew\logs\Nordlys`. In Homebrew, tap the **ⓘ** and then **Save to USB**. The log has technical data of your car, so do not post it in public.

## Branches

- `main`: the list that Homebrew reads. Its `src/` is the older 0.1.10-keep3.
- `new-look`: the source of Nordlys, in `src/`.
- `ci-logs-…`: the logs of the tests.

## Licence and credits

GPL-2.0, see `LICENSE`, and `NOTICE.txt` and `licenses` in `src/`.

Stormbreaker and Mjolnir are by **mazzarin**, with work by kaamo5, Nemoview, Lystic317, aaayd, Salru13, nis057489, sls13n, OpenIHU and FFmpeg. The way back to the map with the turn uses what [mib2q-carplay-rgi](https://github.com/luka-dev/mib2q-carplay-rgi) and [DiPlay](https://github.com/shihabal3amri/DiPlay) found out. The font is DM Sans (SIL Open Font License).

An AI (Claude) wrote the changes in this version, and most of the original code was written by AI as well. No relation to Volvo or Apple.
