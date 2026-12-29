#!/usr/bin/env python3
"""break_chip.py [number ...] - breaks view/chip.c, view/chip_test.c or a place where they are called, on purpose, one at a time in a copy of the app, and sees whether a story in chip_stories.py notices."""
import break_resize

C, T, H, M, L = "view/chip.c", "view/chip_test.c", "view/shell.cpp", "view/main.cpp", "view/log.c"
break_resize.AT_ONCE = 1
break_resize.STORIES = ("chip_stories.py", r"(?m)^def (chip\w*)\(\):")
break_resize.BREAKS = [
    # one message at a time, and what if there is no answer
    (C, "if (trust == CHIP_UNSURE || messages == INVALID_HANDLE_VALUE) return 0;", "if (messages == INVALID_HANDLE_VALUE) return 0;", "after a message without an answer it goes on asking"),
    (C, "doubt(CHIP_TOO_SLOW);\n    LOGE", "LOGE", "a slow answer is taken as if nothing had been"),
    (C, "if (WaitForSingleObject(answered, late) != WAIT_OBJECT_0) {", "{", "a late answer is not waited for, so nothing can be closed"),
    (C, "if (!ok) { doubt(CHIP_UNSURE); LOGE(\"[chip] the answer to message", "if (!ok) { LOGE(\"[chip] the answer to message", "an answer that cannot be fetched does not matter"),
    (C, "  doubt(CHIP_NOT_TAKEN);\n", "", "what a driver refuses is taken for the decoder's answer"),
    (C, "else { *others = 1; LOG(", "else { LOG(", "another program's decoder is not seen"),
    (C, "in[6] = MODE;", "in[6] = 0;", "the video is opened in another way than the unit's filter does it"),
    (C, "in[4] = AT_ONCE;", "in[4] = 0;", "the same for decoding"),
    # places
    (C, "if (within(p, s->part) && ", "if (", "places outside the part are believed"),
    (C, "!(p.from % (i < s->pictures ? PICTURE_ALIGN : 1)) && ", "", "a picture at an odd place is believed"),
    (C, "return !chip_clash(s, s);", "return 1;", "two pictures in one place are believed"),
    (C, "s->pictures > CHIP_PICTURES ||", "", "(second line of defence: what lies behind the list of places is no place either)"),
    (C, " || s->rows > ROWS_MOST", "", "(second line of defence: such a picture does not fit into its part either)"),
    (C, "opened[free] = s; s->is_open = 1;", "s->is_open = 1;", "if the test breaks, nobody knows any more what is open"),
    # the input
    (C, "*entry++ = *u; *entry++ = at;", "*entry++ = at; *entry++ = *u;", "the list is the wrong way round"),
    (C, "s->next_entry += n; s->next_byte += bytes;", "s->next_entry += n;", "the input of each picture goes to the same place, so the one before has to be waited for"),
    (C, "if (!decode(s, 0, 0, 0)) return -1;                /* it may", "/* it may", "a decoder that keeps a piece until it is asked for more is waited for in vain"),
    (C, "return say_when_free(piece, &list, &ring) && decode_all(s, piece, first, n);", "return decode_all(s, piece, first, n);", "the decoder is not told to say when the piece is free"),
    (C, "  return say_when_free(piece, &list, &ring) && decode_all(s, piece, first, n);", "  return say_when_free(piece, &list, &ring) && decode(s, piece, first, n);", "(a picture that comes only when it is asked for once more comes with the next one, so nothing is lost)"),
    (C, "static const u32 END_OF_STREAM[] = { 1, 0x0B };", "static const u32 END_OF_STREAM[] = { 1, 0x0A };", "the end is not said as the unit's filter says it"),
    (C, "  fetch_the_last(s, 1);\n", "", "what is not fetched before a video is closed stays in the driver"),
    (C, "left[i] |= slot[i].waits; ", "", "an event of our own is taken for another program's (the car, 28 December 2026)"),
    (C, "else if (GetLastError() != THERE) *from_before = 0;", "else if (GetLastError() != THERE) ;", "once we have left an event, another program's is never seen again"),
    # all is closed
    (C, "for (int i = 0; i < CHIP_SLOTS; i++) if (opened[i]) chip_close(opened[i]);\n", "", "what is open stays open if the test breaks"),
    (C, "if (mapped && !call(memory, MEMORY_LET_GO, 0, 0, 0, 0))", "if (0)", "the memory is not let go"),
    (T, "  if (!chip_close(&v->s)) go_on = 0;\n", "", "a video is closed only when the drivers are let go"),
    # what is right
    (T, "{ { 16, 8 }, { 32, 8 }, { 24, 8 }, { 48, 8 }, { 1, 1 } }", "{ { 1, 1 }, { 1, 1 }, { 1, 1 }, { 1, 1 }, { 1, 1 } }", "a picture is read row by row, as before 0.1.5"),
    (T, "all = shape == UNKNOWN && (look == 1 || look == LOOKS)", "all = 0", "only one height of the blocks is tried"),
    (T, "HELD_BACK = 4 };", "HELD_BACK = 0 };", "a picture that stays in the decoder is wrong"),
    (T, "shape = UNKNOWN; began", "began", "the shape that an earlier test found is believed without a look at the others"),
    (T, "  if (is > 0) spoil(v);\n", "", "old pictures are taken for new ones"),
    (T, " || c->at[k][2] != colours)) k++;", ")) k++;", "wrong colours do not matter"),
    (T, "(c->at[k][1] != brightness || ", "(", "wrong brightness does not matter"),
    (T, "if (k < c->pictures || look == LOOKS) break;", "break;", "a picture that is not finished is wrong"),
    (T, "&& !v->wrong && !v->missed && v->right &&", "&& v->right &&", "one wrong picture does not matter"),
    (T, "b->s.handle == a->s.handle || ", "", "one video that is said to be two is believed"),
    (T, "if (again != RIGHT) {", "if (0) {", "a decoder that is not as it was is not noticed"),
    (T, "if (!large.takes) return CHIP_NO_RESULT;", "", "it says no although not even one alone was right"),
    (T, "tried ? CHIP_NO : CHIP_NO_ROOM", "CHIP_NO", "it says no although a second one was not tried"),
    (T, "*q <= (u32)(end - q - 1) * sizeof *q", "(*q + sizeof *q - 1) / sizeof *q < (u32)(end - q)", "a unit that is longer than all memory is taken"),
    (T, "if (!small->takes) measure(", "if (0) measure(", "the map's clip is tried in one size only"),
    (T, "WIDER[] = { 1280, 1920 }", "WIDER[] = { 1280 }", "told as one wider size only"),
    (T, "low < 2 && is != RIGHT", "low < 1 && is != RIGHT", "the map's part is tried in one place only"),
    (T, "return large->takes <= whole_bytes && small->takes <= whole_bytes - large->takes;", "return 1;", "the memory is divided although it is too small for both"),
    (T, "(chip_takes(&first_video.s) + PLACE_STEP - 1) & ~(u32)(PLACE_STEP - 1)", "chip_takes(&first_video.s)", "with little to spare a part begins at an odd place (the review of 28 Dec)"),
    (T, "|| took < best->takes", "|| took > best->takes", "the size that takes the most memory is kept"),
    (T, "is == RIGHT || tried || i ==", "is == RIGHT || i ==", "after a no it goes on asking"),
    (T, "    if (last && go_on) copy_speed(&first_video);\n", "", "nobody hears how fast a picture can be copied"),
    (C, "if (p.from + p.bytes > end) end = p.from + p.bytes;", "end = p.from;", "what the decoder takes is counted wrongly"),
    # two videos in one
    (T, "common_clip.told_h, 0) == RIGHT;", "common_clip.told_h, 0) != STOPPED;", "a common clip that is wrong is a yes"),
    (T, "return common ? CHIP_TURNS : !small.takes", "return !small.takes", "the yes for two videos in one is not said"),
    (T, "if (!common) is = apart(&large, &small);", "is = apart(&large, &small);", "after that yes the older question is asked all the same"),
    (T, "common ? c->pictures : ALONE", "ALONE", "only some of the common clip is decoded"),
    (T, "    if (common) mark_pages(whole);\n", "", "every page counts as written to"),
    (T, "if (!is) continue;\n    if (!changed++ || i - last > PAGE_GAP) begins = i;", "if (!is) continue;\n    if (!changed++) begins = i;", "a page far behind counts with the pictures"),
    (T, "if (open > 0) yes = bytes; else no = bytes;", "if (open > 0) no = bytes; else yes = bytes;", "the least memory is looked for in the wrong direction"),
    (T, "!is_input(s, p.from + i * PAGE_BYTES) && ", "", "what the app itself writes counts as written by the decoder (the review of 28 Dec)"),
    (T, "if (open > 0) yes = bytes;", "if (open) yes = bytes;", "a video outside of what it was given counts as one that fits (the review of 28 Dec)"),
    (T, "  if (again != RIGHT) {", "  if (small.takes && again != RIGHT) {", "after no result nobody looks whether the decoder is as it was (the review of 28 Dec)"),
    (T, "if (v->given > v->came + v->behind) v->behind = v->given - v->came;", "", "the log does not say how many pictures the decoder keeps"),
    # when it must not run
    (T, "carplay_live > LIVE_NO || carplay_covered || graph30_covered()", "carplay_covered || graph30_covered()", "it runs under CarPlay's picture"),
    (T, "|| carplay_covered ", "", "the camera does not end it"),
    (T, "|| carplay_covered ", "|| carplay_hold == 1 ", "nor does it after a start that ended badly (the review of 28 Dec)"),
    (T, "graph30_left_events() ? CHIP_OURS : CHIP_BUSY", "CHIP_BUSY", "what this app has left behind is said to be another app's (the review of 28 Dec)"),
    (T, "  if (carplay_link == LINK_PHONE) return CHIP_PHONE;\n  return carplay_link == LINK_READY ? 0 : CHIP_NOT_NOW;", "  return 0;", "it runs with an iPhone"),
    (T, "graph30_state() != G30_NONE || ", "", "it runs beside our own filters"),
    (T, " || ihu_file_exists(DECODER_OPEN)) return CHIP_BUSY;", ") return CHIP_BUSY;", "another app's mark does not matter"),
    (T, "GetTickCount() - began > TEST_MOST_MS", "0", "it takes as long as it takes"),
    (T, "else if (!wanted) why = ENDED;", "", "a tap does not end it"),
    (T, "state == CHIP_LEFT || state == CHIP_RESTART || ", "", "it can be begun although the unit has to be restarted"),
    # the marks
    (T, "if (is != CHIP_RESTART) take_marks_away();", "take_marks_away();", "nobody hears that the unit has to be restarted"),
    (T, "if (!carplay_mark(TRY, 1)) return 0;", "", "the next start does not know of the test"),
    (T, "if (ihu_file_exists(DECODER_OPEN)) { state = CHIP_LEFT;", "if (0) { state = CHIP_LEFT;", "the next start does not say that the last one was cut off"),
    (T, "if (is >= CHIP_YES) carplay_mark(PROVEN, is == CHIP_YES);", "if (is == CHIP_YES) carplay_mark(PROVEN, 1);", "an old yes stays"),
    (T, "p[6] == bytes / sizeof *p - HEAD_WORDS && ", "", "(second line of defence: the pictures that are cut off are not there either)"),
    (T, "p[5] <= CLIP_PICTURES && ", "", "a clip with too many pictures is taken"),
    # the page, the app's end, its breaking
    (T, "return chip_stuck() ? CHIP_RESTART : state;", "return state;", "a driver that does not come back is not said"),
    (T, "running && GetTickCount() - t < END_MS;", "running;", "the app waits for the decoder for ever when it ends"),
    (T, "chip_disconnect();      /* it was", ";      /* it was", "if the test breaks, the decoder stays open"),
    (M, "  chip_end();\n", "", "the app ends in the middle of it"),
    (L, "  chip_crash();\n", "", "the app breaks, and nothing is closed"),
    (H, "    else if (what == 13) chip_turn(v);\n", "", "the button does nothing"),
    (H, 'set("chip", chip_says()); ', "", "the page hears nothing"),
]

if __name__ == "__main__": break_resize.main()
