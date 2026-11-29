ENTRY(stock_flash_id_entry)
SECTIONS {
  . = 0xc000f900;
  .text : { KEEP(*(.entry)) *(.text*) *(.rodata*) }
  .data : { *(.data*) }
  .bss (NOLOAD) : { *(.bss*) *(COMMON) }
  ASSERT(. <= 0xc000ff00, "stock RAM flash-ID code exceeds reviewed slot")
}
