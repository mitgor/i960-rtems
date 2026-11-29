/* Operation-13 returning probe. g0 is the seven-word report; g1 is nonce.
 * The stock reset path reads this same address before loading firmware.
 * Only the low byte is needed by the emulator's board-selector check.
 */
 .text
 .globl _start
_start:
 lda 0x314e5552,r4
 st r4,(g0)
 st g1,4(g0)
 lda 0x31454e4f,r4
 st r4,8(g0)
 lda 0xe0400000,r5
 ldob (r5),r4
 st r4,24(g0)
 mov 0,g0
 ret
