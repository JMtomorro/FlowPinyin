#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise Fcitx's own input contexts on the disposable bus in smoke.sh."""
import os
from pathlib import Path
import sys
import tempfile
import time

from gi.repository import Gio, GLib

SERVICE = "org.fcitx.Fcitx5"
INTERFACE = "org.fcitx.Fcitx.InputContext1"
LEFT_SHIFT, RIGHT_SHIFT, LEFT, RIGHT, ESC = 65505, 65506, 65361, 65363, 65307
SHIFT, CAPS, CTRL = 1, 2, 4
PREEDIT, PASSWORD, FORMATTED, UNFOCUS_COMMIT, CLIENT_PANEL = 2, 8, 16, 32, 1 << 39
CAPS_NORMAL = PREEDIT | FORMATTED | UNFOCUS_COMMIT | CLIENT_PANEL


def call(path, interface, method, signature=None, *args):
    params = GLib.Variant(signature, args) if signature else None
    return bus.call_sync(SERVICE, path, interface, method, params, None,
                         Gio.DBusCallFlags.NO_AUTO_START, 3000, None).unpack()


def mode():
    return call("/controller", "org.fcitx.Fcitx.Controller1", "CurrentInputMethod")[0]


def committed(*responses):
    return "".join(text for events, _ in responses for kind, text in events if kind == 0)


class Context:
    def __init__(self, name, *, display=None):
        options = [("program", name)]
        if display:
            options.append(("display", display))
        self.path, _ = call("/org/freedesktop/portal/inputmethod",
                            "org.fcitx.Fcitx.InputMethod1", "CreateInputContext",
                            "(a(ss))", options)
        self.frames = []
        bus.signal_subscribe(SERVICE, INTERFACE, "UpdateClientSideUI", self.path, None,
                             Gio.DBusSignalFlags.NONE, self.update, None)
        self.send("SetCapability", "(t)", CAPS_NORMAL)
        self.send("FocusIn")

    def update(self, connection, sender, path, interface, member, payload, user_data):
        self.frames.append(payload.unpack())

    def send(self, method, *args):
        return call(self.path, INTERFACE, method, *args)

    def key(self, key, mods=0, release=False):
        code = ord(key) if isinstance(key, str) else key
        return self.send("ProcessKeyEventBatch", "(uuubu)", code, 0, mods, release, 0)

    def tap(self, key, mods=0):
        down = self.key(key, mods)
        up = self.key(key, mods | (SHIFT if key in (LEFT_SHIFT, RIGHT_SHIFT) else 0), True)
        return down, up

    def spell(self, text):
        for char in text:
            self.tap(char)

    def candidates(self):
        ctx = GLib.MainContext.default()
        for _ in range(15):
            while ctx.pending():
                ctx.iteration(False)
            time.sleep(0.001)
        frame = self.frames[-1]
        return [entry[1] for entry in frame[4]], frame[5]


def public_words(ic):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
    import online_words as words

    assert words.DICT.is_relative_to(Path.home()) and not words.DICT.exists()
    def candidates():
        ic.spell("changpinxingzhou")
        values, _ = ic.candidates()
        ic.tap(ESC)
        return values

    term = "畅拼星舟"
    original = candidates()
    assert term not in original
    with tempfile.TemporaryDirectory() as folder:
        data = words.compile_dict(Path(folder), {(term, "chang'pin'xing'zhou"): (200, "yiren")})
    words.atomic(words.DICT, data)
    assert words.reload_dict() and term in candidates()
    words.DICT.unlink()
    assert words.reload_dict() and candidates() == original
    assert mode() == "pinyin"
    print("PASS hot reload and removal of an isolated public dictionary")


def exercise():
    ic = Context("test-one")
    assert mode() == "keyboard-us"
    ic.tap(LEFT_SHIFT)
    assert mode() == "pinyin"
    assert committed(*ic.tap(";")) == "；"
    ic.spell("nihao")
    assert len(ic.candidates()[0]) == 7
    assert committed(*ic.tap(" ")) == "你好"
    assert not ic.candidates()[0]
    assert committed(*ic.tap(";")) == "；"
    ic.spell("h")
    assert "h" not in ic.candidates()[0]
    ic.tap(ESC)
    print("PASS startup, semicolon, Pinyin, seven candidates, no prediction or English insertion")

    for char in "ABCDEFGHIJKLMNOPQRSTUVWXYZ;":
        assert ic.tap(char, CAPS)[0] == ([], False)
    for shift in (LEFT_SHIFT, RIGHT_SHIFT):
        for before, after in (("pinyin", "keyboard-us"), ("keyboard-us", "pinyin")):
            down = ic.key(shift)
            assert mode() == before
            up = ic.key(shift, SHIFT, True)
            assert mode() == after and not committed(down, up)

        ic.key(shift)
        assert ic.tap("A", SHIFT)[0] == ([], False)
        ic.key(shift, SHIFT, True)
        assert mode() == "pinyin"
        ic.key(shift)
        assert committed(*ic.tap("^", SHIFT)) == "……"
        ic.key(shift, SHIFT, True)
        assert mode() == "pinyin"
        ic.key(shift)
        assert ic.tap("F", CTRL | SHIFT)[0] == ([], False)
        ic.key(shift, SHIFT, True)
        assert mode() == "pinyin"

        for raw in ("hello", "wxqcf", "ok"):
            ic.spell(raw)
            assert committed(*ic.tap(shift)) == raw
            assert mode() == "keyboard-us"
            ic.tap(" ", CTRL)
            assert mode() == "pinyin"
    for index in range(100):
        ic.tap((LEFT_SHIFT, RIGHT_SHIFT, RIGHT_SHIFT, LEFT_SHIFT)[index % 4])
        assert mode() == ("pinyin" if index % 2 else "keyboard-us")
    print("PASS both Shift keys, release, chords, raw spelling, Ctrl+Space and 100 mixed taps")

    ic.spell("jius")
    first, selected = ic.candidates()
    assert len(first) == 7 and selected == 0
    for index in range(1, 8):
        ic.tap(RIGHT)
        words, selected = ic.candidates()
        assert selected == index % 7 and (words == first) == (index < 7)
    for index in reversed(range(7)):
        ic.tap(LEFT)
        assert ic.candidates() == (first, index)
    ic.tap(ESC)
    for key in (LEFT, RIGHT):
        assert ic.tap(key)[0] == ([], False)
    print("PASS cross-page selection in both directions and normal editing outside composition")

    # Artificial fixtures only. Keep test records inside the temporary HOME.
    ic.spell("nihap")
    assert ic.candidates()[0][0] == "你好"
    assert committed(*ic.tap(LEFT_SHIFT)) == "nihap"
    ic.tap(LEFT_SHIFT)
    ic.spell("py")
    choices, _ = ic.candidates()
    assert committed(*ic.tap(str(choices.index("拼音") + 1))) == "拼音"
    ic.spell("pengyou")
    assert committed(*ic.tap(" ")) == "朋友"
    ic.spell("py")
    assert ic.candidates()[0][0] == "拼音"
    ic.tap(ESC)
    print("PASS spelling correction, raw Shift and independent initial preference")

    # These work without downloaded weights or a personal dictionary.
    for raw, expected in [("wxqcf", "我想去吃饭"), ("nsmshhl", "你什么时候回来"),
                          ("womeniyqiquchufan", "我们一起去吃饭")]:
        ic.spell(raw)
        assert ic.candidates()[0][0] == expected, (raw, ic.candidates())
        ic.tap(ESC)
    for raw, symbol in [("ok", "👌"), ("xiaolian", "😀"), ("aixin", "❤️"),
                        ("bixin", "🫶"), ("dianzan", "👍"), ("shengrikuaile", "🎂"),
                        ("slh", "……"), ("shenglvehao", "……")]:
        ic.spell(raw)
        words, index = ic.candidates()
        assert index == 0 and words[1] == symbol and words.count(symbol) == 1, (raw, words)
        ic.tap(RIGHT)
        assert ic.candidates() == (words, 1)
        assert committed(*ic.tap("2")) == symbol
        assert not ic.candidates()[0]
    for _ in range(5):
        ic.spell("aixin")
        assert ic.candidates()[0][:2] == ["爱心", "❤️"]
        assert committed(*ic.tap("2")) == "❤️"
    ic.spell("aixin")
    assert committed(*ic.tap(" ")) == "爱心"
    ic.spell("ok")
    assert committed(*ic.tap(LEFT_SHIFT)) == "ok"
    ic.tap(LEFT_SHIFT)
    print("PASS sentence initials, multi-edit spelling, emoji, ellipsis and literal Shift")
    public_words(ic)

    ic.send("FocusOut")
    other = Context("test-two")
    assert mode() == "pinyin"
    other.tap(RIGHT_SHIFT)
    other.send("FocusOut")
    ic.send("FocusIn")
    assert mode() == "keyboard-us"
    ic.tap(LEFT_SHIFT)
    ic.send("SetCapability", "(t)", CAPS_NORMAL | PASSWORD)
    assert ic.tap("x")[0] == ([], False)
    ic.send("SetCapability", "(t)", CAPS_NORMAL)
    assert mode() == "pinyin"
    ic.send("FocusOut")
    print("PASS shared state and password input")


if __name__ == "__main__":
    if (not __debug__ or not os.environ.get("PINYIN_TEST_HOME")
            or Path.home() != Path(os.environ["PINYIN_TEST_HOME"])
            or "/run/user/" in os.environ["DBUS_SESSION_BUS_ADDRESS"]
            or os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        raise SystemExit("Run bash tests/smoke.sh in an isolated environment.")
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    exercise()
