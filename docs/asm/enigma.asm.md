# enigma.asm - the player

Every 50 Hz frame it makes three lists of 312 words for the ASIC's sound DMA, one for each AY channel, and
hands over those made in the frame before.  Background: [WRITEUP.md](../WRITEUP.md); all formats and the
memory map: [DETAILS.md](../DETAILS.md).

## Using it

1. Unlock the ASIC.  Copy page 1 (0x3000 bytes) to 0x4000 and the code to 0x8000.  Interrupts off.
   `call enigma_init`.  AY register 7 must be 0x3F: no tone, no noise.
2. Set the raster interrupt to a fixed line, 56-255.  Each frame, first thing after the interrupt:
   `call enigma_swap`.
3. Later in the same frame, interrupts off: `call enigma_build`.

Define before the `include`: `VUMETER` (0 or 1), `RAW`, `SAVES`, `VARS`.  The order of the two calls matters
only in that each is made once a frame.  The frame must have 312 lines.

State after `enigma_build`: lower ROM off, ASIC page off, mode 1 in the Gate Array's mode byte (0x85), any cart page
at 0xC000.  **Another screen mode: change 0x85 and 0x81** in `enigma_init`, `bvoice` and `m_end`.

## How it works

**Two sets of lists.**  `BUF` says which one is made now.  `NEXTA`, `NEXTB`, `NEXTC` are what `enigma_swap` starts.

**Pulse waves** (`sidv`, once for A and once for C).  A list is empty but for the edges of the wave.

1. Blank what was written in this list two frames ago.  The addresses are on a stack of its own, one of four in
   `SAVES`.  The chain before `s_chend` has 42 copies of the blanking code, and is entered so that exactly
   the right number run.
2. If an edge fell on the last line of the frame before, write its final level on line 0.
3. Read the definition: period, and 2 or 4 edges.
4. For each edge the macro `EDGE` takes phase + offset, less one period if that is not negative, and from there
   writes an edge every period until the list ends.  An edge is two words: the in-between level, then the new one.
5. The first edge also gives the phase for the next frame.

**Samples on A and C** (`s_digi`) have lists of their own in which every other word is already a LOAD.  Only the
level bytes change, and no blanking is needed.

**B** (`bvoice`) reads the record of the tick, sets up the two sample windows (X at 0x0000, Y at 0xC000) and
jumps to one of six mixers.  X is read with `POP`, one byte a line; Y through HL, moved on by patched code.

## Memory

The code changes itself: it must run from RAM.  Labels with a local name inside a routine hold operands
(`s_rec`, `m_x`, `vf_x`, ...), and `f_s0`..`f_s31`, `pf_s`, `vf_s`, `vh_s` are the pitch slots.

| Symbol | What |
|---|---|
| `BUFS` | 4 records of 8 bytes: end page of the list, number of edges in it, 2 free, stack base, sample list |
| `VA`, `VC` | the voices: AY register; phase in lines (2) and its fraction; level to carry over (0xFF: none); sample address (2), fraction, page; free; level for a meter |
| `SEGT` | 10 pairs: mix table page, nudge of Y's pointer |
| `CURPAT` | which pitch pattern is patched into each mixer |
| `PTA`, `PTC`, `PTB` | address and page of the three streams |
| `SEQP`, `TICKS`, `ORDN` | place in the sequence, ticks left in the row, song position |
| `BLANK` | B's lists that are silent already |
| `XP`, `XB`, `XF` / `YP`, `YB`, `YV`, `YT` | X: address, page, fraction / Y: address, page, volume page, nudge row in `SEGT` |

## Routines

| Routine | In | Out / changes | What it does |
|---|---|---|---|
| `enigma_init` | interrupts off | all | clears the variables, empties all lists, song position 0 |
| `enigma_swap` | ASIC unlocked | BC, HL, A | starts the lists made last.  52 NOPs |
| `enigma_build` | interrupts off | everything, both register sets | the next three lists |
| `seqord` | `ORDN` | A, DE, HL, BC | finds the sequence of a position |
| `seqrow` | - | A = ticks; BC, DE, HL | next row, next position, or the song's start again |
| `sidv` | IX = voice, IY = list record, HL, A = tick record | HL = the list to play | one frame of A or C |
| `bvoice` | `PTB`, `NEXTB` | all | one frame of B |

Inside `bvoice`: `b_gl` brings a very low X to 15.6 kHz (four lines a step), `p_f`, `p_pf`, `p_vf` and the code
before them patch a mixer, `m_idle`, `m_p`, `m_f`, `m_pf`, `m_vf`, `m_vh` are modes 0-5.

## Inner loops

An edge of a pulse wave (`EDGE`), 46 NOPs, and 10 for blanking it later:

```
 ld a,c            ; fraction of a line
 and #E0           ; its top 3 bits
 or 0              ; patched: which pair of levels
 exx
 ld l,a
 ld a,(hl)         ; the level in between
 exx
 ld (hl),a
 inc l
 push hl           ; note where
 ld (hl),b         ; LOAD this register
 inc hl
 ld (hl),0         ; patched: the new level
 inc l
 ld (hl),b
```

then the period is added to HL and C.  DE is twice the whole lines less 3, since HL is 3 further already.

A line of mode 3, the commonest (`m_pf`), here an even one:

```
 pop bc            ; two bytes of X (every other line)
 ld e,(hl)         ; Y
 nop               ; patched: NOP or INC HL, twice
 nop
 ld a,(de)         ; x volume
 add a,c           ; + X
 exx
 ld l,a
 ld a,(hl)         ; mix -> AY level
 ld (de),a         ; into the list
 inc e
 inc e
 exx
```

## Interrupts and timing

- `enigma_swap` writes the last address about 50 NOPs after the interrupt when nothing comes before it.  All three must be
  written before the next line starts.
- `enigma_build`: mean 8,240, worst 14,800 NOPs, without a break that is safe for an interrupt.  Raster effects
  need another place in the frame, or the routine has to be split between `sidv`, `sidv` and `bvoice`.
- If it is not finished before the next `enigma_swap`, the music runs a frame late but goes on.

## Traps

- The list addresses are not free: 0x..90 + 0x270 must be a page's start for A and C, 0x..D0 for B.
- A pulse list takes at most 42 edges a frame.  The encoder's limits keep below that; the code does not check.
- `SAVES`: an overflowing stack would run into the one before.
- X must lie in cart pages 0-7.
- The pitch patterns are read from page 1 at 0xF000 even while the song plays: page 1 stays needed after the copy.
