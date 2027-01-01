# Enigma on the Amstrad Plus: how it was done

"Enigma" is a four-channel Amiga module of five and a half minutes by Firefox &
Tip, from the Phenomena demo.  This is the story of playing it on an Amstrad 6128
Plus or a GX4000, closely enough to be recognised instrument by instrument, and
cheaply enough that a demo can run beside it.

Contents: [the two machines](#1-the-two-machines) - [the idea](#2-the-idea) -
[the converter](#3-the-converter) - [channels A and C](#4-channels-a-and-c-pulse-waves) -
[channel B](#5-channel-b-samples) - [making it cheap](#6-making-it-cheap) -
[testing](#7-testing) - [traps](#8-traps-worth-knowing) -
[what differs from the original](#9-what-differs-from-the-original)

## 1. The two machines

| | Amiga 500 | Amstrad Plus |
|---|---|---|
| Sound | 4 channels of 8-bit samples | the AY: 3 channels, each with a 4-bit volume |
| Who feeds it | DMA reads the samples by itself | the ASIC's DMA writes AY registers from lists in RAM |
| Rate | any, up to about 28 kHz a channel | one write a channel a scan line: 15,625 Hz |
| Volume | 64 steps, linear | 16 steps, roughly logarithmic |
| CPU | 68000, 7 MHz | Z80, 4 MHz |

**The budget.**  Time is counted in NOPs of 1 microsecond.  A frame is 312 lines of
64 NOPs: 19,968.  One tick of this module is one frame.

**The DMA.**  Each of its three channels walks through a list of 16-bit words, one a
scan line.  A word says "write this value to that AY register".  A list for a frame
is 312 words.  Once started it needs no CPU; the whole cost is in *making* three
lists, 50 times a second.

With the AY's own tone and noise switched off, a channel's output is simply its
volume register.  Written every line, that is a 4-bit converter at 15.6 kHz.
All sound here is made that way: the AY's tone generators are never used.

## 2. The idea

Four Amiga channels have to go into three.  The module decides how: its parts are
drums, sampled chords, a bass and a synthetic lead.

- **A and C** play what is really a simple waveform on the Amiga (bass, lead, pads) as
  pulse waves of changing width, like the SID voice of Atari ST tunes.  A pulse wave
  is a handful of writes a frame.
- **B** plays what the AY cannot imitate, drums and sampled chords, as samples: two
  of them, mixed by the Z80.

That makes four voices, A + C + two in B, for four Amiga channels.  Which Amiga channel
goes where changes four times in the song, by position; nothing needs to be dropped.

An earlier conversion of another tune had tried the same split and failed: its pulse
voices were out of tune, sounded an octave low and could hardly be heard.  So the
rule for this one was to *measure* the pitch, level and colour of every instrument
instead of choosing them.

## 3. The converter

Four steps, all in `tools/`:

1. `modplay.py` plays the module tick by tick as ProTracker does, and notes for every
   tick and channel: sample, position in it, period, volume.
2. `fit.py` turns the synthetic samples into pulse waves (section 4).
3. `encode.py` is the centre.  It assigns the channels, chooses for every frame how B
   is mixed, and runs an **exact model of the Z80 player**, in the same integers.  Its
   result is the volume of A, B and C on every scan line of the song.
4. `pack.py` writes the data: rows that occur more than once are stored once.  Of 2,888
   rows a channel needs 645 (A), 672 (C) and 1,320 (B).

The model is what makes the rest possible.  Quality is judged on the model's output, and
the Z80 code is right when it gives the same numbers.

## 4. Channels A and C: pulse waves

**Measuring.**  A sample is cut into pieces of one tick.  For each, the energy around
each harmonic is measured.  `fit.py` then tries about 3,000 pulse shapes, with one or two
pulses a cycle, and takes the one whose harmonics come nearest, weighted as the ear
hears.  A search over the whole sample keeps the shape from jumping between ticks.
The result is a pulse width that moves the way the sample's filter does.

The level is not taken from the fit but set so that the loudness (A-weighted) is equal.

**Two pulses a cycle** matter for the bass: its second harmonic is stronger than the
first, and no single pulse does that.  Below 60 lines a cycle one pulse has to do; two
would cost too many writes.

**In tune between the lines.**  A write can only happen on a scan line.  A lead
note of 700 Hz has 22 lines a cycle, so an edge is up to half a line, over 2 % of the
cycle, off.  The pitch is right on average but each cycle has another length, and that is
heard as grit.  Rounding the period instead gives wrong notes.

The remedy costs one more write.  When an edge falls at 0.3 of a line, that line
gets a level *in between*, as if the edge had been drawn with a soft brush:

    wanted            written
    ____              ____
        |                 |_ 
        |____               |____
       ^ 0.3 into the line

The level comes from a small table: old level, new level, which eighth of the line.
Position and period are kept to 1/256 of a line, so the pitch is exact.

**The sine.**  One instrument is a pure sine.  Below about 390 Hz it gets a step at half height on
each side of its pulse; higher, it is a plain square, and that is the
instrument that differs most.

## 5. Channel B: samples

**Steps.**  The AY's volumes are about 3 dB apart.  That is fine near silence and coarse
near the top: from 12 to 13 the output jumps by 14 % of its whole range.  A sample centred at half
range sits exactly where the steps are coarsest.

So the centre moves.  For every 32 lines the encoder picks one of 16 offsets, just high
enough for the lowest point of the wave, and lets it change slowly.  Quiet
sounds then play near zero where the steps are small.  The movement itself is too slow
to hear.  Measured on this song, against a fixed centre: about 2.7 dB less noise
(A-weighted), about 5 dB in the low notes.

Noise shaping, the usual trick, was tried and dropped: it moves the noise upwards, and
by the A-weighted measure the result was noisier, not cleaner.

**Pitch.**  Drums are stored at exactly 15,625 Hz for the pitch they are
played at: one byte a line.  Chords are played at eleven pitches, with vibrato
and slides, and are stored once; the player has to step through them at any rate.
How it does that without paying for it is the best part of section 6.

## 6. Making it cheap

The first version that sounded right took 11,800 NOPs on average (with its level meters) and 18,800 at worst:
fine for a music disk, useless for a demo.  The sound was to stay as it was.

Where the time went:

| | NOPs a frame |
|---|---|
| mixing B | 6,200 |
| reading B's data, bringing chords to 15.6 kHz in a buffer | 2,450 |
| pulse waves | 2,440 |
| the rest, with the meters | 700 |

**Pitch in the code.**  The buffer pass had to go.  Storing each chord at each pitch
would do it, for 125 KB of cartridge.  Instead the mixer is unrolled for 32 lines, and
each line has two bytes where a sample pointer moves on:

    ld e,(hl)      ; next byte of the chord
    nop            ; \  patched: NOP NOP, INC HL NOP
    nop            ; /  or INC HL INC HL
    ld a,(de)      ; its volume

A pitch is a pattern of 0, 1 and 2 steps over those 32 lines, and the player copies the
pattern in when the pitch changes (about 260 NOPs).  32 lines only allow steps
of 1/32, which is far too coarse for music, so between the blocks of 32 the pointer is
nudged by -1, 0 or +1.  The encoder works out the nudges so that the pointer is never more than
a sample or so from where it should be.  Vibrato is mostly nudges, and needs no patching at all.
Cost: about 1 NOP a sample.

**POP as a sample reader.**  The other voice, usually the drums, is read with `POP`:
two samples for 3 NOPs.  Full-volume drums are stored already halved for the mix, so they
need no volume table.

**A mixer for each case.**  One voice, two voices, one of them with a volume: five loops, of
8.5 to 26 NOPs a sample, and the encoder names the one to use.  When B is silent its
list is written once and then left alone.

**Pulse waves.**  A list must be empty before new edges go in.  Clearing it costs 1,250
NOPs.  The player remembers on the stack where it wrote, and blanks just those words with a chain
of `POP`s: 10 NOPs an edge.  The rest was won by keeping everything in registers, and by writing
the code for the four possible edges out instead of looping.

| NOPs a frame | before | after |
|---|---|---|
| mean | 11,800 | 8,300 |
| worst | 18,800 | 14,900 |

The music did not change: A and C are the same but for about one scan line in
ten thousand, and B is within 0.3 dB of
the first version in every frequency band.

Mean cost of the parts now:

| | NOPs a frame |
|---|---|
| mixing B | 5,450 |
| reading B's data, patching | 480 |
| pulse waves, A and C | 1,940 |
| samples on A and C | 200 |
| sequencer, handing over the lists | 200 |

## 7. Testing

`tools/emu.c` runs the finished cartridge: Z80, paging, raster interrupt and sound DMA.  It notes the
three volumes after every scan line.  `verify.py` compares them with the
encoder's model: 16,694 frames, 5.2 million lines a channel, and not one may differ.

This finds everything that matters here: a wrong carry, a phase used too early, a frame
that took too long (all that follows is one frame late).  It does *not* tell whether the
emulator is like the machine.  It was written for this player, its
timing comes from the documented instruction lengths, and it ignores what the
player does not use.

How it *sounds* is a separate question.  The model's output was compared with the Amiga's channel
by channel, in seven frequency bands, for each section of the song.  That found, for instance,
a bass 2.5 dB too quiet, because the first fit looked no higher than 1.9 kHz.

## 8. Traps worth knowing

- **All three list addresses must change within one line.**  Otherwise the channels drift
  apart by a line.  The hand-over takes about 50 NOPs, so it has to come first after the interrupt.
- **The raster line register has 8 bits**, a frame has 312 lines: a value below 56 matches
  twice a frame.
- **An edge on the last line** has its second write on line 0 of the next frame.  It must be
  carried over, or the level sticks for a cycle.
- **Update the phase last.**  Every edge of a cycle is placed from the same phase.  Storing the new one
  after the first edge shifted all the others.
- **A list is played while the next is made.**  There are two of each; "blank what I wrote" means what was
  written *two* frames ago.
- **SP is in the data.**  During `enigma_build` an interrupt would push its return address
  into the lists, or try to return through cartridge ROM.
- **Blank words.**  To blank a list entry only its high byte is written, and the low one keeps
  an old volume.  0x20 (REPEAT) makes that harmless; 0x40 would not, since there the low bits mean LOOP,
  INT and STOP.

## 9. What differs from the original

| | Amiga | Here |
|---|---|---|
| Bass, leads, pads | samples | pulse waves fitted to them, on A and C |
| Bass | | up to 6 dB more between 120 and 500 Hz, up to 4 dB less above 2 kHz; equal loudness |
| Sine instrument | a sine | a stepped or plain square: clearly buzzier |
| Drums, chords | 8 bit | 4 bit, with an audible grain; loudness within about 1 dB |
| A few effects when B is full | samples | samples on A or C, at 7.8 kHz (782 frames) |
| The quiet middle part | a drone and three pads | two pads as pulse waves, the third and the drone in B; that pad is read at 7.8 kHz.  B's grain is easiest to hear here |
| Very low end | | pulses rise from zero, so each change of level also shifts the centre: a little extra below 120 Hz |
| Stereo | channels 1 and 4 left, 2 and 3 right | A left, C right, B in the middle |
| Tempo | 50 Hz | 312 lines a frame, 50.08 Hz |

## Credits

The music is the work of Firefox & Tip of Phenomena.  Nothing of it is in this repository.
