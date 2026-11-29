ENTRY(_ram_payload_entry)
SECTIONS {
  . = 0xc0710000;
  .text : { KEEP(*(.entry)) *(.text*) *(.rodata*) }
  .data : { *(.data*) }
  . = ALIGN(16);
  _runner_bss_start = .;
  .bss (NOLOAD) : { *(.bss*) *(COMMON) }
  . = ALIGN(16);
  _runner_bss_end = .;
  ASSERT(. <= 0xc07d0000, "Doom runner overlaps odd-page frame stage")
}
