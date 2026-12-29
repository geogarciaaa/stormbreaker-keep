#!/usr/bin/env python3
"""break_stay.py [number ...] - breaks on purpose, one place at a time in a copy of the app, what keeps the car's own CarPlay page away while this app's page is open without CarPlay (view/carplay.c, page_stays()),
and the choice between 30 and 60 pictures a second there, and sees whether a story in test_unit.py notices."""
import sys
from concurrent.futures import ThreadPoolExecutor

import break_resize

C = "view/carplay.c"
BREAKS = [
    (C, "if (unit->terms && looked == now) page_stays();", "", "after the camera the car's own page comes, as in the car on 29 December 2026"),
    (C, "  if (carplay_link != LINK_PHONE) { lent_end(); return; }\n", "", "the iPhone is pulled out during the camera, and a false word stays"),
    (C, "LOG(\"[car] the camera or a call, while CarPlay is not on show here\"); lend(); return; }", "return; }", "the camera is seen, and nothing is done"),
    (C, "{ LOGE(\"[car] DiPO.exe does not answer: the car's own page may come\"); lent = 0; deaf = 1; }", "{ lent = 0; }", "a program that does not answer is asked for ever"),
    (C, "if (is.owner != OWNER_FORCED) deaf = 0;", "", "after one time without an answer the page is never kept again"),
    (C, "if (state) end_live(LIVE_NO); else lent_end();", "if (state) end_live(LIVE_NO);", "the app is closed during the camera, and a false word stays"),
    (C, "    if (!passed_over()) poke_word(STATUS, lent_word);\n", "", "the iPhone is pulled out, the app is closed, and the camera's word does not come back"),
    (C, "if (how == LENT_OVER) { tries = 0;", "if (0) { tries = 0;", "(CarPlay's page is asked for later after the camera)"),
    (C, "if (lent && is.status == SAID_CARPLAY && !passed_over()) is.status = lent_word;", "if (lent && is.status == SAID_CARPLAY && is.owner == OWNER_FORCED && !passed_over()) is.status = lent_word;", "a new session of the iPhone counts as the end of the camera (the review of 29 Dec)"),
    (C, "if (there(DRAW_30) && there(DRAW_OK)) {", "if (0) {", "the old note keeps the decoder waiting for each picture"),
    (C, "if (there(DRAW_30) && there(DRAW_OK)) {", "if (there(DRAW_30)) {", "a drawing that never went well is tried again"),
    (C, "!died && !there(DRAW_30) && !there(DRAW_OLD);", "!died && !there(DRAW_30);", "what was given up is forgotten at the next start"),
]


def main():
    todo = [int(x) for x in sys.argv[1:]] or list(range(len(BREAKS))); left = []
    break_resize.BREAKS, break_resize.STORIES = BREAKS, ("test_unit.py", r"(?m)^def ((?:stays(?!_)|draw(?!ing)|race|camera(?!_))\w*)\((?:\w+=[^)]*)?\):")
    if break_resize.try_one(break_resize.UNBROKEN)[1] != "NOT NOTICED": sys.exit("an unbroken copy fails, so nothing can be said")
    with ThreadPoolExecutor(break_resize.AT_ONCE) as pool:
        for i, how, where in pool.map(break_resize.try_one, todo):
            print("%2d %-12s %-90s %s" % (i, how, BREAKS[i][3], where), flush=True)
            if how != "noticed" and not BREAKS[i][3].startswith("("): left.append(i)
    print("%d tried; not noticed, though they should be: %s" % (len(todo), left)); sys.exit(1 if left else 0)


if __name__ == "__main__": main()
