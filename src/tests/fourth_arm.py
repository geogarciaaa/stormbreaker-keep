"""fourth_arm.py - fill_fourth() (view/convert.c) as it is in Nordlys.exe, ARM code and all, on a made-up processor: the fourth byte of each dot is 255 after it, the colours stay, and nothing before or behind is touched"""
import os, random, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
exe = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "Nordlys.exe"), "rb").read()
four = struct.pack("<8H", 0xEF20, 0x0170, 0xEF22, 0x2170, 0xEF24, 0x4170, 0xEF26, 0x6170)      # its four "vorr", which are nowhere else
assert exe.count(four) == 1
at = exe.index(four); code = exe[at - 8:at + 24]; h = struct.unpack("<16H", code)      # from its "vmov" to its "bne". The compiler puts it where it likes, with registers of its own choice, so they are read from the code
assert h[0] >> 4 == 0xFFC and h[1] == 0x065F and h[2] >> 4 == 0xEC9 and h[3] == 0x0B10 and h[12] >> 4 == 0xECA and h[13] == 0x0B10 and h[2] & 15 == h[12] & 15 and h[14] >> 6 == 0x79 and h[14] & 7 == h[14] >> 3 & 7 and h[15] == 0xD1F1, code.hex()
REG = [globals()["UC_ARM_REG_R%d" % k] for k in range(13)]; TO, COUNT = REG[h[2] & 15], REG[h[14] & 7]; END = len(code)
CODE, DOTS, N = 0x10000, 0x200000, 640 * 384
u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
for a, size in ((CODE, 0x1000), (DOTS, 0x200000)): u.mem_map(a, size)
u.reg_write(UC_ARM_REG_C1_C0_2, u.reg_read(UC_ARM_REG_C1_C0_2) | 0xF << 20); u.reg_write(UC_ARM_REG_FPEXC, 0x40000000)      # NEON is on
u.mem_write(CODE, code); bad = 0
def check(what, ok):
    global bad; bad += not ok; print("ok   " if ok else "FAIL ", what)
random.seed(4); was = random.randbytes(4 * (N + 128)); u.mem_write(DOTS, was)
def run(where, pieces): u.reg_write(TO, where); u.reg_write(COUNT, pieces); u.emu_start(CODE | 1, CODE + END); return u.reg_read(UC_ARM_REG_PC) & ~1 == CODE + END and u.reg_read(TO) == where + 64 * pieces
wants = bytearray(was)
for i in range(64, 64 + N): wants[4 * i + 3] = 255
check("a whole map: each fourth byte is 255, the colours and all around it stay", run(DOTS + 256, N // 16) and bytes(u.mem_read(DOTS, len(was))) == bytes(wants))
print("%d failed" % bad); sys.exit(bad != 0)
