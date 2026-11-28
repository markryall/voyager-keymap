# voyager-keymap

My ZSA Voyager layout as plain QMK source, built and flashed locally instead
of through Oryx.

The keymap lives in `keyboards/zsa/voyager/keymaps/very_normal/`. This repo is
a [QMK external userspace](https://docs.qmk.fm/newbs_external_userspace): ZSA's
QMK fork is cloned into `.qmk/` (ignored) on the branch in the `Makefile`, and
never edited.

## Setup

```sh
brew install qmk/qmk/qmk   # QMK CLI and the ARM toolchain
brew install zapp          # ZSA's flasher
make setup                 # clone ZSA's fork into .qmk/
```

## Use

```sh
make         # compile; the .bin lands in the repo root
make flash   # compile and flash it with zapp
```

## Layers

| Layer  | Reached by                       | Holds                                |
|--------|----------------------------------|--------------------------------------|
| BASE   |                                  | letters, home-row mods on S D T / J K E |
| SYM    | hold left thumb-inner            | shifted symbols                      |
| NUM    | hold right thumb-inner           | numbers and brackets                 |
| FN     | hold Tab, or left thumb's second key | hyper-c, numpad, RGB             |
| MIRROR | hold bottom-left                 | right half mirrored onto the left    |
| VIM    | hold right thumb backspace       | vim motions                          |

Started from Oryx layout `Xx6pM` revision `v6lKrl` (firmware 25.0).
