/* First RAM-only execution probe. The resident RTEMS task calls this function
 * with the RAM1 control page pointer in g0; it returns a fixed word in g0. */
 .section .entry,"ax"
 .globl _ram_payload_entry
_ram_payload_entry:
 lda 0x9601abcd,g0
 ret
