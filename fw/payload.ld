/* The payload image in the TRIAD memory: text + rodata + data + bss must fit below the scratch word (0x3F0). */
MEMORY { TRIAD (rwx) : ORIGIN = 0x10000000, LENGTH = 1008 }
ENTRY(payload)
SECTIONS
{
    .text   : { *(.text.payload) *(.text*) } > TRIAD
    __payload_text_end = .;
    .rodata : { *(.rodata*) *(.srodata*) } > TRIAD
    .data   : { *(.data*) *(.sdata*) } > TRIAD
    . = ALIGN(4);
    __payload_image_end = .;
    .bss    : { *(.bss*) *(.sbss*) *(COMMON) } > TRIAD
    . = ALIGN(4);
    __payload_bss_end = .;
    ASSERT(__payload_bss_end <= 0x10000000 + 1008, "payload does not fit in the TRIAD memory image area")
}
