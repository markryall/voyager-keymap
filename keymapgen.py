#!/usr/bin/env python3
"""Turn layout.txt into a QMK keymap.c for a ZSA Voyager.

layout.txt draws each layer in the shape of the keyboard: four rows of
twelve keys (six per half) and a row of four thumb keys. See README.md for
the key names. The key and LED order come from QMK's keyboard.json, so the
same file builds for the wired and wireless Voyager.

Usage: keymapgen.py LAYOUT KEYBOARD_JSON OUT

OUT is the keymap.c to write; config.h goes beside it.
"""

import os

import colorsys
import json
import re
import sys

ROWS = [12, 12, 12, 12, 4]
KEYS = sum(ROWS)

NAMED = {
    "_": "KC_TRANSPARENT",
    "no": "KC_NO",
    "tab": "KC_TAB",
    "esc": "KC_ESCAPE",
    "bspc": "KC_BSPC",
    "del": "KC_DELETE",
    "enter": "KC_ENTER",
    "spc": "KC_SPACE",
    "left": "KC_LEFT",
    "right": "KC_RIGHT",
    "up": "KC_UP",
    "down": "KC_DOWN",
    "home": "KC_HOME",
    "end": "KC_END",
    "pgup": "KC_PAGE_UP",
    "pgdn": "KC_PAGE_DOWN",
    "shift": "KC_LEFT_SHIFT",
    "ctl": "KC_LEFT_CTRL",
    "alt": "KC_LEFT_ALT",
    "gui": "KC_LEFT_GUI",
    "rshift": "KC_RIGHT_SHIFT",
    "rctl": "KC_RIGHT_CTRL",
    "ralt": "KC_RIGHT_ALT",
    "rgui": "KC_RIGHT_GUI",
    # Mac names: Cmd is GUI, Option is Alt.
    "cmd": "KC_LEFT_GUI",
    "opt": "KC_LEFT_ALT",
    "rcmd": "KC_RIGHT_GUI",
    "ropt": "KC_RIGHT_ALT",
    "vold": "KC_AUDIO_VOL_DOWN",
    "volu": "KC_AUDIO_VOL_UP",
    "mute": "KC_AUDIO_MUTE",
    "rgb_tog": "RGB_TOG",
    "rgb_mod": "RGB_MODE_FORWARD",
    "unds": "KC_UNDS",
    # Unshifted punctuation.
    ";": "KC_SCLN",
    "'": "KC_QUOTE",
    ",": "KC_COMMA",
    ".": "KC_DOT",
    "/": "KC_SLASH",
    "-": "KC_MINUS",
    "=": "KC_EQUAL",
    "[": "KC_LBRC",
    "]": "KC_RBRC",
    "\\": "KC_BSLS",
    "`": "KC_GRAVE",
    # Shifted symbols.
    "~": "KC_TILD",
    "!": "KC_EXLM",
    "@": "KC_AT",
    "#": "KC_HASH",
    "$": "KC_DLR",
    "%": "KC_PERC",
    "^": "KC_CIRC",
    "&": "KC_AMPR",
    "*": "KC_ASTR",
    "(": "KC_LPRN",
    ")": "KC_RPRN",
    "+": "KC_PLUS",
    "{": "KC_LCBR",
    "}": "KC_RCBR",
    "|": "KC_PIPE",
    ":": "KC_COLN",
    '"': "KC_DQUO",
    "<": "KC_LT",
    ">": "KC_GT",
    "?": "KC_QUES",
}
for c in "abcdefghijklmnopqrstuvwxyz0123456789":
    NAMED[c] = f"KC_{c.upper()}"
for n in range(1, 25):
    NAMED[f"f{n}"] = f"KC_F{n}"

# Emacs-style modifier prefixes: C-u, S-v, A-C-spc, H-c (all four).
PREFIX = {"C": "LCTL", "S": "LSFT", "A": "LALT", "G": "LGUI"}
HYPER = ["LALT", "LGUI", "LCTL", "LSFT"]

# Home-row mod names for x+mod; the side of the board picks left or right
# unless the name says (lctl, rgui, ...).
MODS = {"ctl": "CTL", "shift": "SFT", "alt": "ALT", "gui": "GUI", "opt": "ALT", "cmd": "GUI"}
MODIFIER_KEYS = {"KC_LEFT_CTRL", "KC_LEFT_SHIFT", "KC_LEFT_ALT", "KC_LEFT_GUI",
                 "KC_RIGHT_CTRL", "KC_RIGHT_SHIFT", "KC_RIGHT_ALT", "KC_RIGHT_GUI"}

RAW = re.compile(r"^[A-Z][A-Z0-9_]*(\(.*\))?$")


class LayoutError(Exception):
    pass


class Keymap:
    def __init__(self):
        self.colors = {}
        self.layers = []  # (name, [token]*KEYS, lights or None)
        self.macros = []  # strings to send
        self.dual = []  # (tap keycode, layer name)
        self.settings = {}  # config.h defines: name -> value ("" for a flag)

    def layer_names(self):
        return [name for name, _, _ in self.layers]


def parse(text):
    km = Keymap()
    lines = []
    for n, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        lines.append((n, stripped))

    i = 0
    while i < len(lines):
        n, line = lines[i]
        words = line.split()
        if words[0] == "setting":
            # setting FLOW_TAP_TERM 150   # a comment
            # setting CHORDAL_HOLD
            words = line.split(" #", 1)[0].split(None, 2)
            if len(words) < 2 or not re.fullmatch(r"[A-Z][A-Z0-9_]*", words[1]):
                raise LayoutError(f"line {n}: expected `setting NAME [VALUE]`")
            km.settings[words[1]] = words[2].strip() if len(words) > 2 else ""
            i += 1
        elif words[0] == "color":
            # color queen = 203 218 204   # a comment
            # color queen = #9E1DCC
            words = line.split(" #", 1)[0].split()
            if len(words) == 4 and words[2] == "=" and re.fullmatch(r"#[0-9A-Fa-f]{6}", words[3]):
                km.colors[words[1]] = hex_to_hsv(words[3])
            elif len(words) == 6 and words[2] == "=" and all(w.isdigit() for w in words[3:]):
                km.colors[words[1]] = tuple(int(w) for w in words[3:])
            else:
                raise LayoutError(f"line {n}: expected `color NAME = H S V` or `color NAME = #RRGGBB`")
            i += 1
        elif words[0] in ("layer", "lights"):
            block = words[0]
            if block == "layer":
                if len(words) != 2:
                    raise LayoutError(f"line {n}: expected `layer NAME`")
                name = words[1]
            elif not km.layers or km.layers[-1][2] is not None:
                raise LayoutError(f"line {n}: `lights` goes after the layer it colours")
            tokens = []
            i += 1
            for want in ROWS:
                if i >= len(lines):
                    raise LayoutError(f"line {n}: {block} ends early")
                rn, row = lines[i]
                got = row.split()
                if len(got) != want:
                    raise LayoutError(f"line {rn}: {len(got)} keys, the row has {want}")
                tokens.extend(got)
                i += 1
            if block == "layer":
                km.layers.append((name, tokens, None))
            else:
                name, keys, _ = km.layers[-1]
                km.layers[-1] = (name, keys, tokens)
        else:
            raise LayoutError(f"line {n}: expected `setting`, `color`, `layer` or `lights`, got {words[0]!r}")
    if not km.layers:
        raise LayoutError("no layers")
    return km


def hex_to_hsv(text):
    """QMK's 0-255 HSV for a #RRGGBB colour. Oryx's own conversion can land a
    hue or two away, so colours copied from Oryx keep its HSV numbers."""
    r, g, b = (int(text[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return round(h * 255), round(s * 255), round(v * 255)


def side(index):
    """'L' or 'R' for a position in the drawn grid."""
    if index >= 48:
        return "L" if index < 50 else "R"
    return "L" if index % 12 < 6 else "R"


def layer_id(km, name, n):
    if name not in km.layer_names():
        raise LayoutError(f"{n}: no layer called {name!r}")
    return name.upper()


def basic(km, tok, where):
    if tok in NAMED:
        return NAMED[tok]
    m = re.fullmatch(r"((?:[CSAGH]-)+)(.+)", tok)
    if m and m.group(2) in NAMED:
        mods = []
        for p in m.group(1).split("-")[:-1]:
            mods.extend(HYPER if p == "H" else [PREFIX[p]])
        code = NAMED[m.group(2)]
        for mod in reversed(mods):
            code = f"{mod}({code})"
        return code
    if RAW.match(tok):
        return tok
    raise LayoutError(f"{where}: don't know the key {tok!r}")


def keycode(km, tok, index, where):
    if tok.startswith('"') and tok.endswith('"') and len(tok) > 2:
        km.macros.append(tok[1:-1])
        return f"ST_MACRO_{len(km.macros) - 1}"
    if len(tok) > 1 and tok.startswith("@"):
        return f"MO({layer_id(km, tok[1:], where)})"
    if ">" in tok[1:]:
        tap, layer = tok.rsplit(">", 1)
        code = basic(km, tap, where)
        target = layer_id(km, layer, where)
        if code in MODIFIER_KEYS:
            # A tapped modifier can't go in LT(); Oryx's dual-function trick.
            km.dual.append((code, target))
            return f"DUAL_FUNC_{len(km.dual) - 1}"
        return f"LT({target}, {code})"
    if "+" in tok[1:]:
        tap, mod = tok.rsplit("+", 1)
        hand = side(index)
        if mod[0] in "lr" and mod[1:] in MODS:
            hand, mod = mod[0].upper(), mod[1:]
        if mod not in MODS:
            raise LayoutError(f"{where}: don't know the modifier {mod!r}")
        return f"MT(MOD_{hand}{MODS[mod]}, {basic(km, tap, where)})"
    return basic(km, tok, where)


def send_string(text):
    if re.fullmatch(r"[a-z0-9]+", text):
        return " ".join(f"SS_TAP(X_{c.upper()})" for c in text)
    return json.dumps(text)


def generate(km, keyboard):
    layout = [tuple(k["matrix"]) for k in keyboard["layouts"]["LAYOUT"]["layout"]]
    leds = [tuple(k["matrix"]) for k in keyboard["rgb_matrix"]["layout"]]
    if len(layout) != KEYS or len(leds) != KEYS:
        raise LayoutError(f"keyboard.json has {len(layout)} keys and {len(leds)} LEDs, expected {KEYS}")
    led_of = [leds.index(m) for m in layout]

    layers = []
    for name, tokens, _ in km.layers:
        codes = [keycode(km, t, i, f"layer {name}, key {i + 1}") for i, t in enumerate(tokens)]
        layers.append((name.upper(), codes))

    out = []
    w = out.append
    w("// Generated from layout.txt by keymapgen.py. Edit layout.txt, not this.\n")
    w('#include QMK_KEYBOARD_H\n#include "version.h"\n#define MOON_LED_LEVEL LED_LEVEL\n')
    w("#ifndef ZSA_SAFE_RANGE\n#define ZSA_SAFE_RANGE SAFE_RANGE\n#endif\n\n")
    w("enum layers {\n" + "".join(f"  {n},\n" for n, _ in layers) + "};\n\n")
    w("enum custom_keycodes {\n  RGB_SLD = ZSA_SAFE_RANGE,\n")
    w("".join(f"  ST_MACRO_{i},\n" for i in range(len(km.macros))))
    w("};\n\n")
    for i, _ in enumerate(km.dual):
        w(f"#define DUAL_FUNC_{i} LT({12 + i}, KC_F{4 + i})\n")
    w("\nconst uint16_t PROGMEM keymaps[][MATRIX_ROWS][MATRIX_COLS] = {\n")
    for name, codes in layers:
        w(f"  [{name}] = LAYOUT_voyager(\n    " + ", ".join(codes) + "\n  ),\n")
    w("};\n\n")

    if "CHORDAL_HOLD" in km.settings:
        # A hold only counts with a key on the other hand. Thumb keys are
        # exempt, so a thumb layer works with keys on its own side.
        hands = ["'*'" if i >= 48 else f"'{side(i)}'" for i in range(KEYS)]
        w("const char chordal_hold_layout[MATRIX_ROWS][MATRIX_COLS] PROGMEM = LAYOUT_voyager(\n    ")
        w(", ".join(hands) + "\n);\n\n")

    lit = [(name.upper(), lights) for name, _, lights in km.layers if lights]
    w("extern rgb_config_t rgb_matrix_config;\n\n")
    w("RGB hsv_to_rgb_with_value(HSV hsv) {\n  RGB rgb = hsv_to_rgb( hsv );\n")
    w("  float f = (float)rgb_matrix_config.hsv.v / UINT8_MAX;\n")
    w("  return (RGB){ f * rgb.r, f * rgb.g, f * rgb.b };\n}\n\n")
    w("void keyboard_post_init_user(void) {\n  rgb_matrix_enable();\n}\n\n")
    w("const uint8_t PROGMEM ledmap[][RGB_MATRIX_LED_COUNT][3] = {\n")
    for name, lights in lit:
        hsv = [(0, 0, 0)] * KEYS
        for i, c in enumerate(lights):
            if c == ".":
                continue
            if c not in km.colors:
                raise LayoutError(f"lights for {name.lower()}, key {i + 1}: no color called {c!r}")
            hsv[led_of[i]] = km.colors[c]
        w(f"    [{name}] = {{ " + ", ".join("{%d,%d,%d}" % v for v in hsv) + " },\n\n")
    w("};\n\n")
    w("""void set_layer_color(int layer) {
  for (int i = 0; i < RGB_MATRIX_LED_COUNT; i++) {
    HSV hsv = {
      .h = pgm_read_byte(&ledmap[layer][i][0]),
      .s = pgm_read_byte(&ledmap[layer][i][1]),
      .v = pgm_read_byte(&ledmap[layer][i][2]),
    };
    if (!hsv.h && !hsv.s && !hsv.v) {
        rgb_matrix_set_color( i, 0, 0, 0 );
    } else {
        RGB rgb = hsv_to_rgb_with_value(hsv);
        rgb_matrix_set_color(i, rgb.r, rgb.g, rgb.b);
    }
  }
}

bool rgb_matrix_indicators_user(void) {
  if (rawhid_state.rgb_control) {
      return false;
  }
  if (!keyboard_config.disable_layer_led) {
    switch (biton32(layer_state)) {
""")
    for name, _ in lit:
        w(f"      case {name}:\n        set_layer_color({name});\n        break;\n")
    w("""     default:
        if (rgb_matrix_get_flags() == LED_FLAG_NONE) {
          rgb_matrix_set_color_all(0, 0, 0);
        }
    }
  } else {
    if (rgb_matrix_get_flags() == LED_FLAG_NONE) {
      rgb_matrix_set_color_all(0, 0, 0);
    }
  }

  return true;
}

bool process_record_user(uint16_t keycode, keyrecord_t *record) {
  switch (keycode) {
  case QK_MODS ... QK_MODS_MAX:
    // Mouse and consumer keys (volume, media) with modifiers work inconsistently across operating systems,
    // this makes sure that modifiers are always applied to the key that was pressed.
    if (IS_CONSUMER_KEYCODE(QK_MODS_GET_BASIC_KEYCODE(keycode))) {
      if (record->event.pressed) {
        add_mods(QK_MODS_GET_MODS(keycode));
        send_keyboard_report();
        wait_ms(2);
        register_code(QK_MODS_GET_BASIC_KEYCODE(keycode));
        return false;
      } else {
        wait_ms(2);
        del_mods(QK_MODS_GET_MODS(keycode));
      }
    }
    break;
""")
    for i, text in enumerate(km.macros):
        w(f"    case ST_MACRO_{i}:\n    if (record->event.pressed) {{\n")
        w(f"      SEND_STRING({send_string(text)});\n    }}\n    break;\n")
    for i, (code, target) in enumerate(km.dual):
        w(f"""
    case DUAL_FUNC_{i}:
      if (record->tap.count > 0) {{
        if (record->event.pressed) {{
          register_code16({code});
        }} else {{
          unregister_code16({code});
        }}
      }} else {{
        if (record->event.pressed) {{
          layer_on({target});
        }} else {{
          layer_off({target});
        }}
      }}
      return false;
""")
    w("""    case RGB_SLD:
      if (record->event.pressed) {
        rgblight_mode(1);
      }
      return false;
  }
  return true;
}
""")
    return "".join(out)


# What Oryx puts in every Voyager config.h; a setting with the same name wins.
CONFIG_DEFAULTS = {
    "USB_SUSPEND_WAKEUP_DELAY": "0",
    "LAYER_STATE_8BIT": "",
    "RGB_MATRIX_STARTUP_SPD": "60",
}


def config(km):
    defines = {**CONFIG_DEFAULTS, **km.settings}
    lines = ["// Generated from layout.txt by keymapgen.py. Edit layout.txt, not this.\n"]
    for name, value in defines.items():
        lines.append(f"#define {name} {value}".rstrip() + "\n")
    return "".join(lines)


def write_if_changed(path, text):
    try:
        with open(path) as f:
            if f.read() == text:
                return
    except FileNotFoundError:
        pass
    with open(path, "w") as f:
        f.write(text)


def main(argv):
    if len(argv) != 4:
        sys.exit(__doc__.strip())
    _, layout_path, keyboard_path, out_path = argv
    try:
        with open(layout_path) as f:
            km = parse(f.read())
        with open(keyboard_path) as f:
            keyboard = json.load(f)
        code = generate(km, keyboard)
    except LayoutError as e:
        sys.exit(f"{layout_path}: {e}")
    write_if_changed(out_path, code)
    write_if_changed(os.path.join(os.path.dirname(out_path), "config.h"), config(km))


if __name__ == "__main__":
    main(sys.argv)
