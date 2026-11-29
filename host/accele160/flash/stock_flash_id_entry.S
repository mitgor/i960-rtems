/* Run the existing FF/90/FF Intel-ID probe from RAM under stock 0x8f.
 * Return through the exact stock unsupported completion path. */
 .section .entry,"ax"
 .globl stock_flash_id_entry
stock_flash_id_entry:
 lda 0xc000f800,g0
 call _stock_flash_id_main
 lda 0xc0023790,g1
 bx (g1)
