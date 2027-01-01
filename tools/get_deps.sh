#!/bin/sh
# The assembler (RASM) and the Z80 core for the test emulator, from source, into tools/deps.
# RASM=<path> in build.sh uses an assembler you already have.
set -e
cd "$(dirname "$0")"; mkdir -p deps; cd deps
get() { # URL DIR COMMIT
    [ -d "$2" ] || git clone -q "$1" "$2"
    git -C "$2" checkout -q "$3"
}
get https://github.com/EdouardBERGE/rasm rasm d6b479c57b5050d356e9719e552b7bfbc7eccc13
get https://github.com/superzazu/z80 z80 d64fe10a2274e5e40019b1086bf7d8990cbc5f23
make -C rasm -f Makefile.linux >/dev/null 2>&1 || make -C rasm
ls rasm/rasm z80/z80.c
