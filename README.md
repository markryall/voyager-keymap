# voyager-keymap

Build and flash a ZSA Voyager layout locally from a plain text file, instead
of through Oryx.

A layout is a `layout.txt`, drawn in the shape of the keyboard, and `make`
turns it into `keymaps/very_normal/keymap.c` with `keymapgen.py`. The
`layout.txt` here is an example for the wired Voyager (mine, as it was when
this started), and `wireless.txt` is ZSA's default for the wireless Voyager with
a Navigator trackpad and trackball. Keep yours wherever you like, like
[keyboard-layout](https://github.com/markryall/keyboard-layout) does. The
generated keymap folder (`keymap.c`, `config.h`, `rules.mk`, `keymap.json`)
isn't kept in the repo. This repo is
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
make LAYOUT=wireless.txt          # compile the wireless example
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
| `vold` `volu` `mute` `prev` `next` `stop` `play` | media keys       |
| `caps` `caps_word` `lock` `boot` | Caps Lock, Caps Word, layer lock, bootloader |
| `rgb_tog` `rgb_mod` `rgb_vai` `rgb_vad` `rgb_sld` `layer_color` `f1`..`f24` | the rest |
| `hsv:red`      | sets the lights to the `color` called red             |
| `btn1` `btn2` `btn3` `drag_scroll` `toggle_scroll` `cpi_up` `cpi_down` | mouse buttons, and the Navigator's scrolling and speed |
| `bt_menu` `ship` | the wireless Voyager's Bluetooth menu and ship mode |
| `C-u` `S-v` `A-C-spc` `H-c` | with Ctrl, Shift, Alt, GUI; `H-` is all four |
| `s+ctl` `t+cmd` | s on tap, Ctrl on hold (left or right by the side it's on; `s+rctl` to choose) |
| `=+esc`        | = on tap, Esc on hold (any key)                       |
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
keys on its own side. A setting whose value is a layer's name gets the layer's
number (`setting AUTOMOUSE_LAYER mouse`), since `config.h` can't see the names.

`combo caps = '+shift bspc+shift` makes pressing those keys together type
Caps Lock. The keys are written as they are in the layers.

`include layout.txt` reads another layout in its place (relative to the file
that includes it), so one board's layout can build on another's. Anything
after it adds to it or wins over it: a later `setting`, and a `layer` with a
name that's already there, which replaces that layer where it is, `lights`
and all.

## The wireless Voyager and the Navigators

`keyboard wireless_voyager` builds for the wireless Voyager (the default is
`keyboard voyager`), and adds ZSA's `wireless` module. `module NAME` adds
another of ZSA's QMK modules from `.qmk/modules/zsa/`; for a Navigator
trackball, trackpad, or both, and the layer that comes on when one moves:

```
module navigator_trackball
module navigator_trackpad
module automouse
setting AUTOMOUSE_LAYER mouse
```

The Navigators aren't keys, so the layers keep their shape. `rules.mk` gets
what Oryx would give it for the keys and modules used (mouse keys, Caps Word,
combos, layer lock, the trackpad's driver); `rule NAME VALUE` adds or changes
a line. `wireless.txt` has all of it.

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

`wireless.txt` is Oryx layout `q6ENV` revision `DzvR7K` (firmware 25.0), and
builds byte-for-byte what its exported source builds here, once the source's
placeholder for its one dual-function key (`LT(3, KC_I)`) is changed to the
one `keymapgen.py` uses (`LT(12, KC_F4)`); Oryx picks its placeholder
arbitrarily, and it does nothing itself. Oryx's own `.bin` is
`tmp/oryx-DzvR7K.bin`.
