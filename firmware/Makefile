# Coolant Sense v1 firmware.
#   ./fetch_deps.sh && make        (arm-none-eabi-gcc; newlib not needed)
#   make VID=0x1209 PID=0x....     (your own USB ID; default is the pid.codes test ID 1209:0001)
#   make flash                     (dfu-util; the board must be in its ROM bootloader, 0483:df11)
CROSS   ?= arm-none-eabi-
VID     ?= 0x1209
PID     ?= 0x0001
CC      := $(CROSS)gcc
OBJCOPY := $(CROSS)objcopy
SIZE    := $(CROSS)size

TUSB := ext/tinyusb/src
SRC  := src/main.c src/usb_desc.c src/startup.c src/sys.c \
        $(TUSB)/tusb.c $(TUSB)/common/tusb_fifo.c \
        $(TUSB)/device/usbd.c \
        $(TUSB)/class/hid/hid_device.c \
        $(TUSB)/portable/st/stm32_fsdev/dcd_stm32_fsdev.c \
        $(TUSB)/portable/st/stm32_fsdev/fsdev_common.c

INC  := -Isrc/include -Isrc -I$(TUSB) \
        -Iext/cmsis-device-f0/Include -Iext/cmsis-core

CFLAGS := -mcpu=cortex-m0 -mthumb -mfloat-abi=soft -Os -g \
          -ffreestanding -ffunction-sections -fdata-sections \
          -Wall -Wextra -Wno-unused-parameter \
          -DSTM32F042x6 -DCFG_TUSB_MCU=OPT_MCU_STM32F0 \
          -DUSB_VID=$(VID) -DUSB_PID=$(PID) $(INC)
LDFLAGS := -mcpu=cortex-m0 -mthumb -nostdlib -nostartfiles -Wl,--gc-sections \
           -Wl,-Map=build/sense.map -T stm32f042x6.ld

OBJ := $(patsubst %.c,build/%.o,$(SRC))

all: build/sense.bin

build/%.o: %.c
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@

build/sense.elf: $(OBJ) stm32f042x6.ld
	$(CC) $(LDFLAGS) $(OBJ) -lgcc -o $@
	$(SIZE) $@

build/sense.bin: build/sense.elf
	$(OBJCOPY) -O binary $< $@

flash: build/sense.bin
	dfu-util -d 0483:df11 -a 0 -s 0x08000000:leave -D build/sense.bin

clean:
	rm -rf build

.PHONY: all flash clean
