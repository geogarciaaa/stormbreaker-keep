"""fourth_arm.py - fill_fourth() (view/convert.c) as it is in Nordlys.exe, ARM code and all, on a made-up processor: the fourth byte of each dot is 255 after it, the colours stay, and nothing before or behind is touched"""
import os, random, struct, sys
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
exe = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "Nordlys.exe"), "rb").read()
four = struct.pack("<8H", 0xEF20, 0x0170, 0xEF22, 0x2170, 0xEF24, 0x4170, 0xEF26, 0x6170)      # its four "vorr", which are nowhere else
assert exe.count(four) == 1
begin = exe.index(four) - 14; code = exe[begin:begin + 48]; assert code[:6] == bytes.fromhex("002908bf7047"), code.hex()      # cmp r1, #0; it eq; bx lr
CODE, DOTS, STOP, N = 0x10000, 0x200000, 0x7F000000, 640 * 384
u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
for a, size in ((CODE, 0x1000), (DOTS, 0x200000), (STOP, 0x1000)): u.mem_map(a, size)
u.reg_write(UC_ARM_REG_C1_C0_2, u.reg_read(UC_ARM_REG_C1_C0_2) | 0xF << 20); u.reg_write(UC_ARM_REG_FPEXC, 0x40000000)      # NEON is on
u.mem_write(CODE, code); bad = 0
def check(what, ok):
    global bad; bad += not ok; print("ok   " if ok else "FAIL ", what)
random.seed(4); was = random.randbytes(4 * (N + 128)); u.mem_write(DOTS, was)
def run(at, pieces): u.reg_write(UC_ARM_REG_R0, at); u.reg_write(UC_ARM_REG_R1, pieces); u.reg_write(UC_ARM_REG_LR, STOP); u.emu_start(CODE | 1, STOP); return u.reg_read(UC_ARM_REG_PC) == STOP
check("nothing to do: nothing is done", run(DOTS + 256, 0) and bytes(u.mem_read(DOTS, len(was))) == was)
wants = bytearray(was)
for i in range(64, 64 + N): wants[4 * i + 3] = 255
check("a whole map: each fourth byte is 255, the colours and all around it stay", run(DOTS + 256, N // 16) and bytes(u.mem_read(DOTS, len(was))) == bytes(wants))
print("%d failed" % bad); sys.exit(bad != 0)
