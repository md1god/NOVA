/* Placeholder freestanding linker script (U16-1 scaffold). */
ENTRY(nova_entry)
SECTIONS { . = 1M; .text : { *(.text*) } .rodata : { *(.rodata*) } .data : { *(.data*) } .bss : { *(.bss*) } }
