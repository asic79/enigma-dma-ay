#!/bin/sh
# data/enigma.mod -> build/enigma.cpr (standalone cartridge with meters).
#   ./build.sh          everything
#   ./build.sh asm      only assemble again (after a change in src/)
#   ./build.sh verify   assemble without the meters, play the whole song in the test
#                       emulator and compare every scan line with the encoder's model
# RASM=<path>: the assembler.
set -e
cd "$(dirname "$0")"
PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python
RASM=${RASM:-$PWD/tools/deps/rasm/rasm}
mkdir -p build/bin
asm() { # OUTPUT OPTIONS: RASM includes relative to the source, so work on a copy
    cp src/*.asm build/
    (cd build && "$RASM" player.asm -s "$@" >asm.txt 2>&1) || { grep -iE 'error|asm:' build/asm.txt; exit 1; }
}
case "${1:-all}" in
all)    $PY tools/modplay.py; $PY tools/encode.py; $PY tools/pack.py; $PY tools/screen.py; asm; ls -l build/enigma.cpr ;;
asm)    asm; ls -l build/enigma.cpr ;;
verify) asm -DVUMETER=0
        cc -O2 -Itools/deps/z80 -o build/emu tools/emu.c tools/deps/z80/z80.c
        build/emu build/enigma.cpr 16760 build/lines.bin build/cpu.bin
        asm
        $PY tools/verify.py ;;
*)      sed -n '2,8p' "$0"; exit 1 ;;
esac
