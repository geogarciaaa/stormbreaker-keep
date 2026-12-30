#!/usr/bin/env python3
"""Runs Nordlys.exe, the very file for the unit, in an ARM emulator. From kaamo5's Lysview (GPL 2.0).

  NEMFAKEGRAPH=1 python build.py && python tests/test_unit.py [story] [-v]        needs: pip install "unicorn>=2"

Windows CE, Qt, OpenGL ES and the decoder are stand-ins, from SensusAuto's tests/emulate.py (GPL 2.0). The unit's CarPlay program, its menu,
its player and the iPhone are stand-ins too, made after what the programs of an IHU 3.2 and a 3.0 do. So this shows that the program does what it
should with them, not that the unit behaves like them. Time is made up."""
import base64
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

# of kaamo5's stories those that fit: not his decoder in software (soft, hurt, lag), the ways to draw its pictures (quick, steady), further sizes (chosen), the log on a stick (again)
STORIES = [s + "@3.0" for s in ("show", "small", "menu", "jam", "silent", "nothing", "gone", "stale", "other", "closed", "refused", "back", "busy", "leave", "own", "faster", "clock", "swipes", "dongle", "donglesoon", "donglelate", "dongletwice", "donglethrice", "donglealways", "donglenever", "dongleterms", "donglecamera", "donglecall", "donglecovered", "donglemenu", "dongleend", "donglepulled", "donglehome", "donglenew", "donglerejoin", "donglehigh", "donglesees", "dongleleft", "donglestop", "donglestopgo", "donglesilent", "dongleslow", "donglekilled", "answerslate", "donglelateword", "broken", "early",
                                "rejoin", "reconnect", "rejoincall", "rejoinlost", "rejoinself", "rejoinpulled", "rejoinend", "rejoinyank", "rejoinlate", "rejointired", "rejoinmark", "rejoinmend", "camerahome", "camerahomecall", "callknown", "sizefills", "cameraagain", "rejoinpause2", "rejoinpause3", "rejoinpause4", "rejoinpause5", "rejoinpause6", "rejoinpause7", "rejoinpause8", "rejoinpausebad", "rejoinpausethis", "rejoinpausethissilent", "rejoinpauselonger", "rejoinpauselist", "redraws", "rejoinpausemixed", "drawforgiven", "drawtold", "drawnoted30", "highkeptfiner", "highsister", "highbreaker", "highsisterother", "highsisterstale", "highours", "highoursnot", "highourscar", "highoursstart", "hightapnote", "hightapnotenot", "rejoinunanswered", "rejoinanswered", "highfailsnot", "highdiednot", "highnotefalse", "highpulled", "highoursonce", "highheld", "rejoinasked", "rejoinasked2", "rejoinnostream", "rejoinaskedboth", "cableslow", "rejoinpause9", "rejoinpausewoken", "rejoinpauseold", "fpscamera", "fpstold", "drawwell", "drawproven", "drawcalm", "drawpile", "drawfails", "drawfailssoon", "drawfailslater", "drawdied", "drawnoted", "drawleft", "drawended", "drawturn", "drawearly", "drawearlyok", "drawstill", "drawfew", "drawnomark", "drawfewagain", "drawboth", "drawnogiveup", "drawdiednomark", "drawcapture", "high", "highreplug", "hightap", "highfails", "highjoin", "highcapture", "highpile", "highdied", "highwell", "highmark", "highkept", "highkeptother", "highkeptold", "highcrash", "highcamera", "highcareful", "highcable", "highleft", "highstuck", "highnolist", "highlater", "highwidth", "highcrashsoon", "highunknown", "highodd", "highstillthere", "highwidthfails", "highnophone", "queuefull", "openanew", "openanewfails", "drawstuck", "drawjoin", "drawold", "rejoinshown", "rejoinshowngood", "earlyowner", "earlyhome", "earlynot", "earlycall", "earlyshown", "earlylate", "camerahomeback", "camerahomeend", "camerahomeother", "camerahomeunplug", "camerahomesoon", "cameraunheard", "camerasession", "rejoinunheard", "camerarejoin", "lockleft", "ringlockleft", "still", "stillnot", "stillmark", "hold", "holdbad", "fps", "fpsold", "covered", "coveredlong", "rejoinjam", "beginjam", "beginlost", "crossed", "justnow", "rival", "owner", "playerless", "stillfull", "notfull", "rejoinpause", "rejoinsilent", "rejoinmute", "rejoinmuteend", "rejoinmutecall", "rejoingapcable", "rejoingapend", "cameraback", "camerapage", "cameraend", "cameraslow", "camerafast", "cameraother", "camerastale", "camerastaleend", "rejoinstuck", "replug", "away", "strange", "handed", "nolist", "late", "slow", "race", "race2", "race3", "race4", "race5", "race6", "race7", "rejoinendslow", "overtaken", "fills", "fills2", "camerashort", "cameracall", "cameraleave", "cameraleave2", "cameraleft", "cameratired", "cameratiredback", "camerastalled", "cameradeaf", "rejoinagain", "rejointakes", "rejointakesagain", "rejointakescamera", "rejointakescall", "rejointakesmenu", "rejointakesnew", "rejointakesend", "rejointakeslate", "noyes", "noyessoon", "noyeslate", "noyesnever", "noyesafter", "noyescamera", "noyescall", "noyesmenu", "noyesend", "noyesnew", "noyescovered", "direct", "directfresh", "directwaits", "directoff", "directlive", "directsoon", "directrefused", "directrefusedlater", "directslow", "directpile", "directdied", "directdiedwell", "directfirst", "directmark", "directcamera", "directleft", "directfails", "directfailslater", "directturn", "directhigh", "directhighfirst", "directtidy", "directupgrade", "directupgradeoff", "directupgradecut", "directupgradeold", "directupgradetry", "directupgradenote", "directdiednote", "directrefusednote", "dueahead", "hightidy", "rejoinagain2", "rejoinflaps", "refuses")]
RESIZE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resize_stories.py")      # the stories of the resize test, with the car's own library
DIM = os.path.join(os.path.dirname(RESIZE), "dim_stories.py")                                   # and of the test picture on the driver display
GAUGE = os.path.join(os.path.dirname(RESIZE), "gauge_stories.py")                               # and of the iPhone's map there, which needs both
CHIP = os.path.join(os.path.dirname(RESIZE), "chip_stories.py")                                 # and of the test with the unit's own decoder
STAY = os.path.join(os.path.dirname(RESIZE), "stay_stories.py")                                 # and of the camera and calls, and whose page is there after them
STORIES += [s + "@3.0" for s in re.findall(r"^def ((?:stays|theirs|camera)\w*)\((?:\w+=[^()]*)?\):", open(STAY).read(), re.M) if s + "@3.0" not in STORIES]
BOOT = os.path.join(os.path.dirname(RESIZE), "boot_stories.py")                                 # and of "Open with the car"
STORIES += [s + "@3.0" for at, name in ((BOOT, "starter"), (BOOT, "boot"), (RESIZE, "resize"), (DIM, "dim"), (GAUGE, "gauge"), (CHIP, "chip")) for s in re.findall(r"^def (%s\w*)\(\):" % name, open(at).read(), re.M)]
def not_stable():
    """the stories about what the stable version (app.conf) leaves out: High resolution, and "Open with the car" in the app"""
    is_on = re.search(r"^Stable\s*=\s*1", open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.conf"), encoding="utf-8").read(), re.M)
    out, bodies = set(), {}
    for f in (__file__, STAY, BOOT):
        for part in re.split(r"^(?=def )", open(f, encoding="utf-8").read(), flags=re.M):
            m = re.match(r"def (\w+)\(", part)
            if m: bodies[m[1]] = part.split("\n\n\n")[0]
    for _ in range(4): out |= {n for n, b in bodies.items() if n == "finer" or re.search(r"\b(finer|%s)\(" % "|".join(sorted(out) or ["finer"]), b.split(":", 1)[1])}
    return {n + "@3.0" for n in out if n not in ("start",)} | {s for s in STORIES if s.startswith(("boot", "high"))} if is_on else set()


LEFT_OUT = not_stable()
STORIES = [s for s in STORIES if s not in LEFT_OUT]
if len(sys.argv) < 2 or sys.argv[1] not in STORIES:
    with ThreadPoolExecutor(min(len(STORIES), os.cpu_count() or 1)) as pool:       # each story is a program of its own
        done = list(pool.map(lambda s: subprocess.run([sys.executable, __file__, s] + sys.argv[1:], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT), STORIES))
    print("".join(d.stdout for d in done), end="")
    sys.exit("FAILED" if any(d.returncode for d in done) else 0)

from unicorn import Uc, UcError, UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_THUMB  # noqa: E402
from unicorn.arm_const import *  # noqa: E402, F403

(STORY, _, MODEL), VERBOSE = sys.argv[1].partition("@"), "-v" in sys.argv
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "build", "pkg")
UNIT = os.path.join(ROOT, "build", "test", sys.argv[1])
HOME = "\\HDD3\\Qt\\0x000000EC\\"
EXE = "NordlysStart.exe" if STORY.startswith("starter") else "Nordlys.exe"      # what the unit starts by itself, start/: boot_stories.py
STUBS, HEAP, HEAP_SIZE, STACKS, STACK, BACK, SHARED = 0x70000000, 0x20000000, 0x08000000, 0x60000000, 0x100000, 0x700FFF00, 0x58000000
R = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]
NEVER = float("inf")


def real(path): return os.path.join(UNIT, *[p for p in path.split("\\") if p])


def put(path, data=b""):
    os.makedirs(os.path.dirname(real(path)), exist_ok=True)
    open(real(path), "wb").write(data)


shutil.rmtree(UNIT, ignore_errors=True)
shutil.copytree(PKG, real(HOME + "app"))

# ---- the processor and its memory ----
uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A9)           # an IHU 3.0's: what only a newer one knows ends the story, as it would end the app
uc.reg_write(UC_ARM_REG_C1_C0_2, uc.reg_read(UC_ARM_REG_C1_C0_2) | (0xF << 20))
uc.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
u32 = lambda a: struct.unpack("<I", uc.mem_read(a, 4))[0]
i32 = lambda a: struct.unpack("<i", uc.mem_read(a, 4))[0]
s32 = lambda v: v - (1 << 32) if v >> 31 else v
w32 = lambda a, *v: uc.mem_write(a, struct.pack("<%dI" % len(v), *[x & 0xFFFFFFFF for x in v]))
wput = lambda a, t: uc.mem_write(a, t.encode("utf-16le") + b"\0\0")
for at, n in ((HEAP, HEAP_SIZE), (STUBS, 0x100000), (STACKS, 32 * STACK), (SHARED, 0x100000)): uc.mem_map(at, n)
uc.mem_map(0x71000000, 0x1000)          # tests/fake_graph30.c records here
heap_at, sizes, spare = HEAP, {}, {}


def cstr(a):
    b = b""
    while b"\0" not in b: b += bytes(uc.mem_read(a + len(b), 16))
    return b[:b.index(b"\0")].decode("latin-1")


def wstr(a, n=None):
    out = ""
    while n is None or len(out) < n:
        c = struct.unpack("<H", uc.mem_read(a + 2 * len(out), 2))[0]
        if n is None and not c: break
        out += chr(c)
    return out


def alloc(n):
    global heap_at
    n = max(8, (n + 7) & ~7)
    if spare.get(n): a = spare[n].pop(); uc.mem_write(a, b"\0" * n)
    else:
        a, heap_at = heap_at, heap_at + n + 16
        assert heap_at < HEAP + HEAP_SIZE, "out of memory"
        uc.mem_write(a + n, b"\xA5" * 16)                # a fence behind each block
    sizes[a] = n
    return a


# ---- the program ----
exe = open(os.path.join(PKG, EXE), "rb").read()
pe = struct.unpack_from("<I", exe, 0x3C)[0]
opt = pe + 24
entry, base = struct.unpack_from("<I", exe, opt + 16)[0], struct.unpack_from("<I", exe, opt + 28)[0]
uc.mem_map(base, (struct.unpack_from("<I", exe, opt + 56)[0] + 0xFFF) & ~0xFFF)
for i in range(struct.unpack_from("<H", exe, pe + 6)[0]):
    vs, va, rs, ro = struct.unpack_from("<4I", exe, opt + struct.unpack_from("<H", exe, pe + 20)[0] + 40 * i + 8)
    uc.mem_write(base + va, exe[ro:ro + min(rs, vs)])
names, by_name = [], {}


def stub(name):
    if name not in by_name:
        by_name[name] = STUBS + 4 * len(names)
        uc.mem_write(by_name[name], b"\x70\x47\x00\xbf")      # bx lr
        names.append(name)
    return by_name[name] | 1


o = base + struct.unpack_from("<I", exe, opt + 104)[0]
while u32(o + 12):
    ilt, iat, k = base + (u32(o) or u32(o + 16)), base + u32(o + 16), 0
    while u32(ilt + 4 * k):
        n = cstr(base + u32(ilt + 4 * k) + 2)
        w32(iat + 4 * k, alloc(32) if n.startswith("?staticMetaObject") else stub(n))
        k += 1
    o += 20

# ---- threads: one runs until it waits ----
now, stop, in_call, ended = 1000.0, None, 0, None
threads, current, stacks, born, pending = [], None, list(range(32)), [], []


class Thread:
    def __init__(self, fn, args, name):
        self.name, self.wake, self.on, self.then, self.waits_for = name, now, None, None, None
        self.place = stacks.pop(0)
        for r in R: uc.reg_write(r, 0)
        for r, a in zip(R, args): uc.reg_write(r, a & 0xFFFFFFFF)
        sp = STACKS + STACK * (self.place + 1) - 64
        for i, a in enumerate(args[4:]): w32(sp + 4 * i, a)
        uc.reg_write(UC_ARM_REG_SP, sp)
        uc.reg_write(UC_ARM_REG_LR, BACK | 1)
        uc.reg_write(UC_ARM_REG_PC, fn)
        self.ctx, self.pc = uc.context_save(), fn


def run(t, result=None):
    global current, stop
    current, stop = t, None
    uc.context_restore(t.ctx)
    if result is not None: uc.reg_write(R[0], result & 0xFFFFFFFF)
    try: uc.emu_start(t.pc, BACK)
    except UcError as e:
        print("CRASH in", t.name, e, "pc %x lr %x sp %x" % tuple(uc.reg_read(r) for r in (UC_ARM_REG_PC, UC_ARM_REG_LR, UC_ARM_REG_SP)))
        raise
    if stop is None:
        t.wake = NEVER
        if t in threads: threads.remove(t); stacks.append(t.place)
        return "ended"
    t.pc, t.ctx = uc.reg_read(UC_ARM_REG_LR), uc.context_save()
    if stop != "Wait": t.waits_for = None
    return stop


def pause(why, until_, on=None, then=None):
    global stop
    assert not in_call, "the first thread waits in " + why
    assert not held, "asleep with the unit's lock %s" % held
    stop = why
    current.wake, current.on, current.then = until_, on, then
    uc.emu_stop()


def call(fn, *args):
    """a function of the program on the first thread, which waits in exec()"""
    global in_call, current
    before, current = current, gui
    uc.context_restore(gui.ctx)
    for r, v in zip(R, args): uc.reg_write(r, v & 0xFFFFFFFF)
    uc.reg_write(UC_ARM_REG_LR, BACK | 1)
    in_call = 1
    uc.emu_start(fn, BACK)
    in_call = 0; current = before
    return uc.reg_read(R[0])


# ---- the stand-ins ----
files, events, next_handle, locks, last_error, held, soon_done = {}, {}, 100, {}, 0, [], []
wrote = {}                                             # bytes into each file
props, links, timers, drawn, updates, tiles, frames_seen = {}, {}, {}, {}, 0, [], [0]
no_file, at_once, flushed = [], set(), set()           # names that cannot be written; those that were opened to be written at once, and those that were flushed
layout = (0, 0, 0, 0, 0, 0, 0)
running, free_mb = ["nk.exe", "QtArbiter.exe", "DiPO.exe", EXE], 2000
MAY_WRITE = re.compile(r"\\HDD3\\homebrew|\\HDD3\\Qt\\0x000000EC\\(data|app\\log\.txt|app\\ManifestFile\.ini)|\\UH2\\lysview\\", re.I)


class Decoder:
    comp, cb, state, ports, buffers, inputs, free_out, given, made, freed, delay, deaf, ready = 0, 0, 1, {}, {0: [], 1: []}, [], [], [], 0, 0, 0, False, 0
    use, open_, takes = "", 0, 100
    none = False                                                                     # as on a 3.0: there is no such library, and the picture goes to the video plane


def arg(i): return uc.reg_read(R[i]) if i < 4 else u32(uc.reg_read(UC_ARM_REG_SP) + 4 * (i - 4))


def handle(v):
    global next_handle
    next_handle += 4
    files[next_handle] = v
    return next_handle


def changes(path):
    assert MAY_WRITE.match(path), "it writes to " + path
    return real(path)


def find_data(a, d, name):
    p = os.path.join(d, name)
    uc.mem_write(a, b"\0" * 560)
    w32(a, 0x10 if os.path.isdir(p) else 0x80); w32(a + 28, 0, os.stat(p).st_size)
    wput(a + 40, name)


def omx_state(d, new): d.state = new; pending.append((u32(d.cb), (d.comp, 0, 0, 0, new, 0)))


more, expected_errors = {}, set()                      # further stand-ins, by the name of the function, and the stories with errors in the log: resize_stories.py


def on_call(_uc, at, _size, _):
    global updates, last_error
    n = names[(at - STUBS) // 4]
    if n in more:
        r = more[n]()
        if r is not None: uc.reg_write(R[0], int(r) & 0xFFFFFFFF); return                  # None: not for this one
    r = 0
    if n.startswith("omx."): dec = Decoder; assert dec.use and dec.comp == arg(0)
    elif n == "OMX_Deinit": assert not Decoder.use
    if n == "EnterCriticalSection":
        o = locks.get(arg(0))
        assert o is None or o[0] is current, "%s waits for a lock that %s holds while it sleeps" % (current.name, o[0].name)
        locks[arg(0)] = (current, (o[1] if o else 0) + 1); return
    if n == "LeaveCriticalSection":
        o = locks[arg(0)]; assert o[0] is current
        locks[arg(0)] = (current, o[1] - 1) if o[1] > 1 else None; return
    if n == "WriteFile" and STORY == "rejoinyank" and b"next session is to begin" in bytes(uc.mem_read(arg(1), arg(2))) and Car.phone_waits(): Car.unplug()
    if n == "WriteFile": wrote[files[arg(0)].name] = wrote.get(files[arg(0)].name, 0) + arg(2)
    if n == "GetTickCount": r = int(now + GPU.lost)
    elif n == "LocalAlloc": r = alloc(arg(1))
    elif n == "LocalFree": spare.setdefault(sizes.pop(arg(0)), []).append(arg(0))
    elif n == "memcpy":
        uc.mem_write(arg(0), bytes(uc.mem_read(arg(1), arg(2))))
        return
    elif n == "Sleep": return pause("Sleep", now + max(1, arg(0)))
    elif n == "CreateEventW": r = handle("event " + (wstr(arg(3)) if arg(3) else "")); events[r] = bool(arg(2))
    elif n == "CreateMutexW": r = handle("mutex " + (wstr(arg(2)) if arg(2) else "")); last_error = 183 if arg(2) and wstr(arg(2)) == "CarPlayCoreOwner" and Car.owned else 0
    elif n == "ReleaseMutex": held.remove(files[arg(0)]); r = 1
    elif n == "EventModify":
        events[arg(0)] = arg(1) == 3; r = 1
        if files[arg(0)] == "event DIPOQUEUEEVENT": events[arg(0)] = False; Car.signal()
        if files[arg(0)] == "event UI_FUNCDB_SERVER_FUNCWAIT_07": Car.signalled = True
        if files[arg(0)] == "event EVHANDLER_EVNAME_7": Car.woken = True
    elif n == "WaitForSingleObject":
        e, ms = arg(0), arg(1)
        if files[e] == "mutex UI_FUNCDB_QUEUE_SYNC_FUNCTION_07" and Car.locked:
            def ours(): held.append(files[e]); return 0
            return pause("Wait", now + ms, lambda: not Car.locked, lambda: 258 if Car.locked else ours())
        if files[e][:5] == "mutex":                                                           # pause() sees to it that none is held in sleep
            left = Car.left_locked and Car.left_locked[0] in files[e] and Car.left_locked[1] > 0
            if left: Car.left_locked[1] -= 1
            held.append(files[e]); uc.reg_write(R[0], 0x80 if left else 0); return

        def end():
            if events.get(e): events[e] = False; return 0
            return 258
        current.waits_for = files[e]
        return pause("Wait", NEVER if ms == 0xFFFFFFFF else now + ms, lambda: events.get(e), end)
    elif n in ("GetLocalTime", "GetSystemTime"): uc.mem_write(arg(0), struct.pack("<8H", 2026, 12, 6, 26, 12, 30, 15, 0))
    elif n == "GetLastError": r = last_error
    elif n == "SetLastError": last_error = arg(0)
    elif n == "GetModuleFileNameW": wput(arg(1), HOME + "app\\" + EXE); r = len(HOME) + 4 + len(EXE)
    elif n == "CreateFileMappingW": r = handle(wstr(arg(5))); last_error = 183 if files[r] in Car.shared else 0
    elif n == "MapViewOfFile": r = Car.shared[files[arg(0)]]
    elif n == "UnmapViewOfFile": assert arg(0) in Car.shared.values(); r = 1
    # files
    elif n == "CreateFileW":
        name, w, how = wstr(arg(0)), arg(1) & 0x40000000, arg(4)
        p = changes(name) if w else real(name)
        if w and arg(5) & 0x80000000: at_once.add(p)
        try:
            if w and name.split("\\")[-1] in no_file: raise OSError
            r = handle(open(p, "rb" if not w else "r+b" if how == 3 or how == 4 and os.path.exists(p) else "w+b"))
        except OSError: r, last_error = 0xFFFFFFFF, 2
    elif n == "ReadFile": d = files[arg(0)].read(arg(2)); uc.mem_write(arg(1), d); w32(arg(3), len(d)); r = 1
    elif n == "WriteFile":
        files[arg(0)].write(bytes(uc.mem_read(arg(1), arg(2)))); w32(arg(3), arg(2)); r = 1
    elif n == "SetFilePointer": files[arg(0)].seek(s32(arg(1)), arg(3)); r = files[arg(0)].tell()
    elif n == "GetFileSize":
        f = files[arg(0)]
        if f.writable(): f.flush()
        r = os.fstat(f.fileno()).st_size
    elif n == "FlushFileBuffers": files[arg(0)].flush(); flushed.add(files[arg(0)].name); r = 1
    elif n in ("CloseHandle", "CloseToolhelp32Snapshot", "FindClose"):
        f = files.pop(arg(0), None); r = 1
        if hasattr(f, "close"): f.close()
    elif n in ("DeleteFileW", "MoveFileW", "CreateDirectoryW"):
        p = changes(wstr(arg(0)))
        try: os.remove(p) if n[0] == "D" else os.mkdir(p) if n[0] == "C" else os.rename(p, changes(wstr(arg(1)))); r = 1
        except OSError: pass
    elif n == "GetFileAttributesW": p = real(wstr(arg(0))); r = 0xFFFFFFFF if not os.path.exists(p) else 0x10 if os.path.isdir(p) else 0x80
    elif n == "FindFirstFileW":
        d, _, pat = wstr(arg(0)).rpartition("\\")
        d = real(d); pat = pat.rstrip("*").lower()
        got = sorted(f for f in os.listdir(d) if f.lower().startswith(pat)) if os.path.isdir(d) else []
        if got: find_data(arg(1), d, got[0]); r = handle([d, got[1:]])
        else: r = 0xFFFFFFFF
    elif n == "FindNextFileW":
        d, rest = files[arg(0)]
        if rest: find_data(arg(1), d, rest.pop(0)); r = 1
    elif n == "wsprintfW":
        f, k, out, i = wstr(arg(1)), 2, "", 0
        while i < len(f):
            if f[i] != "%": out += f[i]; i += 1; continue
            j = i + 1
            while f[j] in "0123456789": j += 1
            out += wstr(arg(k)) if f[j] == "s" else ("%" + f[i + 1:j + 1]) % arg(k); k += 1; i = j + 1
        wput(arg(0), out); r = len(out)
    # programs and libraries
    elif n == "CreateThread": r = handle("thread"); born.append((arg(2), arg(3))); arg(5) and w32(arg(5), 0x500)
    elif n == "CeSetThreadPriority": urgencies.append((now, arg(0), arg(1))); r = 1
    elif n == "AddVectoredExceptionHandler": r = 1
    elif n == "LoadLibraryW": r = 0 if (REAL or Decoder.none) and wstr(arg(0)) == "libomxr_core.dll" else handle(wstr(arg(0)))
    elif n == "GetProcAddressW": r = stub(wstr(arg(1)))
    elif n == "CeGetTotalProcessors": r = 4
    elif n == "CeGetIdleTimeEx": assert 1 <= arg(0) <= 4; w32(arg(1), int(now) * arg(0) // 5); r = 1
    elif n == "GetCurrentProcessorNumber":            # asked once for each picture that the program has decoded itself
        if STORY == "lag": return pause("Sleep", now + Decoder.takes)
    elif n == "CeGetProcessAffinity": w32(arg(1), 1); r = 1
    elif n == "CeSetProcessAffinity": assert arg(1) == 0; r = 1
    elif n == "??_FIPI_ExternalInterface@@QAAXXZ": uc.mem_write(arg(0), b"\1" * 0x600); Car.interface = arg(0)
    elif n == "?GetInstance@IPI_ExternalInterface@@KAPAV1@XZ": r = Car.interface
    elif n == "CreateToolhelp32Snapshot": r = handle([list(enumerate(running)), 0])
    elif n in ("Process32First", "Process32Next"):
        have, i = s = files[arg(0)]
        s[1] += 1
        if i < len(have): a = arg(1); assert u32(a) == 564, u32(a); r = 1; w32(a + 8, 0x100 + have[i][0]); wput(a + 36, have[i][1])
    # the unit's CarPlay program
    # which programs have the processor: each of the car's has three threads, and the last one of the last program draws the car's own map
    elif n in ("Thread32First", "Thread32Next"):
        have, i = s = files[arg(0)]; i = 0 if n == "Thread32First" else i; s[1] = i + 1
        if i < 3 * len(have): a = arg(1); assert u32(a) == 36, u32(a); r = 1; w32(a + 8, 0x2000 + i); w32(a + 12, 0x100 + have[i // 3][0]); w32(a + 16, 200 + i)      # tpBasePri
    elif n == "OpenThread": assert not arg(1) and arg(2) >= 0x2000; r = 0 if arg(2) == 0x2001 else handle(["thread times", arg(2) - 0x2000])
    elif n == "GetThreadTimes":
        which = files[arg(0)][1]; share = 0.6 if which == 3 * len(running) - 1 else 0.01; r = 1
        for i, v in enumerate((0, 0, int(now * share * 2500), int(now * share * 7500))): uc.mem_write(arg(1 + i), struct.pack("<Q", v))
    elif n == "OpenProcess": assert arg(2) == Car.ID; r = 0 if STORY == "closed" else handle("DiPO.exe"); last_error = 5
    elif n == "ReadProcessMemory":
        a, size = arg(1), arg(3)
        assert files[arg(0)] == "DiPO.exe"
        if Car.lives and Car.LOW <= a and a + size <= Car.HIGH: 
            if Car.at_read: Car.at_read(a)
            uc.mem_write(arg(2), bytes(Car.mem[a:a + size])); w32(arg(4), size); r = 1
    elif n == "WriteProcessMemory":
        a, size = arg(1), arg(3); assert files[arg(0)] == "DiPO.exe"
        assert a >= (0xB8000 if MODEL else 0xC0000) and not any(at <= a < at + 0x400 for at in (Car.STOP, Car.START)), "it writes into the code: %x" % a
        if Car.before_write: Car.before_write(a, uc.mem_read(arg(2), size))
        if Car.lives and STORY != "refused" and not Car.denies: Car.mem[a:a + size] = uc.mem_read(arg(2), size); Car.written.append((a, size)); w32(arg(4), size); r = 1
        if Car.crossed and a == Car.KEY and Car.get(a) != Car.BUTTON:                                   # the menu says something right now: it does not ask for the lock
            Car.crossed = False; w32(Car.QUEUE + 20, 0, Car.get(Car.STATUS)); w32(Car.QUEUE + 8, 8, 0, 1); Car.woken = Car.signalled = True
            soon_done.append((now + 40, lambda: (w32(Car.QUEUE + 16, 0), setattr(Car, "signalled", True), setattr(Car, "woken", True))))      # it has its answer
    elif n == "?NotifyTouchEvent@IPI_DiPO@@SA?AW4IPI_RESULT@@EPAKK@Z":
        assert Car.interface, "IPILib without its object: the program would end here"
        Car.name_finger(arg(0), u32(arg(1)), arg(2))
    # the decoder
    elif n == "OMX_FreeHandle": dec = Decoder; assert dec.comp == arg(0); assert not any(dec.buffers.values()); dec.freed += 1; dec.use = ""
    elif n == "OMX_GetHandle":
        assert cstr(arg(1)) == "OMX.RENESAS.VIDEO.DECODER.H264"
        dec = Decoder; assert not dec.use; dec.use = "used"
        c = dec.comp = alloc(0x80); dec.cb = arg(3); dec.state = 1; dec.inputs = []; dec.free_out = []; dec.buffers = {0: [], 1: []}
        dec.ports = {0: [0x60, 0, 0, 0, 4, 2, 0x80000] + [0] * 17, 1: [0x60, 0, 1, 1, 6, 4, 1 << 20] + [0] * 17}
        for off, f in ((0x14, "omx.command"), (0x18, "omx.get"), (0x1C, "omx.set"), (0x38, "omx.allocate"), (0x3C, "omx.free"), (0x40, "omx.empty"), (0x44, "omx.fill")): w32(c + off, stub(f))
        w32(arg(0), c)
    elif n == "omx.command": omx_state(dec, arg(2)) if arg(2) != 2 or dec.state == 3 else setattr(dec, "want_idle", True)
    elif n in ("omx.get", "omx.set"):
        what, a = arg(1), arg(2)
        if what == 0x01000004: w32(a + 8, 2, 0)
        elif what == 0x02000001:
            p = dec.ports[u32(a + 8)]
            if n == "omx.get": w32(a, *p)
            else:
                p[:] = struct.unpack("<24I", uc.mem_read(a, 96))
                if p[2]: p[6] = p[14] * p[15] * 3 // 2
    elif n == "omx.allocate":
        b = alloc(0x4C); w32(b, 0x4C, 0, alloc(arg(4)), arg(4)); w32(arg(1), b); dec.buffers[arg(2)].append(b)
        if sum(len(x) for x in dec.buffers.values()) == 10: omx_state(dec, 2)
    elif n == "omx.free": assert dec.state == 1; b = arg(2); dec.buffers[arg(1)].remove(b); [spare.setdefault(sizes.pop(x), []).append(x) for x in (u32(b + 8), b)]
    elif n == "omx.fill": dec.free_out.append(arg(1))
    elif n == "omx.empty": b = arg(1); assert dec.state == 3; dec.inputs.append((bytes(uc.mem_read(u32(b + 8), u32(b + 0x10))), b)); assert u32(b + 0x40) == 0x10
    # Qt
    elif n == "?fromWCharArray@QString@@SA?AV1@PBGH@Z": t = wstr(arg(1), arg(2)); a = alloc(2 * len(t) + 2); wput(a, t); w32(arg(0), a); r = arg(0)
    elif n.startswith("?utf16@"): r = u32(arg(0))
    elif n.startswith("?fromLocalFile"): w32(arg(0), u32(arg(1))); r = arg(0)
    elif n.startswith("?setSource"): props["source"] = wstr(u32(arg(1)))
    elif n == "??0QVariant@@QAA@H@Z": w32(arg(0), arg(1)); r = arg(0)
    elif n == "??0QVariant@@QAA@ABVQString@@@Z": w32(arg(0), u32(arg(1))); r = arg(0)
    # the unit's network framework
    elif n.startswith("?GetInstance@QVICIF"): r = 0x7000F100
    elif n.startswith("?setProperty"): props[cstr(arg(1))] = i32(arg(2)); r = 1
    elif n.startswith("?rootObject"): r = 0x7000F000
    elif n.startswith("?connect@"): links[cstr(arg(2))[1:]] = (arg(3), cstr(arg(4))[1:], arg(5)); w32(arg(0), 1); r = arg(0)
    elif n.startswith("?startTimer"): timers[len(timers) + 1] = [arg(1), now + arg(1), arg(0)]; r = len(timers)
    elif n.startswith("?killTimer"): timers[arg(1)][1] = NEVER
    elif n.startswith("?timerId"): r = u32(arg(0))
    elif n.startswith("?update@"): updates += 1
    elif n.startswith("?exec@"): return pause("exec", NEVER)
    elif n == "?getWidgetAttribute@QIVIBuiltInSystemUI@@QBA?AUSystemUI_LayoutInfo@@XZ": w32(arg(1), *layout); r = arg(1)
    elif n.startswith("?requestGetStartUp"): w32(arg(1), 0, 0, 0, 0); r = arg(1)
    elif n.startswith("?registerApp"): tiles.append(wstr(u32(arg(1))))
    elif n.startswith("??0"): r = arg(0)
    # OpenGL ES
    elif n in ("glTexImage2D", "glTexSubImage2D") and arg(8) and (arg(3) if n == "glTexImage2D" else arg(4)) * {0x1909: 1, 0x190A: 2}.get(arg(6), 4) % 4: raise AssertionError("OpenGL steps whole words from row to row")
    elif n in ("glGetShaderiv", "glGetProgramiv"): w32(arg(2), 1)
    elif n == "glGetIntegerv": w32(arg(1), *((0, 0, 768, 1024) if arg(0) == 0x0BA2 else (4,) if arg(0) == 0x0CF5 else (7,)))
    elif n == "glGetVertexAttribiv": w32(arg(2), 0)
    elif n in ("glCreateShader", "glCreateProgram"): r = 5
    elif n == "glGenTextures": w32(arg(1), *range(11, 11 + arg(0)))
    elif n == "glGetString": r = alloc(400); uc.mem_write(r, b"GL_FIRST " + b"x" * 200 + b" GL_LAST\0")
    elif n == "glActiveTexture": GPU.unit = arg(0) & 3
    elif n == "glBindTexture": GPU.bound[GPU.unit] = arg(1)
    elif n == "glTexImage2D" and arg(6) == 0x80E1 and GPU.no_bgra: GPU.error = 0x500
    elif n == "glTexImage2D" and not arg(8): GPU.size[GPU.bound[GPU.unit]] = arg(3), arg(4), arg(6)
    elif REAL and n in ("glTexImage2D", "glTexSubImage2D"):
        w, h, form = (arg(3), arg(4), arg(6)) if n == "glTexImage2D" else (arg(4), arg(5), arg(6))
        plane = GPU.unit; row = w * {0x1909: 1, 0x190A: 2}.get(form, 4); all_ = bytes(uc.mem_read(arg(8), row * h))
        GPU.planes[plane] = b"".join(all_[y * row:y * row + (374 if plane else 748)] for y in range(h))      # the rows are longer than the picture is wide
        if len(GPU.planes) == 3:
            pairs = bytearray(2 * len(GPU.planes[1])); pairs[::2], pairs[1::2] = GPU.planes[1], GPU.planes[2]
            shown.append(hashlib.md5(GPU.planes[0] + pairs).hexdigest()); GPU.planes.clear()
    elif n in ("glTexImage2D", "glTexSubImage2D") and Graph.get(Graph.KEEP_AT): drawn[arg(6)] = tuple(arg(i) for i in ((3, 4, 8) if n == "glTexImage2D" else (4, 5, 8)))
    elif n == "glTexSubImage2D" and not REAL: GPU.fill(arg(4), arg(5), arg(6), arg(8))
    elif n == "glGetError": r, GPU.error = GPU.error, 0
    elif n == "glTexImage2D": drawn[arg(6)] = (arg(3), arg(4), bytes(uc.mem_read(arg(8), 8))); GPU.fill(arg(3), arg(4), arg(6), arg(8))
    elif n == "glViewport": drawn["last"] = tuple(arg(i) for i in range(4))
    elif n == "glDrawArrays": drawn["at"] = drawn["last"]; drawn["n"] = drawn.get("n", 0) + 1; drawn["when"] = now; GPU.draw()
    uc.reg_write(R[0], int(r) & 0xFFFFFFFF)


# ---- the unit's CarPlay program DiPO.exe, the menu, the player, and an iPhone ----
def bits(*parts): return "".join(format(v, "0%db" % n) for v, n in parts)
def ue(v): return "0" * (len(bin(v + 1)) - 3) + bin(v + 1)[2:]


def settings(w, h):
    """H.264's settings (SPS, PPS) for this size, as an iPhone made them"""
    mw, mh = (w + 15) // 16, (h + 15) // 16
    b = bits((100, 8), (0, 8), (31, 8)) + ue(0) + ue(1) + ue(0) + ue(0) + "00" + ue(0) + ue(2) + ue(4) + "0" + ue(mw - 1) + ue(mh - 1) + "11" + "1" + ue(0) + ue((mw * 16 - w) // 2) + ue(0) + ue((mh * 16 - h) // 2) + "0" + "1"
    b += "0" * (-len(b) % 8)
    raw = bytes(int(b[i:i + 8], 2) for i in range(0, len(b), 8))
    return [b"\x27" + re.sub(b"\0\0(?=[\0-\3])", b"\0\0\3", raw), b"\x28\xee\x3c\x80"]


class GPU:
    """what is bound, what each texture is of, and how long it takes to fill one. Textures 11 to 19 are brightness and one or two colours of the three ways, 20 is the browser's"""
    unit, bound, size, of, lost, wrong, error, no_bgra = 0, [0] * 4, {}, {}, 0, [], 0, False
    planes = {}
    cost = 0, 0, 0                                    # ms, for each way

    @staticmethod
    def fill(w, h, form, at):
        t = GPU.bound[GPU.unit]
        if t == 20: return
        if GPU.size.get(t) != (w, h, form): GPU.wrong.append((t, w, h, form))
        bytes_ = w * h * {0x1909: 1, 0x190A: 2}.get(form, 4)
        GPU.of[t] = at - (2 * bytes_ if (t - 11) % 3 else 0)                           # where its picture begins: the colour is half as much, after the brightness
        GPU.lost += GPU.cost[(t - 11) // 3]

    @staticmethod
    def draw():
        a, b = GPU.bound[:2]
        if a != 20 and (b != a + 1 or GPU.of.get(a) is None or GPU.of[a] != GPU.of.get(b)): GPU.wrong.append(("of two pictures", a, b))


REAL, shown = STORY in ("soft", "hurt", "lag"), []         # a real video, decoded by the program itself
if REAL:
    DATA = os.path.join(ROOT, "tests", "data")
    WANT = open(os.path.join(DATA, "phone.md5")).read().split()
    UNITS, VIDEO = [u for u in re.split(rb"\x00?\x00\x00\x01", open(os.path.join(DATA, "phone.h264"), "rb").read()) if u], [[]]
    for unit in UNITS:                               # one list for each picture: what comes before it, and itself
        VIDEO[-1].append(unit)
        if unit[0] & 31 in (1, 5): VIDEO.append([])
    VIDEO.pop()


urgencies = []                                                                   # when, which thread, how urgent it was made


class Car:
    LOW, HIGH, ID, RING = 0x10000, 0x300000, 0x102, 0x70800
    CLIENT, SCREEN, INPUT, THREAD, LIST, TOLD = 0x200000, 0x201000, 0x202000, 0x203000, 0x204000, 0x205000
    # what differs between a 3.0 and a 3.2: two globals, two places in the client, and the number for "something else is on the screen"
    STATUS, GLOBALS, AT_TOLD, AT_SETTINGS, OTHER = (0xBBA60, 0xC9150, 0x24, 0x34, 4) if MODEL else (0xC2ADC, 0xD038C, 0x2C, 0x3C, 6)
    never, relaxed = False, 0                                                                   # how often the car has allowed the phone to take the screen, unasked by the menu
    CODE_IN_DLL, DLL_LIST, LISTED_TOLD = 0x220000, 0x220000 + 0x1E8E8, 0x206000     # a 3.0's list of what its iPhones were told
    SESSION, ASK_KIND, ASK, ASK_NOT, STREAM = GLOBALS + 4, GLOBALS + 0xC, GLOBALS + 0x2D, GLOBALS + 0x30, GLOBALS + 0x61
    UNIT, OURS = (748, 480, 134, 86, 8, 60), (748, 856, 134, 153, 8, 60)
    mem, lives, written, says, asked_menu, asked_phone, fingers, sent, lost = bytearray(HIGH), True, [], [], [], [], [], [], 0
    signalled, woken, locked, waits, todo, busy, slow = False, False, False, False, [], 0, 0
    answers, plays, phone_sends, stream, size, touches, parts = True, True, True, False, None, [], []
    # DipoClient.dll as rejoin() needs it: where it is loaded, its stop and start, whose session runs. Only the stories of rejoin() have its code
    DLL = 0x220000 - 0x3B644
    KEY, BUTTON, STOP, START, BUSY, CALLS = 0xB8120, DLL + 0x3B480, DLL + 0x3E950, DLL + 0x40254, DLL + 0x5A0D4, 0x207000
    pauses = []
    keys, lib, returns, by_itself, stop_ms, notes, at_start, deaf_to_start = [], [], True, False, 400, [], [], 0
    stalls = 0                                                                       # so long the next call is only "running"
    eager, took_at = [], []                                                           # so many ms after each permission the phone takes the screen by itself, None: it does not; when it did, and who was noted as the owner
    begins = []                                                                       # what an iPhone does after it has connected once more: ms after that, and 4 for a new session or 2 for its end
    at_read = None                                                                    # and right before it reads there
    before_write = None                                                               # a story's own: what happens right before the app writes there
    whole = 0                                                                        # so many pictures come, all of them whole, and then nothing more: see by_dongle()
    anew = False                                                                     # the next picture begins a stream of Car.size, without an end of the old one
    needs, ended_at, mute, takes_ms, every, shown, deaf_asks = 2900, 0, False, 300, 33, False, 0                            # an iPhone whose last session ended less than `needs` ms ago comes back, and then never answers: seen in a car
    held = False                                                                     # the car's library passes no picture on
    crossed, owned, big = False, False, 1                                           # another app has the name of the one that may write; how much larger the pictures are
    left_locked = None                                                               # [part of a lock's name, how often]: whoever had it has ended without giving it back
    interface, event_set, player, played = 0, False, "none", 0      # player: "waits" for the ring's event, "reads", "failed", "none"
    shared = {"UI_FUNCDB_SHAREDINFO_MEMORY": SHARED, "UI_FUNCDB_QUEUE_FUNCTION_07": SHARED + 0x8000, "DIPOQUEUEMEM": SHARED + 0x20000}
    LISTED, QUEUE, DATA = SHARED + 4, SHARED + 0x8000, SHARED + 0x20000

    denies = False                                                                   # nothing can be written into DiPO.exe
    def get(a): return struct.unpack_from("<I", Car.mem, a)[0]
    def put(a, *v): struct.pack_into("<%dI" % len(v), Car.mem, a, *v)

    def begin():
        c, total = Car, 0x811C9DC5
        for i in range(0x1A000 // 4 - 1): total = total * 0x01000193 & 0xFFFFFFFF                      # its code is zeros here, and a last word that makes the sum right
        target = 0xD9E75D0D if MODEL else 0x4971FD1F
        c.put(0x38000 - 4, total ^ (target * pow(0x01000193, -1, 1 << 32) & 0xFFFFFFFF) if STORY != "other" else 1)
        c.put(c.STATUS, c.OTHER); c.put(c.GLOBALS, c.CLIENT); c.put(Car.SESSION, 1); c.put(c.GLOBALS + 0x1C, c.SCREEN, c.INPUT); c.mem[Car.ASK_NOT] = 1
        c.put(c.CLIENT + c.AT_TOLD, 0); c.put(c.CLIENT + c.AT_SETTINGS, c.CLIENT + 0x100); c.put(c.CLIENT + 0x160, *c.UNIT); c.put(c.INPUT + 0xC, 10, 424, 748, 480)
        if MODEL: c.put(0xB810C, c.CODE_IN_DLL); c.put(c.DLL_LIST, 0); c.put(c.KEY, c.BUTTON); c.put(0xC9280, c.CALLS); c.put(c.CALLS, c.CALLS + 0x100); c.put(c.CALLS + 0x220, 0x1000, 0x1000)
        c.locked, c.waits, c.todo = False, False, []; c.hum()
        w32(c.LISTED + 0x80, 9)
        for i in range(9): wput(c.LISTED + 0x88 + 128 * i, "DIPO" if i == 7 else "PROGRAM%d" % i); wput(c.LISTED + 0x1488 + 128 * i, "EVHANDLER_EVNAME_%d" % i); w32(c.LISTED + 0x2888 + 4 * i, c.ID if i == 7 else 0x200 + i)
        w32(c.QUEUE, 0x10410, 0x10400, 12, 12, 0, 2, 2, 2)          # as the last call left it: a key
        w32(c.DATA, 0x11435612, 0x70700, 0x70700, 0, 2)             # so that the first pictures go over its end

    def has_code():
        """its stop and start are zeros here, and a last word that makes the sum right"""
        for at, n, target in ((Car.STOP, 0x32C, 0xE0D2F859), (Car.START, 0x2EC, 0x72482408)):
            total = 0x811C9DC5
            for i in range(n // 4 - 1): total = total * 0x01000193 & 0xFFFFFFFF
            Car.put(at + n - 4, total ^ (target * pow(0x01000193, -1, 1 << 32) & 0xFFFFFFFF))
        if not Car.shown: w32(Car.DATA + 4, 0, 0)                   # the unit has not shown CarPlay since its start

    def session(state, busy): Car.put(Car.CLIENT + 0x5C, state); Car.put(Car.BUSY, busy)

    def lib_stop():
        """_Stop of DipoClient.dll: at once in state 3; when the phone has let go, DiPO.exe is told (4: disconnectSession), then the session's thread ends"""
        c = Car
        if c.get(c.CLIENT + 0x5C) == 3 or not c.get(c.BUSY): return
        c.put(c.CLIENT + 0x5C, 3)

        def told_4():
            if c.get(c.SESSION) != 1: c.put(c.SESSION, 2)
            c.put(c.SCREEN + 0x1C, 0); c.stop()

        def thread_ends():
            c.session(0, 0); c.ended_at = now
            if c.by_itself: c.lib_start()
        soon_done.append((now + c.stop_ms, told_4)); soon_done.append((now + c.stop_ms + 60, thread_ends))

    def lib_start():
        """_Start: only if none runs. The phone finds the car again, and DiPO.exe accepts it only in state 2 (completeCarPlayAuth)"""
        c = Car
        assert c.get(c.CLIENT + 0x5C) != 3, "a start in a stop: DiPO.exe's thread waits for up to ten seconds"
        if c.get(c.CLIENT + 0x5C) or c.get(c.BUSY): return
        c.mute = now - c.ended_at < c.needs; c.pauses.append(now - c.ended_at)
        c.at_start.append(c.get(c.TOLD + 0x1C)); c.put(c.CLIENT + 0x5C, 1); soon_done.append((now + 80, lambda: c.session(2, c.CLIENT)))

        def accepted():
            c.notes.append(c.get(c.SESSION))
            if c.returns and c.get(c.SESSION) == 2: c.tell(); c.put(c.SESSION, 3); soon_done.append((now + 250, lambda: c.phone() and c.put(c.SESSION, 4))); soon_done.extend((now + 250 + ms, lambda v=v: c.new_session(v)) for ms, v in c.begins)
        def too_late(): c.returns or c.put(c.SESSION, 5)                                                     # _ConnectTimerProc: the iPhone has ten seconds
        soon_done.append((now + 1500, accepted)); soon_done.append((now + 10000, too_late))

    def key(kind, press):
        """notifyKeyEvent: taken only while an iPhone is there, and handed to the library through the pointer"""
        c = Car
        if not c.phone(): return
        to = c.get(c.KEY); c.keys.append((kind, press, to))
        assert to in (c.BUTTON, c.STOP, c.START), "DiPO.exe jumps to %x" % to
        if to == c.START and c.deaf_to_start: c.deaf_to_start -= 1; return                                   # it came to the key too late: the pointer leads to the keys again
        if to != c.BUTTON: c.lib.append("stop" if to == c.STOP else "start"); (c.lib_stop if to == c.STOP else c.lib_start)()

    def connect():
        """the first iPhone is told what the settings say; that is noted down (_SetupAirPlay), and all that follow are told what is noted"""
        c = Car
        c.mute = False; c.tell(); c.session(2, c.CLIENT); c.put(Car.SESSION, 2)
        soon_done.append((now + 300, lambda: c.put(Car.SESSION, 4)))

    def tell():
        c = Car
        n = c.get(c.DLL_LIST) and c.get(c.LISTED_TOLD + 0x1C)                                          # a 3.0 adds one for each connection, and uses the first
        if MODEL or not c.get(c.CLIENT + c.AT_TOLD):
            new = c.TOLD + 0x100 * n
            w, h, wm, hm, _, rate = struct.unpack_from("<6I", c.mem, c.CLIENT + 0x160); c.put(new + 0xC, 8, rate, 0, w, h, wm, hm); c.put(c.CLIENT + c.AT_TOLD, new)
            if MODEL: c.put(c.DLL_LIST, c.LISTED_TOLD); c.put(c.LISTED_TOLD, 0x156); c.put(c.LISTED_TOLD + 0x1C, n + 1, c.LISTED_TOLD + 0x100); c.put(c.LISTED_TOLD + 0x100 + 4 * n, new)
        c.size = struct.unpack_from("<2I", c.mem, c.TOLD + 0x18)
        if MODEL: c.never = True; c.put(c.SCREEN + 8, 1, 500, 1000, 500, 0)                                            # getInitialModeParam: the car has the screen, and the phone may never take it
    def new_session(v):
        """the iPhone begins another one, or ends it: DiPO.exe tells it anew that it may never take the screen (getInitialModeParam)"""
        c = Car
        if v == 4: c.never = True; c.put(c.SCREEN + 8, 1, 500, 1000, 1000 if c.get(c.SCREEN + 0x1C) == 1 else 500, 0)
        else: c.put(c.SCREEN + 0x1C, 0); c.stop()
        c.put(c.SESSION, v)

    def unplug(): Car.session(0, 0); MODEL and Car.put(Car.CLIENT + Car.AT_TOLD, 0); Car.put(Car.SESSION, 1); Car.put(Car.SCREEN + 0x1C, 0); Car.stop()
    def phone_waits(): return Car.get(Car.SESSION) == 2
    def phone(): return Car.get(Car.SESSION) in (3, 4)

    def round():
        """DiPO.exe's one thread for calls and events (UI_FunctionDBServer::DoAction, NEventHandler::EventWaitLoop). After a call it waits for the
        caller's second signal, without a limit, and does nothing else"""
        c, q = Car, Car.QUEUE
        if now < c.busy or c.locked or not c.answers: return
        if c.waits:
            if not c.signalled: return
            c.signalled = c.waits = False; c.woken = True
        if not c.woken: return
        if u32(q + 16):
            if MODEL and u32(q + 16) == 1 and (u32(q + 8), u32(q + 12), u32(q + 20)) == (12, 0, 2):
                kind, let_go = u32(q + 24), u32(q + 28)
                assert (kind, let_go) == (2, 2), "a key that means something to the phone: %s" % ((kind, let_go),)
                c.todo.append(lambda: c.key(kind, let_go)); w32(q + 8, 0, 0); w32(q + 16, 4); c.locked = True; soon_done.append((now + 2, c.answered)); return
            assert u32(q + 16) == 1 and (u32(q + 8), u32(q + 12), u32(q + 20)) == (8, 0, 0), "another function: %s" % [u32(q + 4 * i) for i in range(7)]
            v = u32(q + 24)
            if c.never and v == c.OTHER and c.get(c.SCREEN + 0x1C) != 1: c.relaxed += 1                    # only a permission; after the camera it is the car that takes the screen
            else: c.says.append(v)
            slow, c.slow = c.slow, 0
            c.todo += [lambda: setattr(c, "busy", now + slow), lambda: c.said(v)]; w32(q + 8, 0, 0); w32(q + 16, 4)
            if c.stalls: w32(q + 16, 2); c.locked = True; soon_done.append((now + c.stalls, lambda: (w32(q + 16, 4), c.answered()))); c.stalls = 0; return
            c.locked = True; soon_done.append((now + 2, c.answered)); return
        c.woken = False
        while c.todo and now >= c.busy: c.todo.pop(0)()
        c.woken = bool(c.todo)

    def hum(): Car.woken = True; soon_done.append((now + 700, Car.hum))      # there is always something else for it
    def answered(): Car.signalled = Car.locked = False; Car.waits = True
    def event(what): Car.todo.append(what); Car.woken = True
    def menu(v, late=0):
        """the menu's own call, with both signals. It is answered at once; late: so many ms later the word is noted, unless another call has taken its place"""
        c, q = Car, Car.QUEUE
        c.waits = False
        if not u32(q + 16): w32(q + 8, 0, 8); w32(q + 20, 0, v)
        if not late: return c.event(lambda: c.said(v))
        def noted(): (u32(q + 20), u32(q + 24)) == (0, v) and c.event(lambda: c.said(v))
        soon_done.append((now + late, noted))

    def said(v):
        """notifyApplicationScreenStatus"""
        c, before = Car, Car.get(Car.STATUS)
        if MODEL and not 0 <= v <= 4: return                                                            # it says "invalid number" and drops it
        if v != before:
            owner, popup = c.get(c.SCREEN + 0x1C), c.get(c.SCREEN + 0x58) == 3 and v == 5
            if popup: pass
            elif v in (2, 4, 6):
                if MODEL and owner in (2, 3) and c.eager and c.eager[0] is None: c.eager.pop(0)
                elif MODEL and owner in (2, 3) and c.eager: soon_done.append((now + c.eager.pop(0), lambda: c.event(c.phone_took)))
                if MODEL and owner in (1, 2, 3): c.never = False; c.put(c.SCREEN + 8, 1, 500, 500, 100, 0)               # 0x76210: the phone may take it if the user wants it
                c.car_takes(0)
            elif v in (0, 1) and MODEL and owner == 1: pass                                          # it has the screen already: nothing is done, nor is the phone told
            elif v in (0, 1): MODEL and c.put(c.SCREEN + 8, 1, 500, 1000, 1000, 0); c.never = bool(MODEL) or c.never; c.car_takes(1 if MODEL else 2)
            elif v == 3 and (owner in (0, 1) if MODEL else owner != 3): MODEL and soon_done.append((now + c.takes_ms // 2, lambda: c.event(c.phone_lets_go))); c.mem[Car.ASK] = 1; c.never = False; MODEL and (c.put(c.SCREEN + 8, 2, 0, 0, 0, 0), c.put(c.SCREEN + 0x1C, 0))      # it gives the screen up
            if not popup: c.put(c.SCREEN + 0x58, v)
            c.put(Car.STATUS, v)
        if not c.phone(): return
        c.put(c.INPUT + 0x38, int(v == 3))
        if v == 3 and not c.get(c.INPUT + 8): c.put(c.INPUT + 8, c.THREAD); c.mem[c.THREAD + 0xF0:c.THREAD + 0x100] = c.mem[c.INPUT + 0xC:c.INPUT + 0x1C]; c.put(c.THREAD + 0x108, c.LIST, c.LIST, c.LIST + 2000)
        if c.mem[Car.ASK]:
            c.mem[Car.ASK] = 0
            if not c.mem[Car.ASK_NOT] and c.get(Car.ASK_KIND) == 0: c.asked_phone.append(now); soon_done.append((now + c.takes_ms, lambda: c.event(c.phone_takes)))
        if v != 3 or not c.mem[Car.STREAM]: c.mem[Car.ASK_NOT] = 0

    def car_takes(owner): Car.put(Car.SCREEN + 0x1C, owner); Car.stop()

    def phone_lets_go():
        """notifyModesChanged, the first answer to "CarPlay": the car still has the screen. An owner noted meanwhile is undone"""
        c = Car
        if not c.phone() or c.mute: return
        c.put(0xC9134, 2)
        if c.get(c.SCREEN + 0x1C) in (2, 3): c.put(c.SCREEN + 0x1C, 0); c.put(c.SCREEN + 8, *((1, 500, 500, 100, 0) if c.get(c.SCREEN + 8) == 2 else (3, 500, 0, 0, 500)))

    def camera_on(word=0):
        """the camera or a call still has the screen as far as DiPO.exe knows; the app may have noted "CarPlay" meanwhile"""
        return Car.get(Car.SCREEN + 0x1C) == (1 if MODEL else 2) and (Car.get(Car.STATUS) == word or MODEL and Car.get(Car.STATUS) == 3 and not Car.get(Car.INPUT + 0x38))

    def phone_took():
        """seen in a car, 28 December: it may take the screen, and does so by itself. DiPO.exe passes over that while the screen is noted as the camera's (FUN_2F9A0), but the phone sends its picture"""
        c = Car
        if not c.phone() or c.mute or c.never: return
        owner = c.get(c.SCREEN + 0x1C); c.took_at.append((now, owner)); c.phone_takes(True)      # asked_menu then tells that the car's own page would come

    def phone_takes(by_itself=False):
        """notifyModesChanged: the phone has the screen"""
        c = Car
        if not c.phone() or c.mute: return
        if c.deaf_asks: c.deaf_asks -= 1; return
        if MODEL: c.put(0xC9134, 2 if c.never else 1)
        if c.never:                                                                                     # seen in a car: the phone says that the car has it
            if c.get(c.SCREEN + 0x1C) in (2, 3): c.put(c.SCREEN + 0x1C, 0); c.put(c.SCREEN + 8, 3, 500, 0, 0, 500)
            return
        if MODEL and not by_itself and c.get(c.SCREEN + 0x1C) == 1: return                              # the camera or a call
        if c.get(c.SCREEN + 0x1C) in ((0,) if MODEL else (0, 1)): c.asked_menu.append(True); c.put(c.SCREEN + 0x1C, 3)      # the menu would switch to the unit's own CarPlay view
        if not c.phone_sends or c.stream: return
        c.stream, c.mem[Car.STREAM], c.player = True, 1, "waits"
        assert not u32(c.DATA + 20), "the player would end at once: the last one's stop is still set"
        sent = [0]

        def picture():
            if not c.stream: return
            if c.held: soon_done.append((now + c.every, picture)); return
            n = sent[0]; sent[0] += 1
            if c.whole and n >= c.whole: return
            key = not n or c.anew or c.whole; c.anew = False
            units = (settings(*c.size) if key else []) + [(b"\x21" if not key else b"\x25") + bytes([1 + (len(c.sent) * 7 + i) % 255 for i in range(200)]) * ((n % 7 * 9 + 1) * c.big if n else 150) + b"\7" * (n % 4)]
            if REAL:
                if STORY == "lag": n %= len(VIDEO)
                if n >= len(VIDEO): return
                units = [u[:len(u) // 3] if STORY == "hurt" and n == 1 and not shown[1:] else u for u in VIDEO[n]] + ([b"\x0c" + b"\xff" * 12000] if STORY == "lag" else [])
            wait = c.write(struct.pack("<Q", 0), b"".join(struct.pack(">I", len(u)) + u for u in units))      # each with its length in front
            if not wait: c.sent.append(b"".join(b"\0\0\0\1" + u for u in units))
            soon_done.append((now + (wait or (2 if c.whole else c.every)), picture))
        soon_done.append((now + 200, picture))

    def stop():
        c = Car
        if c.stream and c.player == "waits": w32(c.DATA + 20, 1); c.signal(); soon_done.append((now + 40, c.stopped))
        c.stream = False; c.mem[Car.STREAM] = 0
    def stopped(): assert Car.player == "none" and not u32(Car.DATA + 20), "the player waits for its end for ever"

    def signal():
        """the ring's event: one of those who wait is woken, the most urgent one, and that is not the player"""
        mine = [t for t in threads if t.waits_for == "event DIPOQUEUEEVENT" and t.on]
        if mine: next(events.__setitem__(e, True) for e, f in files.items() if f == "event DIPOQUEUEEVENT")
        elif Car.player == "waits": Car.player = "reads"; soon_done.append((now + 1, Car.play))
        else: Car.event_set = True

    def play():
        """as DipoSourceFilter.dll reads the ring, and the unit's decoder what it gets"""
        c, h = Car, Car.DATA
        assert not [x for x in held if "DIPOQUEUE" in x]
        if not u32(h + 12):
            if u32(h + 20): w32(h + 20, 0); c.player = "none"; return
            c.player = "waits"
            if c.event_set: c.event_set = False; c.signal()
            return
        if not c.plays: return
        got, two = u32(h + 8), []
        for _ in range(2):
            got %= c.RING; n = u32(h + 24 + got); got += 4
            two.append(bytes(uc.mem_read(h + 24 + (got + i) % c.RING, 1)[0] for i in range(min(n, 40)))); got += n + 3 & ~3
            if got > c.RING: got -= c.RING
            w32(h + 12, u32(h + 12) - 4 - (n + 3 & ~3))
        assert len(two[0]) == 8 and len(two[1]) > 8, "half a pair for the player: %s" % two
        w32(h + 8, got); c.played += 1
        if two[1][4] == 0x27 and two[1][4:4 + len(settings(748, 480)[0])] != settings(748, 480)[0]: c.player = "failed"; return
        c.play()

    def write(*records):
        """as DipoClient.dll writes the ring"""
        c, h = Car, Car.DATA
        need = sum(4 + (len(r) + 3 & ~3) for r in records)
        assert not [x for x in held if "DIPOQUEUE" in x]
        if c.RING - u32(h + 12) < need: c.lost += 1; return 500
        for r in records:
            at = u32(h + 4)
            if at == c.RING: at = 0
            w32(h + 24 + at, len(r)); at += 4; w32(h + 4, at)
            pad, part = -len(r) % 4, c.RING - at
            w32(h + 12, u32(h + 12) + 4 + len(r) + pad)
            uc.mem_write(h + 24 + at, r[:part]); uc.mem_write(h + 24, r[part:])
            w32(h + 4, at + len(r) + pad if len(r) <= part else len(r) + pad - part)
        c.signal()
        return 0

    def tell_phone(down, x, y):
        """dipo_ui_touch_event: the iPhone is told which part of the width and height in the settings that is, and nothing beyond them. From kaamo5's Lysview 0.2.1"""
        w, h = picture_size()[:2]
        if 0 <= x <= w and 0 <= y <= h: Car.touches.append((down, x, y)); Car.parts.append((x / w, y / h))

    def touch(finger, *points):
        """a finger as the touch thread sees it: ten milliseconds from point to point, the last one lets go"""
        c, t = Car, Car.THREAD

        def one(x, y, down):
            ax, ay, w, h = struct.unpack_from("<4I", c.mem, t + 0xF0)
            if not (ax <= x <= ax + w and ay <= y <= ay + h): x, y, down = ax, ay, 0
            if c.get(t + 0x100) == finger:
                c.tell_phone(down, x - ax, y - ay)
                if not down: c.put(t + 0x100, 0)
            else: end = c.get(t + 0x10C); c.put(end, finger, int(now) & 0xFFFF, down, x, y); c.put(t + 0x10C, end + 20)
        for i, (x, y) in enumerate(points): soon_done.append((now + 10 * i, lambda x=x, y=y, d=int(i < len(points) - 1): one(x, y, d)))

    def name_finger(n, finger, since):
        c, t = Car, Car.THREAD
        assert n == 1 and c.get(c.INPUT + 0x38), "touches are not wanted"
        c.fingers.append(finger); ax, ay = struct.unpack_from("<2I", c.mem, c.INPUT + 0xC)
        if not c.get(t + 0x100): c.put(t + 0x100, finger)
        for at in range(c.get(t + 0x108), c.get(t + 0x10C), 20):
            f, when, down, x, y = struct.unpack_from("<5I", c.mem, at)
            if f == finger and when >= since:
                c.tell_phone(down, x - ax, y - ay)
                if not down: c.put(t + 0x100, 0)
        c.put(t + 0x10C, c.get(t + 0x108))


uc.hook_add(UC_HOOK_CODE, on_call, begin=STUBS, end=STUBS + 0xEFFF)


def decode(d_):
    while d_.state == 3 and d_.inputs and d_.free_out and now >= d_.ready:
        d_.ready = now + d_.delay
        d, b = d_.inputs.pop(0)
        d_.given.append(d)
        pending.append((u32(d_.cb + 4), (d_.comp, 0, b)))
        if d_.deaf: continue
        out, p = d_.free_out.pop(0), d_.ports[1]
        for i in range(0, p[14] * p[13], p[14] * 100): uc.mem_write(u32(out + 8) + i, b"\x51" * 8)
        uc.mem_write(u32(out + 8) + p[14] * p[15], b"\xC0" * 8)
        w32(out + 0x10, p[14] * p[15] * 3 // 2); w32(out + 0x40, 0x10); d_.made += 1
        pending.append((u32(d_.cb + 8), (d_.comp, 0, out)))


# ---- Qt's side of the signals: the slot is found by name in the program's hand-written meta-object, as Qt does it ----
SCRATCH = alloc(256)


def emit(signal, *values):
    receiver, slot, _how = links[signal]
    meta = call(u32(u32(receiver)), receiver)
    strings, data = u32(meta + 4), u32(meta + 8)
    text = lambda i: bytes(uc.mem_read(strings + 16 * i + i32(strings + 16 * i + 12), i32(strings + 16 * i + 4))).decode()
    ids = {text(u32(data + 4 * (u32(data + 20) + 5 * i))) + "()": i for i in range(u32(data + 16))}
    w32(SCRATCH, 0, *[SCRATCH + 64 + 4 * i for i in range(len(values))])
    if values: w32(SCRATCH + 64, *values)
    call(u32(meta + 12), receiver, 0, ids[slot], SCRATCH)


def advance(ms):
    """lets the unit run for this long"""
    global now, updates
    end = now + ms
    while True:
        decode(Decoder)
        Car.round()
        for x in sorted((x for x in soon_done if x[0] <= now), key=lambda x: x[0]): soon_done.remove(x); x[1]()
        while pending: fn, a = pending.pop(0); threads.append(Thread(fn, a, "callback"))
        while born: fn, a = born.pop(0); threads.append(Thread(fn, (a,), "thread at %x" % fn))
        ran = False
        for t in list(threads):
            if t in threads and (t.wake <= now or (t.on and t.on())):
                then, t.on, t.then = t.then, None, None
                run(t, then() if then else None); ran = True
        for i, t in list(timers.items()):
            if t[1] <= now: t[1] = now + t[0]; w32(SCRATCH + 128, i); call(u32(u32(t[2]) + 24), t[2], SCRATCH + 128)
        if updates: updates = 0; frames_seen[0] += 1; emit("afterRendering()"); emit("frameSwapped()"); now += GPU.lost; GPU.lost = 0
        if ran and any(t.wake <= now or (t.on and t.on()) for t in threads) or born or pending: continue
        if now >= end: return
        soon = [end] + [t.wake for t in threads if t.wake > now] + [t[1] for t in timers.values() if t[1] > now] + [x[0] for x in soon_done]
        soon += [Decoder.ready] * (Decoder.ready > now)
        now = max(now + .01, min(soon))


def until(what, ms=20000):
    end = now + ms
    while now < end and not what(): advance(50)
    return bool(what())


def place(state):
    global layout
    layout = {2: (0, 0, 0, 0, 0, 0, 2), 3: (8, 320, 748, 576, 8, 499, 3), 4: (10, 56, 748, 856, 10, 56, 4)}[state]
    emit("notifyWillSetWidgetState()"); advance(100); emit("notifyDidSetWidgetState()")


def the_log():
    d = real(HOME + "data\\out")
    return "".join(open(os.path.join(d, f), encoding="latin-1", newline="").read() for f in sorted(os.listdir(d)) if re.match(r"view-\d+\.log", f))


fails = []


def check(what, ok, detail=""):
    print(("ok    " if ok else "FAILED") + " " + what + ("" if ok else "   " + str(detail)))
    if not ok: fails.append(what)


def start(before=lambda: None, opened=True):
    """opened: by a tap; else the unit has started the app by itself"""
    global gui, layout
    os.makedirs(real("\\HDD7\\Qt"));
    for old in ("SD2#APL#DiPO.exe", "programs.txt", "copy-0001.log"): put(HOME + "data\\out\\" + old, b"old")
    layout = (8, 320, 748, 576, 8, 499, 3)
    cmd = alloc(256); wput(cmd, '0x00000004 0x000000EC "" "" %d:3:1:0:0x0a:2' % (not opened))
    if STORY not in ("directfresh@3.0", "directfresh"): put(HOME + "data\\direct-known")      # Mjolnir has direct drawing on from the first start, and its stories expect that. Here it is off until the driver wants it: directfresh
    Car.begin(); before()
    gui = Thread(base + entry, (1, 0, cmd), "first thread")
    check(EXE + " starts", run(gui) == "exec")
    advance(3500)


press = lambda what, value: emit("command(int,int)", what, value)
now_is = lambda *names: tuple(props.get(n) for n in names)
place_of = lambda x, y, w, h: (x, 1024 - y - h, w, h)              # OpenGL counts from the bottom
picture_size = lambda: struct.unpack_from("<6I", Car.mem, Car.CLIENT + 0x160)
told = lambda: struct.unpack_from("<4I", Car.mem, Car.TOLD + 0x18)      # what each further iPhone gets


def connected(first_size=True):
    """full view, and an iPhone connected; first_size False: before the app was started"""
    start(before=(lambda: None) if first_size else Car.connect); place(4); advance(900)
    if first_size: check("the size is set", now_is("car", "size") == (1, 2) and picture_size() == Car.OURS, (props, picture_size())); Car.connect(); advance(1200)


def live(where=(10, 56, 748, 856)):
    drawn.pop("at", None); press(2, 1); advance(250)
    check("the page says that it asks", props["live"] == 1, props)
    check("the picture comes, in its place", until(lambda: "at" in drawn, 5000) and drawn["at"] == place_of(*where) and now_is("live", "pictureHeight") == (2, where[3]), (drawn, props))


def show():
    connected()
    check("shown on the page: size and iPhone", now_is("car", "size", "live") == (2, 2, 0), props)
    check("only this run's log is there", sorted(os.listdir(real(HOME + "data\\out"))) == ["view-0001.log"])
    check("nothing is said to the unit unasked", not Car.says and not any(a < 0x200000 for a, n in Car.written), (Car.says, Car.written))
    live(); advance(20000)
    check("the unit is told once that CarPlay is on the screen, and its menu is not asked to switch", Car.says == [3] and not Car.asked_menu, (Car.says, Car.asked_menu))
    check("and still knows what the menu itself said", Car.get(Car.STATUS) == Car.OTHER)
    check("the unit's player gets none of the large pictures, and goes on waiting", Car.played == 0 and Car.player == "waits" and Car.lost == 0, (Car.played, Car.player, Car.lost))
    n = len(Decoder.given)
    check("every picture reaches the decoder, whole and in order, also over the end of the ring", n > 550 and Decoder.given == Car.sent[:n] and len(Car.sent) - n < 4, (n, len(Car.sent)))
    # how fast it is on the screen is the video plane's matter here: tests/graph30_test.c
    area = (10, 56, 748, 856)
    check("touches are taken where the picture is", struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == area == struct.unpack_from("<4I", Car.mem, Car.THREAD + 0xF0))
    Car.touch(5, (110, 156), (110, 156)); advance(3); press(3, 1); advance(300)
    check("a short tap", Car.touches == [(1, 100, 100), (0, 100, 100)] and Car.fingers == [5], (Car.touches, Car.fingers))
    Car.touches.clear(); way = [(200 + 5 * i, 700 - 10 * i) for i in range(40)]
    Car.touch(5, *way); advance(25); press(3, 1); advance(600)
    check("a swipe of the same finger, from its very start, and nothing of the tap", Car.touches == [(int(i < 39), x - 10, y - 56) for i, (x, y) in enumerate(way)], Car.touches)
    Car.touches.clear(); press(3, 1); advance(1000); check("a press that the unit does not have does nothing", not Car.touches and len(Car.fingers) == 2)
    place(3); advance(1500)
    check("away from full view the car takes the screen back, and the phone stops", Car.says == [3, Car.OTHER] and Car.get(Car.SCREEN + 0x1C) == 0 and not Car.stream and Car.get(Car.STATUS) == Car.OTHER, Car.says)
    check("the touches' place is as before", struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == (10, 424, 748, 480) and Decoder.freed == 1 and props["live"] == 0)
    place(4); check("back in full view it goes on by itself", until(lambda: props["live"] == 2, 5000) and Car.says == [3, Car.OTHER, 3])
    os.makedirs(real("\\UH1")); place(3); advance(7000); check("nothing is written to a stick", not os.listdir(real("\\UH1")))
    check("DiPO.exe is called with both signals, and let go at once", not Car.waits and max(int(x) for x in re.findall(r"(?:done|taken in) after (\d+) ms", the_log())) < 20, re.findall(r".* after \d+ ms", the_log()))
    Car.unplug(); advance(600)
    check("the player was let go", Car.player == "none")
    place(2); advance(500)
    check("as a small tile it has its name", "Nordlys" in tiles and not [t for t in tiles if t not in ("", "Nordlys")], tiles)


def soft():
    connected(); live(); advance(3000)
    check("the unit has no decoder for us: every picture is decoded by the program itself, to the last bit", shown == WANT, (len(shown), [a == b for a, b in zip(shown, WANT)]))
    check("the unit's own is left alone", not Decoder.comp and "ERROR" not in the_log())
    place(3); advance(1500); shown.clear(); place(4)
    check("it stops and begins again", until(lambda: len(shown) == len(WANT), 5000) and shown == WANT and props["live"] == 2, (len(shown), props))
    check("the car allowed the phone to take the screen once, and that was enough", Car.relaxed == 1, Car.relaxed)
    Car.unplug(); advance(1500); shown.clear(); Car.connect()
    check("the next iPhone is allowed too", until(lambda: len(shown) == len(WANT), 6000) and Car.relaxed == 2, (len(shown), Car.relaxed))
    place(3); advance(1500); shown.clear(); press(25, 1); place(4)
    check("with a third processor it is the same picture", until(lambda: len(shown) == len(WANT), 6000) and shown == WANT, len(shown))
    check("and what else runs goes first", re.findall(r"(\d) pictures at a time, priority (\d+)", the_log())[-2:] == [("2", "251"), ("3", "252")], re.findall(r".* pictures at a time.*", the_log()))


def hurt():
    connected(); live()
    check("after a broken picture the phone is asked for a new beginning, soon", until(lambda: len(shown) > 20, 3000), (len(shown), props))
    check("and nothing is shown that is built on the broken one", shown == WANT[:1] + WANT[:len(shown) - 1], shown)


def lag():
    connected(); live(); advance(20000)
    asked = len(Car.asked_phone)
    check("the processor is too slow: it begins anew each time, and is not given up", props["live"] in (1, 2) and 1 < asked < 6 and len(shown) > 240, (asked, len(shown), props))
    check("the log says how much of each processor is left", "idle 19% 39% 60% 80%" in the_log(), re.findall("processors used.*", the_log()))
    check("what is left of the old stream is not taken for the new one", "the stream has ended" not in the_log())


def late():
    connected(); Car.slow = 4000; press(2, 1)
    check("DiPO.exe is late when the phone is to be allowed: it is not asked, as it would refuse", until(lambda: props["live"] == -2, 8000) and not Car.asked_phone and not Car.asked_menu, (props, Car.asked_phone))
    advance(5000); check("the car has the screen, and the menu's word is as it was", Car.get(Car.SCREEN + 0x1C) == 0 and Car.get(Car.STATUS) == Car.OTHER)
    live()
    place(3); advance(1500); Car.never = True; Car.put(Car.SCREEN + 8, 3, 500, 0, 0, 500)      # as a refusal leaves it
    place(4); check("after a refusal the phone is allowed again", until(lambda: props["live"] == 2, 5000), props)


def slow():
    connected(); live(); advance(1500); Car.slow = 4000; place(3); advance(12000)
    check("DiPO.exe is late when the screen is given back: it is given back all the same", Car.get(Car.SCREEN + 0x1C) == 0 and not Car.stream, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS), Car.stream))


def menu_interrupts(when):
    """the menu says "camera" right after our "something else" """
    said = Car.said
    def both(v):
        said(v)
        if v == Car.OTHER and Car.said is both: Car.said = said; said(0)
    Car.said = both; when()


def race():
    connected(); live(); advance(1500); menu_interrupts(lambda: place(3)); advance(5000)
    check("the camera comes just as the screen is given back: the menu's word stays", Car.camera_on(), (Car.get(Car.STATUS), Car.says))
    Car.menu(3); advance(3000); check("and after it the car's own page does not come", not Car.asked_menu and not Car.stream, (Car.asked_menu, Car.says))


def race2():
    connected(); menu_interrupts(lambda: press(2, 1)); advance(5000)
    check("the camera comes just as the phone is to be allowed: its word stays, and CarPlay does not come over it", Car.camera_on() and not Car.asked_phone and props["live"] == 1, (Car.get(Car.STATUS), props))
    Car.menu(Car.OTHER); check("after it the picture comes", until(lambda: props["live"] == 2, 6000), props)


def camera_at(where, value, when, skip=0):
    """the camera comes right before the app writes that; DiPO.exe has noted it by then"""
    left = [skip]
    def look(a, new):
        if a != where or struct.unpack("<I", new)[0] != value: return
        if left[0]: left[0] -= 1; return
        Car.before_write = None; Car.said(0)
    Car.before_write = look; when(); advance(3000)
    check("the camera came at that moment", Car.before_write is None)
    check("it stays noted, and nothing is asked of the phone", Car.camera_on() and not Car.stream and props["live"] == 1, (Car.get(Car.STATUS), Car.get(Car.SCREEN + 0x1C), Car.says, props))
    Car.menu(Car.OTHER); check("after it the picture comes", until(lambda: props["live"] == 2, 9000) and not Car.asked_menu, props)


def race3(): connected(); camera_at(Car.SCREEN + 0x1C, 3, lambda: press(2, 1))      # the first thing that is written
def race4(): connected(); camera_at(Car.STATUS, 3, lambda: press(2, 1))              # to make "something else" news
def race5(): connected(); camera_at(Car.SCREEN + 0x1C, 3, lambda: press(2, 1), 1)   # right before the phone is asked
def race6(): connected(); camera_at(Car.STATUS, Car.OTHER, lambda: press(2, 1), 1)  # when the phone has been asked, and the menu's word is put back
def race7(): connected(); camera_at(Car.ASK_KIND, 0, lambda: press(2, 1))            # between that and our word


def overtaken():
    """the camera comes after the last look at the menu's word (every 40 ms) and before the phone is asked"""
    connected(); live(); advance(6000); before = [0]; Car.menu(2); until(lambda: props["live"] == 1, 1000)
    def look(a):
        if a == Car.STATUS and before[0] != Car.SESSION: Car.at_read = None; Car.said(0)      # not a look at everything, which reads that right before
        before[0] = a
    Car.at_read = look; advance(4000)
    check("the camera came at that moment, and the page still waits", Car.at_read is None and props["live"] == 1 and Car.camera_on(), (Car.at_read, props))
    Car.menu(Car.OTHER); check("after it CarPlay comes by itself", until(lambda: props["live"] == 2, 6000), props)


def menu_fills(v):
    """the menu fills the queue just as we look whether it has said something"""
    connected(); asked = []
    def write(a, new):
        if a == Car.ASK and new[0]: asked.append(1); Car.before_write = None; Car.at_read = read
    def read(a):
        if a == Car.STATUS: Car.at_read = None; w32(Car.QUEUE + 20, 0, v); w32(Car.QUEUE + 8, 8, 0, 1); Car.woken = Car.signalled = True; soon_done.append((now + 60, ends))
    def ends(): w32(Car.QUEUE + 16, 0); Car.signalled = True                                       # the menu ends its call
    Car.before_write = write; press(2, 1); check("the picture comes all the same", until(lambda: props["live"] == 2, 9000) and asked and Car.at_read is None, (props, Car.says))


def fills(): menu_fills(Car.OTHER)
def fills2(): menu_fills(2)


def rejoinendslow():
    """the app is closed while the iPhone takes its time: the unit's size is put back before the program ends"""
    there_before(stop_ms=12000); until(lambda: Car.lib == ["stop"], 5000); advance(100)
    timers.clear(); threads.append(gui); gui.wake, gui.then = now, lambda: 0; advance(30000)
    check("all is put back, however long it took", "exit 0" in the_log() and picture_size() == Car.UNIT and told() == Car.UNIT[:4] and Car.lib == ["stop", "start"], (picture_size(), told(), Car.lib))


def ways(best, turns):
    connected(); live(); advance(20000)
    lines = [x for x in the_log().splitlines() if "[screen]" in x]
    check("each way of handing a picture over was measured, as often as the others", len([x for x in lines if ", %d pictures: " % (19 * (18 // turns - 1)) in x]) == turns, lines)
    check("what the unit's OpenGL can do is in the log, to its end", any("can: GL_FIRST" in x for x in lines) and any(x.endswith("GL_LAST") for x in lines), lines)
    check("the quickest is kept: " + best, any("from now on: " + best in x for x in lines), lines)
    check("brightness and colour are always of the same picture", not GPU.wrong and GPU.of, GPU.wrong[:5])


def quick():
    GPU.cost = 12, 5, 3; ways("four in one, BGRA", 3)


def steady():
    GPU.cost, GPU.no_bgra = (3, 5, 0), True; ways("a point each", 2)


def small():
    connected(first_size=False)
    check("an iPhone that was there before keeps its size, touches with it, and that is said", now_is("car", "size") == (2, 1) and picture_size() == Car.UNIT and told() == Car.OURS[:4], (props, told()))
    live((10, 56 + 188, 748, 480))
    advance(300)                                       # until there is a picture, fingers() looks five times a second
    Car.touch(9, (10, 244), (757, 723)); advance(3); press(3, 1); advance(200)
    check("touches count from the small picture's corner", Car.touches == [(1, 0, 0), (0, 747, 479)], Car.touches)
    check("the unit's player gets every picture of its own size", len(Car.sent) - Car.played < 2 and Car.player in ("waits", "reads"), (Car.played, len(Car.sent)))
    Car.unplug(); advance(1500)
    check("the iPhone is pulled out: now the size is set", now_is("car", "size", "live") == (1, 2, 0) and picture_size() == Car.OURS and Decoder.freed == 1 and Car.says == [3], (props, Car.says))
    Car.connect(); check("and comes back with the full size, shown at once", until(lambda: props["pictureHeight"] == 856, 6000) and drawn["at"] == place_of(10, 56, 748, 856), props)


def chosen():
    kept = lambda: open(real(HOME + "data\\settings")).read()
    connected(); check("what is chosen is told to the page", props["chosen"] == 0b01100, props)
    press(20, 1); advance(500); check("three points for two: kept, and for the next connection of the iPhone", until(lambda: told() == (1122, 1284, 134, 153), 2000) and kept() == "101100" and picture_size() == Car.OURS and props["chosen"] == 0b01101, (told(), kept(), props))
    Car.put(Car.CLIENT + 0x160, *Car.UNIT); live(); advance(1000)      # as when the app was closed and opened again
    check("an iPhone that is connected keeps the size it has, whatever is chosen", picture_size() == Car.OURS and told() == (1122, 1284, 134, 153), (picture_size(), told()))
    press(2, 0); advance(500); Car.unplug(); advance(1500); Car.connect()
    check("the iPhone gets it", until(lambda: now_is("car", "size") == (2, 2), 4000) and Car.size == (1122, 1284) and picture_size() == (1122, 1284, 134, 153, 8, 30), (Car.size, picture_size(), props))
    live(); advance(1500)
    check("its picture is drawn smaller, over the same place", drawn["at"] == place_of(10, 56, 748, 856) and Decoder.ports[1][12:14] == [1136, 1296] and GPU.size[11][1] == 1284 and 1122 <= GPU.size[11][0] <= 1152, (drawn, Decoder.ports, GPU.size))
    check("and touches are taken there", struct.unpack_from("<4I", Car.mem, Car.INPUT + 0xC) == (10, 56, 748, 856))
    press(20, 0); press(21, 1); check("back, and 60 a second", until(lambda: told() == Car.OURS[:4], 2000) and kept() == "011100" and picture_size()[0] == 1122, (told(), kept(), picture_size()))
    press(2, 0); Car.unplug(); advance(1500); check("without an iPhone the settings follow", picture_size() == Car.OURS[:5] + (60,), picture_size())
    press(23, 0); Car.connect(); advance(1500); GPU.of.clear(); live(); advance(1500); check("the plain way only", set(GPU.of) == {11, 12} and kept() == "011000", (GPU.of, kept()))


class Graph:
    """what tests/fake_graph30.c keeps"""
    KEY, COVERED, TIDY, ALONE, KEEP_AT, KEPT, ANEW, WAITING, SLOW, FAILS, IN_TURN, OWN, STUCK, OPEN_MS, GIVE_MS, TORN, CAPTURE, OTHER, WAY, DIRECT, DIRECT_SAYS, HOLDS, OPENS, GIVEN, STATE, W = 5, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 50, 52, 53, 54, 55, 58, 59, 65, 66, 68, 0, 2, 4, 10      # 56 and 57: chip_stories.py
    def opened(): return the_log().count("opening the decoder took")
    def get(i): return u32(0x71000000 + 4 * i)
    def set(i, v): w32(0x71000000 + 4 * i, v)


def covered():
    """the display goes to something else and the menu says nothing of it"""
    connected(); live(); advance(1000)
    n, opened, freed, status = len(Car.says), Graph.opened(), Decoder.freed, Car.get(Car.STATUS); Graph.set(Graph.COVERED, 1); Decoder.deaf = True; advance(25000)
    check("something else has the display: the menu and the phone are left alone, however long it takes", len(Car.says) == n and (Graph.opened(), Decoder.freed) == (opened, freed) and props["live"] == 2 and Car.get(Car.STATUS) == status, (Car.says[n:], props))
    Graph.set(Graph.COVERED, 0); Graph.set(Graph.KEY, 1)
    check("it is over: the decoder is let go", until(lambda: Decoder.freed == freed + 1, 3000), Decoder.freed); Graph.set(Graph.KEY, 0); Decoder.deaf = False
    check("and with a new one CarPlay is back by itself", until(lambda: Graph.opened() == opened + 1 and props["live"] == 2, 8000), (props, Car.says[n:]))
    check("what may have been left on the display is looked after", Graph.get(Graph.TIDY) > 100)


def coveredlong():
    """the menu says that the camera is over, and the display is not given back yet"""
    connected(); live(); advance(1000)
    n, opened = len(Car.says), Graph.opened(); Car.menu(0); Graph.set(Graph.COVERED, 1); advance(3000); Car.menu(Car.OTHER); advance(6000)
    check("the camera still has the display: nothing is asked and no decoder is opened, whatever the menu says", len(Car.says) == n and Graph.opened() == opened and props["live"] == 1, (Car.says[n:], props))
    Graph.set(Graph.COVERED, 0)
    check("the display is given back: CarPlay comes by itself", until(lambda: Graph.opened() == opened + 1 and props["live"] == 2, 8000) and Car.says[n:] == [3], (props, Car.says[n:]))


def menu():
    connected()
    w32(Car.QUEUE + 8, 4, 0, 0); soon_done.append((now + 40, lambda: w32(Car.QUEUE + 8, 8, 0, 2))); soon_done.append((now + 90, lambda: w32(Car.QUEUE + 8, 0, 0, 0)))
    live(); advance(1000)
    for name, first, wait in (("the reversing camera", 0, 5000), ("a call", 1, 3000), ("a message over the picture", 5, 2000))[:2 if MODEL else 3]:      # a 3.0 has no number for a message
        n, opened, freed = len(Car.says), Graph.opened(), Decoder.freed; Car.menu(first)
        if MODEL: check(name + ": our picture is away at once, and its decoder with it", until(lambda: Decoder.freed == freed + 1, 400), Decoder.freed)
        advance(wait)
        check(name + ": left alone", len(Car.says) == n and Car.camera_on(first) and Graph.opened() == opened, Car.says)
        Car.menu(Car.OTHER); given = len(Decoder.given); advance(4000)
        check("and after it the picture comes back", Car.says[n:] == [3] and len(Decoder.given) > given + 60 and Decoder.given[-1] in Car.sent[-3:], (Car.says[n:], len(Decoder.given) - given))
        if MODEL: check("with a new decoder", Graph.opened() == opened + 1, (opened, Graph.opened()))
    Car.car_takes(0); advance(1500)
    check("the phone gives the screen back: the page is there again", props["live"] == 0 and Car.says[-1] == 3 and Decoder.freed == (3 if MODEL else 1), (props, Car.says))
    advance(5000); check("and it stays", props["live"] == 0 and not Car.stream)
    live(); Car.menu(3); place(2); advance(1500)
    check("the unit's own CarPlay view comes: nothing is said against it", Car.says[-1] == 3 and Car.get(Car.STATUS) == 3 and Car.stream, Car.says)
    check("the menu was never asked to switch", not Car.asked_menu)


def jam():
    Car.plays = False
    connected(first_size=False); live((10, 56 + 188, 748, 480)); advance(30000)
    check("a player that does not read does not hold up the picture", len(Decoder.given) > 850 and Decoder.given == Car.sent[:len(Decoder.given)] and Car.lost < 3, (len(Decoder.given), len(Car.sent), Car.lost))
    check("said once", the_log().count("the ring is emptied") == 1)


def silent():
    Car.answers = False
    connected(); press(2, 1)
    check("DiPO.exe does not answer", until(lambda: props["live"] == -2, 8000), props)
    check("the screen's owner is as before, and the queue is free", Car.get(Car.SCREEN + 0x1C) == 0 and u32(Car.QUEUE + 16) == 0)
    advance(5000); check("it is not tried again by itself", the_log().count("the car has the screen" if MODEL else "asking the phone") == 1 and not Car.asked_phone)      # a 3.0 is not even asked, as it did not take the first call


def nothing():
    Car.phone_sends = False
    connected(); press(2, 1)
    check("the phone sends nothing: three tries, then it is said", until(lambda: props["live"] == -3, 60000) and Car.says == [3, Car.OTHER] * 3, (props, Car.says))
    check("no decoder was asked for", Decoder.comp == 0)


def gone():
    connected(); live(); Car.lives = False; running.remove("DiPO.exe"); advance(3000)
    check("DiPO.exe ends", now_is("car", "live") == (0, 0) and Decoder.freed == 1, props)
    Car.lives = True; running.insert(2, "DiPO.exe"); Car.stop(); Car.begin(); Car.connect()
    check("and is found again", until(lambda: props["car"] == 2 and props["size"] == 0, 5000), props)


def stale():
    connected(); Car.mem[Car.ASK_NOT] = 0; Car.menu(3); advance(2000)
    check("the unit's own CarPlay view has the picture", Car.stream and Car.asked_menu)
    n = len(Car.says); press(2, 1)
    check("the menu never said that it is gone: the picture is asked for anew, as it has no beginning", until(lambda: props["live"] == 2, 40000) and Car.says[n:] == [3, Car.OTHER, 3], (props, Car.says))


def back():
    start(); Car.put(Car.CLIENT + 0x160, *Car.OURS); Car.connect(); advance(700); place(4); advance(500)
    check("the app ended meanwhile, and the iPhone has the full size", now_is("car", "size") == (2, 2), props)
    live()
    check("the menu does not switch to the unit's own CarPlay", len(Car.asked_phone) == 1 and not Car.asked_menu)


def busy():
    connected(); Car.slow = 9000; press(2, 1)
    check("DiPO.exe has something else to do for nine seconds", until(lambda: props["live"] == -2, 8000), props)
    advance(9000); Car.menu(2); advance(3000)
    check("late as it is, it does not ask the phone any more, and the unit's own CarPlay does not come up", not Car.asked_phone and not Car.asked_menu and Car.get(Car.SCREEN + 0x1C) == 0, (Car.asked_phone, Car.says))
    Car.busy = now + 9000; press(2, 1)
    check("nor when it does not even take the call", until(lambda: props["live"] == -2, 8000), props)
    advance(9000); Car.menu(Car.OTHER); advance(3000); check("again nothing comes up", not Car.asked_phone and not Car.asked_menu)
    live()


def leave():
    connected(); live()
    timers.clear(); threads.append(gui); gui.wake, gui.then = now, lambda: 0; advance(3000)
    check("the page is ended: the next iPhone gets the car's own size", picture_size() == Car.UNIT and told() == Car.UNIT[:4], (picture_size(), told()))
    check("and the program does end", "exit 0" in the_log() and gui not in threads)
    check("no mark is left", not os.path.exists(real(HOME + "data\\full-try")))


def away():
    """found in review: the app is closed while no iPhone is there: the next one must not be told our size, which the unit's own player cannot show"""
    start(before=Car.connect); place(4); advance(900); press(1, 1); advance(500)
    check("the next iPhone is to get the full size", told() == Car.OURS[:4], told())
    Car.unplug(); Car.put(Car.GLOBALS, 0); advance(1500)                                     # not even a client
    timers.clear(); threads.append(gui); gui.wake, gui.then = now, lambda: 0; advance(8000)
    check("closed without an iPhone: the car's own size is noted again", told() == Car.UNIT[:4], told())


def strange():
    """what iPhones are told is not a size we know: nothing is written, and the page does not promise the full size"""
    start(before=lambda: (Car.connect(), struct.pack_into("<4I", Car.mem, Car.TOLD + 0x18, 960, 540, 1, 2))); place(4); advance(900); press(1, 1); advance(900)
    check("left alone", told() == (960, 540, 1, 2) and picture_size() == Car.UNIT and props["size"] == 0, (told(), picture_size(), props["size"]))


def replug():
    start(before=lambda: (Car.connect(), Car.unplug())); place(4); advance(900)
    check("an iPhone was there and went before the app was started: the size is set all the same", told() == Car.OURS[:4] and picture_size() == Car.OURS, (told(), picture_size()))
    press(2, 1)
    for i in range(3):
        if i: Car.unplug(); advance(1500)
        Car.connect(); check("it gets the full size, and is shown", Car.size == (748, 856) and until(lambda: props["live"] == 2 and props["pictureHeight"] == 856, 6000), (Car.size, props))
    timers.clear(); threads.append(gui); gui.wake, gui.then = now, lambda: 0; advance(8000)
    check("the page is ended: the next iPhone gets the car's own size", picture_size() == Car.UNIT and told() == Car.UNIT[:4], (picture_size(), told()))
    check("and the screen is given back before the program ends", Car.says[-1] == Car.OTHER and "exit 0" in the_log() and u32(Car.QUEUE + 16) == 0, Car.says)


def there_before(opened=False, **what):
    """an iPhone was connected before the app was there, and the page opens CarPlay by itself in full view"""
    for k, v in what.items(): setattr(Car, k, v)
    start(before=lambda: (Car.has_code(), Car.connect()), opened=opened); place(4); press(2, 2)


def as_it_was(): return Car.get(Car.KEY) == Car.BUTTON and not os.path.exists(real(HOME + "data\\rejoin-try"))
def full_now(ms=20000): return until(lambda: now_is("size", "live", "pictureHeight") == (2, 2, 856), ms)


def closes():
    timers.clear(); threads.append(gui); gui.wake, gui.then = now, lambda: 0; advance(16000)
    check("the page is ended: all is as it was", "exit 0" in the_log() and picture_size() == Car.UNIT and told() == Car.UNIT[:4] and as_it_was() and u32(Car.QUEUE + 16) == 0, (picture_size(), told(), the_log()[-300:]))


def rejoin():
    there_before()
    check("the page says that the iPhone connects once more", until(lambda: props["live"] == 3, 3000), props)
    check("without a cable it gets the full size, and is shown", full_now() and Car.size == (748, 856) and drawn["at"] == place_of(10, 56, 748, 856), (Car.size, props, Car.lib))
    check("its session was ended once and begun once", Car.lib == ["stop", "start"], Car.lib)
    check("DiPO.exe was waiting for the iPhone when it came", Car.notes == [2], Car.notes)
    check("DiPO.exe's pointer leads to the keys again, and no mark is left", as_it_was(), hex(Car.get(Car.KEY)))
    advance(100); check("touches count for the full size", picture_size() == Car.OURS and tap(), picture_size())      # not in the first moment: the place for touches is set a few ms after the first picture
    advance(20000); check("and not again", Car.lib == ["stop", "start"] and props["live"] == 2, Car.lib)
    Car.unplug(); advance(1500); Car.connect(); check("a cable still does it too", full_now(8000) and Car.lib == ["stop", "start"], props)
    closes()


def rejoinpause():
    """an iPhone needs time to notice that the car's CarPlay was gone"""
    there_before(); check("it is given 3.5 seconds, and shown at the first go", full_now() and Car.lib == ["stop", "start"] and 3500 <= Car.pauses[0] <= 4100, (Car.pauses, Car.lib, props))


def rejoinagain():
    """seen in a car, 27 December: the iPhone comes back and begins one more session while it is being allowed to take the screen"""
    there_before(begins=[(1300, 4)])
    check("it is allowed once more before it is asked, and shown at the first go", full_now(16000) and Car.lib == ["stop", "start"] and not Car.asked_menu and "says no" not in the_log(), (Car.lib, props))


def rejoinagain2():
    """and one right before it answers, so that it says no; three times"""
    there_before(begins=[(1300, 4)]); asked = []
    def again(): asked.append(now); len(asked) < 4 and Car.new_session(4)
    takes = Car.phone_takes; Car.phone_takes = lambda: (again(), takes())
    check("it is asked again at once, and shown at the first go", full_now(20000) and len(asked) == 4 and Car.lib == ["stop", "start"] and not Car.asked_menu, (asked, Car.lib, props))


def takes_itself(*ms, **what): Car.eager = list(ms); there_before(**what)


def rejointakes(*ms, **what):
    """seen in a car, 28 December, with an iPhone that was new to it: it took the screen 0.1 s after it had been allowed to, and the car's own page came"""
    takes_itself(*(ms or (110,)), **what); check("this app stays, and the picture comes at the first go", full_now(12000) and not Car.asked_menu and Car.lib == ["stop", "start"], (Car.asked_menu, Car.took_at, props, Car.lib))
    check("it had taken it by itself, while the screen was noted as the camera's, and was not asked", Car.took_at and Car.took_at[-1][1] == 1 and not Car.asked_phone and "has taken the screen by itself" in the_log(), (Car.took_at, Car.asked_phone))
    check("then the screen is noted as the phone's, and the menu's word as before", Car.get(Car.SCREEN + 0x1C) == 3 and Car.get(Car.STATUS) == 4, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS))); advance(300); check("touches arrive", tap(), Car.touches); closes()


def rejointakesagain():
    """as it was there: one more session had begun after the first permission"""
    rejointakes(None, 110, begins=[(1300, 4)])


def rejointakescamera(word=0):
    """the camera or a call comes in that half second"""
    takes_itself(); waits = lambda: Car.get(Car.SCREEN + 0x1C) == 1 and Car.get(Car.STATUS) == 4
    check("the screen is noted as the camera's until the phone is asked", until(waits, 12000), Car.get(Car.SCREEN + 0x1C)); advance(60); Car.menu(word); advance(1500)
    check("then it is the camera's: nothing is asked", Car.camera_on(word) and not Car.asked_phone, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS), Car.asked_phone)); advance(5000); check("and it stays so", Car.camera_on(word) and not Car.asked_phone, Car.asked_phone)
    Car.menu(Car.OTHER); check("CarPlay comes afterwards", full_now(9000) and not Car.asked_menu, (props, Car.asked_menu)); closes()


def rejointakescall(): rejointakescamera(1)


def rejointakesnew():
    """the iPhone begins a further session in that half second: DiPO.exe then tells it "never take, never borrow", as the screen is noted as the camera's"""
    takes_itself(); waits = lambda: Car.get(Car.SCREEN + 0x1C) == 1 and Car.get(Car.STATUS) == 4; check("it waits", until(waits, 12000)); advance(60); Car.new_session(4)
    check("the camera's terms", Car.get(Car.SCREEN + 0x14) == 1000, Car.get(Car.SCREEN + 0x14)); check("it is allowed once more, and shown at the first go", full_now(9000) and Car.lib == ["stop", "start"] and not Car.asked_menu and "says no" not in the_log(), (props, Car.lib)); advance(1000); closes()


def rejointakesmenu():
    """the driver opens the car's own CarPlay page in that half second"""
    takes_itself(); waits = lambda: Car.get(Car.SCREEN + 0x1C) == 1 and Car.get(Car.STATUS) == 4; check("it waits", until(waits, 12000)); advance(60); Car.menu(3); advance(40)
    check("that counts: the screen is not noted as the camera's any more", Car.get(Car.SCREEN + 0x1C) != 1 and Car.get(Car.STATUS) == 3, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS))); advance(700); check("nor later", Car.get(Car.SCREEN + 0x1C) != 1, Car.get(Car.SCREEN + 0x1C))


def rejointakesend():
    """the app is closed in that half second"""
    takes_itself(); waits = lambda: Car.get(Car.SCREEN + 0x1C) == 1 and Car.get(Car.STATUS) == 4; check("it waits", until(waits, 12000)); advance(60); closes(); check("the screen is the car's again", Car.get(Car.SCREEN + 0x1C) == 0 and Car.get(Car.STATUS) == 4, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS)))


def rejointakeslate():
    """it does so just after it has been asked: as ever"""
    takes_itself(560); check("the picture comes", full_now(12000) and not Car.asked_menu and len(Car.asked_phone) == 1, (Car.asked_menu, Car.asked_phone, props)); advance(1000); closes()


kept_at = []                                                                         # when the app has noted the screen as the camera's after a no
u32_of = lambda b: struct.unpack_from("<I", b)[0] if len(b) >= 4 else None


def saysno(yes_after=None, then=lambda: None):
    """an iPhone that says no when it is asked for the first time. yes_after: so many ms later it takes the screen by itself. Returns when it has said no: []: not yet"""
    said_no, answers = [], Car.phone_takes
    def answer(by_itself=False):
        if said_no or by_itself: return answers(by_itself)
        said_no.append(now); Car.put(0xC9134, 2)
        if Car.get(Car.SCREEN + 0x1C) in (2, 3): Car.put(Car.SCREEN + 0x1C, 0)                   # DiPO.exe notes the car as the owner; what the phone may do stays as it was (log of that car)
        if yes_after is not None: soon_done.append((now + yes_after, lambda: Car.event(Car.phone_took)))
        then()
    def look(a, new): a == Car.SCREEN + 0x1C and u32_of(new) == 1 and said_no and kept_at.append(now)
    Car.phone_takes = answer; connected(); Car.before_write = look; press(2, 1)
    return said_no


def noyes(ms=40):
    """seen in a car, 28 December, with an iPhone that had only been there for a second: it said no 453 ms after it had been asked, and took the screen 40 ms later. The car's own page came, and this app ended"""
    said_no = saysno(ms); check("this app stays, and the picture comes", full_now(9000) and not Car.asked_menu and len(said_no) == 1, (Car.asked_menu, Car.took_at, props))
    check("the screen was noted as the camera's when it took it, and it was not asked again", Car.took_at[-1][1] == 1 and len(Car.asked_phone) == 1 and "the iPhone says no" in the_log() and "has taken the screen by itself" in the_log(), (Car.took_at, Car.asked_phone))
    check("then the screen is noted as the phone's, and the menu's word as before", Car.get(Car.SCREEN + 0x1C) == 3 and Car.get(Car.STATUS) == 4, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS))); advance(300); check("touches arrive", tap(), Car.touches); closes()


def noyessoon(): noyes(12)
def noyeslate(): noyes(440)


def noyesnever():
    """it says no, and nothing more: it is asked again as ever"""
    said_no = saysno(); check("the picture comes", full_now(9000) and not Car.asked_menu and len(Car.asked_phone) == 2, (Car.asked_menu, Car.asked_phone, props)); check("half a second after the no", 480 <= Car.asked_phone[1] - said_no[0] <= 700, (Car.asked_phone, said_no)); closes()


def noyesafter():
    """its yes comes once it has been asked again: as ever"""
    saysno(600); check("the picture comes", full_now(9000) and not Car.asked_menu, (Car.asked_menu, Car.took_at, props)); advance(1000); closes()


kept_off = lambda: Car.get(Car.SCREEN + 0x1C) == 1 and Car.get(Car.STATUS) == 4


def noyescamera(word=0):
    """the camera or a call comes in the half second after the no"""
    said_no = saysno(); check("the screen is noted as the camera's at once", until(lambda: said_no and kept_off(), 9000) and kept_at[0] - said_no[0] <= 12, (said_no, kept_at)); advance(60); Car.menu(word); advance(1500)
    check("then it is the camera's: nothing is asked", Car.camera_on(word) and len(Car.asked_phone) == 1, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS), Car.asked_phone)); advance(5000); check("and it stays so", Car.camera_on(word) and len(Car.asked_phone) == 1, Car.asked_phone)
    Car.menu(Car.OTHER); check("CarPlay comes afterwards", full_now(9000) and not Car.asked_menu, (props, Car.asked_menu)); closes()


def noyescall(): noyescamera(1)


def noyesmenu():
    """the driver opens the car's own CarPlay page then"""
    said_no = saysno(); check("it waits", until(lambda: said_no and kept_off(), 9000)); advance(60); Car.menu(3); advance(40)
    check("that counts: the screen is not noted as the camera's any more", Car.get(Car.SCREEN + 0x1C) != 1 and Car.get(Car.STATUS) == 3, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS))); advance(700); check("nor later", Car.get(Car.SCREEN + 0x1C) != 1, Car.get(Car.SCREEN + 0x1C))


def noyesend():
    """the app is closed then"""
    said_no = saysno(); check("it waits", until(lambda: said_no and kept_off(), 9000)); advance(60); closes(); check("the screen is the car's again", Car.get(Car.SCREEN + 0x1C) == 0 and Car.get(Car.STATUS) == 4, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS)))


def noyescovered():
    """the display goes to something else when it says no, and the menu says nothing of it"""
    said_no = saysno(then=lambda: Graph.set(Graph.COVERED, 1)); check("it has said no", until(lambda: said_no, 9000)); advance(4000); check("it is not asked meanwhile", len(Car.asked_phone) == 1, Car.asked_phone); Graph.set(Graph.COVERED, 0); check("CarPlay comes when it is over", full_now(9000) and not Car.asked_menu, (props, Car.asked_menu)); closes()


def noyesnew():
    """a further session begins then, which may never take it: it is allowed once more"""
    said_no = saysno(); check("it waits", until(lambda: said_no and kept_off(), 9000)); advance(60); Car.new_session(4); check("the picture comes", full_now(12000) and not Car.asked_menu, (props, Car.asked_menu)); advance(1000); closes()


def by_dongle(gives=1100, takes=1290, times=1, then=lambda: None, ends=False, holds=4):
    """seen in a car, 29 December, each time an iPhone had connected without a cable, through a device in the car's USB port: when it is asked, four whole pictures of one size come within 6 ms and nothing more; none is
    seen, as the decoder still holds them. gives: so many ms after the first one the phone gives the screen back; takes: so many ms after that it takes it again by itself, None: it does not. Then its real pictures come.
    The car's own page came 0.1 s after that and ended this app. ends: what the phone may do changes with it. Returns when it has given the screen back"""
    gave, answers, Car.takes_again = [], Car.phone_takes, takes
    def lets_go():
        if not Car.phone() or not Car.whole: return
        gave.append(now); Car.whole = 0; Car.put(0xC9134, 2)
        if Car.get(Car.SCREEN + 0x1C) in (2, 3): Car.put(Car.SCREEN + 0x1C, 0); ends and Car.put(Car.SCREEN + 8, 3, 500, 0, 0, 500)
        Car.stop()
        if Car.takes_again is not None: soon_done.append((now + Car.takes_again, lambda: Car.event(Car.phone_took)))
        then()
    def answer(by_itself=False):
        begins_now = not by_itself and not Car.stream and Car.phone() and not Car.never and len(gave) < times
        if begins_now: Car.whole = 4
        answers(by_itself)
        if begins_now: soon_done.append((now + 200 + gives, lets_go)) if Car.stream else setattr(Car, "whole", 0)
    def look(a, new): a == Car.SCREEN + 0x1C and u32_of(new) == 1 and gave and kept_at.append(now)
    Car.phone_takes = answer; Car.before_write = look; Graph.set(Graph.HOLDS, holds)
    return gave


given = lambda: Graph.get(Graph.GIVEN)


def dongled(**what):
    """the page asks, and the phone has just given the screen back"""
    Decoder.none = True; Car.every = 33; connected(); gave = by_dongle(**what); press(2, 1); check("it asks, four pictures come, and none is seen", until(lambda: gave, 9000) and props["live"] == 1 and given() == 4, (gave, props, given()))
    return gave


def dongle_stays(gave, ms=9000):
    check("this app stays, and the picture comes", full_now(ms) and not Car.asked_menu, (Car.asked_menu, Car.took_at, props))
    check("the screen was noted as the camera's when it took it, and it was not asked again", Car.took_at and Car.took_at[-1][1] == 1 and "has taken the screen by itself" in the_log(), (Car.took_at, Car.asked_phone))
    check("then the screen is noted as the phone's, and the menu's word as before", Car.get(Car.SCREEN + 0x1C) == 3 and Car.get(Car.STATUS) == 4, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS)))
    advance(300); check("touches arrive", tap(), Car.touches); n = given(); advance(3000); check("and it goes on", given() > n + 60 and props["live"] == 2 and not Car.asked_menu, (given() - n, props))


def donglewith(**what):
    gave = dongled(**what); advance(100); check("noted as the camera's soon after", kept_at and kept_at[0] - gave[0] <= 60, (gave, kept_at)); what.get("takes", 1290) > 200 and check("what the decoder held is let go meanwhile, so that the page can be seen", Graph.get(Graph.STATE) == 0, Graph.get(Graph.STATE)); dongle_stays(gave)
    check("asked once", len(Car.asked_phone) == 1, Car.asked_phone); check("the page says all the time that it asks", "the phone has given the screen back" not in the_log()); closes()


def dongle(): donglewith()
def donglesoon(): donglewith(takes=80)
def donglelate(): donglewith(gives=2500, takes=2800)
def dongleterms(): donglewith(ends=True)


def dongletwice():
    """it does so once more when it is asked again: the first time it had not taken the screen in time"""
    gave = dongled(takes=None, times=2); check("asked again, and the same comes once more", until(lambda: len(gave) == 2, 12000), (gave, Car.asked_phone)); soon_done.append((now + 1290, lambda: Car.event(Car.phone_took))); dongle_stays(gave); closes()


def donglealways():
    """it never takes the screen again, however often it is asked"""
    expected_errors.add(STORY); dongled(takes=None, times=99); check("in the end the page says that no picture comes", until(lambda: props["live"] < 0, 90000) and not Car.asked_menu, (props, Car.asked_phone)); print("      asked %d times in %d s" % (len(Car.asked_phone), (now - Car.asked_phone[0]) // 1000))
    check("not without a pause in between", all(b - a > 3000 for a, b in zip(Car.asked_phone, Car.asked_phone[1:])), Car.asked_phone); check("and the screen is the car's", Car.get(Car.SCREEN + 0x1C) == 0, Car.get(Car.SCREEN + 0x1C))
    check("it is waited for twice, then no more", the_log().count("gives the screen back, ") == 2 and len(Car.asked_phone) <= 5, (the_log().count("gives the screen back, "), Car.asked_phone))
    Car.takes_again = 1290; press(2, 0); advance(300); press(2, 1); check("after a tap it is waited for again, and the picture comes", full_now(12000) and not Car.asked_menu, (props, Car.asked_menu)); closes()


def donglenever():
    """nothing more comes: after three seconds it is asked again, and then all is as ever"""
    gave = dongled(takes=None); check("the picture comes", full_now(12000) and not Car.asked_menu and len(Car.asked_phone) == 2, (Car.asked_menu, Car.asked_phone, props)); check("three seconds after it had given it back", 2900 <= Car.asked_phone[1] - gave[0] <= 3600, (Car.asked_phone, gave)); closes()


def donglethrice():
    """each time that it is asked, after the camera as well: it is waited for each time"""
    gave = dongled(times=3); check("the first time", full_now(9000) and len(gave) == 1, (gave, props))
    for n in (2, 3): advance(1000); Car.menu(0); advance(2000); Car.menu(3); check("after the camera, number %d" % n, until(lambda: len(gave) == n, 9000) and full_now(9000) and not Car.asked_menu, (gave, props, Car.asked_menu))
    closes()


def donglecamera(word=0):
    """the camera or a call comes while it is waited for, and the phone wants the screen meanwhile"""
    gave = dongled(); check("the screen is noted as the camera's", until(kept_off, 100)); advance(300); Car.menu(word); advance(3000)
    check("then it is the camera's: nothing is asked", Car.camera_on(word) and len(Car.asked_phone) == 1 and not Car.asked_menu, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS), Car.asked_phone)); advance(5000); check("and it stays so", Car.camera_on(word) and len(Car.asked_phone) == 1, Car.asked_phone)
    Car.menu(3); check("CarPlay comes afterwards", full_now(9000) and not Car.asked_menu, (props, Car.asked_menu)); closes()


def donglecall(): donglecamera(1)


def donglecovered():
    """the display goes to something else then, and the menu says nothing of it"""
    gave = dongled(takes=None, then=lambda: Graph.set(Graph.COVERED, 1)); advance(6000); check("it is not asked meanwhile", len(Car.asked_phone) == 1, Car.asked_phone); Graph.set(Graph.COVERED, 0); check("CarPlay comes when it is over", full_now(12000) and not Car.asked_menu, (props, Car.asked_menu)); closes()


def donglemenu():
    """the driver opens the car's own CarPlay page then"""
    dongled(takes=None); check("it waits", until(kept_off, 100)); advance(300); Car.menu(3); advance(40)
    check("that counts: the screen is not noted as the camera's any more", Car.get(Car.SCREEN + 0x1C) != 1 and Car.get(Car.STATUS) == 3, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS))); advance(3500); check("nor later", Car.get(Car.SCREEN + 0x1C) != 1, Car.get(Car.SCREEN + 0x1C))


def dongleend():
    """the app is closed then"""
    dongled(takes=None); check("it waits", until(kept_off, 100)); advance(300); closes(); check("the screen is the car's again", Car.get(Car.SCREEN + 0x1C) == 0 and Car.get(Car.STATUS) == 4, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS)))


def donglepulled():
    """it is pulled out of the USB port then"""
    dongled(takes=None); check("it waits", until(kept_off, 100)); advance(300); Car.unplug(); advance(600); check("that is seen at once", props["car"] == 1 and Car.get(Car.SCREEN + 0x1C) == 0, (props, Car.get(Car.SCREEN + 0x1C)))
    advance(3000); Car.connect(); check("and CarPlay comes with the next connection", full_now(12000) and not Car.asked_menu, (props, Car.asked_menu)); closes()


def donglehome():
    """the driver leaves full view then"""
    dongled(); check("it waits", until(kept_off, 100)); advance(300); place(3); advance(4000); check("this app stays, and the car's own page does not come", not Car.asked_menu and props["live"] == 0 and Car.get(Car.STATUS) == 4, (Car.asked_menu, props, Car.took_at))
    check("the screen is the car's again", Car.get(Car.SCREEN + 0x1C) == 0 and not Car.stream, Car.get(Car.SCREEN + 0x1C)); place(4); press(2, 1); check("back in full view it comes", full_now(12000) and not Car.asked_menu, props); closes()


def dongleleft(how=lambda: place(3)):
    """he leaves full view, or stops it, while it is waited for, and the phone does not take the screen again: it is not asked, as its yes would come when the screen is the car's again"""
    Car.takes_ms = 300; gave = dongled(takes=None); advance(300); began = now; how(); check("the page says so at once", until(lambda: props["live"] == 0, 500), (now - began, props)); advance(7000)
    check("the phone is not asked any more, and the car's own page does not come", len(Car.asked_phone) == 1 and not Car.asked_menu, (Car.asked_phone, Car.asked_menu)); check("the screen is the car's again", Car.get(Car.SCREEN + 0x1C) == 0 and Car.get(Car.STATUS) == 4 and not Car.stream, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS)))
    place(4); press(2, 1); check("afterwards it opens as ever", full_now(12000) and not Car.asked_menu, (props, Car.asked_menu)); closes()


def donglestop(): dongleleft(lambda: press(2, 0))


def donglestopgo():
    """he stops it, and wants it again, both while it is waited for"""
    gave = dongled(); advance(200); press(2, 0); advance(200); check("stopped", props["live"] == 0, props); press(2, 1); check("wanted again: the page says so at once", until(lambda: props["live"] == 1, 500) and now - gave[0] < 1200, props); dongle_stays(gave); closes()


def donglesilent():
    """it takes the screen again, but no stream begins until it is asked: whether it does is not known, as the car's own page came 0.4 s after that each time"""
    ordinary = Car.phone_took; expected_errors.add(STORY)
    def took():
        if not Car.phone() or Car.never: return
        owner = Car.get(Car.SCREEN + 0x1C); Car.took_at.append((now, owner)); Car.put(0xC9134, 1)
        if owner == 0: Car.asked_menu.append(True); Car.put(Car.SCREEN + 0x1C, 3)
    Car.phone_took = took; gave = dongled(); check("it takes the screen", until(lambda: Car.took_at, 3000)); Car.phone_took = ordinary
    check("the picture comes all the same", full_now(6000) and not Car.asked_menu, (props, Car.asked_menu)); print("      %d ms after it had given the screen back" % (now - gave[0])); check("asked once more, two seconds after it had taken it", len(Car.asked_phone) == 2 and 2000 <= Car.asked_phone[1] - Car.took_at[0][0] <= 3500, (Car.asked_phone, Car.took_at)); closes()


def answerslate():
    """a usual iPhone that needs three seconds to answer: it is not asked again meanwhile"""
    Decoder.none = True; Car.every = 33; Car.takes_ms = 3000; connected(); press(2, 1); check("the picture comes", full_now(12000) and not Car.asked_menu, (props, Car.asked_menu)); check("asked once", len(Car.asked_phone) == 1, Car.asked_phone); Car.takes_ms = 300; closes()


def dongleslow(ms=2500):
    """the decoder is still being opened when the phone gives the screen back"""
    Graph.set(Graph.OPEN_MS, ms); Decoder.none = True; Car.every = 33; connected(); gave = by_dongle(); press(2, 1); check("it gives the screen back", until(lambda: gave, 9000), (gave, props)); check("noted as the camera's soon after", until(lambda: kept_at, 200), kept_at); Graph.set(Graph.OPEN_MS, 100); dongle_stays(gave, 12000); closes()


def donglekilled():
    """this app was ended while the screen was noted as the camera's: at the next start that is put right"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.SCREEN + 0x1C, 1)); Decoder.none = True; Car.every = 33; connected(); press(2, 1); check("the picture comes", full_now(9000) and not Car.asked_menu, (props, Car.get(Car.SCREEN + 0x1C))); closes()


def donglelateword():
    """the camera is noted as the owner, and its word comes only half a second later: the owner is left alone meanwhile"""
    Decoder.none = True; Car.every = 33; connected(); Car.put(Car.SCREEN + 0x1C, 1); advance(500); check("the screen stays noted as the camera's", Car.get(Car.SCREEN + 0x1C) == 1 and "the camera is noted as the owner, but" not in the_log(), Car.get(Car.SCREEN + 0x1C))
    Car.menu(0); advance(2000); check("and is the camera's", Car.camera_on(0), (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS))); Car.menu(4); press(2, 1); check("CarPlay comes afterwards", full_now(9000) and not Car.asked_menu, (props, Car.asked_menu)); closes()


def donglenew():
    """a further session begins then, which may never take the screen: it is allowed once more"""
    dongled(takes=None); check("it waits", until(kept_off, 100)); advance(300); Car.new_session(4); check("the picture comes", full_now(15000) and not Car.asked_menu, (props, Car.asked_menu)); advance(1000); closes()


def donglerejoin():
    """as it was in the car: connected before the app was opened, so the session is to end once for the full size. The device in the USB port then goes away altogether, for 8 seconds"""
    Decoder.none = True; Car.every = 33; there_before(); check("the session is to end", until(lambda: Car.lib == ["stop"], 6000), Car.lib); advance(400); Car.unplug(); advance(8000); check("the page waits for it", props["car"] == 1, props)
    gave = by_dongle(); Car.connect(); check("it gives the screen back", until(lambda: gave, 12000), (gave, props)); dongle_stays(gave); check("no further restart", Car.lib == ["stop"], Car.lib); closes()


def donglehigh():
    """with the finer picture, as it was in the car as well"""
    finer(show=0); gave = by_dongle(); press(2, 1); check("it gives the screen back", until(lambda: gave, 9000), (gave, props)); check("the finer picture comes, and the car's own page does not", high_up() and not Car.asked_menu, (props, joined(), Car.asked_menu)); advance(1500); check("and stays", high_up() and not Car.asked_menu, props)


def donglesees():
    """the pictures of a usual iPhone have been seen when it gives the screen back: it is let go, as ever"""
    Decoder.none = True; Car.every = 33; connected(); press(2, 1); check("it is up", full_now(9000), props); advance(1000); Car.put(0xC9134, 2); Car.car_takes(0); advance(1500); check("the page is there again", props["live"] == 0 and Car.get(Car.SCREEN + 0x1C) == 0 and Car.says[-1] == 3, (props, Car.says)); advance(5000); check("and it is not asked again", props["live"] == 0 and len(Car.asked_phone) == 1, (props, Car.asked_phone))


def rejoinflaps():
    """the second time in that car: it came and went twice before it stayed"""
    there_before(begins=[(70, 2), (320, 4), (1400, 4), (1860, 2), (4620, 4)])
    check("it is shown when it stays, without the cable and without a further go", full_now(25000) and Car.lib == ["stop", "start"] and not Car.asked_menu, (Car.lib, props))


def refuses():
    """an iPhone that always says no"""
    connected(); takes = Car.phone_takes; Car.phone_takes = lambda: (Car.new_session(4), takes()); press(2, 1); advance(9000); quick = len(Car.asked_phone)
    check("it is asked several times, a second apart", 5 <= quick <= 8 and props["live"] == 1, (quick, props))
    check("then less often, and in the end it is said", until(lambda: props["live"] == -3, 60000) and len(Car.asked_phone) <= quick + 4 and not Car.lib, (len(Car.asked_phone), props))


def note(next_one, last, silent=0, ours=0): return bytes([next_one, last, silent, 3, ours])      # data\pauses as it is since 0.1.18: the list of pauses is the third one. ours: an iPhone that had one of our sizes, 0: not tried, 1: was given another, 2: in vain
def pause_kept(): return open(real(HOME + "data\\pauses"), "rb").read()


def rejoinpause2():
    """the search for a shorter pause: it was enough, so the next start tries a shorter one, down to the last"""
    put(HOME + "data\\pauses", note(1, 2)); there_before(needs=2900)
    check("the pause is the one that is next", full_now() and 4000 <= Car.pauses[0] <= 4600 and pause_kept() == note(2, 2, 0), (Car.pauses, Car.lib, pause_kept()))
    advance(5000); check("it counts once", pause_kept() == note(2, 2, 0) and the_log().count("was enough") == 1); Car.unplug(); advance(1500); Car.connect(); full_now(8000); check("the cable says nothing about it", the_log().count("was enough") == 1)


def rejoinpause3():
    """a car in which 0.1.15 found that 3 s are enough: they were too short in another, so there is no such pause any more"""
    put(HOME + "data\\pauses", bytes([3, 3, 0])); there_before(needs=3450); check("the shortest one of now takes its place, and stays", full_now() and 3500 <= Car.pauses[0] <= 4100 and pause_kept() == note(2, 2, 0) and "makes no sense" not in the_log(), (Car.pauses, pause_kept()))


def rejoinpausemixed():
    """0.1.17 found that 3.5 s are too short, but that was after a tap on "High resolution": such notes say nothing"""
    put(HOME + "data\\pauses", bytes([1, 1, 0, 2])); there_before(); check("it begins with 3.5 s again", full_now() and 3500 <= Car.pauses[0] <= 4100 and pause_kept() == note(2, 2) and "makes no sense" not in the_log(), (Car.pauses, pause_kept()))


def rejoinpause4():
    """too short: only the cable helps, and that one is never tried again"""
    put(HOME + "data\\pauses", note(2, 2)); there_before(needs=3950); check("the iPhone is silent: said within 17 seconds, and nothing more is tried", until(lambda: props["live"] == -5, 17000) and (advance(20000), len(Car.pauses))[1] == 1 and props["live"] == -5, (Car.pauses, Car.lib, props))
    check("from now on it is the one before, and it is noted that the iPhone is silent", pause_kept() == note(1, 1, 1) and "3500 ms was too short; the next time it is 4000" in the_log(), pause_kept())
    Car.unplug(); advance(1000); check("the cable is pulled: no more", pause_kept() == note(1, 1, 0)); press(2, 2); advance(500); Car.connect(); check("with the cable it opens by itself, in full", full_now(9000), props)


def rejoinpause5():
    put(HOME + "data\\pauses", note(1, 1)); there_before(needs=3950); check("and it stays at that", full_now() and 4000 <= Car.pauses[0] <= 4600 and pause_kept() == note(1, 1, 0), (Car.pauses, pause_kept()))


def rejoinpause6():
    """the driver pulls the cable, as nothing comes"""
    put(HOME + "data\\pauses", note(1, 2)); there_before(needs=9000); until(lambda: props["live"] == 1 and len(Car.lib) == 2, 20000); advance(1500); Car.unplug(); advance(1000)
    check("that counts as too short, too", pause_kept() == note(0, 0, 0), pause_kept()); Car.connect(); check("and with the cable it opens", full_now(9000))


def rejoinpause7():
    """the key for the home screen before anything has come, and later the cable: that is another connection"""
    put(HOME + "data\\pauses", note(1, 2)); there_before(needs=2900); until(lambda: len(Car.lib) == 2 and Car.phone(), 20000); press(2, 0); place(3); advance(3000); Car.unplug(); advance(1500); Car.connect(); advance(1500)
    place(4); press(2, 2); check("it opens, and says nothing about the pause", full_now(9000) and pause_kept() == note(1, 2) and "was enough" not in the_log(), (pause_kept(), props))


def rejoinpause8():
    """the car begins the iPhone's next session by itself, long before the pause is over"""
    put(HOME + "data\\pauses", note(1, 2)); there_before(needs=100); until(lambda: "to notice that" in the_log(), 9000); advance(500); Car.lib_start()
    check("CarPlay comes, and that says nothing about the pause", until(lambda: props["live"] == 2, 20000) and pause_kept() == note(1, 2) and Car.lib == ["stop"], (pause_kept(), Car.lib, props))


def rejoinpause9():
    """after a pause that was too short the app is started once more, and the cable has not been pulled"""
    put(HOME + "data\\pauses", note(2, 2, 1)); there_before(needs=1 << 30); check("the iPhone is silent all the same", until(lambda: props["live"] == -5, 17000), props)
    check("which says nothing about 3500 ms", pause_kept() == note(2, 2, 1) and "says nothing about 3500 ms" in the_log(), pause_kept()); Car.unplug(); advance(1000); check("until the cable is pulled", pause_kept() == note(2, 2, 0), pause_kept())


def rejoinpausewoken():
    """the cable was pulled while the app was not there, and this iPhone has our size already: it sends its picture, so it is not silent any more"""
    put(HOME + "data\\pauses", note(2, 2, 1)); put(HOME + "data\\full-phone", struct.pack("<2I", Car.ID, Car.TOLD)); size = Car.phone_takes
    Car.phone_takes = lambda: (setattr(Car, "size", (748, 856)), size()); there_before()
    check("it is shown without a pause, and that it is awake is noted", full_now() and Car.lib == [] and pause_kept() == note(2, 2, 0), (Car.lib, pause_kept(), props))

def rejoinpauseold():
    """0.1.12 had one more pause, a shorter one, which came next"""
    put(HOME + "data\\pauses", bytes([3, 4])); there_before(); check("it is the shortest one of now", full_now() and 3500 <= Car.pauses[0] <= 4100 and pause_kept() == note(2, 2, 0) and "makes no sense" not in the_log(), (Car.pauses, pause_kept()))


def rejoinpausethis():
    """a car in which 0.1.15 found that 3 s are too short, or 0.1.16 the same of 3.3 s"""
    put(HOME + "data\\pauses", bytes([2, 2, 0])); there_before(); check("it stays at 3.5 s, noted in the new way", full_now() and 3500 <= Car.pauses[0] <= 4100 and pause_kept() == note(2, 2) and "makes no sense" not in the_log(), (Car.pauses, pause_kept()))


def rejoinpausethissilent():
    """the same car, and the iPhone's cable has not been pulled since"""
    put(HOME + "data\\pauses", bytes([2, 2, 1])); there_before(needs=1 << 30); check("the iPhone is silent all the same", until(lambda: props["live"] == -5, 17000), props)
    check("which says nothing about 3.5 s", "says nothing about 3500 ms" in the_log() and "too short" not in the_log()); Car.unplug(); advance(1000); check("so they are still the next to be tried", pause_kept() == note(2, 2), pause_kept())


def rejoinpauselonger():
    """a car in which 0.1.15 found that 3.5 s are too short as well"""
    put(HOME + "data\\pauses", bytes([1, 1, 0])); there_before(); check("then nothing shorter is tried", full_now() and 4000 <= Car.pauses[0] <= 4600 and pause_kept() == note(1, 1), (Car.pauses, pause_kept()))


def rejoinpauselist():
    """a file of a later version, with another list"""
    put(HOME + "data\\pauses", bytes([1, 1, 0, 4, 0])); there_before(); check("is not used", full_now() and 3500 <= Car.pauses[0] <= 4100 and "makes no sense" in the_log(), Car.pauses)


def rejoinpausebad(): put(HOME + "data\\pauses", bytes([7, 200])); there_before(); check("a file of rubbish: as if there was none", full_now() and 3500 <= Car.pauses[0] <= 4100 and "makes no sense" in the_log(), Car.pauses)


def rejoinasked(times=1):
    """it does not hear the question, or not yet"""
    there_before(deaf_asks=times); check("it is asked again soon, and opens", full_now(14000) and Car.lib == ["stop", "start"] and the_log().count("it is asked again") == times and not Car.asked_menu, (Car.lib, props))
    check("the pause was enough", pause_kept() == note(2, 2, 0), pause_kept()); given = len(Decoder.given); advance(20000); check("and nothing more is asked", the_log().count("it is asked again") == times and props["live"] == 2 and len(Decoder.given) > given + 400, props)


def rejoinasked2(): rejoinasked(2)


def rejoinnostream():
    """it says that it has the screen, and sends nothing: asking again would only take that away"""
    there_before(phone_sends=False); check("it is not asked again, and the cable is asked for", until(lambda: props["live"] == -5, 17000) and "it is asked again" not in the_log(), props)


def rejoinaskedboth():
    """three questions are not heard, so it is kept away for longer; and then one more is not"""
    put(HOME + "data\\pauses", note(0, 0)); there_before(deaf_asks=4); check("after the longer pause it is asked as often again", full_now(45000) and Car.lib == ["stop", "start"] * 2 and the_log().count("it is asked again") == 3, (Car.lib, the_log().count("it is asked again"), props))


def cableslow():
    """an iPhone connected with the cable that takes its time: nothing was made to connect once more, so there is nothing to ask again"""
    Car.takes_ms = 3500; start(); place(4); press(2, 2); advance(500); Car.connect(); check("it is waited for, and opens", full_now(12000) and not Car.lib and "it is asked again" not in the_log(), (Car.lib, props))


def rejoinshown():
    """the unit has shown CarPlay before, and the pause was too short"""
    there_before(shown=True, needs=1 << 30); check("soon it is said that the cable is needed", until(lambda: props["live"] == -5, 17000), props); advance(20000)
    check("nothing more is tried, and the pause is a longer one from now on", Car.lib == ["stop", "start"] and props["live"] == -5 and pause_kept() == note(1, 1, 1), (Car.lib, props))
    n = the_log().count("it is asked again"); press(2, 1); check("a tap asks as often again", n == 2 and until(lambda: props["live"] == 1, 500) and until(lambda: props["live"] == -5, 12000) and the_log().count("it is asked again") == 4, (n, props))
    Car.unplug(); advance(1000); press(2, 2); advance(500); Car.connect(); check("with the cable it opens by itself, in full", full_now(9000) and len(Car.lib) == 2, props)


def rejoinshowngood(): there_before(shown=True); check("seen in a car: with a pause that is long enough it opens, and that counts", full_now() and Car.lib == ["stop", "start"] and pause_kept() == note(2, 2, 0), (Car.lib, props))


def earlytap():
    """opened by a tap: the iPhone connects once more at once, and not only in full view, which comes three seconds later"""
    start(before=lambda: (Car.has_code(), Car.connect())); check("it has begun already, on the home screen, and the page says so", Car.lib == ["stop"] and props["live"] == 3 and props["layoutState"] == 3, (Car.lib, props))
    at = float(re.search(r"([\d.]+)\s+\[step\] the iPhone's session is to end", the_log())[1]) - float(re.search(r"([\d.]+)\s+\[step\] run begins", the_log())[1]); check("at once: only an iPhone that has just connected gets a second", at < 2, at)
    place(4); press(2, 2); check("it goes on in full view, and CarPlay is there within seven seconds more", full_now(7000) and Car.lib == ["stop", "start"] and as_it_was() and Car.size == (748, 856), (Car.lib, props))
    check("the pause was a whole one, and counts", 3500 <= Car.pauses[0] <= 4100 and pause_kept() == note(2, 2, 0), (Car.pauses, pause_kept())); advance(20000); check("and not again", Car.lib == ["stop", "start"] and props["live"] == 2); closes()


def earlynot():
    start(before=lambda: (Car.has_code(), Car.connect()), opened=False); advance(20000); check("the unit has started the app by itself: the iPhone is left alone", Car.lib == [] and props["live"] == 0 and Car.says == [], (Car.lib, props))


def earlystays():
    """full view does not come after all"""
    start(before=lambda: (Car.has_code(), Car.connect())); advance(25000); check("the iPhone is back, and nobody has asked it for the screen", Car.lib == ["stop", "start"] and Car.phone() and props["live"] == 0 and not Car.stream and Car.says == [] and as_it_was() and "CarPlay is to be shown" not in the_log(), (Car.lib, props, Car.says))
    place(4); press(2, 2); check("later it opens at once, in full", full_now(4000) and Car.lib == ["stop", "start"], (Car.lib, props)); place(3); press(2, 0); advance(3000); check("and the home screen stays quiet", props["live"] == 0 and Car.lib == ["stop", "start"], props)


def earlycall():
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.CALLS + 0x224, 0x101C)); start(before=lambda: (Car.has_code(), Car.connect())); advance(20000); check("a call: the iPhone is left alone", Car.lib == [], Car.lib)
    Car.put(Car.CALLS + 0x224, 0x1000); advance(5000); check("also when it ends long after the app was opened", Car.lib == [], Car.lib)


def earlyshown():
    """the phone's picture is still on another page of the car just then"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.STATUS, 3)); start(before=lambda: (Car.has_code(), Car.connect())); advance(4000); check("the iPhone is left alone", Car.lib == [], Car.lib)


def earlyowner():
    """or it is just going from there: the menu has said so, and the screen still is the phone's"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.SCREEN + 0x1C, 3)); start(before=lambda: (Car.has_code(), Car.connect())); advance(4000); check("the iPhone is left alone", Car.lib == [], Car.lib)


def earlyhome():
    """in full view the picture was small, as a call was on; the call ends on the home screen"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.CALLS + 0x224, 0x101C)); start(before=lambda: (Car.has_code(), Car.connect())); place(4); press(2, 2); check("small", until(lambda: now_is("live", "pictureHeight") == (2, 480), 4000), props)
    press(2, 0); place(3); advance(300); Car.put(Car.CALLS + 0x224, 0x1000); advance(9000); check("the iPhone is left alone until full view comes again", Car.lib == [], Car.lib); place(4); press(2, 2); check("and then it gets the full size", full_now() and Car.lib == ["stop", "start"], (Car.lib, props))


def earlyend(): start(before=lambda: (Car.has_code(), Car.connect())); closes(); check("closed before full view came: the iPhone has its session again", Car.lib == ["stop", "start"] and Car.at_start == [480] and as_it_was() and "was enough" not in the_log(), (Car.lib, Car.at_start))


def earlylate():
    """opened without an iPhone, which comes with the cable: it has the full size from the start"""
    start(before=Car.has_code); advance(2000); Car.connect(); advance(3000); place(4); press(2, 2); check("nothing has to be done twice", full_now(5000) and Car.lib == [], (Car.lib, props))


def rejoinsilent():
    """the pause is not enough for it: it comes back, and does not answer"""
    put(HOME + "data\\pauses", note(0, 0)); there_before(needs=14000); check("it is seen soon that nothing comes, and the page still says that the iPhone connects", until(lambda: len(Car.lib) == 3, 20000) and (advance(400), props["live"])[1] == 3, (Car.lib, props))
    check("with a longer pause it is shown, without the cable", full_now(25000) and Car.lib == ["stop", "start"] * 2 and Car.pauses[1] >= 15000 and "does not answer" in the_log(), (Car.pauses, Car.lib, props))
    check("all is as it was", as_it_was() and Car.notes == [2, 2] and not Car.asked_menu, (Car.notes, Car.asked_menu)); advance(20000); check("and not again", len(Car.lib) == 4 and props["live"] == 2, Car.lib)


def rejoinmute():
    """no pause helps"""
    put(HOME + "data\\pauses", note(0, 0)); there_before(needs=1 << 30); check("within three quarters of a minute it is said that the cable is needed", until(lambda: props["live"] == -5, 45000) and Car.lib == ["stop", "start"] * 2 and as_it_was(), (Car.lib, props))
    advance(20000); check("and nothing more is tried", len(Car.lib) == 4 and props["live"] == -5, (Car.lib, props))
    press(2, 1); check("a tap asks, and says it again soon", until(lambda: props["live"] == 1, 500) and until(lambda: props["live"] == -5, 12000) and len(Car.lib) == 4, (Car.lib, props))
    Car.unplug(); advance(1000); check("unplugged: seen", props["car"] == 1); press(2, 2); advance(500); Car.connect()      # the page asks for it then, see test_page.py
    check("with the cable it opens by itself, in full", full_now(9000) and Car.size == (748, 856) and len(Car.lib) == 4, props)


def camerastaleend():
    """the same, and the app is closed before the phone has sent anything"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.STATUS, 3)); Car.phone_sends = False; start(before=Car.connect); place(4); press(2, 2)
    check("the phone is asked", until(lambda: Car.says == [3], 9000), Car.says); advance(1000); closes()
    check("closed: the car has the screen again", Car.get(Car.SCREEN + 0x1C) == 0 and Car.says == [3, Car.OTHER], (Car.says, Car.get(Car.STATUS)))


def rejoinstuck():
    """the second try cannot begin"""
    there_before(needs=1 << 30); until(lambda: len(Car.lib) == 2, 20000); advance(1000); Car.put(Car.KEY, 0x12345)
    check("another library by then: the page does not wait for ever, and asks for the cable", until(lambda: props["live"] == -5, 60000) and len(Car.lib) == 2, (Car.lib, props))


def rejoinmuteend():
    there_before(needs=1 << 30); until(lambda: len(Car.lib) == 2 and Car.phone(), 20000); advance(1000); closes()
    check("closed before it has answered: that is noted as well", open(real(HOME + "data\\full-phone"), "rb").read() == struct.pack("<3I", Car.ID, Car.TOLD + 0x100, 0x101))      # each connection has a place of its own


def rejoinunanswered(mute=True):
    """the next start after that: this iPhone was told our size, so it is not one with the unit's size, and says nothing about the pause for those"""
    put(HOME + "data\\pauses", note(2, 2)); put(HOME + "data\\full-phone", struct.pack("<3I", Car.ID, Car.TOLD, 0x101)); takes = Car.phone_takes; Car.phone_takes = lambda: (Car.lib or setattr(Car, "size", (748, 856)), takes())
    start(before=lambda: (Car.has_code(), Car.connect(), setattr(Car, "mute", mute))); place(4); press(2, 2)
    if not mute: check("it answers after all: shown at once", full_now(9000) and not Car.lib, (Car.lib, props)); return closes()
    check("silent: the page asks for the cable", until(lambda: props["live"] == -5, 25000) and not Car.lib and pause_kept() == note(2, 2), (Car.lib, props, pause_kept())); Car.phone_takes = takes
    Car.unplug(); advance(1500); Car.connect(); press(2, 1); check("and with it CarPlay comes", full_now(9000), props)


def rejoinanswered(): rejoinunanswered(False); check("and the next start knows that it has", open(real(HOME + "data\\full-phone"), "rb").read() == struct.pack("<3I", Car.ID, Car.TOLD, 1))


def rejoinmutecall():
    put(HOME + "data\\pauses", note(0, 0)); there_before(needs=14000); until(lambda: len(Car.lib) == 2 and props["live"] == 1, 20000); Car.put(Car.CALLS + 0x224, 0x101C); advance(30000)
    check("a call begins before the second try: it is waited for, however long it takes", len(Car.lib) == 2 and props["live"] == 3, (Car.lib, props))
    Car.put(Car.CALLS + 0x224, 0x1000); check("and then the iPhone gets its longer pause", full_now(30000) and len(Car.lib) == 4, (Car.lib, props))


def rejoingapcable():
    there_before(); until(lambda: "to notice that" in the_log(), 5000); advance(2000); Car.unplug(); advance(1500)
    check("the cable is pulled in the pause: it is left at that", Car.lib == ["stop"] and as_it_was() and Car.get(Car.SESSION) == 1, (Car.lib, props))
    Car.connect(); check("and it opens in full when it is back", full_now(9000) and Car.lib == ["stop"], (Car.lib, props))


def rejoingapend():
    there_before(); until(lambda: "to notice that" in the_log(), 5000); advance(1000); closes()
    check("closed in the pause: the iPhone has its session again, after the whole pause, with the car's own size", Car.lib == ["stop", "start"] and Car.pauses[0] >= 6000 and Car.at_start == [480] and as_it_was(), (Car.lib, Car.pauses, Car.at_start))


def after_the_camera(first=0, wait=5000, ms=60):
    """CarPlay is up, the camera comes, and after it the menu says "CarPlay" itself"""
    Car.takes_ms = ms; connected(); live(); advance(1500); freed = Decoder.freed; Car.menu(first); until(lambda: Decoder.freed == freed + 1, 400); advance(wait)
    n = len(Car.says); Car.menu(3); return n


def cameraback():
    for first, name in ((0, "the camera"), (1, "a call")):
        n = after_the_camera(first) if not first else len(Car.says); opened = Graph.opened()
        if first: Car.menu(1); advance(3000); check("a call: noted as lent", Car.camera_on(1)); Car.menu(3)
        check(name + " is over: the picture is back by itself", until(lambda: Graph.opened() == opened + 1 and props["live"] == 2, 4000), (props, Car.says[n:]))
        given = len(Decoder.given); advance(3000)
        check("and stays; the menu is not asked to change to its own page, the car takes the screen, and then the phone is asked", not Car.asked_menu and Car.says[n:] == [Car.OTHER, 3] and len(Decoder.given) > given + 40 and Car.get(Car.STATUS) == Car.OTHER and Car.get(Car.SCREEN + 0x1C) == 3, (Car.asked_menu, Car.says[n:], Car.get(Car.STATUS)))
        check("touches count", tap())
    press(2, 0); advance(1500); check("a tap on stop: the car has the screen again", props["live"] == 0 and Car.get(Car.SCREEN + 0x1C) == 0 and not Car.stream and Car.get(Car.STATUS) == Car.OTHER, (props, Car.get(Car.STATUS)))
    place(2); Car.menu(3); advance(1500); check("and the car's own CarPlay page still gets the picture when it is opened", Car.stream and Car.asked_menu)


def camerapage():
    n = after_the_camera(); advance(100); place(2); advance(1500)
    check("the page goes right after the camera: the car has the screen, and the phone was not asked", not Car.stream and Car.get(Car.SCREEN + 0x1C) == 0 and Car.says[n:] == [Car.OTHER] and props["live"] == 0 and not Car.asked_menu, (Car.says[n:], props))
    place(4); check("back in full view: the picture comes", until(lambda: props["live"] == 2, 5000), (props, Car.says[n:]))
    place(2); Car.menu(Car.OTHER); advance(1500); check("something else on the screen: the car has it", not Car.stream and Car.get(Car.SCREEN + 0x1C) == 0, Car.says[n:])
    Car.menu(3); advance(1500); check("and its own CarPlay page still gets the picture when it is opened", Car.stream and Car.asked_menu)


def cameraend():
    n = after_the_camera(); advance(3000); closes()
    check("closed: the car has the screen, and the stream has ended", Car.get(Car.STATUS) == Car.OTHER and Car.get(Car.SCREEN + 0x1C) == 0 and Car.says[n:] == [Car.OTHER, 3, Car.OTHER] and not Car.stream, (Car.get(Car.STATUS), Car.says[n:]))
    Car.menu(3); advance(1500); check("so the car's own CarPlay page gets a new one", Car.stream and Car.asked_menu)


def camerastale():
    """the app is opened while "CarPlay" stands as the menu's last word from before"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.STATUS, 3)); start(before=Car.connect); place(4); press(2, 2)
    check("it is shown after a while", until(lambda: props["live"] == 2, 12000), props); n = len(Car.says); closes()
    check("closed: the car has the screen again", Car.says[n:] == [Car.OTHER] and Car.get(Car.SCREEN + 0x1C) == 0 and not Car.stream, (Car.says[n:], Car.get(Car.STATUS)))


def cameraslow():
    """the menu says that the camera is over, and the display is given back later"""
    connected(); live(); advance(1000); n, opened = len(Car.says), Graph.opened(); Car.takes_ms = 60
    Car.menu(0); Graph.set(Graph.COVERED, 1); advance(3000); Car.menu(3); advance(4000)
    check("the camera still has the display: no decoder is opened", Graph.opened() == opened and not Car.asked_menu, (Graph.opened(), Car.says[n:]))
    Graph.set(Graph.COVERED, 0); check("the display is given back: CarPlay comes by itself", until(lambda: Graph.opened() == opened + 1 and props["live"] == 2, 8000) and not Car.asked_menu, (props, Car.says[n:]))


def camerafast():
    n = after_the_camera(ms=0); advance(4000)
    check("the phone answers at once: the menu is not asked to change to its own page all the same", not Car.asked_menu and Car.says[n:] == [Car.OTHER, 3] and props["live"] == 2, (Car.says[n:], props))


def camerashort():
    """into reverse and out of it again, several times, and the camera comes back right after the menu's "CarPlay" """
    expected_errors.add(STORY)                           # our word is not taken in, as the camera came back in the same 15 ms
    Car.takes_ms = 60; connected(); live(); advance(1500)
    for stay in (60, 200, 15, 1000, 5): Car.menu(0); advance(100); Car.menu(3); advance(stay)
    Car.menu(0); advance(2000); check("the camera is on: nobody has asked the phone or the menu", Car.camera_on() and not Car.stream and not Car.asked_menu, (Car.get(Car.STATUS), Car.says))
    Car.menu(3); check("after the last time the picture is back", until(lambda: props["live"] == 2, 5000) and not Car.asked_menu, (props, Car.says))


def cameracall():
    """a call while the camera is on, then CarPlay"""
    connected(); live(); advance(1500); n = len(Car.says); Car.menu(0); advance(2000); Car.menu(1); advance(2000)
    check("the call has the screen", Car.camera_on(1) and Car.says[n:] == [], Car.get(Car.STATUS)); Car.menu(0); advance(1000); check("the camera again", Car.camera_on())
    Car.menu(2); check("the radio after it: the picture is back by itself", until(lambda: props["live"] == 2, 5000) and Car.says[n:] == [3] and not Car.asked_menu, (props, Car.says[n:]))


def cameraleave():
    """the page goes while the camera is on"""
    connected(); live(); advance(1500); n = len(Car.says); Car.menu(0); advance(2000); closes()
    check("closed: the camera is noted again, and the menu is told nothing", Car.get(Car.STATUS) == 0 and Car.get(Car.SCREEN + 0x1C) == 1 and Car.says[n:] == [], (Car.get(Car.STATUS), Car.says[n:]))
    Car.menu(3); advance(1500); check("the car's own CarPlay page is there after it as ever", Car.stream and Car.asked_menu)


def cameraleave2():
    """the page goes just when the menu has said CarPlay, which was passed over"""
    connected(); live(); advance(1500); n = len(Car.says); Car.menu(0); advance(2000); before = Car.before_write
    def write(a, new):
        if a == Car.STATUS and new[0] == 0: Car.before_write = before; Car.said(3)
    Car.before_write = write; closes(); advance(1500)
    check("the menu's word counts all the same: the car's own page gets the picture", Car.stream and Car.asked_menu and Car.says[n:] == [3], (Car.get(Car.STATUS), Car.says[n:]))


def cameraleft():
    """an app that broke off during the camera has left "CarPlay" noted; this one is opened after it"""
    def broken(mark):
        begin = Car.begin
        def left(): begin(); Car.put(Car.STATUS, 3); Car.put(Car.SCREEN + 0x1C, 1); Car.put(Car.INPUT + 0x38, mark)
        Car.begin = left
    broken(0); start(before=Car.connect); place(4); press(2, 2); advance(6000)
    check("the camera may still be on: it is waited for", props["live"] == 1 and Car.says == [], (props, Car.says))
    Car.menu(3); check("after it the picture comes", until(lambda: props["live"] == 2, 6000) and not Car.asked_menu, (props, Car.says))


def cameratired():
    """DiPO.exe needs four seconds after the camera: first for our word, then before it even looks at it"""
    connected(); live(); advance(1500)
    for late in ("its answer", "the call"):
        Car.menu(0); advance(2000); said = Car.said
        def busy(v): said(v); Car.said = said; Car.busy = now + 4000
        if late == "the call": Car.said = busy
        else: Car.slow = 4000
        Car.menu(3); check(late + " is late: the picture is back all the same", until(lambda: props["live"] == 2, 12000) and not Car.asked_menu, (props, Car.says)); advance(1500)


def cameratiredback():
    """it needs four seconds for our word, and the camera is back on by then"""
    connected(); live(); advance(1500); Car.menu(0); advance(2000); Car.slow = 4000; Car.menu(3); advance(2500); Car.menu(0); asked = len(Car.asked_phone); advance(8000)
    check("the camera's word is the last one, and nobody has asked the phone", Car.camera_on() and len(Car.asked_phone) == asked and not Car.stream and props["live"] == 1, (Car.get(Car.STATUS), Car.get(Car.SCREEN + 0x1C), Car.says, props))
    Car.menu(3); check("after it the picture is back", until(lambda: props["live"] == 2, 6000) and not Car.asked_menu, (props, Car.says))


def camerastalled():
    """the same, and it does not answer in time either"""
    connected(); live(); advance(1500); Car.menu(0); advance(2000); Car.stalls = 2400; Car.slow = 4000; Car.menu(3); advance(4000); Car.menu(0); asked = len(Car.asked_phone); advance(8000)
    check("the camera's word is the last one, and nobody has asked the phone", Car.camera_on() and len(Car.asked_phone) == asked and not Car.stream and props["live"] == 1, (Car.get(Car.STATUS), Car.get(Car.SCREEN + 0x1C), Car.says, props))
    Car.menu(3); check("after it the picture is back", until(lambda: props["live"] == 2, 6000) and not Car.asked_menu, (props, Car.says))


def cameradeaf():
    """DiPO.exe does not answer after the camera"""
    connected(); live(); advance(1500); Car.menu(0); advance(2000)
    said = Car.said
    def once(v): said(v); Car.said = said; Car.answers = False
    Car.said = once; Car.menu(3)
    check("it is said, and not tried for ever", until(lambda: props["live"] == -2, 30000), props); n = the_log().count("does not get free"); advance(5000); check("nor again", the_log().count("does not get free") == n)


def camera_home(first=0):
    """CarPlay is up, the camera comes, and the key for the home screen is pressed while it is on"""
    Car.takes_ms = 60; connected(); live(); advance(1500); Car.menu(first); advance(2000); n = len(Car.says); press(2, 0); place(3); advance(6000)      # longer than the 3 s after which "CarPlay" would be taken for the phone's
    check("on the home screen while the camera is on: no picture is asked for", props["live"] == 0 and Car.says[n:] == [] and Car.camera_on(first), (props, Car.says[n:], Car.get(Car.STATUS)))
    return n


def camerahome():
    for first, name in ((0, "the camera"), (1, "a call")):
        n = camera_home(first) if not first else len(Car.says)
        if first: Car.menu(1); advance(2000); press(2, 0); place(3); advance(1000)
        Car.menu(3); advance(4000)
        check(name + " is over: the car's own page is not called up, and the car has the screen", not Car.asked_menu and not Car.stream and Car.says[n:] == [Car.OTHER] and Car.get(Car.SCREEN + 0x1C) == 0 and props["live"] == 0 and "exit" not in the_log(), (Car.asked_menu, Car.says[n:], Car.get(Car.SCREEN + 0x1C), props))
        place(4); press(2, 2); check("and in full view CarPlay is back", until(lambda: props["live"] == 2, 6000) and not Car.asked_menu, (props, Car.says[n:])); advance(1000)
    press(2, 0); place(2); advance(1500); Car.menu(3); advance(1500); check("the car's own CarPlay page still gets the picture when it is opened", Car.stream and Car.asked_menu)


def camerahomecall():
    """on the home screen a call comes in addition to the camera, and one of the two is over first"""
    n = camera_home(); Car.menu(1); advance(2000); Car.menu(0); advance(2000); Car.menu(3); advance(4000)
    check("the car's own page is not called up after both", not Car.asked_menu and not Car.stream and Car.says[n:] == [Car.OTHER] and Car.get(Car.SCREEN + 0x1C) == 0 and props["live"] == 0, (Car.asked_menu, Car.says[n:], Car.get(Car.SCREEN + 0x1C)))
    place(4); press(2, 2); check("and in full view CarPlay is back", until(lambda: props["live"] == 2, 6000), props)


def sizefills():
    """while the iPhone draws in the upper part only, the video plane is only as high as that; unless the driver wants it black. 99: what resize.c says, in the emulator's build"""
    high = lambda: Graph.get(19); put(HOME + "data\\draw-ok"); drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(1500); check("CarPlay is large", high() == 856 and props["fills"] == 1, (high(), props)); n, opened = Graph.get(7), Graph.opened()
    press(99, 4); advance(1500); check("small: only as high as that", high() == 480, high()); press(99, 3); advance(500); check("on its way: all of it", high() == 856, high()); press(99, 4); advance(500); check("small", high() == 480, high())
    advance(20000); check("CarPlay goes on, with the same decoder", props["live"] == 2 and Graph.opened() == opened and Graph.get(7) == n + 3, (props, Graph.get(7) - n))
    press(24, 0); advance(1000); check("the driver wants it black", high() == 856 and props["fills"] == 0 and os.path.exists(real(HOME + "data\\size-black")), (high(), props)); press(24, 1); advance(1000); check("and not black", high() == 480 and props["fills"] == 1 and not os.path.exists(real(HOME + "data\\size-black")), high()); press(99, 0); advance(500); check("large again", high() == 856, high())


def callknown():
    """the page hears of a phone call, and only of a call: it comes back after one, see qml/main.qml"""
    connected(); live(); advance(1500); check("no call", props["call"] == 0, props); Car.menu(1); advance(2000); check("a call", props["call"] == 1, props)
    Car.menu(3); check("over, and the picture is back", until(lambda: props["live"] == 2 and props["call"] == 0, 6000), props); Car.menu(0); advance(2000); check("the camera is no call", props["call"] == 0 and props["hold"] == 1, props); Car.menu(3); check("and back", until(lambda: props["live"] == 2, 6000), props)
    Car.menu(1); advance(1000); place(3); advance(2000); check("full view is left during a call: that still counts", props["call"] == 1, props); Car.menu(3); advance(4000); check("over", props["call"] == 0, props); place(4); press(2, 1); check("the page asks for CarPlay again, and it is there", until(lambda: props["live"] == 2, 9000), props)


def cameraagain():
    """the camera is over and comes back at once, while the app says that the car takes the screen"""
    Car.takes_ms = 60; connected(); live(); advance(1500); Car.menu(0); advance(2000); before = Car.before_write; n = len(Car.says)
    Car.menu(3); Car.menu(0, 100); advance(3000)
    check("its word is not lost", Car.camera_on() and props["live"] == 1 and not Car.asked_menu, (Car.get(Car.STATUS), Car.says[n:], props)); Car.menu(3); check("after it the picture is back", until(lambda: props["live"] == 2, 6000) and not Car.asked_menu, (props, Car.says[n:]))


def camerahomeback():
    n = camera_home(); place(4); press(2, 2); advance(1500)
    check("back in full view, and the camera still on: it is waited for", props["live"] == 1 and Car.says[n:] == [] and Car.camera_on(), (props, Car.says[n:]))
    Car.menu(3); check("after it the picture is back", until(lambda: props["live"] == 2, 6000) and not Car.asked_menu and Car.says[n:] == [Car.OTHER, 3], (props, Car.says[n:]))


def camerahomeend():
    n = camera_home(); closes()
    check("then closed: the camera is noted again, and the menu is told nothing", Car.get(Car.STATUS) == 0 and Car.get(Car.SCREEN + 0x1C) == 1 and Car.says[n:] == [], (Car.get(Car.STATUS), Car.says[n:]))
    Car.menu(3); advance(1500); check("the car's own CarPlay page is there after it as ever", Car.stream and Car.asked_menu)


def camerahomeother():
    n = camera_home(); Car.menu(2); advance(3000)
    check("the radio after it: nothing is said, and the car has the screen", Car.says[n:] == [] and Car.get(Car.STATUS) == 2 and Car.get(Car.SCREEN + 0x1C) == 0 and props["live"] == 0, (Car.says[n:], Car.get(Car.STATUS)))


def camerahomeunplug():
    n = camera_home(); Car.unplug(); advance(1000); Car.menu(Car.OTHER); advance(2000); place(4); press(2, 2); Car.connect()
    check("the iPhone is unplugged meanwhile: the next one opens as ever", until(lambda: props["live"] == 2, 9000), (props, Car.says[n:]))


def camerahomesoon():
    """both at once: DiPO.exe has noted the camera, and the app has not looked yet"""
    Car.takes_ms = 60; connected(); live(); advance(1500); n = len(Car.says); Car.said(0); press(2, 0); place(3); advance(2000); Car.menu(3); advance(3000)
    check("the car's own page is not called up", not Car.asked_menu and not Car.stream and Car.says[n:] == [Car.OTHER], (Car.says[n:], Car.get(Car.STATUS)))


def cameraunheard():
    """the menu's word for the camera is answered, but not noted yet, just when the phone is to be asked"""
    connected(); before = Car.before_write
    def write(a, new):
        if a == Car.SCREEN + 0x1C and new[0] == 3: Car.before_write = before; Car.menu(0, 60)
    Car.before_write = write; press(2, 1); advance(3000)
    check("it is not lost: the camera has the screen, and nobody has asked the phone", Car.camera_on() and Car.says == [] and not Car.asked_phone and props["live"] == 1, (Car.get(Car.STATUS), Car.says, props))
    Car.menu(Car.OTHER); check("after it the picture comes", until(lambda: props["live"] == 2, 6000), props)


def camerasession():
    """the iPhone begins another session at the very moment in which the screen is noted as lent"""
    connected(); live(); advance(1500); before = Car.before_write
    def write(a, new):
        if a == Car.STATUS and new[0] == 3 and Car.get(Car.SCREEN + 0x1C) == 1: Car.before_write = before; Car.new_session(2); Car.new_session(4)
    Car.before_write = write; Car.menu(0); advance(2000)
    check("the camera is still there, and that is what stays noted", Car.before_write is before and Car.camera_on(0) and not Car.asked_phone[1:], (Car.get(Car.STATUS), Car.says))


def rejoinunheard():
    """the camera's word is answered, but not noted yet, just when the iPhone's session is to be ended"""
    start(before=lambda: (Car.has_code(), Car.connect()), opened=False); place(4); Car.answers = False; w32(Car.QUEUE + 16, 2); press(2, 2); until(lambda: "session is to end" in the_log(), 9000)
    w32(Car.QUEUE + 16, 0); Car.answers = True; Car.menu(0, 120); advance(3000)
    check("the word is not lost, and the session is left alone while the camera is on", Car.camera_on() and Car.lib == [], (Car.get(Car.STATUS), Car.lib))
    Car.menu(Car.OTHER); check("after it the iPhone gets the full size", full_now(30000) and Car.lib == ["stop", "start"], (Car.lib, props))


def camerarejoin():
    """the picture is small, as a call was on; the call ends while the camera is on"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.CALLS + 0x224, 0x101C)); Car.takes_ms = 60
    there_before(); check("small at first", until(lambda: now_is("live", "pictureHeight") == (2, 480), 9000), props); advance(1000)
    Car.menu(0); advance(2000); Car.put(Car.CALLS + 0x224, 0x1000); Car.menu(3)
    check("after the camera the iPhone gets the full size, and the car's own page is not called up", full_now(30000) and not Car.asked_menu and Car.lib == ["stop", "start"], (Car.asked_menu, Car.lib, props))


def lockleft():
    """the program that had the lock of DiPO.exe's queue has ended without giving it back"""
    connected(); Car.left_locked = ["QUEUE_SYNC", 1]; live(); advance(1000); check("it is ours then, and given back", Car.left_locked[1] == 0 and props["live"] == 2 and Car.says == [3], Car.says)


def ringlockleft():
    connected(first_size=False); live((10, 56 + 188, 748, 480)); Graph.set(Graph.ALONE, 1); Car.plays = False; Car.big, before = 5, Car.lost; Car.left_locked = ["DIPOQUEUELOCK", 10 ** 6]; advance(9000)
    check("the same with the lock of the pictures: the phone's stream never waits", Car.lost == before and "is emptied for it" in the_log(), (before, Car.lost))


def decoded(seed):
    """a picture as the unit's decoder leaves it: rows of 2048, 864 of brightness, then the colour"""
    row = lambda i: bytes((seed + i * 3 + k) % 251 for k in range(748)) + b"\xEE" * 1300
    uc.mem_write(DECODED, b"".join(row(i) for i in range(856)) + b"\xDD" * 2048 * 8 + b"".join(row(1000 + i) for i in range(428)))
    return b"".join(row(i)[:748] for i in range(856)), b"".join(row(1000 + i)[:748] for i in range(428))


def on_screen_is(y, uv): return drawn.get("at") == place_of(10, 56, 748, 856) and all(f in drawn for f in (0x1909, 0x190A)) and drawn[0x1909][:2] == (748, 856) and drawn[0x190A][:2] == (374, 428) and bytes(uc.mem_read(drawn[0x1909][2], len(y))) == y and bytes(uc.mem_read(drawn[0x190A][2], len(uv))) == uv
def nothing_drawn(ms=300): drawn.clear(); emit("afterRendering()"); advance(ms); emit("afterRendering()"); return "at" not in drawn


def on_plane():
    global DECODED
    Decoder.none = True; DECODED = alloc(2048 * 864 * 3 // 2); Car.takes_ms = 60; connected(); planes = decoded(1); press(2, 1)
    check("the picture is on the video plane", until(lambda: props["live"] == 2, 6000), props); Graph.set(Graph.KEEP_AT, DECODED); advance(1500); return planes


def still():
    """the last picture stays on the screen from the camera until the next one is there"""
    on_plane()
    check("nothing is copied or drawn while the picture is up", Graph.get(Graph.KEPT) == 0 and nothing_drawn())
    for n, seed in enumerate((7, 90)):
        planes = decoded(seed); drawn.clear(); Car.menu(0); until(lambda: props["live"] == 1, 1000); press(4, 1); advance(200)
        check("the camera comes: the last picture is there, point for point", on_screen_is(*planes) and Graph.get(Graph.KEPT) == n + 1, (drawn, Graph.get(Graph.KEPT)))
        decoded(200); drawn.clear(); advance(3000); emit("afterRendering()"); check("a copy: what the decoder's memory holds later does not matter", drawn.get("at") == place_of(10, 56, 748, 856), drawn)
        Car.menu(3); advance(300); emit("afterRendering()"); check("it is over, and it still is there", props["live"] == 1 and drawn.get("at") == place_of(10, 56, 748, 856), props)
        check("until the new one is", until(lambda: props["live"] == 2, 5000)); press(4, 0); check("then it is gone", nothing_drawn()); advance(1000)
    check("and touches count", tap())
    check("no mark is left", not os.path.exists(real(HOME + "data\\keep-try")) and "can be read" in the_log())
    Car.menu(0); until(lambda: props["live"] == 1, 1000); press(4, 1); advance(500); press(4, 0); advance(100); check("the page wants it no more, as after a minute: it goes", nothing_drawn())
    press(4, 1); advance(100); press(4, 0); press(2, 0); place(3); check("on the home screen it is not drawn either", nothing_drawn()); press(4, 1); check("not even if it is asked for", nothing_drawn())


def stillnot():
    on_plane()
    Car.menu(0); until(lambda: props["live"] == 1, 1000); press(4, 1); advance(500); Car.menu(3); until(lambda: props["live"] == 2, 6000); press(4, 0); advance(500)
    Graph.set(Graph.KEEP_AT, 1); drawn.clear(); Car.menu(0); until(lambda: props["live"] == 1, 1000); press(4, 1); advance(500)
    check("the next time it cannot be read: nothing is drawn, and not the old one either", nothing_drawn(), drawn)
    Car.menu(3); check("and CarPlay comes back as ever", until(lambda: props["live"] == 2, 6000) and not Car.asked_menu, props)


def stillmark():
    put(HOME + "data\\keep-try"); on_plane()
    Car.menu(0); until(lambda: props["live"] == 1, 1000); press(4, 1); advance(500)
    check("the app ended in the middle of it once: it is not done again, and the mark stays", nothing_drawn() and os.path.exists(real(HOME + "data\\keep-try")) and Graph.get(Graph.KEPT) == 0)
    Car.menu(3); check("CarPlay comes back as ever", until(lambda: props["live"] == 2, 6000), props)


def hold():
    """what the page needs to know before it goes into full view by itself"""
    connected(); live(); check("nothing is in the way", props["hold"] == 0, props); Car.menu(0); advance(500); check("the camera is", props["hold"] == 1, props)
    Car.menu(3); advance(1500); check("not any more", props["hold"] == 0, props)


def holdbad(): put(HOME + "data\\full-try"); start(before=Car.connect); advance(1000); check("the last start ended badly: full view waits for a tap", props["hold"] == 2, props)


fps_told = lambda: Car.get(Car.TOLD + 0x10)


def fps():
    connected(); live(); check("the iPhone is asked for 60 pictures a second", fps_told() == 60 and picture_size() == Car.OURS, (fps_told(), picture_size()))
    advance(5000); check("the log says how many came, and for how long the display kept them", "within a second, up to 60 are asked for" in the_log() and "of them for one refresh" in the_log()); check("and how evenly they came on", "[rhythm] from one picture to the next: one refresh 0 times, two 1 times" in the_log())
    closes()


mark = lambda name: os.path.exists(real(HOME + "data\\draw-" + name))
marks = lambda: "".join(n for n in ("30", "old", "ok", "try") if mark(n))


def drawing(every=16, **graph):
    """as on a 3.0, with the video plane; so many ms from picture to picture"""
    Decoder.none = True; Car.every = every; connected()
    for name, v in graph.items(): Graph.set(getattr(Graph, name), v)
    press(2, 1)


def drawwell():
    drawing(); check("it opens, and the pictures are drawn on a thread of their own", until(lambda: props["live"] == 2, 9000) and Graph.get(Graph.OWN) == 1, props); check("until that has gone well for a while there is a mark", marks() == "try", marks())
    p = real(HOME + "data\\draw-try"); check("it is on the disk at once, for a crash", p in at_once and p in flushed and os.path.getsize(p) == 1, (sorted(at_once), sorted(flushed)))
    advance(24000); check("then that is noted", marks() == "ok" and "all is well" in the_log(), marks()); advance(40000); check("and 60 a second stay", fps_told() == 60 and marks() == "ok" and props["live"] == 2, (fps_told(), marks()))
    check("the log says how it goes while much moves", re.search(r"while (5|6)\d a second came, (5|6)\d were shown", the_log())); closes(); check("the note stays", marks() == "ok", marks())


def drawproven():
    put(HOME + "data\\draw-ok"); drawing(); check("it has gone well once: no mark is needed any more", until(lambda: props["live"] == 2, 9000) and marks() == "ok" and fps_told() == 60, marks()); advance(1000); closes(); check("nor later", marks() == "ok")


def drawtold():
    """much moves, and every second picture is shown: an even 30, which looks good. Until 0.1.17 the app went back to the old way for that"""
    drawing(SLOW=2); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(70000); check("nothing is given up for it", fps_told() == 60 and marks() == "ok" and props["live"] == 2, (fps_told(), marks()))
    check("the log tells", len(re.findall(r"while (5|6)\d a second came, (2|3)\d were shown", the_log())) > 5); closes()


def drawcalm():
    """little moves, as most of the time: 36 a second come, and that says nothing"""
    drawing(every=28, SLOW=2); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(70000); check("so it stays at 60", fps_told() == 60 and marks() == "ok", (fps_told(), marks()))


def drawpile():
    drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(22000); Graph.set(Graph.WAITING, 30); advance(8000); Graph.set(Graph.WAITING, 2); advance(3000); check("some seconds with many that wait are nothing", marks() == "ok" and way() == 1, (marks(), way()))
    Graph.set(Graph.WAITING, 30); advance(12000); check("they pile up for long: the newest one is shown from then on, and nothing else is given up", way() == 0 and fps_told() == 60 and marks() == "ok" and "from now on the newest one is shown" in the_log(), (way(), fps_told(), marks()))
    Graph.set(Graph.WAITING, 0); Car.menu(0); advance(3000); Car.menu(Car.OTHER); check("the camera comes and goes", until(lambda: props["live"] == 2, 9000), props); advance(500); check("it stays so in this run", way() == 0, way()); advance(22000)
    Graph.set(Graph.WAITING, 30); advance(12000); check("they still pile up for long: as before, from the next connection on", fps_told() == 30 and marks() == "oldok" and props["live"] == 2 and "pile up" in the_log(), (fps_told(), marks())); Graph.set(Graph.WAITING, 0); closes()


def drawfails():
    """no picture comes up at all"""
    drawing(FAILS=1); check("it is said", until(lambda: props["live"] == -4, 20000), props); advance(1000); check("and from now on all is as before", marks() == "old" and "has not come up" in the_log(), marks())
    Graph.set(Graph.FAILS, 0); press(2, 1); check("with that it opens", until(lambda: props["live"] == 2, 9000) and Graph.get(Graph.OWN) == 0 and marks() == "old", (props, marks()))


def drawfailssoon():
    drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(3000); Graph.set(Graph.FAILS, 1); check("it fails soon", until(lambda: props["live"] == -4, 20000), props); check("that counts, too", marks() == "old", marks())


def drawearly(before=""):
    """nothing comes out of the decoder: the thread that draws has not had a picture yet, so it is not to blame"""
    if before: put(HOME + "data\\draw-" + before)
    drawing(FAILS=3); check("it is said", until(lambda: props["live"] == -4, 20000), props); advance(2000); check("nothing is given up for it", marks() == before and fps_told() == 60, (marks(), fps_told()))
    Graph.set(Graph.FAILS, 0); press(2, 1); check("the next time it opens as it should", until(lambda: props["live"] == 2, 9000) and Graph.get(Graph.OWN) == 1 and marks() == (before or "try"), (props, marks()))


def drawearlyok(): drawearly("ok")


def drawstill():
    """nothing moves any more after a few seconds, as on the iPhone's home screen"""
    drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(4000); Car.every = 10 ** 7; advance(10000); check("still being tried", marks() == "try", marks())
    advance(9000); check("after its time it has gone well, though no new picture came", marks() == "ok" and props["live"] == 2, (marks(), props))


def drawfew():
    """hardly a picture has come: that proves nothing"""
    drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); Car.every = 10 ** 7; advance(24000); check("so it is still being tried", marks() == "try" and Graph.get(Graph.GIVEN) < 90, (marks(), Graph.get(Graph.GIVEN)))


def drawfewagain():
    """the first time has shown many pictures but was left too soon, the second one shows hardly any: that proves nothing yet"""
    drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(5000); place(3); advance(3000); check("left too soon", marks() == "", marks())
    place(4); press(2, 1); check("it opens again", until(lambda: props["live"] == 2, 9000), props); Car.every = 10 ** 7; advance(24000); check("so it is still being tried", marks() == "try" and Graph.get(3) < 90, (marks(), Graph.get(3)))


def drawboth():
    """it had gone well, and the power went before the first mark was deleted for good"""
    put(HOME + "data\\draw-try"); put(HOME + "data\\draw-ok"); drawing(); check("that is no crash: it goes on as before", until(lambda: props["live"] == 2, 9000) and Graph.get(Graph.OWN) == 1 and fps_told() == 60 and marks() == "ok", (props, fps_told(), marks())); closes()


def drawnogiveup():
    """it fails within the trial, and that cannot be noted down"""
    no_file.append("draw-old"); drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(3000); Graph.set(Graph.FAILS, 1); check("it fails soon", until(lambda: props["live"] == -4, 20000), props)
    Graph.set(Graph.FAILS, 0); press(2, 1); check("this run goes on in the old way", until(lambda: props["live"] == 2, 9000) and Graph.get(Graph.OWN) == 0, props); advance(24000); closes(); check("the first mark stays, so that the next start knows", marks() == "try", marks())


def drawnomark():
    """the mark cannot be written: no trial without it"""
    no_file.append("draw-try"); drawing(); check("it opens with the old way of drawing", until(lambda: props["live"] == 2, 9000) and Graph.get(Graph.OWN) == 0, props); advance(1000)
    check("the next iPhone is asked for 30, and nothing is given up for good", fps_told() == 30 and marks() == "" and "is not tried" in the_log(), (fps_told(), marks())); closes()


def drawdiednomark():
    """the last run ended in the trial, and that cannot be noted down now"""
    Car.OURS = Car.OURS[:5] + (30,); no_file.append("draw-old"); put(HOME + "data\\draw-try"); drawing(); check("it is not tried again all the same", until(lambda: props["live"] == 2, 9000) and Graph.get(Graph.OWN) == 0 and fps_told() == 30, (props, fps_told()))
    check("and the old mark stays for the next start", marks() == "try", marks())


def drawcapture():
    """the renderer takes no pictures, so the app copies them: 30 are enough, and the thread that draws has not been tried"""
    drawing(); check("it is opened, with the mark", until(lambda: marks() == "try", 9000), marks()); Graph.set(Graph.CAPTURE, 1); check("30 a second are asked for", until(lambda: fps_told() == 30, 9000), fps_told()); check("not for good, and nothing has been proven", marks() == "" and "are copied" in the_log(), marks())


dmarks = lambda: " ".join(n for n in ("direct", "direct-ok", "direct-off", "direct-well", "direct-try") if os.path.exists(real(HOME + "data\\" + n)))
way = lambda: Graph.get(Graph.WAY)
ways = lambda: [Graph.get(Graph.WAY + 1 + i) for i in range(3)]
NEWEST, SECOND, ORDER = range(3)
DIRECT_NOT, DIRECT_REFUSED, DIRECT_SOON, DIRECT_ON, DIRECT_SLOW = range(5)
directly = lambda: Graph.get(Graph.DIRECT)


def directed(*files, says=DIRECT_ON, every=16, **graph):
    """on the video plane, drawn on a thread of its own as it has gone well before, and with direct drawing on, as it is at first. direct.c has a test of its own; here it only says what it is told to"""
    for n in ("draw-ok",) + files: put(HOME + "data\\" + n)
    drawing(every, DIRECT_SAYS=says, **graph); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(500)


def direct():
    """the pictures go into the display directly"""
    directed(); check("each picture is shown, and there is a mark", (way(), directly(), dmarks()) == (ORDER, DIRECT_ON, "direct-try") and props["direct"] == 1, (way(), directly(), dmarks(), props)); p = real(HOME + "data\\direct-try"); check("on the disk at once", p in flushed)
    advance(24000); check("it has gone well for a while: that is noted", dmarks() == "direct-well" and "gone into the display directly for" in the_log(), dmarks()); check("nothing else is given up for it", marks() == "ok" and fps_told() == 60 and props["live"] == 2, (marks(), fps_told()))
    closes(); check("it stays on", dmarks() == "direct-well" and directly() != DIRECT_REFUSED, dmarks())


def directfresh():
    """the first start of this app: direct drawing is off, unlike in Mjolnir, and a tap turns it on for good"""
    put(HOME + "data\\draw-ok"); drawing(DIRECT_SAYS=DIRECT_ON); check("it opens, and it is off", until(lambda: props["live"] == 2, 9000) and props["direct"] == 0 and directly() == DIRECT_NOT and dmarks() == "direct-off", (props, directly(), dmarks()))
    place(3); advance(1500); press(22, 1); check("a tap chooses it, and that is kept", until(lambda: props["direct"] == 1, 1500) and dmarks() == "", (props, dmarks())); place(4); press(2, 1); check("it is on with the next picture", until(lambda: props["live"] == 2 and directly() == DIRECT_ON, 9000), (props, directly())); advance(24000); check("and has gone well", dmarks() == "direct-well", dmarks()); check("the page can say so", props["smooth"] == 3 and props["carBest"] > 0, props); closes()


def directwaits():
    """the very first time: the drawing itself is tried first, so direct drawing begins with the next opening, and the page can say so"""
    drawing(DIRECT_SAYS=DIRECT_ON); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(500); check("direct drawing waits, and the page knows", props["direct"] == 1 and props["smooth"] == 1 and directly() == DIRECT_NOT, (props, directly())); advance(24000)
    place(3); advance(1500); place(4); press(2, 1); check("opened again: now it is on", until(lambda: props["live"] == 2 and directly() == DIRECT_ON, 9000), (props, directly())); advance(1000); check("and the page knows that, too", props["smooth"] == 3, props); closes()


def directoff():
    """the driver has turned it off in an earlier run: each second picture, all the time"""
    for n in ("draw-ok", "direct-off"): put(HOME + "data\\" + n)
    drawing(DIRECT_SAYS=DIRECT_ON); check("it opens", until(lambda: props["live"] == 2, 9000) and props["direct"] == 0, props); advance(40000); check("each second picture, always", (ways()[NEWEST], ways()[ORDER]) == (0, 0) and ways()[SECOND] > 1500 and directly() == DIRECT_NOT and dmarks() == "direct-off", (ways(), directly(), dmarks()))
    place(3); advance(1500); press(22, 1); check("a tap chooses it, and that is kept", until(lambda: props["direct"] == 1, 1500) and dmarks() == "", (props, dmarks())); place(4); press(2, 1); check("it begins without connecting anew", until(lambda: props["live"] == 2 and way() == ORDER, 9000) and not Car.lib and dmarks() == "direct-try", (props, Car.lib, way(), dmarks()))
    place(3); advance(1500); press(22, 0); check("another tap ends it", until(lambda: props["direct"] == 0, 1500) and dmarks() == "direct-off", (props, dmarks())); place(4); press(2, 1); check("it opens", until(lambda: props["live"] == 2, 9000), props); was = ways(); advance(20000); check("as ever again", (ways()[NEWEST], ways()[ORDER]) == (was[NEWEST], was[ORDER]) and way() == SECOND and directly() == DIRECT_NOT, (was, ways())); closes()


def directlive():
    """switched off while the picture is up"""
    directed(); check("it is on", (way(), dmarks()) == (ORDER, "direct-try"), (way(), dmarks())); press(22, 0); advance(300); check("at once as ever, and only the choice is kept", (way(), directly(), dmarks(), props["direct"], props["live"]) == (SECOND, DIRECT_NOT, "direct-off", 0, 2), (way(), directly(), dmarks(), props)); closes()


def directsoon():
    """it is wanted, but nothing could be compared yet"""
    directed(says=0); advance(30000); check("each second picture until then", (way(), directly()) == (SECOND, DIRECT_SOON) and props["direct"] == 1, (way(), directly())); check("nothing has gone well yet", dmarks() == "direct-try", dmarks())
    Graph.set(Graph.DIRECT_SAYS, DIRECT_ON); advance(500); check("now it is on, and the way changes with it", way() == ORDER, way()); advance(9000); check("it has not gone well for long yet, however long CarPlay is there", dmarks() == "direct-try", dmarks()); advance(13000); check("now it has", dmarks() == "direct-well", dmarks()); closes()


def directrefused():
    """another renderer, or the picture is not the same"""
    directed(says=DIRECT_REFUSED); check("it is taken back, the page is told, and CarPlay goes on as before", props["direct"] == 2 and dmarks() == "direct-off" and way() == SECOND and props["live"] == 2 and "cannot go into the display directly" in the_log(), (props, dmarks(), way())); check("once", the_log().count("drawn as before again") == 1)
    advance(24000); check("nothing else is given up for it", marks() == "ok" and fps_told() == 60 and props["live"] == 2 and dmarks() == "direct-off", (marks(), fps_told(), dmarks())); place(3); advance(1500); Graph.set(Graph.DIRECT_SAYS, DIRECT_ON); press(22, 1); check("a tap tries it anew", until(lambda: props["direct"] == 1, 1500) and dmarks() == "", (props, dmarks()))
    place(4); press(2, 1); check("and it goes", until(lambda: props["live"] == 2 and way() == ORDER, 9000) and dmarks() == "direct-try", (props, way(), dmarks())); closes()


def directrefusedlater():
    """it has gone well once, and then not any more"""
    directed("direct-well"); check("no mark is needed", way() == ORDER and dmarks() == "direct-well", (way(), dmarks())); advance(5000); Graph.set(Graph.DIRECT_SAYS, DIRECT_REFUSED); advance(500); check("it is taken back, with the note that it had gone well", props["direct"] == 2 and dmarks() == "direct-off" and way() == SECOND and props["live"] == 2, (props, dmarks(), way())); closes()


def directslow():
    """the first step of the renderer takes too long for each refresh"""
    directed(says=DIRECT_SLOW); check("each second picture, but still directly", (way(), directly()) == (SECOND, DIRECT_SLOW) and props["direct"] == 1, (way(), directly(), props)); advance(24000); check("that is no failure", dmarks() == "direct-well" and props["direct"] == 1, (dmarks(), props)); closes()


def directpile():
    """the pictures pile up: the newest thing is given up first, one after the other"""
    directed("direct-well"); advance(22000); Graph.set(Graph.WAITING, 30); advance(8000); Graph.set(Graph.WAITING, 2); advance(3000); check("some seconds are nothing", way() == ORDER and dmarks() == "direct-well", (way(), dmarks())); Graph.set(Graph.WAITING, 30); advance(11500)
    check("for long: no more directly", way() == SECOND and props["direct"] == 2 and dmarks() == "direct-off" and "the pictures pile up: the pictures are drawn as before" in the_log(), (way(), props, dmarks())); check("and nothing else yet", marks() == "ok" and fps_told() == 60 and props["live"] == 2, (marks(), fps_told()))
    advance(11500); check("still: the newest one", way() == NEWEST and marks() == "ok" and fps_told() == 60, (way(), marks(), fps_told())); closes()


def directdied():
    """an earlier run ended in the trial"""
    for n in ("draw-ok", "direct-try"): put(HOME + "data\\" + n)
    drawing(DIRECT_SAYS=DIRECT_ON); check("it is off, the page is told, and all is as ever", until(lambda: props["live"] == 2, 9000) and props["direct"] == 2 and dmarks() == "direct-off" and "ended while the pictures went into the display directly" in the_log(), (props, dmarks())); advance(20000); check("each second picture, always", (ways()[NEWEST], ways()[ORDER]) == (0, 0) and directly() == DIRECT_NOT, ways())


def directdiedwell():
    """it had gone well before the power went: that is no crash"""
    directed("direct-well", "direct-try"); check("it goes on", way() == ORDER and props["direct"] == 1 and dmarks() == "direct-well", (way(), props, dmarks())); closes()


def directfirst():
    """the thread that draws has not gone well yet: that comes first"""
    drawing(DIRECT_SAYS=DIRECT_ON); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(24000); check("one thing at a time, and the log says so", "another trial comes first" in the_log() and dmarks() == "" and marks() == "ok" and (ways()[NEWEST], ways()[ORDER]) == (0, 0) and props["direct"] == 1, (dmarks(), marks(), ways(), props))
    place(3); advance(1500); place(4); press(2, 1); check("the next opening has it", until(lambda: props["live"] == 2 and way() == ORDER, 9000) and dmarks() == "direct-try", (props, way(), dmarks())); closes()


def directmark():
    no_file.append("direct-try"); directed(); advance(20000); check("the mark cannot be written: it does not begin", (ways()[NEWEST], ways()[ORDER]) == (0, 0) and directly() == DIRECT_NOT and "without a mark direct drawing" in the_log() and props["live"] == 2, (ways(), props))


def directcamera():
    directed(); Car.menu(0); advance(3000); check("the camera: the ignition may go off next, so there is no mark", Car.camera_on() and dmarks() == "", (Car.get(Car.STATUS), dmarks())); Car.menu(Car.OTHER); check("CarPlay is back, and so is that", until(lambda: props["live"] == 2 and way() == ORDER, 9000) and dmarks() == "direct-try", (props, way(), dmarks())); closes()


def directleft():
    directed(); advance(3000); check("nothing is proven yet", dmarks() == "direct-try", dmarks()); closes(); check("the app is left: that is no crash", dmarks() == "", dmarks())


def directfails():
    directed(); Graph.set(Graph.FAILS, 1); check("the picture fails", until(lambda: props["live"] == -4, 20000), props); advance(300); check("it is taken back, and the thread that draws is not blamed", props["direct"] == 2 and dmarks() == "direct-off" and marks() == "ok" and fps_told() == 60, (props, dmarks(), marks(), fps_told()))


def directfailslater():
    directed("direct-well"); advance(3000); Graph.set(Graph.FAILS, 1); check("the picture fails", until(lambda: props["live"] == -4, 20000), props); check("it had gone well: a failure like any other", props["direct"] == 1 and dmarks() == "direct-well" and marks() == "ok", (props, dmarks(), marks()))


def directturn():
    """the decoder has to wait for each picture: no thread of its own, and so nothing directly"""
    directed("direct-well"); Graph.set(Graph.IN_TURN, 1); advance(2000); check("the switch goes, and nothing goes there directly", props["direct"] == -1 and directly() == DIRECT_NOT and way() == SECOND and props["live"] == 2, (props, directly(), way())); closes()


def directhigh():
    """with the finer picture"""
    put(HOME + "data\\draw-ok")
    finer("high-ok", DIRECT_SAYS=DIRECT_ON); check("it is up", high_up(), props); advance(1000); check("directly as well", way() == ORDER and dmarks() == "direct-try", (way(), dmarks())); closes()


def directhighfirst():
    """both are new: the finer picture comes first"""
    put(HOME + "data\\draw-ok")
    finer(DIRECT_SAYS=DIRECT_ON); check("it is up", high_up(), props); advance(1000); check("one thing at a time", way() == SECOND and dmarks() == "" and hmarks() == "high high-try", (way(), dmarks(), hmarks())); closes()


def directtidy():
    """0.1.22 has left the marks of its smoothness test, and 0.1.23 the one with which direct drawing was chosen"""
    for n in ("draw-ok", "direct", "test", "test-try", "test-ok", "swap-try", "swap-ok"): put(HOME + "data\\" + n)
    drawing(DIRECT_SAYS=DIRECT_ON); up = until(lambda: props["live"] == 2, 9000); advance(500); check("they say nothing any more, and are gone", up and props["direct"] == 1 and way() == ORDER and not [n for n in ("direct", "test", "test-try", "test-ok", "swap-try", "swap-ok") if os.path.exists(real(HOME + "data\\" + n))], (props, way())); closes()


def directdiednote():
    """an earlier run ended in the trial, and that cannot be noted down now"""
    for n in ("draw-ok", "direct-try"): put(HOME + "data\\" + n)
    no_file.append("direct-off"); drawing(DIRECT_SAYS=DIRECT_ON); check("it is not tried again all the same", until(lambda: props["live"] == 2, 9000) and props["direct"] == 2 and way() == SECOND and directly() == DIRECT_NOT, (props, way())); check("and the old mark stays for the next start", dmarks() == "direct-try", dmarks())


def directrefusednote():
    """it fails within the trial, and that cannot be noted down"""
    no_file.append("direct-off"); directed(says=DIRECT_REFUSED); check("this run goes on as before", props["direct"] == 2 and way() == SECOND and props["live"] == 2, (props, way())); advance(24000); closes(); check("the first mark stays, so that the next start knows", dmarks() == "direct-try", dmarks())


def directupgrade():
    """0.1.23 had it on, and it had gone well"""
    directed("direct", "direct-ok"); check("it is on, without another trial, and the old marks are gone", props["direct"] == 1 and way() == ORDER and dmarks() == "direct-well", (props, way(), dmarks())); closes()


def directupgradecut():
    """in 0.1.23 it had gone well, and the power went before the mark of the trial was deleted for good: that is no crash"""
    directed("direct", "direct-ok", "direct-try"); check("it is on, and only that it goes well is left", props["direct"] == 1 and way() == ORDER and dmarks() == "direct-well", (props, way(), dmarks())); closes()


def directupgradeold():
    """the driver had turned it off, and since then the unit draws in the old way: that is kept for later"""
    for n in ("draw-old", "direct-ok"): put(HOME + "data\\" + n)
    Car.OURS = Car.OURS[:5] + (30,); drawing(DIRECT_SAYS=DIRECT_ON); check("it opens without it", until(lambda: props["live"] == 2, 9000) and props["direct"] == -1 and dmarks() == "direct-off", (props, dmarks())); closes()


def directupgradeoff():
    """in 0.1.23 the driver had turned it off again"""
    for n in ("draw-ok", "direct-ok"): put(HOME + "data\\" + n)
    drawing(DIRECT_SAYS=DIRECT_ON); check("it stays off", until(lambda: props["live"] == 2, 9000) and props["direct"] == 0 and way() == SECOND and dmarks() == "direct-off", (props, way(), dmarks())); closes()


def directupgradetry():
    """0.1.23 ended in the trial"""
    for n in ("draw-ok", "direct", "direct-try"): put(HOME + "data\\" + n)
    drawing(DIRECT_SAYS=DIRECT_ON); check("it is off, and the page is told", until(lambda: props["live"] == 2, 9000) and props["direct"] == 2 and way() == SECOND and dmarks() == "direct-off", (props, way(), dmarks())); closes()


def directupgradenote():
    """the driver had turned it off, and that cannot be noted down now"""
    for n in ("draw-ok", "direct-ok"): put(HOME + "data\\" + n)
    no_file.append("direct-off"); drawing(DIRECT_SAYS=DIRECT_ON); check("this run tries it, with the mark of a trial", until(lambda: props["live"] == 2, 9000) and dmarks() == "direct-ok direct-try", dmarks()); closes(); check("and the next start knows what the driver wants", dmarks() == "direct-ok", dmarks())


def dueahead():
    """8 bytes come before each picture: the nanoseconds that are left until it is to be seen"""
    drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); wants = [0]; write = Car.write
    Car.write = lambda t, p: write(struct.pack("<Q", wants[0]), p)
    for ns, ms in ((16700000, 16), (33000000, 33), (0, 0), (250000000, 0), (1 << 40, 0), (16700000, 16)): wants[0] = ns; advance(200); check("%d ns: %d ms" % (ns, ms), Graph.get(Graph.WAY + 5) == ms, Graph.get(Graph.WAY + 5))
    Car.write = write; check("each picture has its times", Graph.get(Graph.WAY + 4) >= Graph.get(3) - 3, (Graph.get(Graph.WAY + 4), Graph.get(3)))


HIGH = (940, 1080, 177, 203)
hmarks = lambda: " ".join(n for n in ("high", "high-ok", "high-try") if os.path.exists(real(HOME + "data\\" + n)))
joined = lambda: tuple(Graph.get(i) for i in range(10, 16))                    # w, h, the first column, how many, the place
def high_up(ms=9000): return until(lambda: now_is("live", "size", "high") == (2, 2, 1) and joined() == (940, 1080, 0, 940, 748, 856), ms)
def usual_up(ms=25000): return until(lambda: now_is("live", "size") == (2, 2) and joined()[:2] == (748, 856), ms)


def finer(*marks_, first=None, show=2, **graph):
    """on the video plane, with the finer picture chosen in an earlier run"""
    Decoder.none = True; Car.every = 33
    for m in ("high",) + marks_: put(HOME + "data\\" + m)
    start(before=lambda: (Car.has_code(), first and first())); place(4); advance(900)
    for name, v in graph.items(): Graph.set(getattr(Graph, name), v)
    if not first: Car.connect(); advance(1200)
    if show: press(2, show)


def high():
    finer(); check("the first iPhone after the unit's start is told it, 60 a second", Car.size == HIGH[:2] and told() == HIGH and fps_told() == 60, (Car.size, told(), fps_told()))
    check("its picture comes, whole, over the same place", high_up() and struct.unpack("<4i", struct.pack("<4I", *[Graph.get(i) for i in range(16, 20)])) == (10, 56, 748, 856) and props["pictureHeight"] == 856, (props, joined()))
    check("until that has gone well for a while there is a mark, and nothing else is tried at the same time", hmarks() == "high high-try" and marks() == "", (hmarks(), marks()))
    advance(300); check("touches arrive where the finger is", lands() and lands(757, 911) and lands(11, 57), (Car.touches, Car.parts, picture_size())); check("the settings have the size of the place for that, and the next iPhone is told the finer one", picture_size()[:5] == Car.OURS[:5] and told() == HIGH, (picture_size(), told()))
    advance(24000); check("then that is noted", hmarks() == "high high-ok" and marks() == "" and "the finer picture has been up for 20 s" in the_log(), (hmarks(), marks())); check("without connecting anew", not Car.lib and props["live"] == 2, Car.lib)
    closes(); check("which iPhone has it is noted", open(real(HOME + "data\\full-phone"), "rb").read() == struct.pack("<3I", Car.ID, Car.TOLD, 2)); check("and the choice stays", hmarks() == "high high-ok", hmarks())


def reconnect():
    """the page's key: the iPhone connects once more although its size is right"""
    finer("high-ok"); check("it is up", high_up(), props); advance(25000); check("nothing by itself", not Car.lib, Car.lib); press(40, 1)
    check("it connects once more, without the cable", until(lambda: Car.lib == ["stop", "start"], 20000), (Car.lib, props)); check("and the picture is there again", high_up(20000), (props, joined())); advance(30000); check("once, not again and again", Car.lib == ["stop", "start"], Car.lib)


def highreplug():
    finer("high-ok"); check("it is up, and needs no mark any more", high_up() and hmarks() == "high high-ok", (props, hmarks())); advance(1000)
    for i in range(2):
        Car.unplug(); advance(1500); check("without an iPhone the settings are the finer size again", picture_size() == HIGH + (8, 60), picture_size()); Car.connect()
        check("the next one gets it as well", high_up() and Car.size == HIGH[:2], (props, Car.size)); advance(300); check("and touches arrive", lands(), (Car.parts, picture_size()))
    check("none had to connect anew", not Car.lib, Car.lib)


def hightap():
    """chosen on the page, while the iPhone is connected with the usual size"""
    finer(show=0); press(5, 0); advance(500); Car.unplug(); advance(1000); Car.connect(); advance(1200); press(2, 1); check("the usual picture", usual_up() and hmarks() == "" and props["high"] == 0 and fps_told() == 60, (props, hmarks(), joined())); advance(300); check("touches", lands())
    place(3); advance(1500); press(5, 1); check("a tap: the next connection is told the finer one, and that is kept", until(lambda: now_is("high", "size") == (1, 1), 1500) and told() == HIGH and hmarks() == "high", (props, told(), hmarks()))
    check("nothing happens on the home screen, and the page knows that no cable is needed", not Car.lib and props["again"] == 1, (Car.lib, props)); place(4); press(2, 2); check("in full view the iPhone connects once more, without the cable", until(lambda: props["live"] == 3, 3000), props); check("and sends the finer one", high_up(20000) and Car.lib == ["stop", "start"], (props, Car.lib, joined()))
    advance(300); check("touches arrive where the finger is", lands(), (Car.parts, picture_size()))
    place(3); advance(1500); press(5, 0); check("back again", until(lambda: now_is("high", "size") == (0, 1), 1500) and told() == Car.OURS[:4] and fps_told() == 60, (props, told())); place(4); press(2, 2)
    check("the same way", usual_up() and Car.lib == ["stop", "start"] * 2 and "high" not in hmarks().split(), (props, Car.lib, hmarks())); advance(300); check("touches", lands()); closes()


def gives_up(what, says, ms=20000):
    """the usual picture comes by itself, and nothing else is given up"""
    check(what, until(lambda: props["high"] == 2, ms), props)
    for g in (Graph.FAILS, Graph.WAITING, Graph.CAPTURE): Graph.set(g, 0)
    check("the iPhone connects once more, and the usual one is there without a tap", usual_up() and Car.lib == ["stop", "start"] and Car.size == (748, 856) and fps_told() == 60, (props, Car.lib, joined(), fps_told()))
    check("it is said, and not tried again by itself", says in the_log() and hmarks() == "" and props["high"] == 2, (hmarks(), props)); check("the way of drawing is not blamed", marks() == "try" and Graph.get(Graph.OWN) == 1, marks()); advance(300); check("touches arrive", lands(), Car.parts)


def highfails(): finer(FAILS=1); gives_up("no picture comes up", "has not come up, or has failed soon"); check("the iPhone is not asked in between, only once each time", len(Car.asked_phone) == 2, len(Car.asked_phone)); closes()
def highjoin(): finer(FAILS=2); gives_up("the filters cannot be joined", "has not come up, or has failed soon")
def highcapture(): finer(CAPTURE=1); gives_up("the renderer does not take it", "the renderer does not take the finer picture")


old_ones = ("high60-try", "high60-ok", "high60-died", "high-30")


def hightidy():
    """the marks of 0.1.20's own trial for 60 of them a second"""
    for n in old_ones: put(HOME + "data\\" + n)
    finer("high-ok"); check("they go, and say nothing: 60 are asked for", high_up() and fps_told() == 60 and not [n for n in old_ones if os.path.exists(real(HOME + "data\\" + n))], (props, fps_told()))


def highpile():
    finer("high-ok"); check("it is up", high_up() and fps_told() == 60, props); advance(22000); Graph.set(Graph.WAITING, 30); advance(6000); check("some seconds with many that wait are nothing", props["high"] == 1); gives_up("they pile up for long", "the finer pictures pile up")


def highdied():
    finer("high-try"); check("an earlier run ended in it: the usual one, and that is said", props["high"] == 2 and Car.size == (748, 856) and hmarks() == "" and "ended while the finer picture" in the_log(), (props, Car.size, hmarks()))
    check("it opens at once", usual_up(9000) and not Car.lib and fps_told() == 60 and marks() == "try", (props, marks())); place(3); advance(1500); press(5, 1); check("a tap tries it anew", until(lambda: now_is("high", "size") == (1, 1), 1500) and hmarks() == "high", (props, hmarks()))


def highwell(): finer("high-try", "high-ok"); check("it had gone well, and the power went before the mark was deleted for good: that is no crash", high_up() and hmarks() == "high high-ok", (props, hmarks()))


def highmark(): no_file.append("high-try"); finer(); gives_up("the mark cannot be written: it is not tried", "without a mark")


def highkept(kind=2, size=(940, 1080), *files):
    """the app was closed and is opened again, while the iPhone stayed connected with that size"""
    for f in files: put(HOME + "data\\" + f)
    put(HOME + "data\\full-phone", struct.pack("<3I", Car.ID, Car.TOLD, kind)); takes = Car.phone_takes; Car.phone_takes = lambda: (Car.lib or setattr(Car, "size", size), takes())
    finer("high-ok", first=Car.connect); check("it is shown at once, without connecting anew", high_up() and not Car.lib, (Car.lib, props)); advance(300); check("touches arrive", lands(), (Car.parts, picture_size()))
    closes(); check("and noted again", open(real(HOME + "data\\full-phone"), "rb").read() == struct.pack("<3I", Car.ID, Car.TOLD, 2))


def highkeptother(kind=1, size=(748, 856), files=("high", "high-ok"), finer_one=0):
    """it has the one, and the other is chosen: no iPhone that had one of our sizes has answered after a new connection in the car, so it is left as it is"""
    for f in files: put(HOME + "data\\" + f)
    put(HOME + "data\\full-phone", struct.pack("<3I", Car.ID, Car.TOLD, kind)); takes = Car.phone_takes; Car.phone_takes = lambda: (Car.size[0] in (748, 940) and Car.lib == [] and setattr(Car, "size", size), takes())
    Decoder.none = True; Car.every = 33; start(before=lambda: (Car.has_code(), Car.connect())); place(4); press(2, 2)
    check("it is shown at once as it is", until(lambda: props["live"] == 2 and joined()[:2] == size, 9000) and not Car.lib and "left as it is" in the_log(), (Car.lib, props, joined())); advance(300); check("touches arrive", lands(), (Car.parts, picture_size()))
    if finer_one: check("the finer one is watched all the same: if the app dies in it, the next start knows", hmarks() == "high-try", hmarks())
    advance(20000); check("and it stays", props["live"] == 2 and not Car.lib and props["high"] == (0 if finer_one else 1), (props, Car.lib)); Car.phone_takes = takes
    Car.unplug(); advance(1500); Car.connect(); check("with the cable it gets the chosen one", (usual_up if finer_one else high_up)(9000) and not Car.lib, (props, joined()))


def highkeptfiner(): highkeptother(2, (940, 1080), (), 1)      # run 30: the usual one was chosen again, and the app was opened anew


def hightapnote(ours=0):
    """an earlier start gave it the usual size, and the driver taps on the home screen before CarPlay has been opened: that is not passed over"""
    put(HOME + "data\\pauses", note(2, 2, 0, ours)); put(HOME + "data\\full-phone", struct.pack("<3I", Car.ID, Car.TOLD, 1)); takes = Car.phone_takes; Car.phone_takes = lambda: (Car.lib or setattr(Car, "size", (748, 856)), takes())
    Decoder.none = True; Car.every = 33; start(before=lambda: (Car.has_code(), Car.connect()), opened=False); place(3); advance(900); press(5, 1); advance(900); place(4); press(2, 2)
    if not ours: check("it is tried, as one that has one of our sizes", high_up(20000) and Car.lib == ["stop", "start"] and 6000 <= Car.pauses[0] <= 6600 and pause_kept() == note(2, 2, 0, 1), (props, Car.lib, Car.pauses, pause_kept()))


def hightapnotenot():
    hightapnote(2); check("in this car it needs its cable: what it has is shown", until(lambda: props["live"] == 2 and joined()[:2] == (748, 856), 9000) and not Car.lib and props["again"] == 0, (props, Car.lib))


SISTER = "\\HDD3\\Qt\\0x000000CB\\data\\full-phone"


def highsister():
    """Stormbreaker has just been there: the iPhone has the full size, and that app's note says so"""
    put(SISTER, struct.pack("<2I", Car.ID, Car.TOLD)); takes = Car.phone_takes; Car.phone_takes = lambda: (Car.lib or setattr(Car, "size", (748, 856)), takes())
    Decoder.none = True; Car.every = 33; there_before(); check("it is shown at once, without connecting anew", usual_up(9000) and not Car.lib and "Mjolnir gave" in the_log(), (Car.lib, props)); check("its note is left alone", os.path.exists(real(SISTER)))


def highbreaker():
    """the original Stormbreaker, which can be installed beside this app, has just been there: its note counts as Mjolnir's does, and stays"""
    his = SISTER.replace("0x000000CB", "0x000000CC"); put(his, struct.pack("<2I", Car.ID, Car.TOLD)); takes = Car.phone_takes; Car.phone_takes = lambda: (Car.lib or setattr(Car, "size", (748, 856)), takes())
    Decoder.none = True; Car.every = 33; there_before(); check("it is shown at once, without connecting anew", usual_up(9000) and not Car.lib and "Stormbreaker gave" in the_log(), (Car.lib, props)); check("its note is left alone", os.path.exists(real(his)))


def highsisterother():
    """our own note counts first"""
    put(SISTER, struct.pack("<2I", Car.ID, Car.TOLD)); highkept(); check("Stormbreaker's was not needed", "Mjolnir gave" not in the_log())


def highsisterstale():
    """its note is about another connection"""
    put(SISTER, struct.pack("<2I", Car.ID, Car.TOLD ^ 0x40)); there_before(); check("this iPhone connects once more", full_now() and Car.lib == ["stop", "start"] and "Mjolnir gave" not in the_log(), (Car.lib, props))


def highours(needs=100, ours=0):
    """a tap on the page, while the iPhone has the usual size: it is given the longest pause"""
    put(HOME + "data\\pauses", note(2, 2, 0, ours)); finer(show=0); press(5, 0); advance(500); Car.unplug(); advance(1000); Car.connect(); advance(1200); press(2, 1); check("the usual picture", usual_up(), props)
    place(3); advance(1500); Car.needs = needs; press(5, 1); check("chosen", until(lambda: now_is("high", "size", "again") == (1, 1, 0 if ours == 2 else 1), 1500), props); place(4); press(2, 2)
    if ours == 2 or needs > 6000: return
    check("it connects once more", high_up(20000) and Car.lib == ["stop", "start"] and 6000 <= Car.pauses[-1] <= 6600, (props, Car.lib, Car.pauses)); advance(1000); check("and that it can is noted; nothing else", pause_kept() == note(2, 2, 0, 1), pause_kept())


def highoursnot():
    """it stays silent, as in the car: from then on the cable is asked for at once"""
    highours(9000); check("silent: the page asks for the cable", until(lambda: props["live"] == -5, 25000) and Car.lib == ["stop", "start"], (props, Car.lib)); check("that is noted, and not held against the usual pause", pause_kept() == note(2, 2, 1, 2) and "needs its cable" in the_log(), pause_kept())
    Car.needs = 100; Car.unplug(); advance(1500); Car.connect(); press(2, 1); check("with the cable the finer one comes", high_up(12000) and pause_kept() == note(2, 2, 0, 2), (props, pause_kept()))
    place(3); advance(1500); press(5, 0); check("the next tap: the page knows that the cable is needed", until(lambda: now_is("high", "size", "again") == (0, 1, 0), 1500), props); place(4); press(2, 2); check("and what the iPhone has is shown meanwhile, at once", until(lambda: props["live"] == 2 and joined()[:2] == (940, 1080), 5000) and Car.lib == ["stop", "start"], (props, Car.lib, joined()))


def highoursstart():
    """the app had died while the iPhone had the usual size, the finer one is chosen, and this car's iPhones need the cable for that"""
    put(HOME + "data\\pauses", note(2, 2, 0, 2)); finer("high-ok", first=lambda: (Car.put(Car.CLIENT + 0x160, *Car.OURS), Car.connect(), setattr(Car, "size", (748, 856))))
    check("what the iPhone has is shown at once", until(lambda: props["live"] == 2 and joined()[:2] == (748, 856), 9000) and not Car.lib, (props, Car.lib, joined())); check("and the page does not promise more", props["again"] == 0, props)


def highourscar():
    """the same car, and an iPhone that has the unit's size: nothing has changed for that one"""
    put(HOME + "data\\pauses", note(2, 2, 0, 2)); there_before(); check("it connects once more, after the usual pause", full_now() and Car.lib == ["stop", "start"] and 3500 <= Car.pauses[0] <= 4100 and pause_kept() == note(2, 2, 0, 2), (Car.pauses, Car.lib, pause_kept()))


def highkeptold():
    """noted by 0.1.15, which had only the usual one"""
    put(HOME + "data\\full-phone", struct.pack("<2I", Car.ID, Car.TOLD)); takes = Car.phone_takes; Car.phone_takes = lambda: (Car.lib or setattr(Car, "size", (748, 856)), takes())
    Decoder.none = True; Car.every = 33; there_before(); check("it is shown at once", usual_up(9000) and not Car.lib, (Car.lib, props))


def highcrash():
    """the app ended without a word while the finer picture was up: the settings are those for touches"""
    finer("high-ok", first=lambda: (Car.put(Car.CLIENT + 0x160, *HIGH, 8, 30), Car.connect(), Car.put(Car.CLIENT + 0x160, *Car.OURS))); check("it is shown at once, without connecting anew", high_up() and not Car.lib, (Car.lib, props)); advance(300); check("touches arrive", lands(), (Car.parts, picture_size()))


def highcamera():
    finer("high-ok"); check("it is up", high_up(), props); advance(2000); Car.menu(0); advance(3000); check("the camera has the screen", props["live"] == 1, props)
    Car.menu(3); check("and the finer picture is back after it", high_up() and not Car.lib, (props, Car.lib)); advance(300); check("touches arrive", lands(), (Car.parts, picture_size()))


def highcareful():
    """the last start ended badly: a tap for the finer picture is kept, but sets no size"""
    put(HOME + "data\\full-try"); Decoder.none = True; Car.every = 33; start(before=Car.has_code); place(4); advance(900); press(5, 1); advance(900); check("kept, and nothing is written to the car", hmarks() == "high" and props["high"] == 1 and not Car.written and props["size"] == 0, (hmarks(), props, Car.written))
    press(1, 1); press(2, 1); advance(500); Car.connect(); check("a tap on Open CarPlay sets it", high_up() and Car.size == HIGH[:2], (props, Car.size))


def highcable():
    """it fails, and the iPhone cannot be made to connect once more"""
    finer("rejoin-try", show=0); press(1, 1); advance(500); Car.unplug(); advance(1000); Car.connect(); advance(1200); Graph.set(Graph.FAILS, 1); press(2, 1); check("the page asks for the cable", until(lambda: now_is("live", "high") == (-5, 2), 20000) and not Car.lib, (props, Car.lib))
    Graph.set(Graph.FAILS, 0); Car.unplug(); advance(1500); Car.connect(); advance(500); press(2, 1); check("then the usual one is there", usual_up(9000) and hmarks() == "", (props, hmarks()))


def highleft():
    finer(); check("it is up", high_up(), props); advance(3000); place(3); advance(3000); check("left after some seconds: that says nothing, and the mark goes", hmarks() == "high" and now_is("live", "high") == (0, 1), (hmarks(), props))
    place(4); press(2, 1); check("the next time it is there again", high_up() and hmarks() == "high high-try", (props, hmarks())); closes(); check("the app is closed after some seconds: no mark stays", hmarks() == "high", hmarks())


def highstuck(): finer(STUCK=1); check("it is up", high_up(), props); advance(3000); closes(); check("the filters did not go at the end: the mark stays, so that the next run knows", hmarks() == "high high-try", hmarks())


def highlater():
    """it has gone well before: a failure is one like any other, and the choice stays"""
    finer("high-ok", FAILS=1); check("said, and it waits for a tap", until(lambda: props["live"] == -4, 20000), props); check("it stays chosen", props["high"] == 1 and hmarks() == "high high-ok" and not Car.lib, (props, hmarks())); Graph.set(Graph.FAILS, 0); press(2, 1); check("and is up after the tap", high_up(), props)


def highwidth():
    """nothing comes out of the decoder with the width it is told: with the other one it does"""
    finer(FAILS=3, OTHER=1); check("it is tried once more by itself, on the same connection", high_up(20000) and Graph.get(Graph.OPENS) == 2 and not Car.lib and "with the other width" in the_log(), (props, Graph.get(Graph.OPENS), Car.lib)); check("still as a trial", hmarks() == "high high-try", hmarks()); advance(300); check("touches arrive", lands(), Car.parts)


def highwidthfails(): finer(FAILS=3, OTHER=3); gives_up("the other width does not help either", "has not come up, or has failed soon"); check("it was tried twice, not more", Graph.get(Graph.OPENS) == 3, Graph.get(Graph.OPENS))


def highnophone():
    """chosen while no iPhone is there, and DiPO.exe has not set up its keys yet: the first one gets it, and another change needs no cable"""
    Decoder.none = True; Car.every = 33; start(before=lambda: (Car.has_code(), Car.put(Car.KEY, 0))); place(4); advance(900); press(5, 1); advance(500); check("nothing is said against it", props["again"] == 1 and props["high"] == 1 and "is another one" not in the_log(), props); Car.put(Car.KEY, Car.BUTTON); Car.connect(); advance(1200); press(2, 1); check("the first one gets it", high_up() and not Car.lib, (props, Car.lib))


def highcrashsoon():
    """the app died within the first minute, with the finer picture up: the size is left alone, but nobody gets the finer one again"""
    put(HOME + "data\\full-try"); finer("high-try", first=lambda: (Car.put(Car.CLIENT + 0x160, *HIGH, 8, 30), Car.connect(), Car.put(Car.CLIENT + 0x160, *Car.OURS)), show=0); check("the next iPhone is told the usual size, and that is said", told() == Car.OURS[:4] and now_is("high", "hold", "size") == (2, 2, 1) and hmarks() == "", (told(), props, hmarks()))
    check("nothing else happens before a tap", not Car.lib and not Car.says, (Car.lib, Car.says)); press(2, 1); check("a tap: this iPhone connects once more, and the usual one is up", usual_up() and Car.lib == ["stop", "start"] and Car.size == (748, 856), (props, Car.lib, Car.size))


def highstillthere():
    """the same, and this iPhone cannot be made to connect once more: it goes on sending the finer one, in which the app has just died"""
    for m in ("full-try", "high", "high-try"): put(HOME + "data\\" + m)
    Decoder.none = True; Car.every = 33; start(before=lambda: (Car.put(Car.CLIENT + 0x160, *HIGH, 8, 30), Car.connect(), Car.put(Car.CLIENT + 0x160, *Car.OURS))); place(4); advance(900); press(2, 1); needs_it()


def needs_it():
    check("the page asks for the cable", until(lambda: now_is("live", "high") == (-5, 2), 20000), props); n = Graph.get(Graph.OPENS); press(2, 1); advance(9000); check("also after a further tap: what has failed is not opened again", now_is("live", "high") == (-5, 2) and Graph.get(Graph.OPENS) == n, (props, n, Graph.get(Graph.OPENS)))
    Graph.set(Graph.FAILS, 0); Car.unplug(); advance(1500); Car.connect(); advance(500); press(2, 1); check("with the cable it gets the usual one", usual_up(9000) and Car.size == (748, 856), (props, Car.size))


def highfailsnot():
    """no picture comes up, and in this car such an iPhone needs its cable"""
    put(HOME + "data\\pauses", note(2, 2, 0, 2)); finer(FAILS=1); needs_it(); check("nothing was tried in vain", not Car.lib, Car.lib)


def highdiednot():
    """the app died in it, and in this car such an iPhone needs its cable"""
    put(HOME + "data\\pauses", note(2, 2, 0, 2)); finer("high-try", first=lambda: (Car.put(Car.CLIENT + 0x160, *HIGH, 8, 30), Car.connect(), Car.put(Car.CLIENT + 0x160, *Car.OURS))); needs_it(); check("nothing was tried in vain", not Car.lib, Car.lib)


def highnotefalse():
    """Stormbreaker's note is of an earlier connection that looked the same: this iPhone has the unit's size"""
    put(SISTER, struct.pack("<2I", Car.ID, Car.TOLD)); finer("high-ok", first=Car.connect); check("its picture shows it, and it connects once more", high_up(20000) and Car.lib == ["stop", "start"] and 3500 <= Car.pauses[0] <= 4100, (props, Car.lib, Car.pauses))


def highpulled():
    """the driver does not want to wait, and pulls the cable before the iPhone has answered: that is no proof"""
    highours(9000); check("it is back", until(lambda: Car.lib == ["stop", "start"] and Car.phone(), 20000), (Car.lib, props)); advance(500); Car.unplug(); advance(1500); check("nothing is noted", pause_kept() == note(2, 2), pause_kept())
    Car.needs = 100; Car.connect(); press(2, 1); check("and the finer one comes", high_up(12000), props)


def highoursonce():
    """it has worked before, and is in vain once: that may be chance"""
    highours(9000, 1); check("silent: the page asks for the cable", until(lambda: props["live"] == -5, 25000), props); check("the next time is a try again", pause_kept() == note(2, 2, 1, 0) and "needs its cable" not in the_log(), pause_kept())


def highheld():
    """after a bad start nothing is promised that will not come: in this car such an iPhone needs its cable"""
    put(HOME + "data\\pauses", note(2, 2, 0, 2)); put(HOME + "data\\full-try"); Decoder.none = True; Car.every = 33
    start(before=lambda: (Car.has_code(), Car.put(Car.CLIENT + 0x160, *Car.OURS), Car.connect(), setattr(Car, "size", (748, 856)))); place(3); advance(900); press(5, 1); advance(500); check("the page knows it", now_is("high", "again") == (1, 0), props)


def highunknown():
    """another DipoClient.dll: the iPhone cannot be made to connect once more"""
    Decoder.none = True; Car.every = 33; start(); place(4); advance(900); Car.connect(); advance(1200); check("not known yet", props["size"] == 2, props); press(5, 1); check("the page knows that the cable is needed", until(lambda: now_is("high", "size", "again") == (1, 1, 0), 1500), props)
    Car.unplug(); advance(1500); Car.connect(); advance(1200); press(2, 1); check("and then the finer one is up", high_up(), props)


def highodd():
    """an iPhone that rounds the size: it is the finer one all the same"""
    takes = Car.phone_takes; Car.phone_takes = lambda: (setattr(Car, "size", (940, 1072)) if Car.size == HIGH[:2] else None, takes()); finer(); check("it is up", until(lambda: now_is("live", "size") == (2, 2) and joined()[:2] == (940, 1072), 9000), (props, joined())); advance(300); check("touches arrive, and it is on trial", lands() and hmarks() == "high high-try", (Car.parts, picture_size(), hmarks()))


def highnolist():
    """what iPhones are told is out of reach: the settings are all there is, also for the next iPhone"""
    put(HOME + "data\\high"); put(HOME + "data\\high-ok"); Decoder.none = True; Car.every = 33
    start(before=lambda: Car.put(0xB810C, 0x7FFF0000)); place(4); advance(900); Car.connect(); advance(1200); press(2, 2); check("it is up", until(lambda: joined()[:2] == (940, 1080) and props["live"] == 2, 9000), (props, joined())); advance(300); check("touches arrive", lands(), (Car.parts, picture_size()))
    Car.unplug(); advance(1500); check("without an iPhone the settings are what the next one is to be told", picture_size() == HIGH + (8, 60), picture_size())


def drawfailslater():
    drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(25000); Graph.set(Graph.FAILS, 1); check("much later it fails", until(lambda: props["live"] == -4, 20000), props)
    check("that says nothing against it", marks() == "ok" and fps_told() == 60, marks())


def drawdied():
    Car.OURS = Car.OURS[:5] + (30,); put(HOME + "data\\draw-try"); drawing(); check("an earlier run ended in it: 30 a second and the old way of drawing, for good", until(lambda: props["live"] == 2, 9000) and fps_told() == 30 and Graph.get(Graph.OWN) == 0 and marks() == "old" and Car.size == (748, 856), (fps_told(), marks()))


def drawnoted(files=("draw-old", "draw-ok"), left="oldok"):
    Car.OURS = Car.OURS[:5] + (30,)
    for f in files: put(HOME + "data\\" + f)
    drawing(); check("it was given up in an earlier run", until(lambda: props["live"] == 2, 9000) and fps_told() == 30 and Graph.get(Graph.OWN) == 0 and marks() == left and "did not go well" in the_log(), (fps_told(), marks()))


def drawnoted30(): drawnoted(("draw-30",), "30")      # by an earlier version, and it has never gone well: that still counts


def drawforgiven():
    """0.1.17 gave it up because an even 30 were shown, though it had gone well"""
    put(HOME + "data\\draw-30"); put(HOME + "data\\draw-ok"); drawing(); check("it is used again, and that mark is gone", until(lambda: props["live"] == 2, 9000) and fps_told() == 60 and Graph.get(Graph.OWN) == 1 and marks() == "ok" and "once more" in the_log(), (fps_told(), marks())); closes()


def drawleft():
    drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(3000); check("the mark is there", marks() == "try"); place(3); advance(3000); check("full view is left after some seconds: that says nothing, and the mark goes", marks() == "" and props["live"] == 0, (marks(), props))
    place(4); press(2, 1); check("the next time it is there again", until(lambda: props["live"] == 2, 9000) and marks() == "try", (marks(), props)); advance(24000); check("until it has gone well", marks() == "ok", marks())


def drawended():
    drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(3000); closes(); check("the app is closed after some seconds: no mark stays", marks() == "", marks())


def drawstuck():
    """the program ends within the first seconds, and the filters do not let go: that may be the new way of drawing"""
    drawing(STUCK=1); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(3000); closes(); check("the mark stays, so that the next run knows", marks() == "try", marks())


def drawjoin():
    """the filters cannot be joined: nothing has been drawn yet, so that says nothing about the drawing"""
    drawing(FAILS=2); check("it is said", until(lambda: props["live"] == -4, 20000), props); advance(2000); check("nothing is given up for it", marks() == "" and fps_told() == 60, (marks(), fps_told()))
    Graph.set(Graph.FAILS, 0); press(2, 1); check("the next time it opens as it should", until(lambda: props["live"] == 2, 9000) and Graph.get(Graph.OWN) == 1 and marks() == "try", (props, marks()))


def queuefull():
    """the decoder is far behind when the phone begins a stream of another size: its pictures must not go where the decoder still reads"""
    drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); Graph.set(Graph.GIVE_MS, 90)
    advance(5900); Car.size, Car.anew = (704, 856), True      # the queue has just got full, and the ring begins to fill
    check("the new size comes, without a break before it", until(lambda: Graph.get(Graph.W) == 704, 9000) and "overtaken" not in the_log(), Graph.get(Graph.W)); advance(1500)
    check("no picture has changed while it was read", Graph.get(Graph.TORN) == 0, Graph.get(Graph.TORN)); Graph.set(Graph.GIVE_MS, 0); check("and all is well after it", until(lambda: props["live"] == 2, 9000), props); closes()


def openanew():
    """a new stream while the decoder is still being opened for the old one"""
    Graph.set(Graph.OPEN_MS, 3000); drawing(); check("the opening has begun", until(lambda: "the decoder" in the_log() and Car.stream, 9000)); advance(1000)
    Car.size, Car.anew = (704, 856), True; Graph.set(Graph.OPEN_MS, 0); advance(1500); check("the old opening is still under way", Graph.get(Graph.GIVEN) == 0, Graph.get(Graph.GIVEN))
    check("then the new stream is shown", until(lambda: props["live"] == 2, 9000), props); advance(1000); check("the old filters were given nothing", "0 pictures were given to them" in the_log() and Graph.opened() == 2 and Graph.get(Graph.W) == 704, (Graph.opened(), Graph.get(Graph.W))); closes()


def openanewfails():
    """the old opening fails when a new stream is there already"""
    Graph.set(Graph.OPEN_MS, 3000); drawing(FAILS=2); check("the opening has begun", until(lambda: Car.stream, 9000)); advance(1000); Car.size, Car.anew = (704, 856), True; advance(1900)
    heard = []; until(lambda: heard.append(props["live"]) or Graph.opened() == 1, 9000); Graph.set(Graph.OPEN_MS, 0); Graph.set(Graph.FAILS, 0)
    check("the new one is shown, and nothing is said about the old one", until(lambda: heard.append(props["live"]) or props["live"] == 2, 9000) and not [v for v in heard if v < 0] and Graph.get(Graph.W) == 704, (heard[-1], props)); closes()


def drawturn():
    drawing(IN_TURN=1); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(500); check("the decoder has to wait for each picture: 60 are too many", fps_told() == 30 and marks() == "old" and props["live"] == 2 and "has to wait" in the_log(), (fps_told(), marks()))


def drawold():
    """what 0.1.12 had noted"""
    put(HOME + "data\\fps-30"); drawing(); check("that was about another way of drawing", until(lambda: props["live"] == 2, 9000) and fps_told() == 60, fps_told())


def fpsold():
    """0.1.13 asked for 30, and ended without putting the unit's own size back"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.CLIENT + 0x160, *Car.OURS[:5], 30)); start(); place(4); advance(900)
    check("its size is known, and becomes ours", now_is("car", "size") == (1, 2) and picture_size() == Car.OURS, (props, picture_size())); Car.connect(); advance(1200); live(); check("the iPhone is told 60", fps_told() == 60)


def fpstold():
    """0.1.13 ended without putting anything back, and the next iPhone would be told 30"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.CLIENT + 0x160, *Car.OURS[:5], 30)); start(before=lambda: (Car.connect(), Car.unplug())); place(4); before = fps_told(); advance(2000)
    check("it is told 60", fps_told() == 60 and told() == Car.OURS[:4], (before, fps_told(), told()))


def redraws():
    """our window over the video plane is see-through and stays as it is: drawn for each picture, it takes the plane's time away (seen in a car: 3875 times for 3895 pictures)"""
    drawing(); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(3000); had, shown = frames_seen[0], Graph.get(Graph.GIVEN); advance(10000)
    many, times = Graph.get(Graph.GIVEN) - shown, frames_seen[0] - had; check("while the pictures go on it is drawn now and then only", many > 300 and 8 <= times <= 12, (many, times))
    said = [int(n) for n in re.findall(r"our window was drawn (\d+) times", the_log())]; check("and the log tells how often", said and max(said[4:]) <= 12 and sum(said) <= frames_seen[0], (said, frames_seen)); closes()


def fpscamera():
    """in a car the log said "833 on the screen" after the camera, as the count had begun anew"""
    Decoder.none = True; connected(); press(2, 1); check("it opens", until(lambda: props["live"] == 2, 9000), props); advance(6000); Car.menu(0); advance(8000); Car.takes_ms = 2500; Car.menu(3); check("the picture is back", until(lambda: props["live"] == 2, 9000), props); advance(5000)
    seen = [int(n) for n in re.findall(r"a second: \d+ came, (\d+) on the screen", the_log())]; check("no line says that more were shown than can be", len(seen) > 5 and max(seen) <= 40, seen)


def cameraother():
    """the user opens the car's own CarPlay page long after the camera"""
    connected(); live(); advance(1000); Car.menu(0); advance(3000); Car.menu(Car.OTHER); advance(4000); n = len(Car.says); Car.menu(3); place(2); advance(1500)
    check("nothing is said against it", Car.says[n:] == [] and Car.get(Car.STATUS) == 3 and Car.stream, Car.says[n:])


def rejoincall():
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.CALLS + 0x224, 0x101C))      # one in the list
    there_before(); check("during a call it opens small, and the call is left alone", until(lambda: now_is("live", "pictureHeight") == (2, 480), 9000) and not Car.lib, (props, Car.lib))
    advance(5000); check("as long as it lasts", not Car.lib)
    Car.put(Car.CALLS + 0x224, 0x1000); check("after it the iPhone gets the full size", full_now() and Car.lib == ["stop", "start"], (props, Car.lib))


def rejoinlost():
    there_before(returns=False)
    check("the iPhone does not come back, and DiPO.exe gives it up: said", until(lambda: props["live"] == -5, 18500) and as_it_was() and Car.get(Car.SESSION) == 5, props)
    advance(9000); check("and nothing more is tried", Car.lib == ["stop", "start"], Car.lib)
    Car.unplug(); advance(1500); Car.connect(); check("with the cable it has the full size, and opens by itself", full_now(8000) and Car.size == (748, 856), (Car.size, props))


def rejoinself():
    there_before(by_itself=True, needs=0); check("the car begins the next session itself: ours is not needed", full_now() and Car.lib == ["stop"], (Car.lib, props))


def rejoinpulled():
    there_before(stop_ms=3000); until(lambda: Car.lib == ["stop"], 5000); advance(300); Car.unplug(); advance(4000)
    check("the cable is pulled meanwhile: it is left at that", Car.lib == ["stop"] and as_it_was() and Car.get(Car.SESSION) == 1, (Car.lib, Car.get(Car.SESSION)))
    Car.connect(); check("and the iPhone opens in full when it is back", full_now(9000), props)


def rejoinend():
    there_before(stop_ms=9000); until(lambda: Car.lib == ["stop"], 5000); advance(100); closes(); advance(4000)
    check("the program ends only when that session has begun", 0 < the_log().find("[car] to begin: answered") < the_log().find("exit 0"), the_log()[-600:])
    check("closed meanwhile: the iPhone has a session again, with the car's own size", Car.lib == ["stop", "start"] and Car.phone() and Car.size == (748, 480) and Car.at_start == [480], (Car.lib, Car.size, Car.at_start))


def rejoinyank():
    there_before(); until(lambda: "gone meanwhile" in the_log(), 9000); advance(6000)
    check("the cable is pulled right before the next session is to begin: DiPO.exe still knows that there is no iPhone", Car.get(Car.SESSION) == 1 and Car.lib == ["stop"] and as_it_was(), (Car.get(Car.SESSION), Car.lib))
    Car.connect(); check("and the iPhone opens in full when it is back", full_now(9000), props)


def rejoinlate():
    there_before(deaf_to_start=1); check("DiPO.exe misses the first word to begin: it is said once more", full_now(30000) and Car.lib == ["stop", "start"] and Car.notes == [2], (Car.lib, Car.notes, props))


def rejoinjam():
    """the menu has the queue for a long time just as the session is to end"""
    def taken(): Car.answers = False; w32(Car.QUEUE + 16, 2)
    start(before=lambda: (Car.has_code(), Car.connect()), opened=False); place(4); taken(); press(2, 2); led = set()
    for i in range(36): advance(50); led.add((Car.get(Car.KEY), Car.get(Car.SESSION)))
    check("as long as the queue is not ours nothing is changed in DiPO.exe: the car's own keys work as always", led <= {(Car.BUTTON, 2), (Car.BUTTON, 4)} and not Car.lib and "session is to end" in the_log(), (led, Car.lib))
    w32(Car.QUEUE + 16, 0); Car.answers = True
    check("and then all goes its way", full_now(30000) and Car.lib == ["stop", "start"] and as_it_was(), (Car.lib, props))


def ended_and_jammed(ms):
    """the menu has the queue for that long, from the moment on when the iPhone's session has ended"""
    there_before(); until(lambda: Car.lib == ["stop"], 5000); Car.answers = False; w32(Car.QUEUE + 16, 2); advance(ms)
    check("nothing is changed in DiPO.exe meanwhile", as_it_was_led() and Car.lib == ["stop"], (Car.get(Car.KEY), Car.lib))
    w32(Car.QUEUE + 16, 0); Car.answers = True


def as_it_was_led(): return Car.get(Car.KEY) == Car.BUTTON and Car.get(Car.SESSION) != 4


def beginjam():
    ended_and_jammed(6000); check("the menu had the queue for six seconds in between: the next session begins all the same", full_now(20000) and Car.lib == ["stop", "start"], (Car.lib, props))


def beginlost():
    ended_and_jammed(30000); advance(3000)
    check("for half a minute: it is said that the iPhone has to be connected again", props["live"] == -5 and "does not count" not in the_log(), props)
    Car.unplug(); advance(1500); Car.connect(); check("and that helps", full_now(12000), props)


def crossed():
    """the menu says something just as the queue is ours"""
    said, heard = Car.said, []; Car.said = lambda v: (heard.append((v, len(Car.lib))), said(v)); Car.crossed = True; there_before()
    check("its word is not lost, and the iPhone gets the full size", full_now(20000) and not Car.crossed and Car.lib == ["stop", "start"] and heard[0][1] == 0, (heard, Car.lib, props))


def justnow():
    """an iPhone that has just connected"""
    start(); place(4); press(2, 2); advance(1500); Car.connect(); advance(290); at = now
    check("is not asked in the first moment", until(lambda: Car.says or Car.relaxed, 5000) and 900 <= now - at <= 1900, now - at)
    check("and CarPlay opens by itself", full_now(9000), props)


def rival():
    """the app that was open before is still there for some seconds, and puts its own settings back as it ends"""
    running.append("QwenPlay.exe"); start(before=Car.connect); place(4); press(2, 2); advance(5000)
    check("another CarPlay app is still there: nothing is written, and that is said", props["car"] == -3 and not any(a < 0x200000 for a, n in Car.written) and not Car.says, (props, Car.written))
    running.remove("QwenPlay.exe"); check("when it has ended, all goes on by itself", until(lambda: props["car"] == 2 and props["live"] == 2, 12000), props)
    running.append("QwenPlay.exe"); advance(3000); check("one that starts later does not stop this one", props["live"] == 2, props)


def owner():
    Car.owned = True; start(before=Car.connect); place(4); press(2, 2); advance(5000)
    check("an app on the same core has the name: the same", props["car"] == -3 and not Car.says and not Car.written, (props, Car.written))
    Car.owned = False; check("until it gives it back", until(lambda: props["car"] == 2 and props["live"] == 2, 12000), props)


def playerless():
    """the unit's player has been ended for our picture, and large pictures come"""
    connected(first_size=False); live((10, 56 + 188, 748, 480)); Graph.set(Graph.ALONE, 1); Car.plays = False; Car.big, before = 5, Car.lost; advance(9000)
    check("the ring is emptied before it is full: the phone's stream never waits", Car.lost == before, (before, Car.lost))
    check("the log says how it goes, by the second", "[speed] a second: " in the_log() and " 0 on the screen" not in the_log().split("[speed]")[-1], the_log()[-400:])


def rejointired():
    there_before(stop_ms=60000); check("a session that does not end is given up", until(lambda: props["live"] == -5 or "has not ended" in the_log(), 40000) and Car.lib == ["stop"] and as_it_was(), (props, Car.lib))
    advance(40000); check("later as well", Car.lib == ["stop"], Car.lib)


def rejoinmark():
    put(HOME + "data\\rejoin-try"); there_before(); advance(9000)
    check("the app ended in the middle of it: this time nothing is done by itself", not Car.lib and props["live"] == 0 and not Car.says, (Car.lib, props))
    check("but only this once", not os.path.exists(real(HOME + "data\\rejoin-try")))
    press(2, 1); check("a tap opens it small", until(lambda: now_is("live", "pictureHeight") == (2, 480), 9000) and not Car.lib, props)


def rejoinmend():
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.KEY, Car.STOP)); there_before()
    check("the app ended while DiPO.exe's pointer led to the stop: it is put right first", until(lambda: Car.get(Car.KEY) == Car.BUTTON, 200) and not Car.lib, hex(Car.get(Car.KEY)))
    check("and all works", full_now(), props)


def stillfull():
    """the app was closed and is opened again, while the iPhone stayed connected with the full size"""
    put(HOME + "data\\full-phone", struct.pack("<2I", Car.ID, Car.TOLD)); size = Car.phone_takes
    Car.phone_takes = lambda: (setattr(Car, "size", (748, 856)), size())
    there_before(); check("it is shown at once, without connecting anew", full_now(9000) and not Car.lib and picture_size() == Car.OURS, (Car.lib, props))
    closes(); check("and noted again", open(real(HOME + "data\\full-phone"), "rb").read() == struct.pack("<3I", Car.ID, Car.TOLD, 1))


def notfull():
    put(HOME + "data\\full-phone", struct.pack("<2I", Car.ID, Car.TOLD)); there_before()
    check("the note was wrong: its picture shows it, and it connects once more", full_now() and Car.lib == ["stop", "start"], (Car.lib, props))


def handed():
    connected(); live(); Car.put(Car.SCREEN + 0x1C, 2 if MODEL else 3); place(2); advance(1500)      # a 3.0 also has 2 for the phone
    check("the screen is given back however the phone has it", Car.says == [3, Car.OTHER] and Car.get(Car.SCREEN + 0x1C) == 0, Car.says)


def nolist():
    start(before=lambda: MODEL and Car.put(0xB810C, 0x7FFF0000)); place(4); advance(900); Car.connect(); advance(1200); live()
    check("a list out of reach is said, and the first iPhone still gets the full size", Car.size == (748, 856) and ("cannot be read (7fff0000" in the_log()) == bool(MODEL))


def own():
    connected(); Car.mem[Car.ASK_NOT] = 0; Car.menu(3); advance(3000)
    check("the unit's own CarPlay view asks for the large picture: its player gets none of it", Car.stream and len(Car.sent) > 50 and Car.played == 0 and Car.player == "waits", (len(Car.sent), Car.played, Car.player))


def faster():
    connected(); signal = Car.signal

    def first():
        Car.signal = signal
        if Car.player == "waits": Car.player = "reads"; soon_done.append((now + .5, Car.play))
        else: signal()
    Car.signal = first; live(); advance(5000)
    check("the unit's player is faster once and fails: the picture stays all the same", Car.player == "failed" and drawn["n"] > 100 and Car.lost == 0, (Car.player, drawn, Car.lost))


def tap(x=300, y=400, told=True):
    Car.touches.clear(); Car.touch(1, (x, y), (x, y)); advance(3)
    if told: press(3, 1)
    advance(700); return Car.touches == [(1, x - 10, y - 56), (0, x - 10, y - 56)]


def lands(x=750, y=905):
    """a tap near the lower right corner: the iPhone is told the same place of its picture, whatever that picture's size is"""
    Car.parts.clear(); return tap(x, y) and Car.parts == [((x - 10) / 748, (y - 56) / 856)] * 2


def clock():
    global now
    connected(); live(); got = []
    for wait in (1, 30000, 34000, 40000, 66000, 100, 20000, 131000): now += wait; advance(300); got.append(tap())      # skipped, not run through
    check("taps arrive at any time, though the unit's touch times begin anew every 65.5 seconds", all(got), got)
    place(3); advance(1500); place(4); until(lambda: props["live"] == 2, 5000); check("and after the home screen", tap())
    Car.unplug(); advance(1500); Car.connect(); advance(1500); press(2, 1); until(lambda: props["live"] == 2, 5000); check("and after the iPhone was unplugged", tap())


def swipes():
    connected(); live(); advance(500); named = lambda: len(Car.fingers)
    way = [(600 - 10 * i, 500) for i in range(40)]; Car.touch(1, *way); advance(1000)
    check("a swipe that the page is not told of arrives whole, and once", Car.touches == [(int(i < 39), x - 10, y - 56) for i, (x, y) in enumerate(way)] and named() == 1, Car.touches)
    check("a tap that the page is not told of does not: it may be the unit's own", not tap(told=False) and named() == 1, Car.touches)
    Car.touch(1, *[(700, 20 + 10 * i) for i in range(40)]); advance(1000)
    check("nor a swipe that comes in from outside the picture", named() == 1, Car.touches)
    advance(5000); press(3, 1); advance(1000)
    check("and those are not passed on later", named() == 1, Car.touches)
    check("then a tap as ever", tap())


def broken():
    connected(); live(); advance(2000); Car.stop(); n = len(Car.sent); advance(300)
    check("the stream ends by itself: the page says that it asks again", props["live"] == 1 and props["pictureHeight"] == 0, props)
    check("and the picture is back soon, with touches", until(lambda: props["live"] == 2, 4000) and len(Car.sent) > n and tap(), props)
    Car.phone_sends = False; Car.stop(); advance(3000); Car.unplug(); advance(2000); Car.phone_sends = True; Car.connect()
    check("the iPhone's connection ends too: once it is back, so is the picture, without a tap", until(lambda: props["live"] == 2, 8000), props)


def early():
    begin = Car.begin
    Car.begin = lambda: (begin(), Car.put(Car.SESSION, 2))          # the first iPhone is just connecting, and has not been told a size
    start(); check("the full size is set at once, without a tap", picture_size() == Car.OURS, picture_size())
    Car.connect(); advance(1200); check("so the first iPhone after the unit's start has the full size", Car.size == (748, 856) and now_is("car", "size") == (2, 2), (Car.size, props))
    place(4); live()
    check("a mark says that it is being tried", os.path.exists(real(HOME + "data\\full-try")))
    advance(60000); check("and is gone after a minute", not os.path.exists(real(HOME + "data\\full-try")))


def again():
    os.makedirs(real("\\UH2\\lysview")); put(HOME + "data\\out\\view-0008.log", b"the run before"); put(HOME + "data\\out\\view-0006.log", b"long ago")
    put(HOME + "data\\full-try"); start(); advance(4000)
    on_stick = {f: open(real("\\UH2\\lysview\\" + f), "rb").read() for f in os.listdir(real("\\UH2\\lysview"))}
    check("a stick with a lysview folder gets this log and those of the runs before", sorted(on_stick) == ["log.txt", "view.1.log", "view.3.log"] and (on_stick["view.1.log"], on_stick["view.3.log"]) == (b"the run before", b"long ago") and b"[view]" in on_stick["log.txt"], on_stick.keys())
    press(2, 0); advance(20000); at = real("\\UH2\\lysview\\log.txt"), real(HOME + "app\\log.txt")
    texts = [open(f, "rb").read() for f in at]
    check("both copies of the log grow by what is new, and nothing is written twice", all(len(t) > len(on_stick["log.txt"]) and t.decode("latin-1") in the_log() and wrote[f] == len(t) for f, t in zip(at, texts)), [(len(t), wrote.get(f)) for f, t in zip(at, texts)])
    os.remove(at[0]); advance(4000); check("a stick that has lost it gets all of it again", len(open(at[0], "rb").read()) >= len(texts[0]))
    check("no picture of the car yet", not props.get("photo"), props)
    put("\\UH2\\lysview\\car.jpg", b"a picture"); advance(4000); mine = real(HOME + "data\\car.png")
    check("one on the stick is taken, and the page told", props.get("photo") == 1 and open(mine, "rb").read() == b"a picture" and wrote[mine.replace(".png", ".new")] == 9, (props, wrote))
    advance(8000); check("once", wrote[mine.replace(".png", ".new")] == 9); put("\\UH2\\lysview\\car.png", b"another picture"); advance(4000); check("a new one takes its place", open(mine, "rb").read() == b"another picture")
    put("\\UH2\\lysview\\car.png", b"\x89PNG\r\n\x1a\n\0\0\0\x0dIHDR" + struct.pack(">2I", 8000, 8000) + b"flat"); advance(8000); check("one that takes too much memory to open does not", open(mine, "rb").read() == b"another picture" and the_log().count("is too large") == 1)
    put("\\UH2\\lysview\\car.png", b"\x89PNG\r\n\x1a\n\0\0\0\x0dIHDR" + struct.pack(">2I", 1290, 2796) + b"a screenshot"); advance(4000); check("a screenshot of an iPhone does, and nothing else is left", open(mine, "rb").read().endswith(b"a screenshot") and not os.path.exists(real(HOME + "data\\car.new")))
    check("the unit went down within a minute of the last start: the size is left alone", not Car.written and props["size"] == 0, Car.written)
    check("but only this once", not os.path.exists(real(HOME + "data\\full-try")))
    press(1, 1); advance(600); check("and a tap sets it", picture_size() == Car.OURS)


def other():
    start(); place(4); advance(300); Car.connect(); press(1, 1); press(2, 1); advance(3000)
    check("another DiPO.exe is not touched", now_is("car", "size", "live") == (-2, 0, 0) and not Car.written and not Car.says, (props, Car.written))


def closed():
    start(); place(4); press(1, 1); press(2, 1); advance(3000)
    check("no way in", props["car"] == -1 and not Car.written, props)


def refused():
    start(); place(4); press(1, 1); advance(600)
    check("nothing can be written: said, and nothing more is tried", now_is("car", "size") == (-1, 0), props)
    Car.connect(); advance(700); press(2, 1); advance(3000); check("not by Show CarPlay either", not Car.says and props["live"] == 0)


exec(compile(open(STAY).read(), STAY, "exec"))
if STORY.startswith(("starter", "boot")): exec(compile(open(BOOT).read(), BOOT, "exec"))
if STORY.startswith(("resize", "gauge")) or STORY == "dimresize": exec(compile(open(RESIZE).read(), RESIZE, "exec"))
if STORY.startswith(("dim", "gauge")): exec(compile(open(DIM).read(), DIM, "exec"))
if STORY.startswith("gauge"): exec(compile(open(GAUGE).read(), GAUGE, "exec"))
if STORY.startswith("chip"): exec(compile(open(CHIP).read(), CHIP, "exec"))
print("----", STORY)
globals()[STORY]()
broken = [hex(a) for a, n in sizes.items() if bytes(uc.mem_read(a + n, 16)) != b"\xA5" * 16]
check("no write behind a block of memory", not broken, broken)
errors = [x for x in the_log().splitlines() if ("ERROR" in x or " there is no " in x) and not (Decoder.none and "libomxr_core.dll cannot be loaded" in x)]
if VERBOSE: print(the_log())
check("no errors in the log but those expected", STORY in expected_errors or STORY in ("rejoinunanswered", "highfailsnot", "highdiednot", "highoursonce", "highoursnot", "rejoinpauselist", "rejoinpausethissilent", "highwidthfails", "highstillthere", "highnolist", "highlater", "highwidth", "highcrashsoon", "highunknown", "highfails", "highjoin", "highcapture", "highpile", "directrefused", "directrefusedlater", "directpile", "directdied", "directmark", "directfails", "directfailslater", "directturn", "highdied", "highmark", "highcable", "hurt", "lag", "late", "slow", "race", "race2", "nolist", "broken", "silent", "busy", "nothing", "gone", "stale", "other", "closed", "refused", "strange", "rejoinlost", "rejointired", "rejoinmend", "rejoinsilent", "rejoinshown", "rejoinnostream", "rejoinaskedboth", "rejoinmute", "rejoinmuteend", "rejoinmutecall", "rejoinstuck", "covered", "cameraslow", "rejoinjam", "beginjam", "beginlost", "crossed", "cameratired", "cameratiredback", "camerastalled", "cameradeaf", "refuses", "drawpile", "drawfails", "drawfailssoon", "drawfailslater", "drawdied", "drawturn", "drawearly", "drawearlyok", "drawstill", "drawfew", "drawnomark", "drawfewagain", "drawboth", "drawnogiveup", "directdiednote", "directrefusednote", "directupgradetry", "directupgradenote", "drawdiednomark", "drawcapture", "drawstuck", "drawjoin", "rejoinpause4", "rejoinpause9", "rejoinpausebad") or not errors, errors)
sys.exit(1 if fails else 0)
