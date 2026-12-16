#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise real Fcitx input contexts and disposable Xvfb windows, without ToDesk."""
import ctypes as c
import os
from pathlib import Path
import subprocess
import sys

from gi.repository import Gio, GLib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import keyboard as kb


def exercise():
    x = c.CDLL("libX11.so.6")
    ptr, win, num, string = c.c_void_p, c.c_ulong, c.c_int, c.c_char_p

    def bind(name, result, *args):
        fn = getattr(x, name)
        fn.restype, fn.argtypes = result, args
        return fn

    display = bind("XOpenDisplay", ptr, string)(None)
    assert display
    root = bind("XDefaultRootWindow", win, ptr)(display)
    create = bind("XCreateSimpleWindow", win, ptr, win, num, num, c.c_uint, c.c_uint,
                  c.c_uint, win, win)
    set_class = bind("XSetClassHint", num, ptr, win, c.POINTER(string))
    set_name = bind("XStoreName", num, ptr, win, string)
    show = bind("XMapWindow", num, ptr, win)
    focus = bind("XSetInputFocus", num, ptr, win, num, win)
    sync = bind("XSync", num, ptr, num)

    def window(title, app=b"ToDesk", parent=root):
        w = create(display, parent, 0, 0, 100, 60, 0, 0, 0)
        if app:
            set_class(display, w, (string * 2)(app, app))
            set_name(display, w, title)
        show(display, w)
        return w

    def activate(w, program="ToDesk"):
        focus(display, w, 2, 0)
        sync(display, 0)
        return kb.Context(program, display="x11:" + os.environ["DISPLAY"])

    def local(ic):
        assert kb.mode() == "pinyin"
        ic.spell("zhongwen")
        assert kb.committed(*ic.tap(" ")) == "中文"
        ic.send("FocusOut")

    main = window(b"ToDesk")
    remote = window(b"Windows-Example")
    child = window(None, None, remote)
    other = window(b"Windows-Example", b"Other")
    ic = activate(main)
    if kb.mode() == "keyboard-us":
        ic.tap(kb.LEFT_SHIFT)
    local(ic)
    for w in (remote, child):
        ic = activate(w)
        for key in [*"123zhongwen ABC", kb.LEFT_SHIFT, kb.RIGHT_SHIFT, kb.ESC]:
            events = ic.tap(key)
            assert not any(accepted for _, accepted in events), (key, events)
            assert not kb.committed(*events) and kb.mode() == "pinyin"
        ic.send("FocusOut")
    local(activate(main))
    local(activate(other))
    local(activate(remote, "Other"))
    local(activate(window(b"Windows")))
    bind("XCloseDisplay", num, ptr)(display)
    print("PASS ToDesk key passthrough, child focus, window and program filtering, local Pinyin")


if __name__ == "__main__":
    if (not __debug__ or Path.home() != Path(os.environ["PINYIN_TEST_HOME"])
            or not os.environ["DBUS_SESSION_BUS_ADDRESS"].startswith("unix:path=/tmp/")
            or not os.environ["DISPLAY"].startswith(":")
            or not Path(os.environ["XAUTHORITY"]).parent.name.startswith("xvfb-run.")
            or os.environ.get("WAYLAND_DISPLAY")):
        raise SystemExit("Use tests/smoke.sh with xvfb-run and an isolated bus.")
    kb.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    disabled = "wayland,waylandim,xim,ibusfrontend,notifications,notificationitem,kimpanel,clipboard,portal"
    with subprocess.Popen(["fcitx5", "--keep", "--disable", disabled]) as daemon:
        try:
            subprocess.run(["gdbus", "wait", "--session", "--timeout", "8", kb.SERVICE], check=True)
            owner = kb.bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                                     "org.freedesktop.DBus", "GetConnectionUnixProcessID",
                                     GLib.Variant("(s)", (kb.SERVICE,)), None, 0, 2000, None)
            assert owner.unpack() == (daemon.pid,)
            exercise()
        finally:
            daemon.terminate()
            daemon.wait(timeout=6)
