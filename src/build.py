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
    flags = tc.cflags + ["-Wall", "-Wextra", "-Wframe-larger-than=3900", "-I" + os.path.join(HERE, "ihu", "libc"), "-I" + os.path.join(HERE, "resize"), "-ffile-prefix-map=%s=." % HERE, '-DAPP_VERSION="%s"' % CONF["VersionName"]] + (["-DSTABLE"] if CONF.get("Stable") == "1" else [])
    shutil.rmtree(objdir, ignore_errors=True)
    os.makedirs(objdir)
    sources = sorted(glob.glob(view + "/*.c") + glob.glob(os.path.join(HERE, "resize", "*.c")))      # resize/: what the resize test puts into DiPO.exe, and what puts it there. tests/desk tests these two with the car's own library
    if os.environ.get("NEMFAKEGRAPH"):      # emulator stories replace the real COM/video-plane graph with a recording stand-in
        sources = [s for s in sources if not s.endswith("graph30.c")] + [os.path.join(HERE, "tests", "fake_graph30.c")]
        flags = flags + ["-DEMULATED"]
    colours = os.path.join(view, "convert.c")
    c = compile_all(tc.cc, flags, [s for s in sources if s != colours], objdir) + compile_all(tc.cc, flags + [VECTOR], [colours], objdir) + decoder(tc, flags)
    cxx = compile_all(tc.cxx, flags + tc.cxxflags, sorted(glob.glob(view + "/*.cpp")), objdir)
    exe = tc.link(CONF["ViewProcess"], c + cxx, ["coredll", "qt"])
    # what the unit starts by itself, once "Open with the car" is on: start/, and the switch's own file
    sdir = os.path.join(OUT, "start"); shutil.rmtree(sdir, ignore_errors=True); os.makedirs(sdir)
    tc.cxx_imports("qtcore", os.path.join(HERE, "start", "qtcore.imports"))
    small = [f for f in flags if f != "-DEMULATED"] + ["-DNORDLYS_START"]
    objs = compile_all(tc.cc, small, [os.path.join(HERE, "start", n) for n in ("service.c", "open.c", "camera.c")] + [os.path.join(view, n) for n in ("boot.c", "util.c")], sdir) + compile_all(tc.cxx, small + tc.cxxflags, [os.path.join(HERE, "start", "main.cpp")], sdir)
    return exe, tc.link("NordlysStart.exe", objs, ["coredll", "qtcore"])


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


AXE, FINE = 96, 10                         # what the sign is drawn in, and how many times larger
SKY = ("#1d2547", "#0c1022")               # the night behind it, above and below
LIGHTS = (((22, 80), (36, 46), (50, 64), (64, 82), (78, 44), "#8f87f0", 7), ((20, 66), (32, 26), (46, 48), (60, 70), (76, 24), "#5fe0b5", 9))      # two ribbons, each of two bends: its points, its colour, and how thick


def axe():
    """Nordlys, the northern lights: two ribbons of light and a star, on nothing"""
    k = FINE
    pic = Image.new("RGBA", (AXE * k, AXE * k), (95, 224, 181, 0))
    for a, b, c, d, e, colour, thick in LIGHTS:
        bend = lambda p, q, r: [tuple((1 - t) ** 2 * u + 2 * t * (1 - t) * v + t * t * w for u, v, w in zip(p, q, r)) for t in (n / 200 for n in range(201))]
        line, r = [(x * k, y * k) for x, y in bend(a, b, c) + bend(c, d, e)], thick * k / 2
        light = Image.new("L", pic.size)
        paint = ImageDraw.Draw(light)
        for x, y in line: paint.ellipse([x - r, y - r, x + r, y + r], fill=255)
        for mask in (light.filter(ImageFilter.GaussianBlur(4 * k)).point(lambda v: int(v * 0.55)), light):
            one = Image.new("RGBA", pic.size, colour)
            one.putalpha(mask)
            pic = Image.alpha_composite(pic, one)
    star = Image.new("RGBA", pic.size, (255, 255, 255, 0))
    ImageDraw.Draw(star).ellipse([22 * k, 20 * k, 30 * k, 28 * k], fill="#ffffff")
    return Image.alpha_composite(pic, star)


DRIVER_W, DRIVER_H = 640, 480                            # the picture between the gauges: DIM_W and DIM_H in view/dim.c
FRAMES = ((0, "#ffffff"), (30, "#ffd400"), (60, "#28c76f"), (90, "#3d8bff"))      # how far each is from the edge: a photo then shows how much of the picture can be seen


def driver_picture():
    """the test picture for the driver display, as it lies in memory: the axe, the name and the frames; four bytes a dot, blue first"""
    small, letters, frame, axe_top, name_at = 230, 44, 4, 100, 352
    pic = Image.new("RGBA", (DRIVER_W, DRIVER_H), "#06101f")
    d = ImageDraw.Draw(pic)
    for inset, colour in FRAMES: d.rectangle([inset, inset, DRIVER_W - 1 - inset, DRIVER_H - 1 - inset], outline=colour, width=frame)
    pic.alpha_composite(axe().resize((small, small), Image.LANCZOS), ((DRIVER_W - small) // 2, axe_top))
    d.text((DRIVER_W // 2, name_at), "NORDLYS", fill="#ffffff", font=ImageFont.load_default(letters), anchor="mm")
    r, g, b, _ = pic.split()
    return Image.merge("RGBA", (b, g, r, Image.new("L", pic.size, 255)))


def night(size):
    return Image.composite(Image.new("RGB", size, SKY[1]), Image.new("RGB", size, SKY[0]), Image.linear_gradient("L").resize(size)).convert("RGBA")


def icon(side, share):
    """the app: the lights in the night. share: how much of the canvas it takes"""
    pic = axe()
    edge = Image.new("L", pic.size)
    ImageDraw.Draw(edge).rounded_rectangle([0, 0, pic.width - 1, pic.height - 1], 22 * FINE, fill=255)
    black = night(pic.size)
    pic = Image.alpha_composite(black, pic)
    pic.putalpha(edge)
    inner = round(side * share)
    canvas = Image.new("RGBA", (side, side))
    canvas.paste(pic.resize((inner, inner), Image.LANCZOS), ((side - inner) // 2,) * 2)
    return canvas


CARPLAY_ICON = (120, 180, 256)                           # the sizes that view/resize.c names


def carplay_icon(side):
    """the way back, among the icons of CarPlay: the iPhone rounds the corners itself, so the night goes to the edge"""
    pic = axe()
    black = night(pic.size)
    inner = side
    canvas = black.resize((side, side), Image.LANCZOS)
    canvas.alpha_composite(pic.resize((inner, inner), Image.LANCZOS), ((side - inner) // 2,) * 2)
    return canvas.convert("RGB").quantize(256, kmeans=2) # the iPhone gets all three in one answer, so they are to be small


def night_sky(w=374, h=512, light=False):
    """behind the page, shown twice as large: the night, some stars, and the northern lights as two curtains. Dark enough for white words"""
    top, low = ((206, 218, 242), (240, 244, 252)) if light else ((14, 20, 44), (8, 10, 22))
    pic = Image.new("RGB", (w, h))
    dots = pic.load()
    curtains = ((95, 224, 181), 0.52, 236, 34, 0.0, 150), ((143, 135, 240), 0.46, 288, 40, 1.9, 130)      # colour, how bright, where its lower edge is, how much that swings, how far along, how high the rays go
    rays = []
    for colour, bright, at, swing, along, high in curtains:
        rays.append([(at + swing * math.sin(x / w * 5.2 + along) + 10 * math.sin(x / w * 13 + along), bright * (0.62 + 0.24 * math.sin(x * 0.21 + 3 * along) * math.sin(x * 0.047 + along) + 0.14 * math.sin(x * 0.53)), high * (0.8 + 0.2 * math.sin(x * 0.09 + along))) for x in range(w)])
    for y in range(h):
        base = [a + (b - a) * y / h for a, b in zip(top, low)]
        for x in range(w):
            rgb = base[:]
            for (colour, *_), ray in zip(curtains, rays):
                edge, bright, high = ray[x]
                up = edge - y
                light = bright * (math.exp(-up / high * 2.2) if up >= 0 else math.exp(up / 9))
                rgb = [v + (c - v) * light for v, c in zip(rgb, colour)]
            grain = ((x * 7 + y * 13 + x * y) % 5 - 2) * 0.4      # no steps in the dark
            dots[x, y] = tuple(max(0, min(255, int(v + grain + 0.5))) for v in rgb)
    paint = ImageDraw.Draw(pic)
    for n in range(0 if light else 46):
        x, y, shine = (n * 97 + 31) % w, (n * n * 11 + n * 53) % 170, 90 + n * 37 % 120
        paint.point((x, y), fill=(shine, shine, min(255, shine + 25)))
    return pic


GLOWS = ((95, 224, 181), (143, 135, 240)), ((123, 226, 122), (95, 208, 170)), ((169, 155, 245), (214, 160, 240)), ((111, 205, 242), (140, 170, 250)), ((255, 180, 84), (255, 128, 116)), ((255, 143, 163), (214, 140, 220)), ((232, 211, 106), (240, 170, 90)), ((220, 228, 242), (160, 178, 214))      # as accents in qml/Theme.js
def glow(which=0, w=240, h=120, round_=24):
    """the button to press next: from the one colour of the lights to the other"""
    k, (a, b) = 4, GLOWS[which]
    row = Image.new("RGB", (w, 1))
    for x in range(w): row.putpixel((x, 0), tuple(int(p + (q - p) * x / (w - 1)) for p, q in zip(a, b)))
    pic, edge = row.resize((w, h)).convert("RGBA"), Image.new("L", (w * k, h * k))
    ImageDraw.Draw(edge).rounded_rectangle([0, 0, w * k - 1, h * k - 1], round_ * k, fill=255)
    pic.putalpha(edge.resize((w, h), Image.LANCZOS))
    return pic


SIGNS = "map", "song", "size", "night", "fill"
def sign(which, ink):
    """on a tile of the main page, qml/Tile.qml"""
    k = 40; pic = Image.new("L", (24 * k, 24 * k)); d = ImageDraw.Draw(pic); w = int(2.2 * k)
    box = lambda *v: [int(x * k) for x in v]
    if which == "map":
        d.ellipse(box(5, 2, 19, 16), fill=255); d.polygon(box(5.9, 12.4, 18.1, 12.4, 12, 22.4), fill=255); d.ellipse(box(9.2, 6.2, 14.8, 11.8), fill=0)
    elif which == "song":
        d.ellipse(box(2.5, 15.5, 9.5, 21), fill=255); d.ellipse(box(13, 13, 20, 18.5), fill=255)
        d.rectangle(box(7.6, 5, 9.5, 18), fill=255); d.rectangle(box(18.1, 3, 20, 16), fill=255); d.polygon(box(7.6, 5, 20, 2.4, 20, 6.6, 7.6, 9.2), fill=255)
    elif which == "size":
        for x, y, a, b in ((21, 3, -1, 1), (3, 21, 1, -1)):
            d.line(box(x, y, x + 7.5 * a, y + 7.5 * b), fill=255, width=w); d.line(box(x + a * -0.1, y, x + 7 * a, y), fill=255, width=w); d.line(box(x, y + b * -0.1, x, y + 7 * b), fill=255, width=w)
            d.ellipse(box(x - 1.1, y - 1.1, x + 1.1, y + 1.1), fill=255)
    elif which == "night":
        d.ellipse(box(3, 3, 21, 21), fill=255); d.ellipse(box(5.2, 5.2, 18.8, 18.8), fill=0); d.pieslice(box(5, 5, 19, 19), -90, 90, fill=255)
    else:
        d.rounded_rectangle(box(4, 2, 20, 22), 3 * k, fill=255); d.rounded_rectangle(box(6.2, 4.2, 17.8, 19.8), 1.2 * k, fill=0); d.rectangle(box(6, 13, 18, 20), fill=255)
    out = Image.new("RGBA", (60, 60), ink); out.putalpha(pic.resize((60, 60), Image.LANCZOS))
    return out


def package():
    exe, starter = program()
    shutil.rmtree(PKG, ignore_errors=True)
    shutil.copytree(os.path.join(HERE, "qml"), os.path.join(PKG, "qml"))
    for name, side, share in (("app_pane", 84, 0.68), ("icon", 84, 0.68), ("mini", 80, 0.8), ("tile_icon", 176, 0.8)):
        icon(side, share).save(os.path.join(PKG, name + ".png"))
    for side in CARPLAY_ICON: carplay_icon(side).save(os.path.join(PKG, "carplay-%d.png" % side), optimize=True)
    axe().resize((PAGE_AXE, PAGE_AXE), Image.LANCZOS).save(os.path.join(PKG, "qml", "axe.png"))
    night_sky().save(os.path.join(PKG, "qml", "night.png"), optimize=True)
    night_sky(light=True).save(os.path.join(PKG, "qml", "day.png"), optimize=True)
    for i in range(len(GLOWS)): glow(i).save(os.path.join(PKG, "qml", "glow%d.png" % i), optimize=True)
    for name in ("letters.bin", "letters1.bin", "letters2.bin"): shutil.copy(os.path.join(HERE, "view", name), PKG)      # the driver display's: tests/make_letters.py
    for which in SIGNS:
        for name, ink in (("dark", "#0b0f1e"), ("light", "#ffffff")): sign(which, ink).save(os.path.join(PKG, "qml", "sign-%s-%s.png" % (which, name)), optimize=True)
    if os.environ.get("NEMFAKEGRAPH"):      # 1.4 MB for tests that are not on the page any more: only the emulator needs them
      with open(os.path.join(PKG, "driver.bin"), "wb") as f: f.write(driver_picture().tobytes())
      for name in ("chip-main.bin", "chip-map.bin", "chip-both.bin"): shutil.copy(os.path.join(HERE, "tests", "data", name), PKG)      # the clips of the test with the unit's own decoder: tests/data/make_chip.py
    shutil.copy(exe, PKG)
    shutil.copy(starter, PKG)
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
