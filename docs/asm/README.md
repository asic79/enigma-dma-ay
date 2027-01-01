# The assembly sources, file by file

How each works, its memory, routines (in, out, changed), hot loops with their cost, and what to know before
changing it.  RASM syntax.  Costs are in NOPs, 1 NOP = 1 microsecond = 4 T-states.

| Source | What it is |
|---|---|
| [enigma.asm](enigma.asm.md) | the player: include this in your own program |
| [player.asm](player.asm.md) | a cartridge around it: boot, frame loop, level meters |

`tools/check.py` checks that every source has its page and every called routine is described.
