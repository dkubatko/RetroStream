; iNES NROM, 32K PRG. D-pad moves the tree, A/B play two notes.
.segment "CODE"
.byte "NES",$1a,2,1
.res 10,0
reset:
 sei
 cld
 ldx #$ff
 txs
 inx
 stx $2000
 stx $2001
 bit $2002
wait1: bit $2002
 bpl wait1
wait2: bit $2002
 bpl wait2
 lda #$3f
 sta $2006
 lda #0
 sta $2006
palette:
 lda colors,x
 sta $2007
 inx
 cpx #32
 bne palette
 lda #$ff
 ldx #0
clear:
 sta $2004
 inx
 bne clear
 lda #120
 sta 0
 lda #110
 sta 1
 lda #0
 sta 2
 lda #1
 sta $4015
 lda #$10
 sta $2001
frame:
 bit $2002
 bpl frame
 lda #0
 sta $2003
 lda 1
 sta $2004
 lda #0
 sta $2004
 sta $2004
 lda 0
 sta $2004
 lda #1
 sta $4016
 lda #0
 sta $4016
 ldx #8
read:
 lda $4016
 lsr
 rol 3
 dex
 bne read
 lda 3
 and #$c0
 cmp 2
 beq move
 sta 2
 beq move
 lda #$94
 sta $4000
 lda #8
 sta $4001
 ldx #169
 bit 3
 bmi note
 ldx #213
note:
 stx $4002
 lda #$18
 sta $4003
move:
 lsr 3
 bcc left
 inc 0
left:
 lsr 3
 bcc down
 dec 0
down:
 lsr 3
 bcc up
 inc 1
up:
 lsr 3
 bcc done
 dec 1
done:
 jmp frame
colors:
.repeat 8
 .byte $01,$2a,$28,$30
.endrepeat
.res $7ffa-(*-reset),0
.word reset,reset,reset
.byte $00,$18,$3c,$18,$7e,$3c,$ff,$00
.byte $18,$00,$04,$00,$20,$00,$12,$18
.res 8192-16,0
