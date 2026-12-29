#!/usr/bin/env python3
"""from_mjolnir.py <Mjolnir's source> <new folder> - puts Stormbreaker together: Mjolnir's source as it is, and what is Stormbreaker's own, taken from the folder of this file.

Run it when Mjolnir has something new, then all tests. Mjolnir's folder is only read. Each place that is changed has to be there exactly once, or nothing is made:
then that change has to be thought over, not forced."""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OWN = ("from_mjolnir.py", "README.md", "resize", "tests/desk", "tests/display_page.py", "tests/resize_stories.py", "tests/test_package.py", "tests/break_resize.py", "view/resize.c",
       "tests/dim_stories.py", "tests/break_dim.py", "view/dim.c", "qml/main.qml", "tests/test_page.py",
       "h264", "third_party", "view/gauge.c", "view/convert.c", "tests/gauge_stories.py", "tests/break_gauge.py", "tests/data",
       "view/chip.h", "view/chip.c", "view/chip_test.c", "tests/chip_stories.py", "tests/break_chip.py")
NOT_SOURCE = shutil.ignore_patterns("build", "__pycache__", ".git", ".DS_Store", "build-*.txt", "*.dll", "*.pdb", "*.lib")
CONF = {"PackageID": "0x000000CC", "PartNumber": "000000CCAA", "ApplicationName": "Stormbreaker", "ViewProcess": "Stormbreaker.exe", "Version": "5", "VersionName": "0.1.4"}
CONF_HEAD = """; Stormbreaker - package settings -> ManifestFile.ini (ihu/manifest.py). A test app: Mjolnir %s with four tests more: the resize test (view/resize.c), the iPhone's map
; between the gauges (view/resize.c, view/gauge.c), the test picture on the driver display (view/dim.c), and the video test (view/chip.c, view/chip_test.c). It has its own number, name and folders, so that both can be installed.
; Only one of them can run at a time.
; Nemoview's hardware (graph30) decode + see-through present, driven by kaamo5's clean DiPO data-poke trigger (no borrowed thread).
"""
DIPO = "enum { DIPO_ALONE = 1, DIPO_WAITS = 2, DIPO_STARTED = 4, DIPO_FAILED };"
NOTICE = '''
The resize test (resize/, view/resize.c, tests/desk/) uses a method from Sensus-CarPlay-Core by nis057489 (GPL 2). This method puts code adjacent to the CarPlay library
in the memory, and makes the pointers of the library point to that code. The source code of DiPlay shows that an iPhone accepts more than one area on a screen,
and how an app selects an area.
'''


def ours(path, begin, end):
    """what this folder's file has from one place up to another"""
    with open(os.path.join(HERE, path)) as f: s = f.read()
    if s.count(begin) != 1 or s.count(end) != 1: sys.exit("%s: not once: %s, %s" % (path, begin, end))
    return s[s.index(begin):s.index(end)]


def fit(root):
    def sub(path, *pairs):
        with open(os.path.join(root, path)) as f: s = f.read()
        for a, b, *n in pairs:
            if s.count(a) != (n[0] if n else 1): sys.exit("%s: this is there %d times: %s" % (path, s.count(a), a[:120]))
            s = s.replace(a, b)
        with open(os.path.join(root, path), "w") as f: f.write(s)

    # its own name, number and picture
    with open(os.path.join(root, "app.conf")) as f: s = f.read()
    was = re.search(r"(?m)^VersionName\s*= (\S+)", s)[1]
    s = CONF_HEAD % was + s[s.index("PackageID"):]
    for key, value in CONF.items():
        s, n = re.subn(r"(?m)^(%s\s*= )\S+" % key, lambda m: m[1] + value, s)
        if n != 1: sys.exit("app.conf: %s" % key)
    with open(os.path.join(root, "app.conf"), "w") as f: f.write(s)
    sub("view/log.c", ("logs\\Nemoplay\\", "logs\\Stormbreaker\\"), ('L"Nemoplay"', 'L"Stormbreaker"'))
    sub("view/main.cpp", ("Mjolnir's page (Nemoplay.exe, its name up to 0.1.13)", "Stormbreaker's page (Stormbreaker.exe)"), ('"[view] Mjolnir "', '"[view] Stormbreaker "'), ("  carplay_end();\n", "  dim_end();\n  carplay_end();\n"),
        ("  carplay_start(args_opened(&args));                                         /* before Qt, which takes up to ten seconds while the unit starts: the iPhone may connect meanwhile */\n",
         "  carplay_start(0);                                                          /* before Qt, which takes up to ten seconds while the unit starts: the iPhone may connect meanwhile. 0: CarPlay does not open by itself here */\n  dim_start();\n"))
    sub("view/box.c", ('": Mjolnir "', '": Stormbreaker "'))
    sub("view/graph30.c", ('#define LEFT_OPEN L"\\\\Temp\\\\Nemoplay-decoder.open"', '#define LEFT_OPEN L"\\\\Temp\\\\Nemoplay-decoder.open"      /* the same file as Mjolnir\'s: the decoder and the display are the unit\'s, whichever of the two left them open */'))
    sub("tests/box_test.c", ("run begins: Mjolnir", "run begins: Stormbreaker"))
    sub("tests/test_unit.py", ("Runs Nemoplay.exe", "Runs Stormbreaker.exe"), ("0x000000CB", "0x000000CC", 3), ('"Nemoplay.exe"', '"Stormbreaker.exe"'), ('"Mjolnir"', '"Stormbreaker"', 2))
    with open(os.path.join(root, "build.py")) as f: s = f.read()
    a, b = s.index("HAMMER, FINE = 128, 8"), s.index("def icon(side, share):")
    with open(os.path.join(root, "build.py"), "w") as f: f.write(s[:a] + ours("build.py", "def curve(", "def icon(side, share):") + s[b:])
    sub("build.py", ("the app: the hammer on glossy black", "the app: the axe on glossy black"), ("    pic = hammer()\n", "    pic = axe()\n"), ("PAGE_HAMMER = 320 ", "PAGE_AXE = 320    "),
        ('hammer().resize((PAGE_HAMMER, PAGE_HAMMER), Image.LANCZOS).save(os.path.join(PKG, "qml", "hammer.png"))', 'axe().resize((PAGE_AXE, PAGE_AXE), Image.LANCZOS).save(os.path.join(PKG, "qml", "axe.png"))'),
        ("from PIL import Image, ImageDraw, ImageFilter\n", "from PIL import Image, ImageDraw, ImageFilter, ImageFont\n"),
        ("    shutil.copy(exe, PKG)\n", '    with open(os.path.join(PKG, "driver.bin"), "wb") as f: f.write(driver_picture().tobytes())\n    shutil.copy(exe, PKG)\n'),
        ('    sources = sorted(glob.glob(view + "/*.c"))\n', '    sources = sorted(glob.glob(view + "/*.c") + glob.glob(os.path.join(HERE, "resize", "*.c")))      # resize/: what the resize test puts into DiPO.exe, and what puts it there. tests/desk tests these two with the car\'s own library\n'),
        ('"-I" + os.path.join(HERE, "ihu", "libc"),', '"-I" + os.path.join(HERE, "ihu", "libc"), "-I" + os.path.join(HERE, "resize"),'))

    sub("view/shell.cpp", ('L"Mjolnir"', 'L"Stormbreaker"'), ('set("live", carplay_live);\n', 'set("live", carplay_live); set("resizing", resize_state);\n    set("mapPictures", map_pictures); set("mapping", map_state); set("dimWay", dim_way); set("dim", dim_says());\n'),
        ("    else if (what == 3) carplay_press();\n", "    else if (what == 3) carplay_press();\n    else if (what == 6) resize_turn(v);\n    else if (what == 7) resize_to(v);\n    else if (what == 8) resize_seen(v);\n    else if (what == 9) dim_turn(v);\n    else if (what == 10) dim_seen(v);\n    else if (what == 11) map_turn(v);\n"))

    # where view/resize.c is called
    sub("view/unit.h", ("/* ---- video.c ---- */", ours("view/unit.h", "/* ---- resize.c: ", "/* ---- video.c ---- */") + "/* ---- video.c ---- */"))
    with open(os.path.join(root, "view/carplay.c")) as f: line = [x for x in f if x.startswith(DIPO)]
    if len(line) != 1: sys.exit("view/carplay.c: DIPO_ALONE")
    sub("view/carplay.c", (line[0], ""), ('L"qwenplay.exe" };', 'L"qwenplay.exe", L"nemoplay.exe" };      /* the last one is Mjolnir */'),
        ("static int look(void)  ", line[0] + "static u32 client_dll(void);\nstatic int look(void)  "),
        ("  carplay_link = refused ? LINK_CLOSED : phone ? LINK_PHONE : LINK_READY;\n  return 1;\n", "  carplay_link = refused ? LINK_CLOSED : phone ? LINK_PHONE : LINK_READY;\n  if (resize_due()) {\n    const resize_car c = { dipo, client_dll(), peek, poke, wanted && full && is.session > DIPO_ALONE, is.owner == OWNER_FORCED || graph30_covered() };\n    resize_look(&c);\n  }\n  if (is.session <= DIPO_WAITS || between) resize_both = 0;\n  return 1;\n"),
        # an iPhone that knows both sizes may begin a new stream for the small one
        ("  int to = alone ? next : !stream_is.width ? has", "  int to = alone ? next : resize_both ? 1 : !stream_is.width ? has"),
        ("  h264_sps s;\n  for (u32 i = 0; i < sizeof b; i++) b[i] = ring", "  h264_sps s;\n  if (resize_both) return 1;\n  for (u32 i = 0; i < sizeof b; i++) b[i] = ring"),
        ("decoded_at != since && !is.stream && is.owner == OWNER_PHONE ? \"the stream has ended", "decoded_at != since && !is.stream && is.owner == OWNER_PHONE && !resize_patient() ? \"the stream has ended"),
        ("static void crop_for_full(const h264_sps *s,", "static int size_anew;                                  /* a picture of another size has begun in the middle of the running one: resize.c. worker() then waits for it as for a first one */\nstatic void crop_for_full(const h264_sps *s,"),
        ("      stream_is = s;\n", "      stream_is = s; size_anew = resize_both && carplay_w;\n"),
        ("    if (video_opening && now - asked_at < OPENING_MOST_MS)", "    if (size_anew) { size_anew = 0; since = decoded_at = asked_at = now; decoded = video_pictures; given = count.pictures; }\n    if (video_opening && now - asked_at < OPENING_MOST_MS)"),
        ("(u32)carplay_w, (u32)carplay_h };\n", "(u32)carplay_w, resize_top(carplay_w, carplay_h) ? FULL_H : (u32)carplay_h };\n"),
        ("carplay_y = FULL_Y + (FULL_H - crop_h) / 2;", "carplay_y = FULL_Y + (resize_top(crop_w, crop_h) ? 0 : (FULL_H - crop_h) / 2);"),
        ("(state || !ready ? 40u : 250u)", "(state || !ready || resize_quick() ? 40u : 250u)"),
        ("    if (ending) {                                      /* the unit's own CarPlay page comes next, perhaps: it needs the unit's size */\n", "    if (ending) {                                      /* the unit's own CarPlay page comes next, perhaps: it needs the unit's size */\n      if (ready) resize_end();\n"),
        ("      /* what is outside the picture is kept as", "      if (resize_covers((int)f->x - FULL_X, (int)f->y - FULL_Y)) swipe = 0;\n      /* what is outside the picture is kept as"),
        ("i < 550 && ending != 2;", "i < 550 + 150 && ending != 2;"), ("/* DiPO.exe can take five seconds, twice.", "/* DiPO.exe can take five seconds, twice, and resize_end() three."),
        ('        LOGE("[car] DiPO.exe has ended");\n', '        LOGE("[car] DiPO.exe has ended");\n        resize_gone();\n'))

    sub("view/video.c", ("graph30_open(w, h, now.x, now.cw, FULL_W, FULL_H)", "graph30_open(w, h, now.x, now.cw, FULL_W, resize_top(now.cw, now.ch) ? now.ch : FULL_H)"))

    # the tests
    sub("tests/test_unit.py",
        ("if len(sys.argv) < 2 or sys.argv[1] not in STORIES:\n", 'RESIZE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resize_stories.py")      # the stories of the resize test, with the car\'s own library\nDIM = os.path.join(os.path.dirname(RESIZE), "dim_stories.py")                                   # and of the look at the driver display\nSTORIES += [s + "@3.0" for at, name in ((RESIZE, "resize"), (DIM, "dim")) for s in re.findall(r"^def (%s\\w*)\\(\\):" % name, open(at).read(), re.M)]\nif len(sys.argv) < 2 or sys.argv[1] not in STORIES:\n'),
        ('"earlytap", ', ""), ('"earlyend", ', ""), ('"earlystays", ', ""),      # there Mjolnir takes the iPhone over as soon as it opens. Stormbreaker does not: dimearly
        ("def on_call(_uc, at, _size, _):\n    global updates, last_error\n    n = names[(at - STUBS) // 4]\n", "more, expected_errors = {}, set()                      # further stand-ins, by the name of the function, and the stories with errors in the log: resize_stories.py\n\n\ndef on_call(_uc, at, _size, _):\n    global updates, last_error\n    n = names[(at - STUBS) // 4]\n    if n in more:\n        r = more[n]()\n        if r is not None: uc.reg_write(R[0], int(r) & 0xFFFFFFFF); return                  # None: not for this one\n"),
        ('\nprint("----", STORY)\nglobals()[STORY]()\n', '\nif STORY.startswith("resize") or STORY == "dimresize": exec(compile(open(RESIZE).read(), RESIZE, "exec"))\nif STORY.startswith("dim"): exec(compile(open(DIM).read(), DIM, "exec"))\nprint("----", STORY)\nglobals()[STORY]()\n'),
        ('check("no errors in the log but those expected", STORY in (', 'check("no errors in the log but those expected", STORY in expected_errors or STORY in ('))
    with open(os.path.join(root, "NOTICE.txt")) as f: s = f.read()
    with open(os.path.join(root, "NOTICE.txt"), "w") as f: f.write(s.replace("Nemoplay, which goes on from Nemoview |", "Stormbreaker, which goes on from Mjolnir (Nemoplay) and Nemoview |") + NOTICE)


def main():
    if len(sys.argv) != 3 or not os.path.exists(os.path.join(sys.argv[1], "app.conf")) or os.path.exists(sys.argv[2]): sys.exit(__doc__)
    shutil.copytree(sys.argv[1], sys.argv[2], ignore=NOT_SOURCE)
    fit(sys.argv[2])
    for name in OWN:
        a, b = os.path.join(HERE, name), os.path.join(sys.argv[2], name)
        os.makedirs(os.path.dirname(b), exist_ok=True)
        if os.path.isdir(a): shutil.copytree(a, b, ignore=NOT_SOURCE)
        else: shutil.copy2(a, b)
    print("Stormbreaker is in", sys.argv[2])


if __name__ == "__main__": main()
