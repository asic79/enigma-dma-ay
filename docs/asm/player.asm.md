# player.asm - the standalone cartridge

Boots a Plus or GX4000, starts the player of [enigma.asm](enigma.asm.md) and shows three level meters.  It is also the
example of how to call the player.

## How it works

`boot` runs from cart page 0: it unlocks the ASIC, sets the CRTC and the AY, copies page 1 to 0x4000, the code
to 0x8000 and the picture from page 2 to 0xC000.  `start` sets the inks, switches the sprites off and
puts the raster interrupt on line 250.

`frame` waits with `HALT`.  The interrupt itself does nothing (0x0038 is a RET, and interrupts stay off until the next
`EI`), so the code after `HALT` runs at a fixed line: `enigma_swap`, `enigma_build`, `vu`.  The border is blue while it works
and black while it waits, so the CPU time can be seen.

`-DVUMETER=0` leaves the meters out, in the player too.

## Routines

| Routine | In | Out / changes | What it does |
|---|---|---|---|
| `vu` | the levels in `VA`, `VC`, `SEGT` | all | one meter a frame, in turn |
| `vubar` | A = level 0-15, HL = the level shown, DE = screen | AF, BC, DE, HL | up by two cells at most, down by one |

Meters cost about 300 NOPs a frame.

## Traps

- `SAVES` and `VARS` must start on a page; `RAW` must be a multiple of 4, and the code must end below it (asserted).
- The stack is at 0xBFF0.
- RASM looks for included files beside the source: `build.sh` copies the sources to `build/` and assembles there.
