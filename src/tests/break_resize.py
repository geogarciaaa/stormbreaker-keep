#!/usr/bin/env python3
"""break_resize.py [number ...] - breaks view/resize.c, or a place where it is called, on purpose, one at a time in a copy of the app, and sees whether a story in resize_stories.py notices."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests", "desk"))
import xs  # noqa: E402

COPY_ENV = {**os.environ, "SENSUS_CAPTURE": xs.R, "NEMFAKEGRAPH": "1"}      # a copy lies elsewhere and would not find the car's library by itself
STORY_SECONDS = 180                                       # the longest story takes 40, with eleven others beside it
AT_ONCE, STORIES_AT_ONCE = 3, 3                          # copies; and stories in each of them
R, C, H, V = "view/resize.c", "view/carplay.c", "view/shell.cpp", "view/video.c"
BREAKS = [
    # the iPhone begins a new stream for the small size
    (R, "  if (offered) resize_both = 1;\n", "", "a small stream: the app forgets that this iPhone knows both sizes"),
    (C, "  if (is.session <= DIPO_WAITS || between) resize_both = 0;\n", "", "the next iPhone is taken for one that knows both sizes"),
    (C, "alone ? next : resize_both ? 1 : ", "alone ? next : ", "a small stream: the iPhone is made to connect once more"),
    (C, "  if (resize_both) return 1;\n", "", "a small stream: the unit's own player takes it"),
    (C, "(resize_top(crop_w, crop_h) ? 0 : (FULL_H - crop_h) / 2)", "(FULL_H - crop_h) / 2", "a small stream is shown in the middle"),
    (V, "resize_top(now.cw, now.ch) ? now.ch : FULL_H", "FULL_H", "a small stream is stretched over all of full view"),
    (C, " && !resize_patient()", "", "a stream that ends after a tap is not waited for"),
    (R, "tapped_at && (int)(GetTickCount() - tapped_at) < NEW_STREAM_MS", "tapped_at", "it is waited for without an end"),
    (R, "tapped_at = t | 1; }", "}", "a tap does not count for that"),
    (C, "size_anew = resize_both && carplay_w;", "size_anew = 0;", "a small stream that takes its time is given up"),
    (C, "resize_top(carplay_w, carplay_h) ? FULL_H : (u32)carplay_h };", "(u32)carplay_h };", "a small stream: a finger counts too far down"),
    (R, "  resize_both = 0; phase = OFF;", "  phase = OFF;", "in a new DiPO.exe an old iPhone is taken for one that knows both sizes"),
    # the rest
    (R, "if (small && !flow.waits_since && since(full_at, t) < LEAVE_MS) return;", "", "the pointers are put back before the iPhone has the full area again"),
    (R, " set_area(AREA_FULL); }", " }", "at the end the iPhone is not told the full area"),
    (R, "if (why != RESIZE_OFF) ends_by_itself();", "", "after it ended by itself it begins again at once"),
    (R, "  carplay_resize();\n", "", "the full size is not asked for"),
    (R, "if (is == 1 || (!is && !first))", "if (is == 1 || !is)", "another library is only noticed when an iPhone comes"),
    (R, "(is == IN_NO_ACCESS || is == IN_SOMEONE_ELSE || is == IN_BAD_WISH) && ", "0 && ", "what is only so for a moment ends the test"),
    (R, "(is == IN_NO_ACCESS || is == IN_SOMEONE_ELSE || is == IN_BAD_WISH) && (int)(t - trouble_since) < TROUBLE_MS", "is != IN_OTHER_LIBRARY", "what stays wrong is never said"),
    (R, "refused = stays = 0;\n  if (picture)", "stays = 0;\n  if (picture)", "the next iPhone's page still says that the last one refused"),
    (R, "if (knows && (now.session || now.infos != was.infos)) told = 1;      /*", "if (offered) told = 1;      /*", "an iPhone that leaves at once is not counted"),
    (R, "refused = 1; stays", "stays", "the iPhone's no is not shown"),
    (R, "if (offered && picture && (tapped", "if ((tapped", "(second line of defence: our code tells nothing to an iPhone that knows of no areas)"),
    (R, "else if (!picture && !stays && !flow.waits_since && now.area_wanted != AREA_FULL)", "else if (0)", "after the camera the small area is still the one that counts"),
    (R, "if (offered && carplay_live == LIVE_YES) shown = 1;", "shown = 1;", "it never gives up without a picture"),
    (R, "if (offered && carplay_live == LIVE_YES) shown = 1;", "", "it gives up although the picture came"),
    (R, "if (car.expected && !car.covered) waited", "waited", "unplugged for a minute counts as no picture"),
    (R, "!car.covered", "!carplay_hold", "after a bad start it never gives up without a picture (the review of 28 Dec)"),
    (R, "!picture && !stays && !flow.waits_since", "!picture && !flow.waits_since", "the full area is asked for without an end (the review of 28 Dec)"),
    (R, "stays = !picture; asked", "stays = 0; asked", "that it was refused is not kept"),
    (R, "  if (picture) stays = 0;\n", "", "once refused it is never asked for again"),
    (R, "if (!carplay_size) {", "if (0) {", "our code goes in although iPhones are told the unit's own size (the review of 28 Dec)"),
    (R, "if ((int)(t - small_since) < SIZE_MS) return;", "return;", "it waits for the full size without an end"),
    (R, "x >= KEYS_X && x < (button ? STATE_END : STOP_END) &&", "x >= KEYS_X &&", "beside the button swipes are lost"),
    (C, "if (resize_covers((int)f->x - FULL_X, (int)f->y - FULL_Y)) swipe = 0;", "", "a swipe on the buttons goes to the iPhone (the review of 28 Dec)"),
    (R, "t - asked_at > ANSWER_MS ? RESIZE_MUTE : RESIZE_SWITCHING", "RESIZE_SWITCHING", "it waits for an answer for ever"),
    (R, "there = find30(&o, car.library);", "there = 0;", "what an earlier run left is not found"),
    (R, 'of another version" : ""); leave(RESIZE_OFF, t); }', 'of another version" : ""); }', "what an earlier run left is found and stays"),
    (R, "if (phase == ON && wanted != mode) {", "if (0) {", "the button does not turn it off"),
    (R, "phase = OFF; wanted = NO_TEST; checked = 0;", "phase = OFF; wanted = NO_TEST;", "in a new DiPO.exe nobody looks whether an earlier run has left something"),
    (R, "{ resize_car same = car; resize_look(&same); }", "{ }", "at the end of the app nothing is done"),
    (R, "asked = wish = NO_AREA; small_since", "asked = NO_AREA; small_since", "what was tapped before the test counts in it"),
    (R, "empty = !piece[i];", "empty = 1;", "memory that is in use is taken for new"),
    (R, "if (!empty) { LOGE", "if (0) { LOGE", "memory that is not new is used all the same"),
    (R, "  return room_there && free_there && flush_there;\n}", "  return 1;\n}", "a function that Windows does not have is called"),
    (C, "      if (ready) resize_end();\n", "", "closing the app leaves our code in use"),
    (C, "resize_quick() ? 40u", "0 ? 40u", "it looks too seldom to be there before the iPhone asks"),
    (C, "        resize_gone(); keep_tick(GetTickCount());\n", "", "it is not told that DiPO.exe has ended"),
    (H, ' set("resizing", resize_state);', "", "the page hears nothing"),
    # the steps by themselves
    (R, "steps.since = 0; steps.done = 0; return NO_AREA; }", "return NO_AREA; }", "after the camera it goes on in the middle, or at once"),
    (R, "++steps.cut_off >= CUT_OFF_MOST", "++steps.cut_off < 0", "a picture that goes away in each first step: it is begun anew for ever"),
    (R, "steps.done ? STEP_MS : BEGIN_MS", "STEP_MS", "the first step comes late"),
    (R, "steps.done++ % 2 ? AREA_FULL : AREA_SMALL", "steps.done++ % 2 ? AREA_SMALL : AREA_FULL", "full first"),
    (R, "if (steps.done == STEPS) { leave(RESIZE_DONE, t); return NO_AREA; }", "if (steps.done == STEPS) return NO_AREA;", "it never ends"),
    (R, "  if (steps.by_hand) return NO_AREA;\n", "", "a size by hand does not end the steps"),
    (R, "if (!answered && t - asked_at <= ANSWER_MS) { steps.since = t | 1; return NO_AREA; }", "if (!answered) { steps.since = t | 1; return NO_AREA; }", "an iPhone that does not answer is waited for without an end"),
    (R, "if (step != NO_AREA) tapped = step;", "", "the steps do nothing"),
    (H, "    else if (what == 8) resize_seen(v);\n", "", "the answer is not in the log"),
    # CarPlay stands still after a change
    (R, "if (offered && picture && still != STUCK && !whole_one(asked == NO_AREA, t)) {", "if (0) {", "no whole picture is asked for"),
    (R, "  if (flow.waits_since) return NO_AREA; ", "", "the next size is asked for while the library waits"),
    (R, "int tapped = flow.waits_since || still ? NO_AREA : ", "int tapped = ", "a tap asks for another size while the library waits"),
    (R, "if (flow.waits_since) LOG(", "if (0) LOG(", "at the end the full area is asked for while the library waits"),
    (R, "(flow.waits_since || soon) &&", "flow.waits_since &&", "at the end the full area is asked for in the middle of a change"),
    (R, "int quiet = flow.is_there &&", "int quiet = 0 &&", "the iPhone sends nothing after a change, and is not asked"),
    (R, "int quiet = flow.is_there &&", "int quiet =", "a whole picture is asked for while there is no stream"),
    (R, " || now.setups != was.setups) change", ") change", "a whole picture is asked for although a new stream has just begun"),
    (R, "if (last && waits) return 0;", "", "a picture that stands still for good does not end the test"),
    (R, "change.tries++ % 2 ? KEY_NAMED : KEY_PLAIN", "KEY_PLAIN", "it is asked for in one way only"),
    (R, "switch_ms), 0, \"how long the change takes\");\n  if (!set_area(area))", "switch_ms), SWITCH_MS, \"how long the change takes\");\n  if (!set_area(area))", "a change has a transition, in which the library got too many descriptions in the car"),
    (R, "    resize_damaged = 1;\n", "", "the library's memory is damaged, and nobody says so"),
    (R, "since(flow.asked_at, t) < WHOLE_EACH_MS && (last || !waits || !change.fresh)", "0", "it is asked for at each look"),
    # what the review of the Audi project has brought, 28 December 2026
    (R, "(last || !waits || !change.fresh)", "1", "the library waits anew, and it is asked again only a second later"),
    (R, "if (flow.waits_since && (!waits || car.keys != flow.keys)) {", "if (flow.waits_since && !waits) {", "a new wait right behind a whole picture is not noticed"),
    (R, "  if (change.fresh) change.tries = 0;\n", "", "a new wait does not begin with the library's own way of asking"),
    (R, "change.asks++; change.fresh = 0;", "change.fresh = 0;", "it is asked for without an end"),
    (R, "since(flow.asked_at, t) >= CALM_MS) change.asks = 0;", "1) change.asks = 0;", "each whole picture makes it begin to count anew"),
    (R, "if (kept && !car.poke(client + KEPT_SETTINGS, &none, sizeof none))", "if (0)", "the library's second pointer to its settings stays"),
    (R, "if (there_still && !car.poke(client + KEPT_SETTINGS, &taken_out, sizeof taken_out))", "if (0)", "the library's second pointer is not put back"),
    (R, " && read_notes(&now) && now.session == session && now.sessions == taken_in;", ";", "a pointer to settings that are gone is put back (the review of 28 Dec)"),
    (R, "    one_owner(is ? now.session : 0, 0, 0); ", "", "at the end of the test one of the library's pointers stays out"),
    (R, "int is = !foreign && has_sizes() &&", "int is = !foreign && mode == SIZE_TEST &&", "what an earlier run has left is taken out before the iPhone has the full area again"),
    (R, "see_library(is ? now.session : 0, t);", "see_library(small ? now.session : 0, t);", "stopped in the full area: one of the library's pointers stays out"),
    (R, "{ still = GOES; begin_anew = 0; }", "{ }", "the next iPhone finds a test that is nearly over"),
    (R, "if (car.covered || !car.expected) still_since", "if (car.covered) still_since", "the home screen counts as time without a picture"),
    (R, "if (car.covered || !car.expected) still_since", "if (!car.expected) still_since", "the camera counts as time without a picture"),
    (R, "still_since = t | 1; back_at = 0; begin_anew = 1;", "still_since = t | 1; back_at = 0;", "the stream is not begun anew"),
    (C, 'resize_stuck() ? "it stands still after a change of its size" : ', "", "nobody hears that the stream has to begin anew"),
    (R, "if (since(still_since, t) < REOPEN_MS && carplay_live != LIVE_NO_PICTURE && carplay_live != LIVE_NO_ANSWER) return 0;", "return 0;", "the picture does not come back, and the test has no end"),
    (R, "back_at && !flow.waits_since && since(back_at, t) >= BACK_MS", "back_at", "the test ends as soon as the picture is back"),
    (R, "still != STUCK && ", "", "it is asked on while the stream is let go"),
    (R, "still ? RESIZE_SWITCHING : ", "", "the page does not say to wait while the stream begins anew"),
    (C, "    resize_glance(count.pictures, count.keys);\n", "", "it is not looked at more closely after a change"),
    # the iPhone's own button for the size
    (R, "(!want[mode].button_on || now.button == want[mode].button_on)", "(mode != TILE_MODE || now.button == want[mode].button_on)", "an iPhone from the resize test is taken for one that was asked for its button (the review of 28 Dec)"),
    (R, "if (mode == BUTTON_TEST) wish = area;\n    else if (mode != TILE_MODE)", "if (mode != TILE_MODE)", "a tap on the iPhone's button changes nothing"),
    (R, "if (mode == BUTTON_TEST) wish = area;\n    else if (mode != TILE_MODE)", "if (mode != TILE_MODE) wish = area;\n    if (mode != TILE_MODE)", "in the resize test a tap changes the size, too"),
    (R, "steps.by_hand = mode == BUTTON_TEST || mode == TILE_MODE;", "", "the steps of the resize test begin in the button's test, and in the tile"),
    (R, "now->ask_area < AREAS, area", "1, area", "an area that there is not is taken as it is"),
    (R, "now->ask_how > ASK_UNKNOWN && now->ask_how", "now->ask_how", "an area that was not understood is taken for the full one"),
    (R, "if (now.asks != was.asks) {", "if (now.asks > 1 && now.asks != was.asks) {", "the first tap is lost"),
    (R, "mode == BUTTON_TEST && shown ? RESIZE_DONE : RESIZE_OFF", "mode == BUTTON_TEST ? RESIZE_DONE : RESIZE_OFF", "the page asks although no iPhone was there"),
    (R, "mode == BUTTON_TEST && shown ? RESIZE_DONE : RESIZE_OFF", "RESIZE_OFF", "the page does not ask after the button's test"),
    (R, "if (button && is == RESIZE_SMALL) return y >= SMALL_H;", "", "a swipe on the page below the small CarPlay goes to the iPhone"),
    (R, "x < (button ? STATE_END : STOP_END)", "x < STOP_END", "a swipe on our own key for the small size goes to the iPhone"),
    (R, "x < (button ? STATE_END : STOP_END)", "x < STATE_END", "in the resize test swipes beside its button are lost"),
    (R, ".resize_on = 1, .button_on = BUTTON_IN_BOTH }", ".resize_on = 1 }", "the iPhone is not asked for its button"),
    (R, "if (n && car.peek(there + (u32)offsetof(inside, ask_raw), raw, n))", "if (0)", "the log does not have what the iPhone sent"),
    (R, "n = now->ask_bytes < sizeof raw ? now->ask_bytes : sizeof raw;", "n = now->ask_bytes;", "a long command is read over the end"),
    # our icon in CarPlay
    (R, "  w->icon_on = 1;\n", "", "the icon is not wished for"),
    (R, "  resize_home++;\n", "", "the page does not hear of a tap"),
    (R, "want[mode].dock = mode == PINCH_MODE ? DOCK_BY_IPHONE : (u32)look_is(LOOK_DOCK);", "want[mode].dock = 0;", "the owner's place for the dock is not told"),
    (R, "see_icon(&now);\n  was = now;\n  if (asked", "was = now;\n  if (asked", "the resize test does not look for taps"),
    (R, "      if (!kept[i]) { LOGE(\"[icon] %S cannot be read, error %u\", path, GetLastError()); continue; }\n", "", "a picture that is not there is not said"),
    # what another version of the app has left
    (R, "foreign = there && !same30(&o, car.library, there);", "foreign = 0;", "the wishes of another version are written to, at places that are something else there"),
    (R, "; else if (!foreign) {", "; else {", "it is told the full area"),
    (R, "&& now.told_dock == want[mode].dock ", "", "an iPhone that knows another place for the dock is taken as it is"),
    # the home tile and the pinch, 29 December 2026
    (R, "&& (again || !refused)) tapped = place;", ") tapped = place;", "a refusing iPhone is asked at each look"),
    (R, "is == AREA_FULL || is == NO_AREA;", "is != AREA_SMALL;", "full view shows the picture of the tile on its way back"),
    (R, "still || flow.waits_since || now.area_now != now.area_wanted ? MOVING : (int)now.area_now;", "(int)now.area_wanted;", "the picture is shown before the iPhone has said yes"),
    (R, "  __atomic_store_n(&tile_anew, 1, __ATOMIC_SEQ_CST);\n", "", "no whole picture is asked for after a move"),
    (R, "  tile_place = in_tile ? AREA_SMALL : AREA_FULL;\n", "", "the iPhone is never told of the tile"),
    (R, "return !now->fingers == !want[mode].fingers_on;", "return 1;", "an iPhone that knows one finger only is taken for one with two"),
    (R, "return !now->fingers == !want[mode].fingers_on;", "return (now->fingers == FINGERS_TOLD) == !!want[mode].fingers_on;", "a library without a touch screen: connect again, for ever"),
    (R, "mode == PINCH_MODE || look_is(LOOK_FINGERS);", "mode == PINCH_MODE;", "the wish does not get there with the tile"),
    (R, "((u32)y & SECOND_PART) << SECOND_Y | ((u32)x & SECOND_PART)", "((u32)x & SECOND_PART) << SECOND_Y | ((u32)y & SECOND_PART)", "x and y of the second finger are mixed up"),
    (H, "tile_on() && !plane_none; }", "tile_on() && video_plane(); }", "the camera ends CarPlay in the tile"),
    (H, "    tile_told = -1;                                    /* also if", "    /* also if", "a move that ends where it began asks for nothing"),
    (H, "GetTickCount() - moved_at > FITS_MS", "0", "full view waits for ever for an iPhone that says nothing"),
    (H, "(!changing && (tile_fits(", "((tile_fits(", "the picture stays on the screen while the app moves"),
    (H, "return last.y + last.height - TILE_H; }", "return last.y; }", "the picture lies under the unit's banner"),
    (C, "      where(&a[0], &a[1]);\n", "      a[0] = (u32)carplay_x; a[1] = (u32)carplay_y;\n", "touches in the tile count from full view's corner"),
    (C, "f->x < x || f->x >= x + TILE_W || f->y < y || f->y >= y + TILE_H", "0", "a swipe below the tile is taken from the unit"),
    (C, "    if (still_the_second(t, n, now)) { before = pair.seen; done = presses; waits = 0; continue; }\n", "", "the rest of the second finger becomes a drag"),
    (C, "&& (!k[0] || pinch_told())) {", "&& !k[0]) {", "the second finger is not looked at"),
    (C, "!(carplay_tile && (t[i].x >= x + TILE_W || t[i].y >= y + TILE_H))", "1", "a finger on our own key beside the tile is a second one"),
    (C, "    if (!down && !pair.down) continue;\n", "", "(an up of nobody is passed on: it is up already)"),
    (C, "(pair.down && t[i].finger != pair.finger)", "0", "a third finger takes the second one's place"),
    (H, " && (fits() || carplay_live != LIVE_YES) && carplay_live > 0", " && fits() && carplay_live > 0", "after the camera no picture is ever drawn in the tile (the review of 29 Dec)"),
    (C, "    if (carplay_unseen && decoded_at != since) { decoded_at = now; given = count.pictures; }", "    ", "a plane that the app hides is taken for a dead decoder (the review of 29 Dec)"),
    (C, "      if (carplay_unseen) swipe = 0;", "      ", "a swipe on what is not to be seen is CarPlay's"),
    (H, "    if (graph30_capture()) plane_none = true;\n", "", "without a video plane CarPlay begins again and again in the tile"),
    (H, "if (w && !plane_w) hidden_at = graph30_shown();", "", "the page gives way to a black plane"),
    (C, "  if (pair.down) pinch_second(0, pair.x, pair.y);", "", "(the second finger is not put up by the app as well: DiPO.exe has done it, unless the first one's end got lost)"),
    (R, "  if (!fresh.at) fresh.at = t | 1;\n", "  return;\n", "an iPhone that sends no whole picture with a change is not asked for one (the review of 29 Dec)"),
    (R, "if (fresh.changed && since(fresh.at, t) < COMES_BY_ITSELF_MS) return;", "", "it is asked for each time, though one is on its way"),
    (R, "if (picture && !fresh.picture && tile_place == AREA_SMALL) moved();", "", "nor for one after the camera"),
    (C, "!video_plane() || carplay_unseen || now - since", "!video_plane() || now - since", "a hidden plane makes the display draw 30 a second for ever (the review of 29 Dec)"),
    # the iPhone's button in the tile, and the pinch by itself
    (R, "(!want[mode].button_on || now.button == want[mode].button_on)", "1", "an iPhone that knows the small area of another function is told of the tile"),
    (R, "else if (tile_place == AREA_SMALL && area == AREA_FULL) {", "else if (tile_place == AREA_SMALL) {", "a tap that asks for the tile, in the tile, leads to full view"),
    (R, "LOG(\"[tile] full view comes\"); resize_full++;", "resize_home++;", "two quick taps on the button: the second one closes CarPlay"),
    (R, "[TILE_MODE] = { .small = { 0, 0, TILE_W, TILE_H }, .resize_on = 1, .button_on = BUTTON_IN_SMALL }", "[TILE_MODE] = { .small = { 0, 0, TILE_W, TILE_H }, .resize_on = 1 }", "no button in the tile"),
    (R, "return look_is(LOOK_FINGERS) ? PINCH_MODE : NO_TEST; }", "return NO_TEST; }", "the pinch ends with the tile"),
    (R, "  if (mode == PINCH_MODE) look_choose(LOOK_FINGERS, 0);\n", "", "a pinch that cannot be is begun again and again"),
    (R, "if (offered && now.fingers == FINGERS_REFUSED) {", "if (0) {", "that there is one finger only is not said"),
    (R, "  if (look_is(LOOK_FINGERS)) look_choose(LOOK_FINGERS, 0);\n", "", "DiPO.exe has ended, and the key says on"),
    (R, "if (!no_picture(t, offered, &now)) say(offered ? RESIZE_READY : RESIZE_WAITS);", "say(offered ? RESIZE_READY : RESIZE_WAITS);", "no picture comes with two fingers, for ever"),
    (R, "int from = on ? NO_TEST : PINCH_MODE;", "int from = NO_TEST;", "the pinch cannot be turned off"),
    (R, "failed_before = carplay_live < 0; ", "", "the pinch ends for a picture that was given up before it began (the review of 29 Dec)"),
    (H, "set(\"fullTaps\", resize_full); ", "", "the page does not hear of the button"),
]
STORIES = ("resize_stories.py", r"(?m)^def (resize\w*)\(\):")      # tests/break_dim.py has others
SKIP = shutil.ignore_patterns("__pycache__", "usb")
ONLY = os.environ.get("ONLY", "")                         # the beginning of the names of the stories that are to notice; all of them take long


UNBROKEN = -1                                           # a copy with nothing broken: if a story fails there, what the others "notice" means nothing


def try_one(i):
    file, old, new, why = BREAKS[i] if i != UNBROKEN else ("app.conf", "PackageID", "PackageID", "")
    with tempfile.TemporaryDirectory() as d:
        root = os.path.join(d, "app"); shutil.copytree(ROOT, root, ignore=SKIP); path = os.path.join(root, file)
        with open(path) as f: text = f.read()
        if text.count(old) != 1: return i, "CANNOT", "the place is there %d times" % text.count(old)
        with open(path, "w") as f: f.write(text.replace(old, new))
        b = subprocess.run([sys.executable, "build.py"], cwd=root, env=COPY_ENV, capture_output=True, text=True)
        if b.returncode: return i, "CANNOT", (b.stdout + b.stderr)[-600:]
        stories = []
        for name in STORIES[0].split():
            with open(os.path.join(root, "tests", name)) as f: stories += [n for n in re.findall(STORIES[1], f.read()) if re.match(ONLY, n)]
        def run(s):
            try: return s, subprocess.run([sys.executable, os.path.join("tests", "test_unit.py"), s + "@3.0"], cwd=root, env=COPY_ENV, capture_output=True, text=True, timeout=STORY_SECONDS).returncode
            except subprocess.TimeoutExpired: return s + ", which does not come to an end", 1
        with ThreadPoolExecutor(STORIES_AT_ONCE) as pool:
            for done in as_completed([pool.submit(run, s) for s in stories]):
                story, bad = done.result()
                if bad: pool.shutdown(wait=False, cancel_futures=True); return i, "noticed", story
        return i, "NOT NOTICED", ""


def main():
    todo = [int(x) for x in sys.argv[1:]] or list(range(len(BREAKS))); left = []
    control = try_one(UNBROKEN)
    if control[1] != "NOT NOTICED": sys.exit("an unbroken copy fails, so nothing can be said: %s %s" % control[1:])
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for i, how, where in pool.map(try_one, todo):
            print("%2d %-12s %-75s %s" % (i, how, BREAKS[i][3], where), flush=True)
            if how != "noticed": left.append(i)
    print("%d of %d noticed; not: %s" % (len(todo) - len(left), len(todo), left))
    sys.exit(1 if left else 0)


if __name__ == "__main__": main()
