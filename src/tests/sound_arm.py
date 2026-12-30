"""sound_arm.py - the code of "Sound" as it is in Nordlys.exe, ARM code and all, on a made-up processor: copied to another place as the app does it, called as the car's library calls it, and compared with the PC's, sample by sample"""
import os, struct, subprocess, sys, tempfile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
exe = open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build", "Nordlys.exe"), "rb").read()
pe = struct.unpack_from("<I", exe, 60)[0]; n, o = struct.unpack_from("<H", exe, pe + 6)[0], struct.unpack_from("<H", exe, pe + 20)[0]; base = struct.unpack_from("<I", exe, pe + 52)[0]
sections = [struct.unpack_from("<4I", exe, pe + 24 + o + 40 * i + 8) for i in range(n)]
def at(va): return next(va - base - v + p for s, v, r, p in sections if v <= va - base < v + r)
i = exe.index(b"insound's parts\0") + 16; begin, end, out, fill = (x & ~1 for x in struct.unpack_from("<4I", exe, i)); code = exe[at(begin):at(begin) + end - begin]; assert not begin % 16 and 1000 < len(code) < 8000, (hex(begin), len(code))
with tempfile.TemporaryDirectory() as d:
    subprocess.check_call([os.path.join(ROOT, "build", "sound_test"), d], stdout=subprocess.DEVNULL); state, came, wants, after = (bytearray(open(os.path.join(d, x), "rb").read()) for x in ("state", "in", "out", "after"))
bad = 0
def check(what, ok, more=""):
    global bad; bad += not ok; print("ok   " if ok else "FAIL ", what, "" if ok else more)
LIB, HEAP, STACK, HERE_, STOP = 0x40000000, 0x50000000, 0x60000000, 0x70000000, 0x7F000000
u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
for a, size in ((LIB, 0x10000), (HEAP, 0x100000), (STACK, 0x10000), (HERE_, 0x20000), (STOP, 0x1000)): u.mem_map(a, size)
w32 = lambda a, *v: u.mem_write(a, struct.pack("<%dI" % len(v), *v)); r32 = lambda a: struct.unpack("<I", u.mem_read(a, 4))[0]
data = len(state) + 15 & ~15; HOOKS = 3 * 4
u.mem_write(HERE_, bytes(state)); u.mem_write(HERE_ + data, code)
for k, f in enumerate((out, fill)): w32(HERE_ + HOOKS + 16 * k, 0xE59FC000, 0xE59FF000, HERE_, HERE_ + data + (f - begin) + 1)
BUFFER, CLIENT, STREAM, WHAT = HEAP + 0x1000, HEAP + 0x40000, HEAP + 0x41000, HEAP + 0x42000
w32(LIB + 0x1420, 0xE1A0F00E); w32(LIB + 0x2000, 0xE3A00055, 0xE1A0F00E)      # the car's own two: mov pc, lr; and one that answers 55
w32(HERE_ + 8, LIB); w32(HERE_ + HOOKS + 32, LIB + 0x2000)
from unicorn import UC_HOOK_MEM_INVALID
def lost(m, kind, a, size, value, x):
    names = {**{"r%d" % k: globals()["UC_ARM_REG_R%d" % k] for k in range(13)}, "sp": UC_ARM_REG_SP, "lr": UC_ARM_REG_LR, "pc": UC_ARM_REG_PC, "cpsr": UC_ARM_REG_CPSR}
    print("LOST: kind %d at %x, %d bytes;" % (kind, a, size), " ".join("%s %x" % (k, m.reg_read(r)) for k, r in names.items()), "; in our code at %x" % (m.reg_read(UC_ARM_REG_PC) - HERE_ - data)); return False
u.hook_add(UC_HOOK_MEM_INVALID, lost)
calls = []; u.hook_add(UC_HOOK_CODE, lambda m, a, s, x: calls.append((a - LIB, [m.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)], [r32(m.reg_read(UC_ARM_REG_SP) + 4 * k) for k in range(2)], m.reg_read(UC_ARM_REG_SP) % 8)) if a in (LIB + 0x1420, LIB + 0x2000) else None, begin=LIB, end=LIB + 0x3000)
SAVED = [UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11]
def call(where, regs, stack, sp=STACK + 0x8000):
    u.reg_write(UC_ARM_REG_CPSR, 0x1F)                     # first: each mode has a stack of its own
    for r, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), regs): u.reg_write(r, v)
    for k, r in enumerate(SAVED): u.reg_write(r, 0x1111 * (k + 1))
    w32(sp, *stack); u.reg_write(UC_ARM_REG_SP, sp); u.reg_write(UC_ARM_REG_LR, STOP); u.emu_start(where, STOP, count=200000000)
    return u.reg_read(UC_ARM_REG_PC) == STOP and u.reg_read(UC_ARM_REG_SP) == sp and all(u.reg_read(r) == 0x1111 * (k + 1) for k, r in enumerate(SAVED))
heard = bytearray(); k = 0; places = [441, 7, 1024, 1, 480, 333, 2047]; whole = True
head = open(os.path.join(ROOT, "resize", "insound.h")).read(); one_set = 4 * (4 + 5 * 5 + 5 + 3); assert "s32 wide, room, room_by, low, high;" in head and "s32 even, even_from, even_up;" in head and "s32 on, bands, rate;" in head
old_fill = HOOKS + 32 + 4 + 2 * one_set + 4 + 9 * 4      # behind the two sets, `wanted` and the nine that the app reads
w32(HERE_ + old_fill, LIB + 0x1420)
while len(heard) < len(came):
    n = min(places[k % 7] * 4, len(came) - len(heard)); u.mem_write(BUFFER, bytes(came[len(heard):len(heard) + n])); calls.clear(); whole &= call(HERE_ + HOOKS + 16, (1, 2, 3, BUFFER), (n, 0x77), STACK + 0x8000 + 4 * (k % 2)); whole &= len(calls) == 1 and calls[0] == (0x1420, [1, 2, 3, BUFFER], [n, 0x77], 0); heard += u.mem_read(BUFFER, n); k += 1
check("the car's own function is called first, as the library does, and no register or stack is lost", whole, calls); check("30000 samples are those of the PC, bit by bit", heard == wants, next((i for i in range(len(wants)) if heard[i] != wants[i]), None))
now = u.mem_read(HERE_, len(state)); check("and so is all that it remembers", now[old_fill + 4:] == after[old_fill + 4:])
w32(WHAT, 2, 44100, 16, 0, 2); w32(CLIENT + 0x40, STREAM); w32(STREAM + 0x14, LIB + 0x1420); calls.clear(); ok = call(HERE_ + HOOKS, (CLIENT, 0x33, 0, 0), (WHAT,)); check("a sound gets ready: passed on, with the answer", ok and u.reg_read(UC_ARM_REG_R0) == 0x55 and calls[0][:2] == (0x2000, [CLIENT, 0x33, 0, 0]) and calls[0][2][0] == WHAT and calls[0][3] == 0 and r32(STREAM + 0x14) == LIB + 0x1420, calls)
calls.clear(); ok = call(HERE_ + HOOKS, (CLIENT, 0x33, 0, 1), (0,)); check("it starts: ours is in its stream", ok and u.reg_read(UC_ARM_REG_R0) == 0x55 and r32(STREAM + 0x14) == HERE_ + HOOKS + 16 and len(calls) == 1, calls)
count = [0]; h = u.hook_add(UC_HOOK_CODE, lambda m, a, s, x: count.__setitem__(0, count[0] + 1), begin=HERE_, end=HERE_ + 0x1FFFF); u.mem_write(BUFFER, bytes(came[:8000])); call(HERE_ + HOOKS + 16, (1, 2, 3, BUFFER), (8000, 0x77)); each = count[0] / 2000; print("      %d steps for each sample, %.1f million a second" % (each, each * 48000 / 1e6)); check("that is less than 40 million a second", each * 48000 < 40e6)
print("%d failed" % bad); sys.exit(bad != 0)
