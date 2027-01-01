 ifndef VUMETER
VUMETER equ 1
 endif
; ENIGMA standalone cartridge: boots, unlocks the ASIC, runs the player core.
 buildcpr 'enigma.cpr'
RAW       equ #B700        ; 312 bytes
SAVES     equ #B900        ; 512 bytes, page aligned
VARS      equ #BB00        ; 134 bytes, page aligned
VUC       equ #BBA0
RASTER    equ 250

 bank 0
 org 0
 di
 jp boot
 org #38
 ei
 ret
boot:
 ld sp,#BFF0
 im 1
 ld bc,#7F81
 out (c),c
 ld hl,unlock
 ld b,#BC
 ld e,17
.u ld a,(hl)
 out (c),a
 inc hl
 dec e
 jr nz,.u
 ld bc,#7FA0
 out (c),c
; CRTC
 ld hl,crtc
 xor a
.c ld b,#BC
 out (c),a
 ld b,#BD
 ld d,(hl)
 out (c),d
 inc hl
 inc a
 cp 14
 jr nz,.c
; PPI + AY init
 ld bc,#F782
 out (c),c
 ld hl,ayinit
.a ld a,(hl)
 inc hl
 cp #FF
 jr z,.adone
 ld e,(hl)
 inc hl
 ld b,#F4
 out (c),a
 ld bc,#F6C0
 out (c),c
 ld bc,#F600
 out (c),c
 ld b,#F4
 out (c),e
 ld bc,#F680
 out (c),c
 ld bc,#F600
 out (c),c
 jr .a
.adone
; copy tables, code, screen
 ld bc,#DF81
 out (c),c
 ld hl,#C000
 ld de,#4000
 ld bc,#3000
 ldir
 ld hl,ramcode
 ld de,#8000
 ld bc,ramend-ramcode
 ldir
 ld bc,#DF82
 out (c),c
 ld hl,#C000
 ld de,#C000
 ld bc,#4000
 ldir
; RAM #0038: interrupts only ever wake the HALT
 ld a,#C9
 ld (#0038),a
 jp start

unlock db 255,0,255,119,179,81,168,212,98,57,156,70,43,21,138,205,238
crtc   db 63,40,46,#8E,38,0,25,30,0,7,0,0,#30,0
ayinit db 7,#3F,8,0,9,0,10,0,#FF
ramcode
 org #8000,$
 incbin 'bin/tr.bin'
 incbin 'bin/digt.bin'
start:
 ld bc,#7F85
 out (c),c
 ld bc,#7FB8
 out (c),c
 ld hl,pal
 ld de,#6400
 ld bc,8
 ldir
 ld hl,#6004
 ld de,8
 ld b,16
.s ld (hl),0
 add hl,de
 djnz .s
 xor a
 ld (#6801),a
 ld (#6804),a
 ld (#6C02),a
 ld (#6C06),a
 ld (#6C0A),a
 ld (VUC),a
 ld (VUC+1),a
 ld (VUC+2),a
 ld a,RASTER
 ld (#6800),a
 ld bc,#7FA0
 out (c),c
 call enigma_init
 ei
 halt
 di
frame:
 ld bc,#7F10
 out (c),c
 ld c,#54
 out (c),c
 ei
 halt
 di
 call enigma_swap
 ld bc,#7F10
 out (c),c
 ld c,#44
 out (c),c
 call enigma_build
 if VUMETER
 call vu
 endif
 jp frame
 include 'enigma.asm'
corend
 if VUMETER
;---------------------------------------------------------------- VU meters
VUROW equ 12
vu:                      ; one meter per frame, two cells at most
 ld a,(VUN)
 dec a
 jp p,.k
 ld a,2
.k ld (VUN),a
 jr z,.va
 dec a
 jr z,.vb
 ld a,(VC+10)
 ld hl,VUC+2
 ld de,#C000+(VUROW+6)*80+16
 jr vubar
.va
 ld a,(VA+10)
 ld hl,VUC
 ld de,#C000+VUROW*80+16
 jr vubar
.vb
 ld a,(SEGT+4)
 ld b,a
 ld a,(SEGT+12)
 cp b
 jr nc,.m
 ld a,b
.m and 15
 ld hl,VUC+1
 ld de,#C000+(VUROW+3)*80+16
vubar:                   ; A level 0-15, HL -> shown level, DE screen
 ld (VUT),a
 cp (hl)
 ret z
 jr c,.down
 ld b,(hl)              ; up by at most 2 cells a visit
 ld c,2
.up
 push bc
 ld a,b
 call .cell
 ld c,#FF
 call .fill
 pop bc
 inc b
 ld (hl),b
 ld a,(VUT)
 cp b
 ret z
 dec c
 jr nz,.up
 ret
.down
 dec (hl)
 ld a,(hl)
 call .cell
 ld c,0
.fill                    ; C = byte: one cell of 3 bytes x 6 lines at CELL
 push hl
 push de
 ld hl,(CELL)
 ld a,6
.f ld (hl),c
 inc hl
 ld (hl),c
 inc hl
 ld (hl),c
 dec hl
 dec hl
 ld de,#800
 add hl,de
 dec a
 jr nz,.f
 pop de
 pop hl
 ret
.cell                    ; A cell number -> CELL = DE + A*4
 push hl
 add a,a
 add a,a
 ld l,a
 ld h,0
 add hl,de
 ld (CELL),hl
 pop hl
 ret
CELL dw 0
VUT db 0
VUN db 0

 endif
pal db #11,#01, #C4,#09, #FF,#0F, #4E,#08
codeend
 assert codeend<=RAW
ramend equ codeend-#8000+ramcode
 assert ramend<#4000
 include 'pages.asm'
