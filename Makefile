# ZSA's QMK fork, pinned to the firmware revision Oryx last built against.
QMK_BRANCH := firmware25
KEYMAP     := very_normal
# The layout to build: this repo's example, or yours (make LAYOUT=~/my/layout.txt).
LAYOUT     ?= layout.txt
# The board comes from the layout's `keyboard` line: voyager unless it says.
KEYBOARD   := zsa/$(shell python3 keymapgen.py --keyboard $(LAYOUT))
KEYMAP_C   := keyboards/$(KEYBOARD)/keymaps/$(KEYMAP)/keymap.c
BIN        := $(subst /,_,$(KEYBOARD))_$(KEYMAP).bin

export QMK_HOME      := $(CURDIR)/.qmk
export QMK_USERSPACE := $(CURDIR)
# Homebrew keeps QMK's ARM compiler keg-only, off the PATH.
export PATH := $(shell brew --prefix)/opt/arm-none-eabi-gcc@8/bin:$(shell brew --prefix)/opt/arm-none-eabi-binutils/bin:$(PATH)

# keymap.c, and config.h, rules.mk and keymap.json beside it, are regenerated
# every time (LAYOUT may point anywhere), but each is only rewritten when it
# changes, so an unchanged layout doesn't recompile.
.PHONY: build flash setup clean $(KEYMAP_C)

build: .qmk/.ready $(KEYMAP_C)
	qmk compile -kb $(KEYBOARD) -km $(KEYMAP)

# Flashes over the cable with ZSA's zapp (brew install zapp).
flash: build
	zapp flash $(BIN)

setup: .qmk/.ready

$(KEYMAP_C): .qmk/.ready
	python3 keymapgen.py $(LAYOUT) .qmk/keyboards/$(KEYBOARD)/keyboard.json $@

.qmk/.ready:
	git clone --depth 1 --branch $(QMK_BRANCH) --recurse-submodules --shallow-submodules \
		https://github.com/zsa/qmk_firmware .qmk
	touch $@

clean:
	rm -rf .build *.bin $(KEYMAP_C)
