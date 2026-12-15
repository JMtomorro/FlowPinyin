# SPDX-License-Identifier: GPL-3.0-or-later
"""One-shot GNOME Wayland check. Never start, replace or stop an input method."""
import argparse
import os
import re
import stat
import sys
import tempfile
import time
import uuid
from pathlib import Path

from gi.repository import Gio, GLib


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def owner(bus, name):
    return bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                         "org.freedesktop.DBus", "GetConnectionUnixProcessID",
                         GLib.Variant("(s)", (name,)), None,
                         Gio.DBusCallFlags.NO_AUTO_START, 1500, None).unpack()[0]


def session():
    uid = os.getuid()
    require(uid and os.getenv("XDG_SESSION_TYPE") == "wayland"
            and "GNOME" in os.getenv("XDG_CURRENT_DESKTOP", "").split(":"),
            "仅支持当前用户的 GNOME Wayland 会话。")
    require(not (os.getenv("IBUS_ADDRESS") or os.getenv("IBUS_ADDRESS_FILE")),
            "已指定自定义 IBus 地址，保持原样。")
    runtime = Path(os.getenv("XDG_RUNTIME_DIR", ""))
    socket = runtime / "bus"
    address = "unix:path=" + str(socket)
    require(runtime.is_absolute() and socket.resolve() == socket and socket.is_socket()
            and socket.stat().st_uid == uid and runtime.stat().st_uid == uid
            and os.getenv("DBUS_SESSION_BUS_ADDRESS", "").split(",")[0] == address,
            "当前总线与桌面会话不匹配，跳过。")
    wayland = os.getenv("WAYLAND_DISPLAY", "")
    display = re.fullmatch(r":([0-9]+)(?:\.[0-9]+)?", os.getenv("DISPLAY", ""))
    require(re.fullmatch(r"wayland-[0-9]+", wayland), "无法确认 Wayland 显示编号。")
    mid = Path("/etc/machine-id").read_text().strip()
    require(re.fullmatch("[a-f0-9]{32}", mid), "无法确认本机标识。")
    config = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
    directory = config / "ibus/bus"
    require(directory.resolve() == directory and config.is_relative_to(Path.home())
            and directory.is_dir() and directory.stat().st_uid == uid
            and not directory.stat().st_mode & 0o022, "IBus 地址目录未就绪或不属于当前用户。")
    displays = [wayland] + ([display[1]] if display else [])
    return address, [directory / f"{mid}-unix-{d}" for d in displays]


def fcitx_pid(bus):
    pid = owner(bus, "org.fcitx.Fcitx5")
    proc = Path("/proc") / str(pid)
    require(pid == owner(bus, "org.freedesktop.IBus") and proc.stat().st_uid == os.getuid()
            and (proc / "exe").resolve() == Path("/usr/bin/fcitx5"),
            "IBus 兼容服务与 Fcitx5 不属于同一进程，保持原样。")
    # Never repair a second login, nested desktop or sandbox using the host bus.
    fields = (b"HOME", b"XDG_RUNTIME_DIR", b"DISPLAY", b"WAYLAND_DISPLAY")
    env = {}
    for item in (proc / "environ").read_bytes().split(b"\0"):
        key, _, value = item.partition(b"=")
        if key in (*fields, b"XDG_CONFIG_HOME", b"IBUS_ADDRESS_FILE"):
            env[key] = value
    for key in fields:
        require(env.get(key) == os.environb.get(key), "Fcitx5 属于另一个图形会话，跳过。")
    default = os.fsencode(Path.home() / ".config")
    require((env.get(b"XDG_CONFIG_HOME") or default) == (os.environb.get(b"XDG_CONFIG_HOME") or default)
            and not env.get(b"IBUS_ADDRESS_FILE"), "检测到自定义输入法配置目录，跳过。")
    return pid


def read_address(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1
            and info.st_size <= 2048, "地址文件不属于当前用户或类型异常，保持原样。")
    return path.read_bytes()


def inspect(paths, address, pid):
    pending = {}
    for path in paths:
        data = read_address(path)
        if data is None or not data.strip() or data.strip() == b"IBUS_ADDRESS=\nIBUS_DAEMON_PID=":
            pending[path] = data
            continue
        # Only the Fcitx 5 compatibility frontend's own format is recognized.
        match = re.fullmatch(rb"IBUS_ADDRESS=" + re.escape(address.encode())
                             + rb",fcitx_random_string=[a-f0-9]{32}\nIBUS_DAEMON_PID=([0-9]+)", data.strip())
        require(match and int(match[1]) == pid, "发现其他或过期的 IBus 地址，未覆盖。")
    return pending


def repair(bus, paths, address, pid, pending):
    # Match the IBus discovery protocol. A fresh suffix prompts libibus to reconnect.
    payload = (f"IBUS_ADDRESS={address},fcitx_random_string={uuid.uuid4().hex}\n"
               f"IBUS_DAEMON_PID={pid}\n\n").encode()
    for path, old in pending.items():
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
            temp = Path(f.name)
            try:
                f.write(payload)
                f.flush()
                os.fsync(f.fileno())
                require(fcitx_pid(bus) == pid and read_address(path) == old, "连接已变化，请重试。")
                if old is None:
                    os.link(temp, path)
                else:
                    os.replace(temp, path)
            finally:
                temp.unlink(missing_ok=True)
    require(fcitx_pid(bus) == pid and not inspect(paths, address, pid), "输入法连接复查失败。")


def check(fix=False, login=False):
    # Fcitx publishes its addresses asynchronously. Give it first chance.
    if login:
        time.sleep(2)
    deadline = time.monotonic() + (6 if login else 0)
    while True:
        try:
            address, paths = session()
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            pid = fcitx_pid(bus)
            pending = inspect(paths, address, pid)
            if not pending or time.monotonic() >= deadline:
                break
        except (OSError, RuntimeError, GLib.Error):
            if time.monotonic() >= deadline:
                raise
        time.sleep(0.4)
    if pending:
        require(fix or login, "GNOME 输入法地址缺失或为空。可使用 --fix-session 修复。")
        repair(bus, paths, address, pid, pending)
        print("已补全 GNOME 输入法连接地址", len(pending), "项。")
    if not login:
        print("GNOME 输入法地址与当前 Fcitx5 一致。")
        if len(paths) > 1:
            display = os.environ["DISPLAY"][1:].split(".")[0]
            require(owner(bus, "org.fcitx.Fcitx-" + display) == pid, "未检测到同一进程的 Qt 兼容服务。")
            print("WPS 所需的 Fcitx Qt 兼容服务已注册。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--login", action="store_true")
    mode.add_argument("--fix", action="store_true")
    args = parser.parse_args()
    try:
        check(args.fix, args.login)
    except (OSError, RuntimeError, GLib.Error) as exc:
        print("FlowPinyin", exc, file=sys.stderr)
        sys.exit(1)
