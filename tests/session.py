# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise both GNOME and legacy Qt protocols against a disposable daemon."""
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from gi.repository import Gio, GLib

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "dist/flowpinyin.pyz"
BUS = "org.freedesktop.DBus"
IBUS = "org.freedesktop.IBus"
QT = "org.fcitx.Fcitx-0"  # headless fallback, no DISPLAY is exported
BLANK = "IBUS_ADDRESS=\nIBUS_DAEMON_PID=\n\n"


def call(bus, service, path, interface, method, fmt=None, *args):
    return bus.call_sync(service, path, interface, method,
                         GLib.Variant(fmt, args) if fmt else None, None,
                         Gio.DBusCallFlags.NO_AUTO_START, 2500, None).unpack()


def context_test(address, pid, service):
    bus = Gio.DBusConnection.new_for_address_sync(
        address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
        None, None)
    assert call(bus, BUS, "/org/freedesktop/DBus", BUS, "GetConnectionUnixProcessID", "(s)", service) == (pid,)
    if service == IBUS:
        path, = call(bus, IBUS, "/org/freedesktop/IBus", IBUS, "CreateInputContext", "(s)", "gnome-shell")
        interface, signal = "org.freedesktop.IBus.InputContext", "CommitText"
    else:
        num, *_ = call(bus, QT, "/inputmethod", "org.fcitx.Fcitx.InputMethod", "CreateICv3", "(si)", "wpp", os.getpid())
        path = f"/inputcontext_{num}"
        interface, signal = "org.fcitx.Fcitx.InputContext", "CommitString"
    committed = []

    def receive(conn, sender, obj, iface, sig, payload, user):
        data, = payload.unpack()
        committed.append(data[2] if service == IBUS else data)

    sub = bus.signal_subscribe(service, interface, signal, path, None, Gio.DBusSignalFlags.NONE, receive, None)

    def send(method, fmt=None, *args):
        return call(bus, service, path, interface, method, fmt, *args)

    def tap(key):
        for release in (0, 1):
            state = int(release and key == 65506)
            if service == IBUS:
                send("ProcessKeyEvent", "(uuu)", key, 0, state | (release << 30))
            else:
                send("ProcessKeyEvent", "(uuuiu)", key, 0, state, release, 0)

    send("SetCapabilities" if service == IBUS else "SetCapacity", "(u)", 9 if service == IBUS else 0x60)
    send("FocusIn")
    if call(bus, "org.fcitx.Fcitx5", "/controller", "org.fcitx.Fcitx.Controller1",
            "CurrentInputMethod") == ("keyboard-us",):
        tap(65506)
    for c in "zhongwen ":
        tap(ord(c))
    deadline = time.monotonic() + 2
    while not committed and time.monotonic() < deadline:
        GLib.MainContext.default().iteration(False)
        time.sleep(0.005)
    assert "".join(committed) == "中文", (service, committed)
    send("FocusOut")
    bus.signal_unsubscribe(sub)
    bus.close_sync()


def exercise(folder):
    home, runtime = folder / "home", folder / "run"
    home.mkdir()
    runtime.mkdir(mode=0o700)
    cfg = home / ".config"
    shutil.copytree(ROOT / "config/fcitx5", cfg / "fcitx5")
    address = "unix:path=" + str(runtime / "bus")
    env = {"HOME": str(home), "XDG_CONFIG_HOME": str(cfg), "XDG_RUNTIME_DIR": str(runtime),
           "XDG_SESSION_TYPE": "wayland", "XDG_CURRENT_DESKTOP": "ubuntu:GNOME",
           "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "GSETTINGS_BACKEND": "memory",
           "WAYLAND_DISPLAY": "wayland-18977", "DBUS_SESSION_BUS_ADDRESS": address}

    def run(*args, ok=True, overrides=None):
        p = subprocess.run(["/usr/bin/python3", "-I", "-B", *args], env={**env, **(overrides or {})},
                           capture_output=True, text=True, timeout=16, check=False)
        assert (p.returncode == 0) == ok, (args, p.stdout, p.stderr)

    def wait_for(path):
        for _ in range(90):
            if path.exists():
                return
            time.sleep(0.05)
        raise RuntimeError("Private bus did not start")

    with subprocess.Popen(["dbus-daemon", "--nofork", "--config-file=" + str(ROOT / "tests/bus.conf"),
                           "--address=" + address], env=env) as daemon:
        try:
            wait_for(runtime / "bus")
            with subprocess.Popen(["fcitx5", "--keep", "--disable",
                                   "wayland,waylandim,xcb,xim,notifications,notificationitem,kimpanel,clipboard,portal"],
                                  env=env, stderr=subprocess.DEVNULL) as im:
                try:
                    mid = Path("/etc/machine-id").read_text().strip()
                    wayland = cfg / "ibus/bus" / (mid + "-unix-wayland-18977")
                    wait_for(wayland)
                    run(APP, "--check-session")
                    initial = (wayland.read_bytes(), wayland.stat().st_mtime_ns)
                    run(APP, "--fix-session")
                    assert initial == (wayland.read_bytes(), wayland.stat().st_mtime_ns)
                    wayland.write_text(BLANK)
                    run(APP, "--check-session", ok=False)
                    run(APP, "--fix-session", ok=False, overrides={"DISPLAY": ":18978"})
                    run(APP, "--fix-session", ok=False, overrides={"IBUS_ADDRESS": "explicit"})
                    run(APP, "--fix-session", ok=False, overrides={"DBUS_SESSION_BUS_ADDRESS": "unix:path=/absent"})
                    assert wayland.read_text() == BLANK
                    run(APP, "--fix-session")
                    run(APP, "--check-session")
                    assert wayland.stat().st_mode & 0o777 == 0o600
                    recovered = wayland.read_text().splitlines()[0].split("=", 1)[1]
                    context_test(recovered, im.pid, IBUS)
                    context_test(address, im.pid, QT)
                    print("PASS GNOME IBus and WPS Qt both committed 中文 after recovery")
                    wayland.write_text("IBUS_ADDRESS=custom\nIBUS_DAEMON_PID=123\n")
                    run(APP, "--fix-session", ok=False)
                    assert "custom" in wayland.read_text()
                    sentinel = folder / "sentinel"
                    sentinel.write_text(BLANK)
                    wayland.unlink()
                    wayland.symlink_to(sentinel)
                    run(APP, "--fix-session", ok=False)
                    assert sentinel.read_text() == BLANK and wayland.is_symlink()
                    wayland.unlink()
                    # The daemon is already running. Replace only run_im for
                    # this test, then exercise the actual phase-2 login hook.
                    installed = home / ".local/lib/flowpinyin/session.py"
                    installed.parent.mkdir(parents=True)
                    shutil.copyfile(ROOT / "config/session.py", installed)
                    shutil.copyfile(ROOT / "config/xinputrc", home / ".xinputrc")
                    hook = 'run_im() { test "$1" = fcitx5; }; . "$HOME/.xinputrc"; wait'
                    subprocess.run(["/bin/sh", "-ec", hook], env={**env, "IM_CONFIG_PHASE": "2"},
                                   timeout=16, check=True)
                    run(APP, "--check-session")
                    print("PASS login, empty and missing addresses, no-op, foreign session, custom and symlink guards")
                finally:
                    im.terminate()
            run(APP, "--fix-session", ok=False)
        finally:
            daemon.terminate()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        exercise(Path(root))
