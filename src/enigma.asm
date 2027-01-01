;==============================================================================
; ENIGMA  DMA-AY player core for Amstrad Plus / GX4000   (RASM syntax)
;   call enigma_init   once, ASIC unlocked, interrupts off
;   call enigma_swap   every frame, straight after a raster interrupt on a fixed
;                      line (must finish inside that scanline)
;   call enigma_build  every frame, any time before the next swap
; build uses SP as a data pointer: it must run with interrupts OFF.
; Trashes everything incl. IX, IY, alternate set. Leaves lower ROM disabled,
; ASIC page off, upper ROM on an arbitrary cartridge page.
;==============================================================================
VTPAGE    equ #40          ; volume tables, 32 pages
LUTPAGE   equ #60          ; mix -> AY level, 16 pages (one per DC bias)
TRPAGE    equ #80          ; sub-line edge levels, 2 pages
PATTAB    equ #F000        ; pitch patterns, cartridge page 1
BL0       equ #0DD0        ; B lists   (low byte must be #D0)
BL1       equ #10D0
NREG      equ #20          ; high byte of a "do nothing" DMA word (REPEAT)

;---- variables
BUFS      equ VARS         ; 4 x (list end page, edge count, -, -, stack base, sample list)
VA        equ VARS+32      ; reg, phase(2), frac, carry, smp ptr(2), frac, bank, -, vu
VC        equ VARS+44
SEGT      equ VARS+56      ; 10 x (LUT page, pointer nudge)
CURPAT    equ VARS+76
BUF       equ VARS+82
NEXTA     equ VARS+84
NEXTB     equ VARS+86
NEXTC     equ VARS+88
PTA       equ VARS+90
PTC       equ VARS+93
PTB       equ VARS+96
SEQP      equ VARS+99
TICKS     equ VARS+102
ORDN      equ VARS+103
BUFP      equ VARS+104
RECB      equ VARS+106
BLANK     equ VARS+107     ; 2 bytes, B list already silent
XP        equ VARS+110
XB        equ VARS+112
XF        equ VARS+113
YP        equ VARS+114
YB        equ VARS+116
YV        equ VARS+117
YT        equ VARS+118
MODE      equ VARS+119
CPER      equ VARS+120
STEP      equ VARS+122
PH        equ VARS+124
BASE      equ VARS+126
NPH       equ VARS+128
NPHF      equ VARS+130
IXS       equ VARS+132
VARLEN    equ 134

;------------------------------------------------------------------ init
enigma_init:
 ld hl,VARS
 ld de,VARS+1
 ld bc,VARLEN-1
 ld (hl),0
 ldir
 ld bc,#7F85
 out (c),c
 ld hl,#0100            ; every list word: no operation
.n ld (hl),0
 inc l
 ld (hl),NREG
 inc hl
 ld a,h
 cp #1E
 jr nz,.n
 ld hl,BL0+1
 ld e,9
 ld bc,313
 call .fw
 ld hl,BL1+1
 ld bc,313
 call .fw
 ld hl,#1401            ; sample lists: a LOAD on every other line
 ld e,8
 call .fs
 ld e,10
 call .fs
 ld hl,bufinit
 ld de,BUFS
 ld bc,56
 ldir
 ld a,#FF
 ld (YT),a
 ld (CURPAT+2),a
 ld (CURPAT+3),a
 ld (CURPAT+4),a
 ld (CURPAT+5),a
 ld hl,#0190
 ld (NEXTA),hl
 ld hl,#0490
 ld (NEXTC),hl
 ld hl,BL0
 ld (NEXTB),hl
 jp seqord
.fw ld (hl),e
 inc hl
 inc hl
 dec bc
 ld a,b
 or c
 jr nz,.fw
 ret
.fs ld bc,320
.f2 ld (hl),e
 inc hl
 inc hl
 inc hl
 inc hl
 dec bc
 ld a,b
 or c
 jr nz,.f2
 ret
bufinit
 db 4,0,0,0 : dw SAVES+#60 , #1400   ; A even
 db 7,0,0,0 : dw SAVES+#C0 , #1900   ; C even
 db 10,0,0,0 : dw SAVES+#160 , #1680 ; A odd
 db 13,0,0,0 : dw SAVES+#1C0 , #1B80 ; C odd
 db 8,0,0,0,#FF,0,0,0,0,0,0,0        ; voice A
 db 10,0,0,0,#FF,0,0,0,0,0,0,0       ; voice C

;------------------------------------------------------------------ swap
enigma_swap:
 ld bc,#7FB8
 out (c),c
 ld hl,(NEXTA)
 ld (#6C00),hl
 ld hl,(NEXTB)
 ld (#6C04),hl
 ld hl,(NEXTC)
 ld (#6C08),hl
 ld a,7
 ld (#6C0F),a
 ld c,#A0
 out (c),c
 ret

;------------------------------------------------------------------ build
enigma_build:
 ld a,(TICKS)
 or a
 call z,seqrow
 dec a
 ld (TICKS),a
 ld a,(BUF)
 xor 1
 ld (BUF),a
 ld hl,BL0
 ld iy,BUFS
 jr z,.b0
 ld hl,BL1
 ld iy,BUFS+16
.b0
 ld (NEXTB),hl
 ld ix,VA
 ld hl,(PTA)
 ld a,(PTA+2)
 call sidv
 ld (NEXTA),hl
 ld hl,(PTA)
 inc hl
 inc hl
 inc hl
 ld (PTA),hl
 ld iy,(BUFP)
 ld bc,8
 add iy,bc
 ld ix,VC
 ld hl,(PTC)
 ld a,(PTC+2)
 call sidv
 ld (NEXTC),hl
 ld hl,(PTC)
 inc hl
 inc hl
 inc hl
 ld (PTC),hl
 jp bvoice

seqord:                  ; load order ORDN
 ld a,(ORDN)
 ld l,a
 ld h,0
 ld e,l
 ld d,h
 add hl,hl
 add hl,de
 ld de,orders
 add hl,de
 ld de,SEQP
 ldi
 ldi
 ldi
 ret
seqrow:                  ; next row: tick count + three stream pointers, A = ticks
 ld a,(SEQP+2)
 or #80
 ld c,a
 ld b,#DF
 out (c),c
 ld hl,(SEQP)
 ld a,(hl)
 or a
 jr nz,.have
 ld a,(ORDN)
 inc a
 and 63                 ; 64 orders, song loops
 ld (ORDN),a
 call seqord
 jr seqrow
.have
 inc hl
 ld de,PTA
 repeat 9
 ldi
 rend
 ld (SEQP),hl
 ret

;------------------------------------------------------------------ SID voice
; IX voice, IY buffer record, HL/A = 3-byte tick record. Returns HL = list.
sidv:
 ld (BUFP),iy
 ld (s_sp+1),sp
 or #80
 ld c,a
 ld b,#DF
 out (c),c
 ld e,(hl)
 inc hl
 ld d,(hl)
 inc hl
 ld a,(hl)
 ld (RECB),a
 ld (s_rec+1),de
 or #80
 ld c,a
 ld a,d
 or a
 jr z,s_wipe
 out (c),c
 ld hl,3
 add hl,de
 ld a,(hl)
 or a
 jp m,s_digi
; ---- blank the edges written two frames ago: 10 NOPs each
s_wipe
 ld a,(iy+1)
 ld c,a
 ld h,(iy+5)
 ld l,(iy+4)
 add a,a
 ld e,a
 ld a,l
 sub e
 ld l,a
 ld sp,hl
 ld a,e
 add a,a
 add a,c
 ld e,a
 ld d,0
 ld hl,s_chend
 or a
 sbc hl,de
 ld d,NREG
 jp (hl)
 repeat 42
 pop hl
 ld (hl),d
 inc hl
 inc l
 ld (hl),d
 rend
s_chend
 ld c,(iy+0)            ; list end page
 ld a,c
 sub 3
 ld d,a
 ld e,#90
 ld (BASE),de
 ld b,(ix+0)
s_rec
 ld hl,0
 ld a,h
 or a
 jr nz,s_on
 ex de,hl               ; silent: level 0 on line 0
 ld (hl),a
 inc l
 push hl
 ld (hl),b
 ld (ix+1),a
 ld (ix+2),a
 ld (ix+3),a
 if VUMETER
 ld (ix+10),a
 endif
 ld (ix+4),#FF
 jp s_out
s_on
 ld a,(ix+4)            ; level carried over from an edge on the last line
 cp #FF
 jr z,s_nocarry
 ex de,hl
 ld (hl),a
 inc l
 push hl
 ld (hl),b
 ex de,hl
s_nocarry
 ld a,(hl)              ; period: fraction, whole lines
 ld (s_fs+2),a
 inc hl
 ld e,(hl)
 inc hl
 ld d,(hl)
 inc hl
 inc hl
 push hl
 pop iy                 ; IY = edges, (IY-1) = count
 ld a,e
 cpl
 ld l,a
 ld a,d
 cpl
 ld h,a
 ld (CPER),hl
 ex de,hl
 add hl,hl
 dec hl
 dec hl
 dec hl
 ld (STEP),hl
 ld a,(RECB)
 rla
 jr c,s_trig
 ld l,(ix+1)
 ld h,(ix+2)
 ld a,(ix+3)
 jr s_ph
s_trig                   ; note on: restart the cycle
 xor a
 ld l,a
 ld h,a
s_ph
 ld (PH),hl
 exx
 ld b,a                 ; B' = phase fraction
 exx
 if VUMETER
 ld a,(iy+2)
 srl a
 ld (ix+10),a
 endif
 ld (IXS),ix
 ld a,c
s_fs
 ld ixl,0
 ld ixh,a

 macro EDGE o,first
 ld a,(iy+{o}+3)
 ld (@pr+1),a
 ld a,(iy+{o}+2)        ; new level*2 + offset bit 8
 srl a
 ld (@new+1),a
 ld h,0
 rl h
 ld l,(iy+{o}+1)
 ld a,(iy+{o})
 ld e,a
 and 1
 or TRPAGE
 exx
 ld h,a
 ld a,b
 exx
 add a,e                ; HL:C = phase + offset
 ld c,a
 ld de,(PH)
 adc hl,de
 sub ixl                ; minus one period if that is still >= 0
 ccf
 ex de,hl
 ld hl,(CPER)
 adc hl,de
 jr c,@take
 ex de,hl
 ld a,c
@take
 ld c,a
 add hl,hl
 ld de,(BASE)
 add hl,de
 ld de,(STEP)
 ld a,h
 cp ixh
 jr nc,@done
@loop
 ld a,c
 and #E0
@pr
 or 0
 exx
 ld l,a
 ld a,(hl)
 exx
 ld (hl),a
 inc l
 push hl
 ld (hl),b
 inc hl
@new
 ld (hl),0
 inc l
 ld (hl),b
 ld a,c
 add a,ixl
 ld c,a
 jr nc,@ns
 inc hl
 inc hl
@ns
 add hl,de
 ld a,h
 cp ixh
 jr c,@loop
@done
 if {first}
 ld (NPH),hl
 ld a,c
 ld (NPHF),a
 endif
 mend

 EDGE 0,1
 EDGE 4,0
 ld a,(iy-1)
 cp 2
 jp z,s_fin
 EDGE 8,0
 EDGE 12,0
s_fin
 ld a,ixh
 ld e,a
 ld ix,(IXS)
 ld hl,(NPH)
 ld a,h
 sub e
 ld h,a
 srl h
 rr l
 ld (ix+1),l
 ld (ix+2),h
 ld a,(NPHF)
 ld (ix+3),a
 ld c,#FF               ; an edge on line 311 spills into the next frame
 ld h,e
 ld l,1
 ld a,(hl)
 cp b
 jr nz,s_ncar
 dec l
 ld c,(hl)
s_ncar
 ld (ix+4),c
s_out
 ld iy,(BUFP)
 ld hl,0
 add hl,sp
 ld a,(iy+4)
 sub l
 rra
 ld (iy+1),a
s_sp
 ld sp,0
 ld hl,(BASE)
 ret

; ---- the few non-tonal samples that land on A/C: 7.8 kHz, direct to AY levels
s_digi
 ex de,hl
 ld a,(hl)
 ld iyl,a
 inc hl
 ld a,(hl)
 ld (d_i1+1),a
 ld (d_i2+1),a
 inc hl
 ld b,(hl)
 inc hl
 inc hl
 ld a,(hl)
 or a
 jr z,d_cont
 inc hl
 ld a,(hl)
 ld (ix+5),a
 inc hl
 ld a,(hl)
 ld (ix+6),a
 inc hl
 ld a,(hl)
 ld (ix+8),a
 ld (ix+7),0
d_cont
 if VUMETER
 ld a,b
 and 7
 add a,a
 ld (ix+10),a
 endif
 xor a
 ld (ix+1),a
 ld (ix+2),a
 ld (ix+3),a
 ld (ix+4),#FF
 ld a,(ix+8)
 or #80
 ld c,a
 ld a,b
 ld b,#DF
 out (c),c
 ld b,a
 ld iyh,b
 ld hl,(BUFP)
 ld de,6
 add hl,de
 ld e,(hl)
 inc hl
 ld d,(hl)
 ld (d_ret+1),de
 ld l,(ix+5)
 ld h,(ix+6)
 ld iyh,78
 ld a,(ix+7)
 ex af,af'
d_loop
 ld c,(hl)
 ld a,(bc)
 ld (de),a
 inc e
 inc e
 inc e
 inc de
 ex af,af'
 add a,iyl
 ld c,a
 ld a,l
d_i1
 adc a,0
 ld l,a
 jr nc,$+3
 inc h
 ld a,c
 ex af,af'
 ld c,(hl)
 ld a,(bc)
 ld (de),a
 inc e
 inc e
 inc e
 inc de
 ex af,af'
 add a,iyl
 ld c,a
 ld a,l
d_i2
 adc a,0
 ld l,a
 jr nc,$+3
 inc h
 ld a,c
 ex af,af'
 dec iyh
 jr nz,d_loop
 ex af,af'
 ld (ix+7),a
 ld (ix+5),l
 ld (ix+6),h
d_ret
 ld hl,0
 ret

;------------------------------------------------------------------ B: samples
; modes  0 idle  1 X  2 Y  3 X+Y  4 X*vol+Y  5 X*vol+Y (Y fetched every other line)
; X: read with POP, exactly one sample per line.
; Y: any pitch; the step is patched into the mixer as INC HL / NOP pairs.
bvoice:
 ld a,(PTB+2)
 or #80
 ld c,a
 ld b,#DF
 out (c),c
 ld hl,(BUF)
 ld h,0
 ld de,BLANK
 add hl,de
 ex de,hl
 ld hl,(PTB)
 ld a,(hl)
 inc hl
 cp #40
 jr nz,b_busy
 ld (PTB),hl            ; silence: write the list once, then nothing to do
 ld a,(de)
 or a
 ret nz
 inc a
 ld (de),a
 ld (m_sp+1),sp
 ld hl,(NEXTB)
 ld de,624
 add hl,de
 ld sp,hl
 ld de,#0900
 ld b,39
b_z
 repeat 8
 push de
 rend
 djnz b_z
 ld sp,(m_sp+1)
 ret
b_busy
 ld (MODE),a
 ld ixl,a
 xor a
 ld (de),a
 ld de,SEGT
 repeat 5
 ld a,(hl)
 inc hl
 ld c,a
 and 15
 or LUTPAGE
 ld (de),a
 inc e
 inc e
 ld a,c
 rrca
 rrca
 rrca
 rrca
 and 15
 or LUTPAGE
 ld (de),a
 inc e
 inc e
 rend
 ld a,ixl
 and 7
 ld ixh,a               ; IXH = mode
 cp 4
 jr c,b_nxv
 ld a,(hl)
 inc hl
 ld (vf_x+1),a
 ld (vh_x+1),a
b_nxv
 ld a,ixl
 bit 3,a
 jr z,b_nog
 ld a,(hl)
 inc hl
 ld (g_fs+1),a
 ld a,(hl)
 inc hl
 ld (g_in+1),a
b_nog
 ld a,ixl
 bit 4,a
 jr z,b_nxt
 ld e,(hl)
 inc hl
 ld d,(hl)
 inc hl
 ld (XP),de
 ld a,(hl)
 inc hl
 ld (XB),a
 xor a
 ld (XF),a
b_nxt
 ld a,ixh
 cp 2
 jp c,b_noy
 ld a,(hl)
 inc hl
 ld (YV),a
 ld b,(hl)              ; pattern id
 inc hl
 ld c,(hl)              ; pointer correction for this frame
 inc hl
 ld a,ixl
 bit 5,a
 jr z,b_nyt
 ld e,(hl)
 inc hl
 ld d,(hl)
 inc hl
 ld (YP),de
 ld a,(hl)
 inc hl
 ld (YB),a
b_nyt
 ld (PTB),hl
 ld hl,YT
 ld a,c
 cp (hl)
 jr z,b_samet
 ld (hl),a
 ld l,a
 ld h,0
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 ld de,adjtab
 add hl,de
 ld de,SEGT+1
 repeat 10
 ld a,(hl)
 inc hl
 ld (de),a
 inc e
 inc e
 rend
b_samet
 ld a,ixh
 ld e,a
 ld d,0
 ld hl,CURPAT
 add hl,de
 ld a,b
 cp (hl)
 jp z,b_mix
 ld (hl),a              ; new pitch step: patch this mixer's slots
 ld l,a
 ld h,0
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 add hl,hl
 ld de,PATTAB
 add hl,de
 ld (m_sp+1),sp
 ld sp,hl
 ld bc,#DF81
 out (c),c
 ld a,ixh
 cp 3
 jp c,p_f
 jp z,p_pf
 cp 4
 jp z,p_vf
 repeat 16,PN
 pop hl
 ld (vh_s{PN-1}),hl
 rend
 jp p_end
p_f
 repeat 32,PN
 pop hl
 ld (f_s{PN-1}),hl
 rend
 jp p_end
p_pf
 repeat 32,PN
 pop hl
 ld (pf_s{PN-1}),hl
 rend
 jp p_end
p_vf
 repeat 32,PN
 pop hl
 ld (vf_s{PN-1}),hl
 rend
p_end
 ld sp,(m_sp+1)
 jr b_mix
b_noy
 ld (PTB),hl
b_mix
; sample windows: X at #0000, Y at #C000
 ld a,(YB)
 or #80
 ld c,a
 ld b,#DF
 out (c),c
 ld b,#7F
 ld a,(XB)
 or #A0
 ld c,a
 out (c),c
 ld c,#81
 out (c),c
 ld a,ixl
 ld hl,(XP)
 bit 3,a
 jr nz,b_gen
 ld (m_x+1),hl
 ld de,312
 add hl,de
 ld (XP),hl
 jr b_go
b_gen                    ; rare: X at a very low pitch, 4 lines per source step
 ld de,RAW
 ld (m_x+1),de
 ld a,(XF)
 ld b,a
b_gl
 ld a,(hl)
 ld (de),a
 inc e
 ld (de),a
 inc e
 ld (de),a
 inc e
 ld (de),a
 inc de
 ld a,b
g_fs
 add a,0
 ld b,a
 ld a,l
g_in
 adc a,0
 ld l,a
 jr nc,$+3
 inc h
 ld a,e
 cp (RAW+312)&255
 jr nz,b_gl
 ld a,d
 cp (RAW+312)/256
 jr nz,b_gl
 ld (XP),hl
 ld a,b
 ld (XF),a
b_go
 ld (m_sp+1),sp
 ld a,ixh
 ld iyl,10
 ld ix,SEGT
 ld hl,m_jt
 add a,a
 ld e,a
 ld d,0
 add hl,de
 ld a,(hl)
 inc hl
 ld h,(hl)
 ld l,a
 ld de,(NEXTB)
m_x
 ld sp,0
 jp (hl)
m_jt dw m_idle,m_p,m_f,m_pf,m_vf,m_vh
m_yend
 ld (YP),hl
m_end
m_sp
 ld sp,0
 ld bc,#7F85
 out (c),c
 ld c,#A0
 out (c),c
 ret

; ---- building blocks
 macro WR ln            ; A = mix -> level -> list
 ld l,a
 ld a,(hl)
 ld (de),a
 inc e
 if {ln}%32==31
 inc de
 else
 inc e
 endif
 exx
 mend
 macro NUDGE            ; per segment: LUT page and -1/0/+1 on the Y pointer
 exx
 ld h,(ix+0)
 exx
 ld a,(ix+1)
 inc ixl
 inc ixl
 or a
 jr z,@z
 jp m,@m
 inc hl
 inc hl
@m
 dec hl
@z
 mend

m_idle                   ; DC only (bias settling)
 ld hl,624
 add hl,de
 ld sp,hl
 ld ix,SEGT+18
 ld d,9
mi_l
 ld h,(ix+0)
 dec ixl
 dec ixl
 ld l,0
 ld e,(hl)
 repeat 24
 push de
 rend
 dec iyl
 jr z,m_end
 repeat 8
 push de
 rend
 jp mi_l

m_p                      ; X alone, 8.5 NOPs per sample
 ld b,d
 ld c,e
 ld h,(ix+0)
 inc ixl
 inc ixl
 jp mp_8
mp_l
 ld h,(ix+0)
 inc ixl
 inc ixl
LN=0
 repeat 32
 if LN==8
mp_8
 endif
 if LN&1
 ld l,d
 else
 pop de
 ld l,e
 endif
 ld a,(hl)
 ld (bc),a
 inc c
 if LN==31
 inc bc
 else
 inc c
 endif
LN=LN+1
 rend
 dec iyl
 jp nz,mp_l
 jp m_end

m_f                      ; Y alone
 ld a,d
 exx
 ld d,a
 ld e,#D0
 exx
 ld hl,(YP)
 ld a,(YV)
 ld d,a
 NUDGE
 jp mf_8
mf_l
 NUDGE
LN=0
 repeat 32
 if LN==8
mf_8
 endif
 ld e,(hl)
f_s{LN}
 nop
 nop
 ld a,(de)
 exx
 WR LN
LN=LN+1
 rend
 dec iyl
 jp nz,mf_l
 jp m_yend

m_pf                     ; X + Y, about 18.5 NOPs per sample
 ld a,d
 exx
 ld d,a
 ld e,#D0
 exx
 ld hl,(YP)
 ld a,(YV)
 ld d,a
 NUDGE
 jp pf_8
pf_l
 NUDGE
LN=0
 repeat 32
 if LN==8
pf_8
 endif
 if LN&1
 else
 pop bc
 endif
 ld e,(hl)
pf_s{LN}
 nop
 nop
 ld a,(de)
 if LN&1
 add a,b
 else
 add a,c
 endif
 exx
 WR LN
LN=LN+1
 rend
 dec iyl
 jp nz,pf_l
 jp m_yend

m_vf                     ; X*volume + Y
 ld a,(YV)
 ld b,a
 ld a,d
 ex af,af'
 ld a,b
 exx
 ld b,a
 ex af,af'
 ld d,a
 ld e,#D0
 exx
 ld hl,(YP)
vf_x
 ld d,0
 NUDGE
 jp vf_8
vf_l
 NUDGE
LN=0
 repeat 32
 if LN==8
vf_8
 endif
 if LN&1
 else
 pop bc
 endif
 ld a,(hl)
vf_s{LN}
 nop
 nop
 exx
 ld c,a
 ld a,(bc)
 ld c,a
 exx
 if LN&1
 ld e,b
 else
 ld e,c
 endif
 ld a,(de)
 exx
 add a,c
 WR LN
LN=LN+1
 rend
 dec iyl
 jp nz,vf_l
 jp m_yend

m_vh                     ; X*volume + Y, Y held for two lines: 19.5 NOPs
 ld a,(YV)
 ld b,a
 ld a,d
 ex af,af'
 ld a,b
 exx
 ld b,a
 ex af,af'
 ld d,a
 ld e,#D0
 exx
 ld hl,(YP)
vh_x
 ld d,0
 NUDGE
 jp vh_8
vh_l
 NUDGE
LN=0
 repeat 32
 if LN==8
vh_8
 endif
 if LN&1
 ld e,b
 else
 pop bc
 ld a,(hl)
vh_s{LN/2}
 nop
 nop
 exx
 ld c,a
 ld a,(bc)
 ld c,a
 exx
 ld e,c
 endif
 ld a,(de)
 exx
 add a,c
 WR LN
LN=LN+1
 rend
 dec iyl
 jp nz,vh_l
 jp m_yend

adjtab incbin 'bin/adj.bin'
orders incbin 'bin/orders.bin'
