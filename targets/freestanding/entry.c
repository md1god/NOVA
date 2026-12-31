#include <stdint.h>

void nova_entry(void) {
    /* placeholder: real freestanding runtime not implemented */
    volatile uint64_t *vga = (volatile uint64_t*)0xB8000;
    (void)vga;
    for (;;) { __asm__ volatile (\"hlt\"); }
}
