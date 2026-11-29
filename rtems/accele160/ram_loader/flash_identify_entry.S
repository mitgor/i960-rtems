/* Keep the payload entry at the first byte without relying on a section
 * attribute unsupported by the historic i960 COFF compiler. */
 .section .entry,"ax"
 .globl _ram_payload_entry
_ram_payload_entry:
 b _accele160_flash_identify_main
