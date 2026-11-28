# ZSA's QMK fork, pinned to the firmware revision Oryx last built against.
QMK_BRANCH := firmware25
KEYBOARD   := zsa/voyager
KEYMAP     := very_normal
# The layout to build: this repo's example, or yours (make LAYOUT=~/my/layout.txt).
LAYOUT     ?= layout.txt
KEYMAP_C   := keyboards/$(KEYBOARD)/keymaps/$(KEYMAP)/keymap.c

export QMK_HOME      := $(CURDIR)/.qmk
export QMK_USERSPACE := $(CURDIR)
# Homebrew keeps QMK's ARM compiler keg-only, off the PATH.
export PATH := $(shell brew --prefix)/opt/arm-none-eabi-gcc@8/bin:$(shell brew --prefix)/opt/arm-none-eabi-binutils/bin:$(PATH)

# keymap.c is regenerated every time (LAYOUT may point anywhere), but only
# rewritten when it changes, so an unchanged layout doesn't recompile.
.PHONY: build flash setup clean $(KEYMAP_C)

build: .qmk/.ready $(KEYMAP_C)
	qmk compile -kb $(KEYBOARD) -km $(KEYMAP)

# Flashes over the cable with ZSA's zapp (brew install zapp).
flash: build
	zapp flash zsa_voyager_$(KEYMAP).bin

setup: .qmk/.ready

$(KEYMAP_C): .qmk/.ready
	python3 keymapgen.py $(LAYOUT) .qmk/keyboards/$(KEYBOARD)/keyboard.json $@

.qmk/.ready:
	git clone --depth 1 --branch $(QMK_BRANCH) --recurse-submodules --shallow-submodules \
		https://github.com/zsa/qmk_firmware .qmk
	touch $@

clean:
	rm -rf .build *.bin $(KEYMAP_C)
