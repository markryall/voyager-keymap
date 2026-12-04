#!/usr/bin/env python3
"""Turn layout.txt into a QMK keymap.c for a ZSA Voyager.

layout.txt draws each layer in the shape of the keyboard: four rows of
twelve keys (six per half) and a row of four thumb keys. See README.md for
the key names. The key and LED order come from QMK's keyboard.json, so the
same file builds for the wired and wireless Voyager; `keyboard
wireless_voyager` picks the wireless one.

Usage: keymapgen.py LAYOUT KEYBOARD_JSON OUT
       keymapgen.py --keyboard LAYOUT

OUT is the keymap.c to write; config.h, rules.mk and keymap.json go beside
it. --keyboard prints the layout's keyboard (voyager or wireless_voyager).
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
    "rgb_vai": "RGB_VAI",
    "rgb_vad": "RGB_VAD",
    "rgb_sld": "RGB_SLD",
    "layer_color": "TOGGLE_LAYER_COLOR",
    "prev": "KC_MEDIA_PREV_TRACK",
    "next": "KC_MEDIA_NEXT_TRACK",
    "stop": "KC_MEDIA_STOP",
    "play": "KC_MEDIA_PLAY_PAUSE",
    "caps": "KC_CAPS",
    "caps_word": "CW_TOGG",
    "lock": "QK_LLCK",
    "boot": "QK_BOOT",
    # Mouse, and ZSA's Navigator trackball and trackpad.
    "btn1": "KC_MS_BTN1",
    "btn2": "KC_MS_BTN2",
    "btn3": "KC_MS_BTN3",
    "drag_scroll": "DRAG_SCROLL",
    "toggle_scroll": "TOGGLE_SCROLL",
    "cpi_up": "NAVIGATOR_INC_CPI",
    "cpi_down": "NAVIGATOR_DEC_CPI",
    # The wireless Voyager.
    "bt_menu": "BT_MENU",
    "ship": "ZSA_SHP",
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

# What `keyboard` can say, and the modules each one always needs.
KEYBOARDS = {"voyager": [], "wireless_voyager": ["zsa/wireless"]}

RAW = re.compile(r"^[A-Z][A-Z0-9_]*(\(.*\))?$")


class LayoutError(Exception):
    pass


class Keymap:
    def __init__(self):
        self.colors = {}
        self.layers = []  # (name, [token]*KEYS, lights or None)
        self.macros = []  # strings to send
        self.dual = []  # (tap keycode, ("layer", name) or ("key", keycode) on hold)
        self.hsv = []  # (h, s, v) for keys that set the lights to a colour
        self.combos = []  # (line, result token, [key token])
        self.settings = {}  # config.h defines: name -> value ("" for a flag)
        self.rules = {}  # rules.mk: name -> value
        self.modules = []  # QMK community modules, besides the defaults
        self.keyboard = "voyager"
        self.codes = []  # every keycode used, once generated

    def layer_names(self):
        return [name for name, _, _ in self.layers]


def read_lines(text, path, within=()):
    """The layout's lines that aren't blank or comments, each with where it
    is: `line 12`, or `layout.txt line 12` for a line from an include. An
    `include FILE` line is replaced by that file's lines; FILE is relative
    to the file that includes it."""
    lines = []
    for n, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        where = f"line {n}" if not within else f"{os.path.basename(path)} line {n}"
        words = stripped.split(" #", 1)[0].split()
        if words[0] != "include":
            lines.append((where, stripped))
            continue
        if len(words) != 2:
            raise LayoutError(f"{where}: expected `include FILE`")
        base = os.path.dirname(path) if path else "."
        target = os.path.normpath(os.path.join(base, os.path.expanduser(words[1])))
        if target in within or (path and target == os.path.normpath(path)):
            raise LayoutError(f"{where}: {words[1]} includes itself")
        try:
            with open(target) as f:
                included = f.read()
        except OSError as e:
            raise LayoutError(f"{where}: can't read {words[1]}: {e.strerror}")
        lines.extend(read_lines(included, target, (*within, os.path.normpath(path or ""), target)))
    return lines


def parse(text, path=None):
    km = Keymap()
    lines = read_lines(text, path)
    current = None  # the layer a `lights` block colours

    i = 0
    while i < len(lines):
        n, line = lines[i]
        words = line.split()
        if words[0] == "keyboard":
            # keyboard wireless_voyager
            words = line.split(" #", 1)[0].split()
            if len(words) != 2 or words[1] not in KEYBOARDS:
                raise LayoutError(f"{n}: expected `keyboard " + "` or `keyboard ".join(KEYBOARDS) + "`")
            km.keyboard = words[1]
            i += 1
        elif words[0] == "module":
            # module navigator_trackball   (zsa/ is implied)
            words = line.split(" #", 1)[0].split()
            if len(words) != 2:
                raise LayoutError(f"{n}: expected `module NAME`")
            name = words[1] if "/" in words[1] else f"zsa/{words[1]}"
            if name not in km.modules:
                km.modules.append(name)
            i += 1
        elif words[0] == "rule":
            # rule MOUSEKEY_ENABLE no
            words = line.split(" #", 1)[0].split(None, 2)
            if len(words) != 3 or not re.fullmatch(r"[A-Z][A-Z0-9_]*", words[1]):
                raise LayoutError(f"{n}: expected `rule NAME VALUE`")
            km.rules[words[1]] = words[2].strip()
            i += 1
        elif words[0] == "combo":
            # combo caps = '+shift bspc+shift
            words = line.split(" #", 1)[0].split()
            if len(words) < 5 or words[2] != "=":
                raise LayoutError(f"{n}: expected `combo KEY = KEY KEY ...`")
            km.combos.append((n, words[1], words[3:]))
            i += 1
        elif words[0] == "setting":
            # setting FLOW_TAP_TERM 150   # a comment
            # setting CHORDAL_HOLD
            words = line.split(" #", 1)[0].split(None, 2)
            if len(words) < 2 or not re.fullmatch(r"[A-Z][A-Z0-9_]*", words[1]):
                raise LayoutError(f"{n}: expected `setting NAME [VALUE]`")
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
                raise LayoutError(f"{n}: expected `color NAME = H S V` or `color NAME = #RRGGBB`")
            i += 1
        elif words[0] in ("layer", "lights"):
            block = words[0]
            if block == "layer":
                if len(words) != 2:
                    raise LayoutError(f"{n}: expected `layer NAME`")
                name = words[1]
            elif current is None or km.layers[current][2] is not None:
                raise LayoutError(f"{n}: `lights` goes after the layer it colours")
            tokens = []
            i += 1
            for want in ROWS:
                if i >= len(lines):
                    raise LayoutError(f"{n}: {block} ends early")
                rn, row = lines[i]
                got = row.split()
                if len(got) != want:
                    raise LayoutError(f"{rn}: {len(got)} keys, the row has {want}")
                tokens.extend(got)
                i += 1
            if block == "layer" and name in km.layer_names():
                # A layer named again (after an include) replaces it in place.
                current = km.layer_names().index(name)
                km.layers[current] = (name, tokens, None)
            elif block == "layer":
                current = len(km.layers)
                km.layers.append((name, tokens, None))
            else:
                name, keys, _ = km.layers[current]
                km.layers[current] = (name, keys, tokens)
        else:
            raise LayoutError(f"{n}: expected `keyboard`, `module`, `rule`, `setting`, `color`, "
                              f"`combo`, `include`, `layer` or `lights`, got {words[0]!r}")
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
    """'L' or 'R' for a position in the drawn grid, None for no position."""
    if index is None:
        return None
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


def index_of(items, item):
    """Where item is in the list, adding it if it isn't there."""
    if item not in items:
        items.append(item)
    return items.index(item)


def dual(km, tap, hold):
    """LT() only takes a basic tap and a layer, so anything else is Oryx's
    dual-function trick: a placeholder LT() that process_record_user
    handles. Oryx's placeholder is arbitrary; this one is fixed."""
    return f"DUAL_FUNC_{index_of(km.dual, (tap, hold))}"


def keycode(km, tok, index, where):
    """The QMK keycode for a key as written. index is where it is in the
    drawn grid, which picks the side for a hold: None for a key that isn't
    in it."""
    if tok.startswith('"') and tok.endswith('"') and len(tok) > 2:
        return f"ST_MACRO_{index_of(km.macros, tok[1:-1])}"
    if len(tok) > 1 and tok.startswith("@"):
        return f"MO({layer_id(km, tok[1:], where)})"
    if tok.startswith("hsv:"):
        name = tok[4:]
        if name not in km.colors:
            raise LayoutError(f"{where}: no color called {name!r}")
        return "HSV_%d_%d_%d" % km.hsv[index_of(km.hsv, km.colors[name])]
    if ">" in tok[1:]:
        tap, layer = tok.rsplit(">", 1)
        code = basic(km, tap, where)
        target = layer_id(km, layer, where)
        if code in MODIFIER_KEYS:
            return dual(km, code, ("layer", target))
        return f"LT({target}, {code})"
    if "+" in tok[1:]:
        tap, mod = tok.rsplit("+", 1)
        hand = side(index)
        if mod[0] in "lr" and mod[1:] in MODS:
            hand, mod = mod[0].upper(), mod[1:]
        if mod not in MODS:
            # =+esc: = on tap, another key on hold.
            if mod in NAMED or RAW.match(mod):
                return dual(km, basic(km, tap, where), ("key", basic(km, mod, where)))
            raise LayoutError(f"{where}: don't know the modifier or key {mod!r}")
        if hand is None:
            raise LayoutError(f"{where}: say which hand's {mod} with l{mod} or r{mod}")
        return f"MT(MOD_{hand}{MODS[mod]}, {basic(km, tap, where)})"
    return basic(km, tok, where)


def combo_keys(km, n, toks):
    """A combo's keys, each found in the layers so a hold takes its side."""
    codes = []
    for tok in toks:
        index = next((i for _, keys, _ in km.layers for i, t in enumerate(keys) if t == tok), None)
        codes.append(keycode(km, tok, index, f"{n}"))
    return codes


def uses_mouse(km):
    """Mouse keys, or a Navigator: Oryx leaves mouse keys on for either."""
    return any(c.startswith(("KC_MS_", "MS_")) for c in km.codes) or any(
        m.startswith("zsa/navigator") for m in km.modules)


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
    combos = [(keycode(km, result, None, f"{n}"), combo_keys(km, n, toks))
              for n, result, toks in km.combos]
    km.codes = [c for _, codes in layers for c in codes] + [c for r, keys in combos for c in [r, *keys]]

    out = []
    w = out.append
    w("// Generated from layout.txt by keymapgen.py. Edit layout.txt, not this.\n")
    w('#include QMK_KEYBOARD_H\n#include "version.h"\n#define MOON_LED_LEVEL LED_LEVEL\n')
    w("#ifndef ZSA_SAFE_RANGE\n#define ZSA_SAFE_RANGE SAFE_RANGE\n#endif\n\n")
    w("enum layers {\n" + "".join(f"  {n},\n" for n, _ in layers) + "};\n\n")
    w("enum custom_keycodes {\n  RGB_SLD = ZSA_SAFE_RANGE,\n")
    w("".join(f"  ST_MACRO_{i},\n" for i in range(len(km.macros))))
    w("".join("  HSV_%d_%d_%d,\n" % hsv for hsv in km.hsv))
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

    for i, (_, keys) in enumerate(combos):
        w(f"const uint16_t PROGMEM combo{i}[] = {{ " + ", ".join(keys) + ", COMBO_END};\n")
    if combos:
        w("\ncombo_t key_combos[COMBO_COUNT] = {\n")
        w("".join(f"    COMBO(combo{i}, {result}),\n" for i, (result, _) in enumerate(combos)))
        w("};\n\n")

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
    if (""" + ("IS_MOUSE_KEYCODE(QK_MODS_GET_BASIC_KEYCODE(keycode)) || " if uses_mouse(km) else "")
      + """IS_CONSUMER_KEYCODE(QK_MODS_GET_BASIC_KEYCODE(keycode))) {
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
    for i, (code, (kind, hold)) in enumerate(km.dual):
        on, off = ("layer_on", "layer_off") if kind == "layer" else ("register_code16", "unregister_code16")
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
          {on}({hold});
        }} else {{
          {off}({hold});
        }}
      }}
      return false;
""")
    w("""    case RGB_SLD:
      if (record->event.pressed) {
        rgblight_mode(1);
      }
      return false;
""")
    for h, s, v in km.hsv:
        w(f"""    case HSV_{h}_{s}_{v}:
      if (record->event.pressed) {{
        rgblight_mode(1);
        rgblight_sethsv({h},{s},{v});
      }}
      return false;
""")
    w("""  }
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
    # A setting can name a layer (setting AUTOMOUSE_LAYER mouse): config.h
    # can't see the layer names, so it gets the number.
    names = km.layer_names()
    settings = {k: str(names.index(v)) if v in names else v for k, v in km.settings.items()}
    combos = {"COMBO_COUNT": str(len(km.combos))} if km.combos else {}
    defines = {**CONFIG_DEFAULTS, **combos, **settings}
    lines = ["// Generated from layout.txt by keymapgen.py. Edit layout.txt, not this.\n"]
    for name, value in defines.items():
        lines.append(f"#define {name} {value}".rstrip() + "\n")
    return "".join(lines)


def rules(km):
    """rules.mk: what Oryx writes for the keys and modules used, then the
    layout's own `rule` lines."""
    r = {"CONSOLE_ENABLE": "no", "COMMAND_ENABLE": "no"}
    if not uses_mouse(km):
        r["MOUSEKEY_ENABLE"] = "no"
    r.update({"ORYX_ENABLE": "yes", "RGB_MATRIX_CUSTOM_KB": "yes", "SPACE_CADET_ENABLE": "no"})
    if "CW_TOGG" in km.codes:
        r["CAPS_WORD_ENABLE"] = "yes"
    if km.combos:
        r["COMBO_ENABLE"] = "yes"
    if "QK_LLCK" in km.codes:
        r["LAYER_LOCK_ENABLE"] = "yes"
    if "zsa/navigator_trackpad" in km.modules:
        r["PRECISION_TRACKPAD_ENABLE"] = "yes"
        r["PRECISION_TRACKPAD_DRIVER"] = "navigator_trackpad"
    r.update(km.rules)
    return "".join(f"{name} = {value}\n" for name, value in r.items())


def keymap_json(km):
    """keymap.json: the modules, in Oryx's order: oryx, the layout's own,
    defaults, then what the keyboard needs."""
    last = ["zsa/defaults", *KEYBOARDS[km.keyboard]]
    own = [m for m in km.modules if m not in ["zsa/oryx", *last]]
    return json.dumps({"modules": ["zsa/oryx", *own, *last]}, indent=4) + "\n"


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
    if len(argv) == 3 and argv[1] == "--keyboard":
        try:
            with open(argv[2]) as f:
                print(parse(f.read(), argv[2]).keyboard)
        except (OSError, LayoutError) as e:
            sys.exit(f"{argv[2]}: {e}")
        return
    if len(argv) != 4:
        sys.exit(__doc__.strip())
    _, layout_path, keyboard_path, out_path = argv
    try:
        with open(layout_path) as f:
            km = parse(f.read(), layout_path)
        with open(keyboard_path) as f:
            keyboard = json.load(f)
        code = generate(km, keyboard)
    except LayoutError as e:
        sys.exit(f"{layout_path}: {e}")
    out_dir = os.path.dirname(out_path)
    os.makedirs(out_dir, exist_ok=True)
    write_if_changed(out_path, code)
    write_if_changed(os.path.join(out_dir, "config.h"), config(km))
    write_if_changed(os.path.join(out_dir, "rules.mk"), rules(km))
    write_if_changed(os.path.join(out_dir, "keymap.json"), keymap_json(km))


if __name__ == "__main__":
    main(sys.argv)
