#!/usr/bin/env python3
"""Nemoview - builds the car app.

  python build.py            build/pkg: the app folder as it sits on the unit
  python build.py usb <XX>   the same, then build/usb: the VBF for a USB stick. XX: two capital letters,
                             higher than any that were installed before

Needs `pip install ziglang pillow`."""
import glob
import math
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "ihu"))
import manifest  # noqa: E402
import toolchain  # noqa: E402

SDK = os.path.join(HERE, "ihu", "openihu")
OUT = os.path.join(HERE, "build")
PKG = os.path.join(OUT, "pkg")
CONF = manifest.read_conf(os.path.join(HERE, "app.conf"))
VECTOR = "-mfpu=neon"                      # the processor's vector unit: only for the files that decode and draw the iPhone's map
PAGE_AXE = 320                             # how large qml/main.qml shows it


def compile_all(cc, flags, sources, objdir):
    """compiles all of them, several at a time; returns the objects"""
    def one(src):
        obj = os.path.join(objdir, os.path.splitext(os.path.basename(src))[0] + ".o")
        r = subprocess.run(cc + flags + ["-c", "-o", obj, src], capture_output=True, text=True)
        return obj, r.returncode, r.stderr.strip()
    with ThreadPoolExecutor(os.cpu_count() or 4) as pool:
        done = list(pool.map(one, sources))
    for _, _, said in done:
        if said: print(said)
    if any(bad for _, bad, _ in done):
        sys.exit("FAILED")
    return [obj for obj, _, _ in done]


def decoder(tc, flags):
    """FFmpeg's H.264 decoder (third_party/ffmpeg, unchanged) for the iPhone's map, and h264/, which stands in for the rest of FFmpeg. Both as in Sensus-CarPlay-Core"""
    soft, ff, objdir = os.path.join(HERE, "h264"), os.path.join(HERE, "third_party", "ffmpeg"), os.path.join(OUT, "h264")
    sources = [f for f in sorted(glob.glob(ff + "/lib*/*.c") + glob.glob(ff + "/lib*/arm/*.[cS]")) if not f.endswith(("_template.c", "/neon.S", "/asm.S"))]
    shutil.rmtree(objdir, ignore_errors=True)
    os.makedirs(objdir)
    return compile_all(tc.cc, ["-I" + soft, "-I" + os.path.join(soft, "libc"), "-I" + ff] + [f for f in flags if not f.startswith("-W")]
                       + "-w -std=c11 -fno-math-errno -ffunction-sections -fdata-sections -DHAVE_AV_CONFIG_H".split() + [VECTOR], sources + [os.path.join(soft, "decoder.c"), os.path.join(soft, "back.S")], objdir)


def program():
    """the app's one program"""
    tc = toolchain.Ihu(SDK, OUT)
    view, objdir = os.path.join(HERE, "view"), os.path.join(OUT, "view")
    tc.imports("coredll", [os.path.join(SDK, "spec", "coredll.spec"), os.path.join(view, "coredll_more.spec")])
    tc.cxx_imports("qt", os.path.join(view, "qt.imports"))
    flags = tc.cflags + ["-Wall", "-Wextra", "-Wframe-larger-than=3900", "-I" + os.path.join(HERE, "ihu", "libc"), "-I" + os.path.join(HERE, "resize"), "-ffile-prefix-map=%s=." % HERE, '-DAPP_VERSION="%s"' % CONF["VersionName"]]
    shutil.rmtree(objdir, ignore_errors=True)
    os.makedirs(objdir)
    sources = sorted(glob.glob(view + "/*.c") + glob.glob(os.path.join(HERE, "resize", "*.c")))      # resize/: what the resize test puts into DiPO.exe, and what puts it there. tests/desk tests these two with the car's own library
    if os.environ.get("NEMFAKEGRAPH"):      # emulator stories replace the real COM/video-plane graph with a recording stand-in
        sources = [s for s in sources if not s.endswith("graph30.c")] + [os.path.join(HERE, "tests", "fake_graph30.c")]
        flags = flags + ["-DEMULATED"]
    colours = os.path.join(view, "convert.c")
    c = compile_all(tc.cc, flags, [s for s in sources if s != colours], objdir) + compile_all(tc.cc, flags + [VECTOR], [colours], objdir) + decoder(tc, flags)
    cxx = compile_all(tc.cxx, flags + tc.cxxflags, sorted(glob.glob(view + "/*.cpp")), objdir)
    return tc.link(CONF["ViewProcess"], c + cxx, ["coredll", "qt"])


def rounded(corners, steps=14):
    """the closed outline through the corners (x, y, radius)"""
    out = []
    for i, (x, y, r) in enumerate(corners):
        ways = []
        for a, b, _ in (corners[i - 1], corners[(i + 1) % len(corners)]):
            far = math.hypot(a - x, b - y)
            ways.append(((a - x) / far, (b - y) / far, far))
        (ax, ay, af), (bx, by, bf) = ways
        cut = min(r / math.tan(math.acos(ax * bx + ay * by) / 2), af * 0.49, bf * 0.49)
        for t in (k / steps for k in range(steps + 1)):
            u, v = (1 - t) ** 2 * cut, t * t * cut
            out.append((x + ax * u + bx * v, y + ay * u + by * v))
    return out


def curve(*points, steps=24):
    """a smooth line through the points (Catmull-Rom)"""
    p, out = [points[0], *points, points[-1]], []
    for i in range(1, len(p) - 2):
        for n in range(steps):
            t = n / steps
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t * t + (3 * b - a - 3 * c + e) * t ** 3) for a, b, c, e in zip(p[i - 1], p[i], p[i + 1], p[i + 2])))
    return out + [points[-1]]


AXE, FINE = 128, 8                         # what the axe is drawn in, and how many times larger
STEEL, WOOD = ("#7fb2ff", "#ffffff"), ("#ff9a3c", "#ffe2bd")      # the glow, and the line in it


def axe():
    """Stormbreaker as a line of light, lying as Thor's hammer does in a headlamp, on nothing: an axe above, a hammer below, and a handle of wood"""
    k, thick, neck, back = FINE, 4.4, 73, 94             # neck, back: where the handle meets the head, and the head's other side
    blade = curve((55, 38), (65, 27), (82, 21.5), (100, 24), (113, 33))                           # the cutting edge
    head = (curve((neck, 74), (neck, 60), (68, 48), (55, 38)) + blade + curve((113, 33), (101, 46), (back, 59), (back, 74))
            + rounded([(back, 74, 0), (back, 82, 3), (102, 86, 3), (102, 105, 5), (65, 105, 5), (65, 86, 3), (neck, 82, 3), (neck, 74, 0)], 10) + [(neck, 74)])
    top, under = curve((14, 78), (30, 69), (50, 64), (neck, 63)), curve((18, 88.5), (33, 80), (51, 75), (neck, 74))
    pic = Image.new("RGBA", (AXE * k, AXE * k), (127, 178, 255, 0))
    for lines, (glow, colour) in (((top, under, [top[0], under[0]]), WOOD), ((head, curve((66, 46), (83, 41), (102, 44.5))), STEEL)):
        light = Image.new("L", pic.size)
        d, r = ImageDraw.Draw(light), thick * k / 2
        for line in lines:
            p = [(x * k, y * k) for x, y in line]
            d.line(p, fill=255, width=round(thick * k))
            for x, y in p: d.ellipse([x - r, y - r, x + r, y + r], fill=255)      # no gaps where the line bends
        for paint, mask in [(glow, light.filter(ImageFilter.GaussianBlur(far * k)).point(lambda v, m=much: int(v * m))) for far, much in ((7, 0.85), (7 / 3, 0.6))] + [(colour, light)]:
            one = Image.new("RGBA", pic.size, paint)
            one.putalpha(mask)
            pic = Image.alpha_composite(pic, one)
    return pic


DRIVER_W, DRIVER_H = 640, 480                            # the picture between the gauges: DIM_W and DIM_H in view/dim.c
FRAMES = ((0, "#ffffff"), (30, "#ffd400"), (60, "#28c76f"), (90, "#3d8bff"))      # how far each is from the edge: a photo then shows how much of the picture can be seen


def driver_picture():
    """the test picture for the driver display, as it lies in memory: the axe, the name and the frames; four bytes a dot, blue first"""
    small, letters, frame, axe_top, name_at = 230, 44, 4, 100, 352
    pic = Image.new("RGBA", (DRIVER_W, DRIVER_H), "#06101f")
    d = ImageDraw.Draw(pic)
    for inset, colour in FRAMES: d.rectangle([inset, inset, DRIVER_W - 1 - inset, DRIVER_H - 1 - inset], outline=colour, width=frame)
    pic.alpha_composite(axe().resize((small, small), Image.LANCZOS), ((DRIVER_W - small) // 2, axe_top))
    d.text((DRIVER_W // 2, name_at), "STORMBREAKER", fill="#ffffff", font=ImageFont.load_default(letters), anchor="mm")
    r, g, b, _ = pic.split()
    return Image.merge("RGBA", (b, g, r, Image.new("L", pic.size, 255)))


def icon(side, share):
    """the app: the axe on glossy black. share: how much of the canvas it takes"""
    pic = axe()
    edge = Image.new("L", pic.size)
    ImageDraw.Draw(edge).rounded_rectangle([0, 0, pic.width - 1, pic.height - 1], 30 * FINE, fill=255)
    black = Image.composite(Image.new("RGB", pic.size, "#0b0c0f"), Image.new("RGB", pic.size, "#3a3e47"), Image.linear_gradient("L").resize(pic.size)).convert("RGBA")
    pic = Image.alpha_composite(black, pic)
    pic.putalpha(edge)
    inner = round(side * share)
    canvas = Image.new("RGBA", (side, side))
    canvas.paste(pic.resize((inner, inner), Image.LANCZOS), ((side - inner) // 2,) * 2)
    return canvas


CARPLAY_ICON = (120, 180, 256)                           # the sizes that view/resize.c names


def carplay_icon(side):
    """the way back, among the icons of CarPlay: the iPhone rounds the corners itself, so the black goes to the edge"""
    pic = axe()
    black = Image.composite(Image.new("RGB", pic.size, "#0b0c0f"), Image.new("RGB", pic.size, "#3a3e47"), Image.linear_gradient("L").resize(pic.size)).convert("RGBA")
    inner = round(side * 0.84)
    canvas = black.resize((side, side), Image.LANCZOS)
    canvas.alpha_composite(pic.resize((inner, inner), Image.LANCZOS), ((side - inner) // 2,) * 2)
    return canvas.convert("RGB").quantize(256, kmeans=2) # the iPhone gets all three in one answer, so they are to be small


def package():
    exe = program()
    shutil.rmtree(PKG, ignore_errors=True)
    shutil.copytree(os.path.join(HERE, "qml"), os.path.join(PKG, "qml"))
    for name, side, share in (("app_pane", 84, 0.68), ("icon", 84, 0.68), ("mini", 80, 0.8), ("tile_icon", 176, 0.8)):
        icon(side, share).save(os.path.join(PKG, name + ".png"))
    for side in CARPLAY_ICON: carplay_icon(side).save(os.path.join(PKG, "carplay-%d.png" % side), optimize=True)
    axe().resize((PAGE_AXE, PAGE_AXE), Image.LANCZOS).save(os.path.join(PKG, "qml", "axe.png"))
    with open(os.path.join(PKG, "driver.bin"), "wb") as f: f.write(driver_picture().tobytes())
    for name in ("chip-main.bin", "chip-map.bin", "chip-both.bin"): shutil.copy(os.path.join(HERE, "tests", "data", name), PKG)      # the clips of the test with the unit's own decoder: tests/data/make_chip.py
    shutil.copy(exe, PKG)
    os.makedirs(os.path.join(PKG, "licenses"))
    shutil.copy(os.path.join(HERE, "LICENSE"), os.path.join(PKG, "licenses", "GPL-2.0.txt"))
    shutil.copy(os.path.join(HERE, "ihu", "openihu", "LICENSE"), os.path.join(PKG, "licenses", "openihu.txt"))
    shutil.copy(os.path.join(HERE, "NOTICE.txt"), os.path.join(PKG, "licenses"))
    shutil.copy(os.path.join(HERE, "licenses", "DMSans-OFL.txt"), os.path.join(PKG, "licenses"))
    shutil.copy(os.path.join(HERE, "third_party", "ffmpeg", "COPYING.LGPLv2.1"), os.path.join(PKG, "licenses", "FFmpeg-LGPL-2.1.txt"))
    for name in ("AndroidAuto-GPL-3.0.txt", "AndroidAuto-THIRD-PARTY.md"):
        shutil.copy(os.path.join(HERE, "licenses", name), os.path.join(PKG, "licenses", name))
    manifest.write_manifest(CONF, os.path.join(PKG, "ManifestFile.ini"))
    print("package folder %s (%d kB)" % (PKG, sum(os.path.getsize(f) for f in glob.glob(PKG + "/**/*.*", recursive=True)) // 1024))


def usb(letters):
    """build/usb: the one file for a USB stick, with the app and its icons"""
    out = os.path.join(OUT, "usb")
    shutil.rmtree(out, ignore_errors=True)
    subprocess.check_call([sys.executable, os.path.join(HERE, "ihu", "vbf.py"), "pack", PKG, out, "--sw-version", letters, "--app-version", CONF["VersionName"]])


if __name__ == "__main__":
    if len(sys.argv) not in (1, 3) or sys.argv[1:2] not in ([], ["usb"]) or (sys.argv[1:] and not re.fullmatch("[A-Z]{2}", sys.argv[2])):
        sys.exit(__doc__)
    package()
    if sys.argv[1:]: usb(sys.argv[2])
