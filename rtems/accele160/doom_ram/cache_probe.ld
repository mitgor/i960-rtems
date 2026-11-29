ENTRY(_ram_payload_entry)
SECTIONS {
  . = 0xc0710000;
  .text : { KEEP(*(.entry)) *(.text*) *(.rodata*) }
  .data : { *(.data*) }
  .bss (NOLOAD) : { *(.bss*) *(COMMON) }
  ASSERT(. <= 0xc0711000, "cache probe exceeds one RAM1 page")
}
