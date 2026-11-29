ENTRY(_ram_payload_entry)
SECTIONS {
  . = 0xc0710000;
  .text : { KEEP(*(.entry)) *(.text*) *(.rodata*) }
  .data : { *(.data*) }
  .bss (NOLOAD) : { *(.bss*) *(COMMON) }
  ASSERT(. <= 0xc07f0000, "engine stage image exceeds RAM1 window")
}
