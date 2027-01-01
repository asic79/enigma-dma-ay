# An Amiga module on the Amstrad Plus: converter, player and method

"Enigma", the module by Firefox & Tip from the Phenomena demo of that name
(Amiga), played on an Amstrad 6128 Plus or GX4000 through the AY chip and the
ASIC's sound DMA.  Two SID-style voices and a sample channel at 15.6 kHz, for
8,300 NOPs a frame: about 58 % of a 4 MHz Z80 is left.  Made for a remake of the
demo on the Plus, and published for learning.

**Start with [docs/WRITEUP.md](docs/WRITEUP.md)**: the idea, what was tried, what
worked and what it cost.  Formats, addresses and numbers are in
[docs/DETAILS.md](docs/DETAILS.md); a page for each assembly source in
[docs/asm/](docs/asm/README.md).

| NOPs a frame (of 19,968) | |
|---|---|
| mean | 8,290 |
| 99 % of frames are under | 12,279 |
| worst | 14,857 |

Music in the cartridge: 20 pages of 16 KB.  RAM: about 29 KB
in all, so 64 KB machines are enough.

## The music is not here

The module belongs to its authors, and so does everything made from it: there is
no module, no converted data and no cartridge in this repository
([data/README.md](data/README.md)).  With your own copy of the module everything
builds:

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    tools/get_deps.sh            # RASM and a Z80 core, from source
    cp <your copy> data/enigma.mod
    ./build.sh                   # -> build/enigma.cpr
    ./build.sh verify            # plays the song, compares every scan line

Without the module, `./check.sh` still checks the documents and that the sources
assemble.

## Using the player in your own program

`src/enigma.asm` is the player, `src/player.asm` a small cartridge around it.
Three calls:

| Call | When |
|---|---|
| `enigma_init` | once; ASIC unlocked, interrupts off |
| `enigma_swap` | every frame, first thing after a raster interrupt on a fixed line |
| `enigma_build` | every frame, later, **with interrupts off**: SP is a data pointer |

The rules behind this are in [docs/asm/enigma.asm.md](docs/asm/enigma.asm.md).

## Where to look

| Question | File |
|---|---|
| Pulse waves from the sound DMA that are in tune | `src/enigma.asm` (`sidv`), `tools/encode.py` |
| Finding the pulse wave that sounds like a sample | `tools/fit.py` |
| Mixing two samples, one at any pitch, for 18.5 NOPs a scan line | `src/enigma.asm` (`m_pf`) |
| Less noise from 4-bit volumes | [WRITEUP.md, section 5](docs/WRITEUP.md#5-channel-b-samples) |
| A ProTracker player in 80 lines of Python | `tools/modplay.py` |
| A Plus without picture or sound, for tests | `tools/emu.c` |

## Another module?

The player knows nothing about this tune, but the encoder does: which samples
become pulse waves, their cycle lengths, and which channel goes where by song
position are tables at the top of `tools/encode.py` and `tools/fit.py`, filled in
by hand.  [DETAILS.md](docs/DETAILS.md#for-another-module) lists them.  Tunes with
a bass line, a lead and drums suit the method; one built from sampled loops in all
four channels does not.

## State

Checked in the test emulator in `tools/`, for all 16,694 frames of the song.
That emulator was written for this player, so it is no proof of how the real chips
behave.

## Licence

MIT (see [LICENSE](LICENSE)), for the code, tools and documents here.  It does not
cover the module or anything converted from it.

## Credits

Amstrad Plus version: ASiC, 2026.  Original music: Firefox & Tip of Phenomena.
Assembler: [RASM](https://github.com/EdouardBERGE/rasm).  Z80 core of the test
emulator: [superzazu/z80](https://github.com/superzazu/z80).
