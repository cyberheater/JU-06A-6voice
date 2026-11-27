ENTRY(hdr)
SECTIONS {
  . = 0x60340000;
  .all : {
    KEEP(*(.hdr))
    *(.text*) *(.rodata*) *(.data*) *(.bss*) *(COMMON)
    . = ALIGN(4);
  }
  /DISCARD/ : { *(.ARM.exidx*) *(.comment) *(.ARM.attributes) }
}
