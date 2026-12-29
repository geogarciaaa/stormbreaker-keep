#!/bin/sh
# inside30.c and install30.c as a DLL that the desk can load. The settings are those of ihu/toolchain.py, all of them, as in the car.
# (+no-movt puts constants behind the code. That showed on 28 Dec that the code was copied to another remainder of 4: see INSIDE_ALIGN.)
set -e
cd "$(dirname "$0")"
SRC="${SRC:-../../resize}"
python3 -m ziglang cc -target thumb-windows-msvc -mcpu=cortex_a9 -mthumb -mfpu=vfpv3-d16 -mno-unaligned-access \
  -fno-vectorize -fno-slp-vectorize -fshort-wchar -mno-stack-arg-probe -Xclang -target-feature -Xclang +no-movt -O2 -ffreestanding -fno-builtin -fno-stack-protector \
  -Wall -Wextra -Wno-unused-parameter -Wno-int-to-pointer-cast -Wno-pointer-to-int-cast -Wno-int-to-void-pointer-cast -Wno-void-pointer-to-int-cast \
  -shared -nostdlib -Wl,-e,_DllMainCRTStartup -Wl,--image-base=0x30000000 ${EXTRA:-} "$SRC/inside30.c" "$SRC/install30.c" dll.c -I"$SRC" -o "${OUT:-app.dll}"
