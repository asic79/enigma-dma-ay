# Details

Numbers, addresses and formats behind [WRITEUP.md](WRITEUP.md).  NOP: 1 microsecond,
19,968 a frame.  Words are stored low byte first.

## The song

16,694 ticks (333.9 s on the Amiga, 333.3 s here), 64 positions, 47 patterns.
Effects in use are handled as ProTracker does: slides, tone portamento, vibrato, volume
slides, set volume, pattern break, speed.  Tempo stays at 125, so a tick is a frame.

Amiga channels (0-3) by position:

| Positions | A | C | B |
|---|---|---|---|
| 0-4, 57-60 | 2 | 3 | 0 and 1 |
| 5-49, 61-63 | 1 | 3 | 0 and 2 |
| 50-56 | 0 | 3 | 2 and 1 |

What the channels do, in frames:

| | pulse wave | sample | silent |
|---|---|---|---|
| A | 13,042 | 584 | 3,068 |
| C | 13,424 | 198 | 3,072 |

## Levels

Output for volume 0-15, as the encoder assumes it (`DAC` in `tools/fit.py`): 0, .010,
.014, .021, .031, .046, .064, .107, .127, .205, .292, .373, .493, .635, .806, 1.

Gain: an Amiga amplitude of 254 peak to peak at volume 64 becomes 0.8 of the AY's range, on all
three channels.  The mix in B may go beyond; it is clipped at both ends.

Loudness against the Amiga's channels (A-weighted, by section of the song): A -0.2 to +0.6 dB, B
+0.1 to +1.1 dB, C -0.3 to +1.3 dB.

## Cartridge

| Page | What |
|---|---|
| 0 | boot, and the code that is copied to 0x8000 |
| 1 | 0x0000 volume tables, 0x2000 mix tables, 0x3000 pitch patterns (2,912 bytes) |
| 2 | the picture of the standalone cartridge; free in your program |
| 3-7 | samples; voice X is read through the lower ROM window, which reaches pages 0-7 only |
| 8-21 | more samples, wave definitions, rows, sequence |

Samples 138 KB, rows 98 KB, wave definitions 37 KB, sequence 23 KB.

## RAM

| Address | What |
|---|---|
| 0x0038 | a RET; with IM 1 an interrupt only ends the HALT (standalone cartridge) |
| 0x0190-0x0D01 | pulse lists: A even, C even, A odd, C odd |
| 0x0DD0, 0x10D0 | the two lists of B |
| 0x1400-0x1DFF | four lists for samples on A and C |
| 0x4000-0x5FFF | 32 volume tables: signed sample -> sample x volume / 2 |
| 0x6000-0x6FFF | 16 mix tables, one an offset: signed mix -> AY volume |
| 0x8000-0x81FF | levels for edges between lines |
| 0x8200-0x89FF | 8 tables for samples on A and C: signed sample -> AY volume |
| 0x8A00-0x9F58 | code, nudge table, order table |
| `RAW` 312, `SAVES` 512, `VARS` 134 bytes | 0xB700, 0xB900, 0xBB00 in `player.asm`; may move.  `SAVES` and `VARS` start on a page |

`enigma_init` also clears 0x0100-0x1DFF.  The lists must be in the first 64 KB, where the DMA reads.
They lie under the lower ROM: writes always reach them, reads only with that ROM switched off.

## Data formats

**Order table** (`orders`): 64 entries of 3 bytes: address in 0xC000-0xFFFF, page.

**Sequence** of a position: for each row 10 bytes, and a 0 at the end.

| Byte | What |
|---|---|
| 0 | ticks |
| 1-3, 4-6, 7-9 | address and page of the row's data for A, C and B |

**A and C**: 3 bytes a tick: address of a definition; page, and bit 7 = note on (the cycle starts
anew).  Address 0: silence.

**A pulse wave**: 12 or 20 bytes.

| Byte | What |
|---|---|
| 0, 1-2 | period in lines: fraction / 256, whole |
| 3 | edges: 2 or 4 |
| then 4 an edge | offset: fraction (bit 0 = table page of the level pair), low byte of whole lines; new level x 2 + bit 8 of the offset; number of the level pair |

**A sample on A or C**: 5 or 8 bytes: step fraction, step whole (for two lines), table page, 0x80, note
on; if that is 1, address and page.

**B**: one record a tick.  0x40 alone is silence.  Otherwise:

| Item | When | What |
|---|---|---|
| flags | always | bits 0-2 mode; 3 X at a very low pitch; 4 X starts; 5 Y starts; 6 no offset in this frame |
| 5 bytes | always | 10 offsets, 4 bits each, low half first |
| volume page | modes 4, 5 | for X |
| 2 bytes | bit 3 | step for four lines: fraction, whole |
| address, page | bit 4 | where X goes on |
| volume page, pattern, nudge + 10 | modes 2-5 | for Y |
| address, page | bit 5 | where Y goes on |

"Starts" is also used when a loop comes round: the player has no notion of loops.

**Pitch pattern**: pairs of opcodes, 32 (modes 2-4) or 16 (mode 5), each 00 00, 23 00 or 23 23.

## The blocks of B

312 lines are 24 + 9 x 32.  The first block enters the unrolled code at its ninth line.  The lists
start at 0x..D0, so that with 48 bytes for the first block and 64 for each other one a page can
only end where a block ends; only there DE needs a 16-bit step.

| Mode | Frames | What | NOPs a line |
|---|---|---|---|
| 0 | 998 | nothing; mostly free | 0 or 4 |
| 1 | 1,120 | X, full volume | 8.5 |
| 2 | 4,388 | Y | about 16 |
| 3 | 6,864 | X, full volume + Y | about 18.5 |
| 4 | 393 | X with volume + Y | about 25.5 |
| 5 | 2,931 | X with volume + Y, Y held for two lines | 19.5 |

## For another module

| Table | File | What |
|---|---|---|
| `SHA` | `modplay.py` | the file it was tuned for (a warning only) |
| `LAG` | `fit.py` | samples to play as pulse waves, and their cycle length in bytes |
| `REFP`, `BOOST` | `fit.py` | the period each is analysed at; a correction of its level |
| `slots` | `encode.py` | Amiga channel for A, C and B's two voices, by position |
| `REF` | `encode.py` | samples stored ready for 15.6 kHz, at which period |
| `BAKE` | `encode.py` | further pitches stored ready |
| `HALF` | `encode.py` | samples dull enough to be read on every other line |

Some numbers of this tune are also in the code of `encode.py`: sample 22 as the sine, the samples
with full-volume drums, 8 as a preferred X voice, and the assumption of one tick a frame
(tempo 125).  The assertions stop the encoder where a case is not covered.
