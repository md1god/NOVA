CROSS ?= aarch64-linux-gnu-
CC := $(CROSS)gcc
LD := $(CROSS)ld
OBJCOPY := $(CROSS)objcopy
CFLAGS := -Os -ffreestanding -nostdlib -nostartfiles -Wall -Wextra

all: kernel.elf
kernel.elf: start.S main.c link.ld
	$(CC) $(CFLAGS) -c start.S -o start.o
	$(CC) $(CFLAGS) -c main.c -o main.o
	$(LD) -T link.ld start.o main.o -o kernel.elf
clean:
	rm -f start.o main.o kernel.elf
run: kernel.elf
	qemu-system-aarch64 -machine virt -cpu cortex-a57 -nographic -kernel kernel.elf -serial mon:stdio
