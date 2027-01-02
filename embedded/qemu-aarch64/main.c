#include <stdint.h>
#define UART0 ((volatile uint32_t*)0x09000000u)
static void uart_putc(char c){ *UART0 = (uint32_t)c; }
static void uart_puts(const char *s){ while(*s) uart_putc(*s++); }
int main(void){
    uart_puts("NOVA_SVC_BEFORE\n");
    __asm__ volatile("svc #0" ::: "memory");
    uart_puts("NOVA_QEMU_OK\n");
    /* QEMU virt: just halt loop. */
    return 0;
}
