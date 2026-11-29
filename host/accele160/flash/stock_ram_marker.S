/* Temporary stock 0x8f RAM-route proof. Report a marker, then execute the
 * original unsupported handler so the command still completes as stock.
 * This is never placed in a flash image. */
 .text
 .globl stock_ram_marker
stock_ram_marker:
 lda 0x314d4152,g1
 st g1,0xc000f800
 lda 0xc0023790,g1
 bx (g1)
