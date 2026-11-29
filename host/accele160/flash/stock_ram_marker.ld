SECTIONS
{
  . = 0xc000f900;
  .text : { *(.text*) }
  /DISCARD/ : { *(.comment*) *(.note*) }
}
ASSERT(SIZEOF(.text) <= 64, "RAM marker exceeds reviewed slot")
