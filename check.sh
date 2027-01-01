#!/bin/sh
# The verification gate: PASS / FAIL for each check, then ALL GREEN or FAILURES PRESENT.
# Needs no music.  With data/enigma.mod in place it also builds the cartridge and plays the whole song.
cd "$(dirname "$0")"
PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python
RASM=${RASM:-$PWD/tools/deps/rasm/rasm}
OUT=$(mktemp); TMP=$(mktemp -d); FAIL=0
trap 'rm -rf "$OUT" "$TMP"' EXIT
check() { label=$1; shift
    if "$@" >"$OUT" 2>&1; then echo "PASS: $label"; else echo "FAIL: $label"; tail -15 "$OUT"; FAIL=1; fi; }
# the sources against empty tables of the right size: is the code complete, does it fit?
assembles() {
    cp src/*.asm "$TMP"; mkdir -p "$TMP/bin"; : >"$TMP/pages.asm"
    for f in tr:512 digt:2048 adj:336 orders:192; do head -c "${f#*:}" /dev/zero >"$TMP/bin/${f%:*}.bin"; done
    (cd "$TMP" && "$RASM" player.asm && "$RASM" player.asm -DVUMETER=0)
}
check "documents and paths" $PY tools/check.py
check "every Python tool compiles" $PY -m compileall -q tools -x deps
if [ -x "$RASM" ]; then check "the sources assemble" assembles; else echo "SKIP: the sources assemble (run tools/get_deps.sh)"; fi
if [ -f data/enigma.mod ]; then
    check "the song builds" ./build.sh
    check "every scan line as in the model" ./build.sh verify
else echo "SKIP: build and play (no data/enigma.mod)"; fi
if [ $FAIL = 0 ]; then echo "== done: ALL GREEN =="; else echo "== done: FAILURES PRESENT =="; fi
exit $FAIL
