# SPDX-License-Identifier: GPL-3.0-or-later
"""Test only fake launchers and a nested private D-Bus. No WPS installation needed."""
import os
import shlex
import socket
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/flowpinyin.pyz"
PYTHON = "/usr/bin/python3"
HEADER = "[Desktop Entry]\nType=Application\nName=Slides\nIcon=wps-office-wpp\n"


def exercise(home):
    data = home / ".local/share"
    apps = data / "applications"
    script = data / "extra fonts/launch.py"
    state = home / ".local/state"
    run = home / "run"
    bridge = home / ".local/lib/flowpinyin/wps-ime.sh"
    for directory in (apps, script.parent, run):
        directory.mkdir(parents=True)
    env = dict(os.environ, HOME=str(home), XDG_DATA_HOME=str(data), XDG_STATE_HOME=str(state),
               XDG_CONFIG_HOME=str(home / ".config"), XDG_RUNTIME_DIR=str(run),
               QT_IM_MODULE="fcitx", FCITX_DBUS_ADDRESS="", DBUS_SESSION_BUS_ADDRESS="unix:path=/desktop")

    def install(*args, ok=True):
        result = subprocess.run([PYTHON, "-I", BUNDLE, *args], env=env, capture_output=True, text=True)
        assert (result.returncode == 0) == ok, (args, result.stdout, result.stderr)
        return result.stdout

    def entry(name, command):
        path = apps / (name + ".desktop")
        path.write_text(HEADER + "Exec=" + command + "\n")
        return path

    body = """import os, subprocess as sp
raise RuntimeError("Installer must not execute the launcher")
sp.run(['/usr/bin/dbus-run-session', '--', '/usr/bin/wpp', '-multiply', filename], env=env)
"""
    script.write_text(body)
    fixed = script.with_name("fixed.py")
    fixed.write_text("import os\nos.environ['FCITX_DBUS_ADDRESS']='explicit'\n" + body)
    entry("fixed", f'"{fixed}" %f')
    entry("normal", "/usr/bin/wpp %F")
    entry("unrelated", "/usr/bin/dbus-run-session -- /usr/bin/true")
    entry("shell", "/bin/sh -c 'dbus-run-session -- wpp'")
    entry("editor", "/usr/bin/dbus-run-session -- /usr/bin/other %f")
    entry("malformed", '"unterminated')
    link = apps / "linked.desktop"
    external = home / "outside"
    external.write_text(HEADER + "Exec=dbus-run-session -- wpp %F\n")
    link.symlink_to(external)
    skipped = {p: p.read_bytes() for p in apps.iterdir()}
    install("--fix-wps")
    assert not bridge.exists() and not state.exists()
    target = entry("special", f'/usr/bin/python3 "{script}" --direct %f')
    target.chmod(0o700)
    original = target.read_bytes()
    assert str(target) in install("--dry-run")
    assert not bridge.exists() and not state.exists() and target.read_bytes() == original
    install("--fix-wps")
    assert bridge.read_bytes() == (ROOT / "config/wps-ime.sh").read_bytes()
    assert script.read_text() == body and target.stat().st_mode & 0o777 == 0o700
    assert all(p.read_bytes() == v for p, v in skipped.items()) and link.is_symlink()
    first = target.read_bytes()
    args = shlex.split(next(line[5:] for line in target.read_text().splitlines() if line.startswith("Exec=")))
    assert args == ["/bin/sh", str(bridge), PYTHON, str(script), "--direct", "%f"]
    install("--fix-wps")
    assert first == target.read_bytes()
    backup, = state.glob("fcitx5-ubuntu-pinyin/*/backup.json")
    assert not (home / ".xinputrc").exists() and not (state / "flowpinyin-words").exists()
    test = """import os, sys
assert os.environ['DBUS_SESSION_BUS_ADDRESS'] != 'unix:path=/desktop'
assert os.environ['FCITX_DBUS_ADDRESS'] == 'unix:path=/desktop'
assert os.environ['QT_IM_MODULE'] == 'fcitx'
assert sys.argv[1:] == ['中文 名称 $x.pptx']
"""
    subprocess.run([*args[:2], "/usr/bin/dbus-run-session", "--config-file=" + str(ROOT / "tests/bus.conf"),
                    "--", PYTHON, "-I", "-c", test, "中文 名称 $x.pptx"], env=env, check=True)
    with socket.socket(socket.AF_UNIX) as sock:
        sock.bind(str(run / "bus"))
        for overrides, expected in [({"DBUS_SESSION_BUS_ADDRESS": ""}, f"unix:path={run}/bus"),
                                    ({"QT_IM_MODULE": "ibus"}, ""), ({"FCITX_DBUS_ADDRESS": "explicit"}, "explicit")]:
            result = subprocess.check_output([*args[:2], "/usr/bin/printenv", "FCITX_DBUS_ADDRESS"],
                                             env={**env, **overrides}, text=True)
            assert result.strip() == expected
    target.write_bytes(first + b"# user edit\n")
    install("--restore", backup.parent, ok=False)
    assert bridge.exists() and target.read_bytes() == first + b"# user edit\n"
    target.write_bytes(first)
    install("--restore", backup.parent)
    assert not bridge.exists() and original == target.read_bytes()
    assert target.stat().st_mode & 0o777 == 0o700
    print("PASS WPS discovery, isolated bus, arguments, repeat, no global changes, conflict and restore")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        exercise(Path(folder) / "test profile")
