/* Boot image in the CPU's boot memory (16 kB, stack at the top) */
MEMORY { BOOT (rwx) : ORIGIN = 0, LENGTH = 16K }
ENTRY(_start)
SECTIONS
{
    .text   : { *(.text.start) *(.text*) } > BOOT
    .rodata : { *(.rodata*) *(.srodata*) } > BOOT
    .data   : { *(.data*) *(.sdata*) } > BOOT
    . = ALIGN(4);
    __boot_image_end = .;
    .bss    : { *(.bss*) *(.sbss*) *(COMMON) } > BOOT
    . = ALIGN(4);
    _end = .;
    ASSERT(_end < 0x3000, "boot image too large")
}
