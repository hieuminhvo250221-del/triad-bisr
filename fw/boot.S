    .section .text.start
    .globl _start
_start:
    lui   sp, 4                 /* 0x4000: the stack stays in the boot memory */
    jal   ra, main
1:  j     1b

    .section .rodata
    .balign 4
    .globl payload_blob
    .globl payload_blob_end
payload_blob:
    .incbin "payload.bin"
    .balign 4
payload_blob_end:
