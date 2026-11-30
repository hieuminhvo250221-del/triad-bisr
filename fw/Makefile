# TRIAD-SoC firmware (RISC-V rv32i, no libc).  Use fw/build.sh; the objects go to $(OUT).
OUT ?= ../build/soc/fw
CC  := riscv64-unknown-elf-gcc
CFLAGS := -march=rv32i -mabi=ilp32 -ffreestanding -nostdlib -O2 -Wall -fno-builtin -fno-tree-loop-distribute-patterns -fno-pic

all: $(OUT)/firmware.elf $(OUT)/payload.elf

$(OUT)/payload.o: payload.c
	mkdir -p $(OUT)
	$(CC) $(CFLAGS) -c $< -o $@
$(OUT)/payload.elf: $(OUT)/payload.o payload.ld
	$(CC) $(CFLAGS) -nostartfiles -T payload.ld -o $@ $(OUT)/payload.o
$(OUT)/payload.bin: $(OUT)/payload.elf
	riscv64-unknown-elf-objcopy -O binary $< $@
$(OUT)/payload_ref.o: payload.c
	$(CC) $(CFLAGS) -Dpayload=payload_ref -c $< -o $@
$(OUT)/main.o: main.c soc.h
	$(CC) $(CFLAGS) -c $< -o $@
$(OUT)/boot.o: boot.S $(OUT)/payload.bin
	$(CC) $(CFLAGS) -I$(OUT) -c $< -o $@
$(OUT)/firmware.elf: $(OUT)/boot.o $(OUT)/main.o $(OUT)/payload_ref.o boot.ld
	$(CC) $(CFLAGS) -nostartfiles -T boot.ld -Wl,-Map=$(OUT)/firmware.map -o $@ $(OUT)/boot.o $(OUT)/main.o $(OUT)/payload_ref.o
