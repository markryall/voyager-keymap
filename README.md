# voyager-keymap

Build and flash a ZSA Voyager layout locally from a plain text file, instead
of through Oryx.

A layout is a `layout.txt`, drawn in the shape of the keyboard, and `make`
turns it into `keymaps/very_normal/keymap.c` with `keymapgen.py`. The
`layout.txt` here is an example (mine, as it was when this started); keep
yours wherever you like, like [keyboard-layout](https://github.com/markryall/keyboard-layout)
does. The generated `keymap.c` and `config.h` aren't kept in the repo. This repo is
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
make                              # compile the example; the .bin lands in the repo root
make LAYOUT=~/my/layout.txt       # compile yours
make LAYOUT=~/my/layout.txt flash # compile yours and flash it with zapp
```

## layout.txt

Each `layer NAME` is four rows of twelve keys (six per half) and a row of four
thumb keys. Spacing is free; line the columns up however reads best. The first
layer is the one the board starts on. Lines starting with `#` are comments.

| Write          | For                                                   |
|----------------|-------------------------------------------------------|
| `a` `;` `!` `{` | that character (shifted symbols type the symbol)     |
| `_`            | pass through to the layer below                       |
| `no`           | nothing                                               |
| `unds`         | underscore (`_` is taken)                             |
| `tab` `esc` `bspc` `del` `enter` `spc` | those keys                    |
| `shift` `ctl` `alt` `gui` (`rshift`, `rctl`, ...) | modifiers; on a Mac `cmd` is `gui` and `opt` is `alt` |
| `left` `right` `up` `down` `home` `end` `pgup` `pgdn` | navigation      |
| `vold` `volu` `mute` `rgb_tog` `rgb_mod` `f1`..`f24` | the rest         |
| `C-u` `S-v` `A-C-spc` `H-c` | with Ctrl, Shift, Alt, GUI; `H-` is all four |
| `s+ctl` `t+cmd` | s on tap, Ctrl on hold (left or right by the side it's on; `s+rctl` to choose) |
| `tab>numbers`  | tab on tap, the `numbers` layer on hold               |
| `@lower`       | the `lower` layer while held                          |
| `"gg"`         | types gg                                              |
| `KC_...`, `LCTL(KC_X)` | any QMK keycode, as is                        |

`setting NAME VALUE` (or `setting NAME` for a flag) goes into the generated
`config.h`, beside the defaults Oryx uses. Mine:

```
setting CHORDAL_HOLD        # home row mods only hold with a key on the other hand
setting FLOW_TAP_TERM 150   # typing fast, they're always letters
setting RETRO_TAPPING       # held and let go alone, still the letter
```

With `CHORDAL_HOLD` the thumb keys are exempt, so a thumb layer works with
keys on its own side.

A `lights` block after a layer colours its keys while that layer is on, in
the same shape, with `.` for off. Colours are named first:

```
color queen = 203 218 204   # QMK HSV, each 0-255
color moss  = #949114       # or a hex
```

The names come from [ZSA's colour namer](https://colours.zsa.io), the one
Oryx uses: `curl -X POST https://colours.zsa.io/names -H 'Content-Type:
application/json' -d '{"hexes":["#9E1DCC"]}'` says Prom Queen.

Started from Oryx layout `Xx6pM` revision `v6lKrl` (firmware 25.0).
`layout.txt` builds byte-for-byte what that revision's exported source builds
here. Oryx's own `.bin` differs, since it compiles with a newer gcc; to go
back to it, `zapp flash tmp/oryx-v6lKrl.bin`, or flash the revision from Oryx.
