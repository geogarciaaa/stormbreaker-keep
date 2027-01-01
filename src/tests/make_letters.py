"""make_letters.py - how view/letters.bin was made from DM Sans (SIL Open Font License 1.1, licenses/DMSans-OFL.txt): python tests/make_letters.py DMSans[opsz,wght].ttf view/letters.bin. Needs Pillow.
The two smaller ones, for the card: the same with view/letters1.bin 20 28 and view/letters2.bin 16 24 behind it: how large, and how high. The row they stand on is at three quarters of that.
"NL01", how many, how high; for each its code, its width, how far right it begins, how far on the next one is, and where its dots begin; then the dots, a byte each, column by column the same in all rows."""
import struct, sys
from PIL import Image, ImageDraw, ImageFont
src, out = sys.argv[1:3]
SIZE, HIGH = (int(v) for v in sys.argv[3:5]) if len(sys.argv) > 4 else (24, 32)
BASE = HIGH * 3 // 4
f = ImageFont.truetype(src, SIZE)
f.set_variation_by_axes([650 if a["maximum"] > 500 else 24 for a in f.get_variation_axes()])      # heavy: it is read in passing
codes = list(range(0x20, 0x7F)) + list(range(0xA1, 0x180)) + [0x218, 0x219, 0x21A, 0x21B, 0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E, 0x2022, 0x2026, 0x20AC, 0x2122]
table, dots = [], b""
for c in codes:
    ch = chr(c)
    if c != 0x20 and bytes(f.getmask(ch)) == bytes(f.getmask("\U0010FFFF")): continue
    pic = Image.new("L", (64, HIGH)); ImageDraw.Draw(pic).text((16, BASE), ch, 255, font=f, anchor="ls")
    box = pic.getbbox() or (16, 0, 16, 0); l, r = box[0], box[2]; one = pic.crop((l, 0, r, HIGH))
    table.append(struct.pack("<HBbBBxxI", c, r - l, l - 16, round(f.getlength(ch)), 0, len(dots))); dots += one.tobytes()
open(out, "wb").write(b"NL01" + struct.pack("<HH", len(table), HIGH) + b"".join(table) + dots)
print(len(table), "letters,", len(dots), "dots")
