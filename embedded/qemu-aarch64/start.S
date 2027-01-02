.global _start

.section .text.boot
_start:
    ldr x0, =stack_top
    mov sp, x0
    ldr x0, =vectors
    msr vbar_el1, x0
    bl main
1:
    wfe
    b 1b

/* Minimal AArch64 exception vector table (2048-byte aligned).
   Only the Current EL with SPx synchronous entry is handled: it reports
   the exception over UART0 and returns to the instruction after SVC. */
.macro ventry label
    .balign 128
    b \label
.endm

.section .text
.balign 2048
vectors:
    ventry exc_hang   /* 0x000 Current EL SP0 sync */
    ventry exc_hang   /* 0x080 Future */
    ventry exc_hang   /* 0x100 Future */
    ventry exc_hang   /* 0x180 Future */
    ventry el1_sync   /* 0x200 Current EL SPx sync */
    ventry exc_hang   /* 0x280 Current EL SPx IRQ */
    ventry exc_hang   /* 0x300 Current EL SPx FIQ */
    ventry exc_hang   /* 0x380 Current EL SPx SError */
    ventry exc_hang   /* 0x400 Lower EL AArch64 sync */
    ventry exc_hang   /* 0x480 Future */
    ventry exc_hang   /* 0x500 Future */
    ventry exc_hang   /* 0x580 Future */
    ventry exc_hang   /* 0x600 Lower EL AArch32 sync */
    ventry exc_hang   /* 0x680 Future */
    ventry exc_hang   /* 0x700 Future */
    ventry exc_hang   /* 0x780 Future */

el1_sync:
    sub sp, sp, #16
    stp x0, x1, [sp]
    ldr x0, =0x09000000     /* QEMU virt PL011 UART0 */
    mov w1, #'N'
    str w1, [x0]
    mov w1, #'O'
    str w1, [x0]
    mov w1, #'V'
    str w1, [x0]
    mov w1, #'A'
    str w1, [x0]
    mov w1, #'_'
    str w1, [x0]
    mov w1, #'S'
    str w1, [x0]
    mov w1, #'V'
    str w1, [x0]
    mov w1, #'C'
    str w1, [x0]
    mov w1, #'_'
    str w1, [x0]
    mov w1, #'O'
    str w1, [x0]
    mov w1, #'K'
    str w1, [x0]
    mov w1, #10
    str w1, [x0]
    /* ELR_EL1 already points at the instruction after SVC; nothing to advance. */
    ldp x0, x1, [sp]
    add sp, sp, #16
    eret

exc_hang:
    wfe
    b exc_hang
