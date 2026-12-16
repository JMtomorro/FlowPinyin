#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Install or roll back a user-scoped Fcitx 5 profile on Ubuntu GNOME."""
import argparse
import ast
from contextlib import contextmanager
import hashlib
import json
import urllib.request
import http.client
import os
from pathlib import Path
import platform
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time

VERSION = "1.3.3"
ROOT = Path(__file__).resolve().parent
HOME = Path.home().resolve()
CFG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
DATA = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share")
STATE = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local/state") / "fcitx5-ubuntu-pinyin"
THEME = DATA / "fcitx5/themes/yaru-compact"
MODULES = ("latin-direct", "click-select", "flow-correct", "todesk-direct")
CORRECTION = HOME / ".local/lib/fcitx5-flow-correct"
EXTRA_SOURCES = ("core.h", "scene.h", "ranking.h", "semantic.h", "initials.h", "sentence.h", "chat.inc", "emoji.h", "make-index.cpp", "pack.py")
MODEL = CORRECTION / "semantic.bin"
MODEL_SHA = "7c4948d8f0ff59daa526877ee520d00231679115aacba09f92aa7dd1f4466878"
MODEL_URL = ("https://huggingface.co/uer/chinese_roberta_L-4_H-256/resolve/"
             "68d674689f3c9d425e5436149c8acece077187f1/")
ADDONS = ("pinyin", "classicui", "chttrans", "cloudpinyin", "quickphrase", "punctuation")
PACKAGES = """fcitx5 fcitx5-pinyin fcitx5-chinese-addons fcitx5-config-qt fcitx5-frontend-gtk2
fcitx5-frontend-gtk3 fcitx5-frontend-gtk4 fcitx5-frontend-qt5 fcitx5-frontend-qt6
fcitx5-module-chttrans fcitx5-module-fullwidth fcitx5-module-pinyinhelper
im-config fonts-noto-cjk fonts-noto-color-emoji librsvg2-common python3-gi g++ libfcitx5core-dev fcitx5-modules-dev
libxcb1-dev libxcb-ewmh-dev libimecore-dev libime-bin libime-data libime-data-language-model ca-certificates""".split()


def ensure(condition, message):
    if not condition:
        raise RuntimeError(message)


def missing_packages():
    state = subprocess.run(["dpkg-query", "-W", "-f=${Package} ${db:Status-Status}\\n",
                            *PACKAGES], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           text=True).stdout.splitlines()
    return [name for name in PACKAGES if name + " installed" not in state]


def install_deps():
    missing = missing_packages()
    if missing:
        print("将通过 Ubuntu 软件源安装缺少的依赖", *missing, flush=True)
        subprocess.run(["sudo", "apt-get", "update"], check=True)
        subprocess.run(["sudo", "apt-get", "install", "--no-install-recommends",
                        "--no-remove", "-y", *missing], check=True)
        ensure(not missing_packages(), "依赖不完整，请检查 Ubuntu 软件源。")


def build(name, work):
    output = work / ("lib" + name + ".so")
    cmd = ["g++", "-std=c++17", "-O2", "-fPIC", "-fvisibility=hidden",
           "-fstack-protector-strong", "-D_FORTIFY_SOURCE=2", "-shared",
           "-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack", "-Wl,-soname," + output.name]
    cmd += ["-I/usr/include/Fcitx5/" + x for x in ("Core", "Config", "Utils", "Module")]
    cmd += [str(ROOT / "modules" / (name + ".cpp")), "-o", str(output),
            "-lFcitx5Core", "-lFcitx5Config", "-lFcitx5Utils"]
    if name in ("click-select", "todesk-direct"):
        cmd.append("-lxcb")
    if name == "flow-correct":
        cmd.extend(["-I/usr/include/LibIME", "-O3", "-fno-math-errno", "-lIMECore", "-ldl"])
    subprocess.run(cmd, check=True)
    return output.read_bytes()


def system_index(work):
    """Create the correction index only from the system Pinyin dictionary."""
    helper = work / "index"
    subprocess.run(["g++", "-std=c++17", "-O2", "-I/usr/include/LibIME",
                    "-I/usr/include/Fcitx5/Utils", str(ROOT / "modules/make-index.cpp"),
                    "-o", str(helper), "-lIMECore", "-lFcitx5Utils"], check=True)
    system = work / "system.txt"
    subprocess.run(["libime_pinyindict", "-d", "/usr/share/libime/sc.dict", str(system)], check=True)
    with system.open("rb") as f:
        data = subprocess.check_output([str(helper)], stdin=f, env=dict(os.environ, LC_ALL="C"))
    ensure(data.count(b"\n") > 5000, "系统拼音索引不完整，未修改配置。")
    return data


def supports_model():
    flags = Path("/proc/cpuinfo")
    if platform.machine() != "x86_64" or not flags.is_file():
        return False
    return {"avx2", "fma"} <= set(flags.read_text().split())


def model_data(work):
    installed = read(MODEL)
    if digest(installed) == MODEL_SHA:
        print("已验证并复用本机中文模型。")
        return installed
    print("正在从 Hugging Face 获取约 35 MB 的中文模型并校验。", flush=True)
    for filename, size in [("vocab.txt", 109540), ("flax_model.msgpack", 35152065)]:
        with urllib.request.urlopen(MODEL_URL + filename, timeout=60) as response:
            ensure(response.url.startswith("https://"), "模型需要通过 HTTPS 下载。")
            data = response.read(size + 1)
        ensure(len(data) == size, "模型下载不完整。")
        (work / filename).write_bytes(data)
    # pack.py verifies both pinned SHA-256 digests before decoding any tensor.
    packed = work / "semantic.bin"
    subprocess.run(["/usr/bin/python3", "-I", "-B", str(ROOT / "modules/pack.py"),
                    str(work), str(packed)], check=True, stdout=subprocess.DEVNULL)
    data = packed.read_bytes()
    ensure(digest(data) == MODEL_SHA, "本地模型校验失败。")
    return data


# Only registered, user-owned WPS launchers running a private D-Bus session
# need special handling. No blanket changes to WPS, Qt or the login environment.
APPS = DATA / "applications"
WPS_HELPER = HOME / ".local/lib/flowpinyin/wps-ime.sh"
SESSION_HELPER = WPS_HELPER.with_name("session.py")
WPS_PREFIX = f'/bin/sh "{WPS_HELPER}" '.encode()


def local_file(path, limit):
    try:
        info = path.lstat()
        return (stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                and info.st_nlink == 1 and info.st_size <= limit
                and path.is_absolute() and path.is_relative_to(HOME) and path.resolve() == path)
    except (OSError, RuntimeError):
        return False


def private_wpp(args):
    return (len(args) >= 3 and args[0] in ("/usr/bin/dbus-run-session", "dbus-run-session")
            and args[1] == "--" and args[2] in ("/usr/bin/wpp", "wpp"))


def private_calls(tree):
    aliases = {alias.asname or "subprocess" for node in tree.body if isinstance(node, ast.Import)
               for alias in node.names if alias.name == "subprocess"}
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.value.id in aliases
                and node.func.attr in ("run", "Popen", "call", "check_call") and node.args
                and isinstance(node.args[0], (ast.List, ast.Tuple))):
            prefix = [item.value for item in node.args[0].elts[:3] if isinstance(item, ast.Constant)]
            if len(prefix) == 3 and private_wpp(prefix):
                yield node


def wps_profile(source):
    """Also cover callers that import a registered launcher's profile() directly."""
    if b"FCITX_DBUS_ADDRESS" in source or b"_flowpinyin_" in source:
        return None
    tree = ast.parse(source)
    definitions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "profile"]
    if len(definitions) != 1 or not any(
            isinstance(n, ast.ImportFrom) and n.module == "pathlib" and n.level == 0
            and any(a.name == "Path" and not a.asname for a in n.names) for n in tree.body):
        return None
    if not any(any(k.arg == "env" and ast.unparse(k.value) == "env" for k in n.keywords)
               for n in private_calls(tree)):
        return None
    if not any(isinstance(n, ast.Assign) and len(n.targets) == 1 and ast.unparse(n.targets[0]) == "env"
               and isinstance(n.value, ast.Call) and ast.unparse(n.value.func) == "profile"
               for n in ast.walk(tree)):
        return None
    body = definitions[0].body
    if len(body) < 3:
        return None
    assign, loop, ret = body[-3:]
    if not (isinstance(assign, ast.Assign) and len(assign.targets) == 1
            and ast.unparse(assign.targets[0]) == "env" and isinstance(assign.value, ast.Call)
            and ast.unparse(assign.value.func) == "dict" and len(assign.value.args) == 1
            and ast.unparse(assign.value.args[0]) == "os.environ"
            and {"HOME", "XDG_CONFIG_HOME"} <= {k.arg for k in assign.value.keywords}
            and isinstance(loop, ast.For) and isinstance(loop.target, ast.Name)
            and isinstance(loop.iter, (ast.Tuple, ast.List)) and not loop.orelse
            and any(isinstance(k, ast.Constant) and k.value == "DBUS_SESSION_BUS_ADDRESS"
                    for k in loop.iter.elts)
            and len(loop.body) == 1 and ast.unparse(loop.body[0]) == f"env.pop({loop.target.id}, None)"
            and ast.unparse(ret) == "return env"):
        return None
    lines = source.splitlines(keepends=True)
    if not lines[loop.lineno - 1].startswith(b"    for ") or loop.col_offset != 4:
        return None
    block = b"""    # FlowPinyin: keep the desktop IM connected for direct profile() callers.
    if (env.get('QT_IM_MODULE') or 'fcitx') in ('fcitx', 'fcitx5') and not env.get('FCITX_DBUS_ADDRESS'):
        _flowpinyin_runtime = env.get('XDG_RUNTIME_DIR')
        _flowpinyin_bus = Path(_flowpinyin_runtime) / 'bus' if _flowpinyin_runtime else None
        if _flowpinyin_bus and _flowpinyin_bus.is_socket() and _flowpinyin_bus.stat().st_uid == os.getuid():
            env['FCITX_DBUS_ADDRESS'] = 'unix:path=' + str(_flowpinyin_bus)
        elif env.get('DBUS_SESSION_BUS_ADDRESS'):
            env['FCITX_DBUS_ADDRESS'] = env['DBUS_SESSION_BUS_ADDRESS']
        if env.get('FCITX_DBUS_ADDRESS') and not env.get('QT_IM_MODULE'):
            env['QT_IM_MODULE'] = 'fcitx'
"""
    if lines[loop.lineno - 1].endswith(b"\r\n"):
        block = block.replace(b"\n", b"\r\n")
    lines.insert(loop.lineno - 1, block)
    result = b"".join(lines)
    compile(result, "<wps-profile>", "exec")
    return result if len(result) <= 65536 else None


def needs_wps_helper(command, profiles=None):
    """Inspect only literal commands. Never import or execute user launchers."""
    args = shlex.split(command.decode("utf-8"))
    if private_wpp(args):
        return True
    if args and args[0] in ("/usr/bin/python3", "python3"):
        args = args[1:]
    if not args:
        return False
    script = Path(args[0])
    if (script.suffix != ".py" or not script.is_relative_to(DATA)
            or not local_file(script, 65536)):
        return False
    source = script.read_bytes()
    if b"dbus-run-session" not in source or b"FCITX_DBUS_ADDRESS" in source:
        return False
    if not any(private_calls(ast.parse(source))):
        return False
    if profiles is not None:
        patched = wps_profile(source)
        if patched is not None:
            profiles[script] = patched
    return True


def wps_entry(data, *, validate_command=True, profiles=None):
    group = None
    fields = {}
    lines = data.splitlines(keepends=True)
    for n, line in enumerate(lines):
        if line.startswith(b"["):
            group = line.strip()
        elif group == b"[Desktop Entry]" and b"=" in line:
            key, value = line.rstrip(b"\r\n").split(b"=", 1)
            if key in fields:
                return None
            fields[key] = (n, value)
    if (b"Exec" not in fields or fields.get(b"Type", (0, b""))[1] != b"Application"
            or fields.get(b"DBusActivatable", (0, b""))[1] == b"true"
            or fields.get(b"Hidden", (0, b""))[1] == b"true"):
        return None
    index, command = fields[b"Exec"]
    if command.startswith(WPS_PREFIX):
        if profiles is not None:
            needs_wps_helper(command[len(WPS_PREFIX):], profiles)
        return data
    icon = fields.get(b"Icon", (0, b""))[1].lower()
    if not any(s in command.lower() + b" " + icon for s in (b"wpp", b"wps", b"kingsoft")):
        return None
    if validate_command and not needs_wps_helper(command, profiles):
        return None
    lines[index] = b"Exec=" + WPS_PREFIX + lines[index][5:]
    return b"".join(lines)


def wps_plan():
    result = {}
    profiles = {}
    if not APPS.is_dir():
        return result
    for entry in sorted(APPS.glob("*.desktop")):
        if not local_file(entry, 65536):
            continue
        try:
            contents = wps_entry(entry.read_bytes(), profiles=profiles)
        except (OSError, SyntaxError, ValueError, RecursionError):
            continue
        if contents:
            result[entry] = contents
    if result:
        ensure(not any(c in str(WPS_HELPER) for c in '"\\$`%\r\n'),
               "用户目录包含无法安全写入桌面入口的字符，已停止。")
        helper = (ROOT / "config/wps-ime.sh").read_bytes()
        ensure(read(WPS_HELPER) in (None, helper), "同名 WPS 辅助文件已存在且内容不同，已保留。")
        # Validate desktop entries against the original script before patching it.
        return {WPS_HELPER: helper, **result, **profiles}
    return result


def wps_path(path):
    return (path == WPS_HELPER or (path.parent == APPS and path.suffix == ".desktop")
            or (path.suffix == ".py" and path.is_relative_to(DATA)
                and path not in (SESSION_HELPER, CORRECTION / "pack.py")))


def patched_wps(path, original, restoring=False):
    if path.suffix == ".py":
        return wps_profile(original)
    return wps_entry(original, validate_command=not restoring)


def write_target(path, data):
    if path == WPS_HELPER:
        ensure(read(path) in (None, data), "WPS 辅助文件已变更，未替换。")
        mode = 0o600
    elif wps_path(path):
        ensure(local_file(path, 65536) and patched_wps(path, read(path)) == data,
               f"WPS 入口已发生变化，未替换 {path}")
        mode = stat.S_IMODE(path.stat().st_mode) & 0o777
    else:
        mode = 0o700 if path.suffix == ".so" else 0o600
    atomic(path, data, mode)


def fix_wps():
    plan = wps_plan()
    changes = {p: data for p, data in plan.items() if read(p) != data}
    if not changes:
        print("没有需要修改的 WPS 独立会话入口。")
        return 0
    folder = backup(changes, None, False)
    print("已备份至", folder)
    try:
        for path, data in changes.items():
            write_target(path, data)
        ensure(all(read(path) == data for path, data in plan.items()), "WPS 入口校验失败。")
    except (Exception, KeyboardInterrupt):
        restore(folder, rollback=True)
        raise
    print("已修复 WPS 独立会话输入。保存工作后，重新打开相关演示文稿即可。")
    return 0


def targets(work=None, no_model=False, *, include_wps=True):
    """Only enumerate known files. The user's Pinyin data directory is never used."""
    payload = {
        SESSION_HELPER: (ROOT / "config/session.py").read_bytes(),
        HOME / ".xinputrc": (ROOT / "config/xinputrc").read_bytes(),
        CFG / "autostart/im-launch.desktop": (ROOT / "config/im-launch.desktop").read_bytes(),
        CFG / "environment.d/99-fcitx5-ubuntu-pinyin.conf": (ROOT / "config/environment.conf").read_bytes(),
    }
    for rel in ["config", "profile"] + ["conf/" + n + ".conf" for n in ADDONS]:
        payload[CFG / "fcitx5" / rel] = (ROOT / "config/fcitx5" / rel).read_bytes()
    for f in ("theme.conf", "arrow.svg", "check.svg", "hover.svg", "next.svg",
              "previous.svg", "selected.svg", "surface.svg"):
        payload[THEME / f] = (ROOT / "theme/yaru-compact" / f).read_bytes()
    for name in MODULES:
        module_dir = HOME / ".local/lib" / ("fcitx5-" + name)
        library = module_dir / ("lib" + name)
        payload[library.with_suffix(".so")] = build(name, work) if work else None
        payload[module_dir / (name + ".cpp")] = (ROOT / "modules" / (name + ".cpp")).read_bytes()
        template = (ROOT / "modules" / (name + ".conf.in")).read_text()
        payload[DATA / "fcitx5/addon" / (name + ".conf")] = template.replace("@LIBRARY@", str(library)).encode()
    for name in EXTRA_SOURCES:
        payload[CORRECTION / name] = (ROOT / "modules" / name).read_bytes()
    payload[CORRECTION / "words.tsv"] = system_index(work) if work else None
    if not no_model:
        if not work:
            payload[MODEL] = None
        elif supports_model():
            try:
                payload[MODEL] = model_data(work)
            except (OSError, http.client.HTTPException, RuntimeError, subprocess.CalledProcessError) as exc:
                print("未安装新语义模型。基础纠错和简拼学习仍可用，联网后重试安装即可。", type(exc).__name__)
        else:
            print("处理器不支持模型所需的 AVX2 和 FMA，启用本地词语搭配和简拼学习。")
    if include_wps:
        payload.update(wps_plan())
    return payload


def digest(data):
    return None if data is None else hashlib.sha256(data).hexdigest()


def setting_hash(path, data):
    # Fcitx regenerates translated comments on shutdown.
    if data is not None and path.is_relative_to(CFG / "fcitx5"):
        data = b"\n".join(x for x in data.splitlines() if x.strip() and not x.lstrip().startswith(b"#"))
    return digest(data)


def read(path):
    ensure(path.is_absolute() and path.resolve().is_relative_to(HOME)
           and not path.is_symlink(), f"请先检查链接或用户目录 {path}")
    if not path.exists():
        return None
    ensure(path.is_file(), f"无法处理 {path}")
    return path.read_bytes()


def atomic(path, data, mode=0o600):
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        staging = Path(temp) / "new"
        staging.write_bytes(data)
        staging.chmod(mode)
        os.replace(staging, path)


def gtk_override(new=None, *, change=False):
    from gi.repository import Gio, GLib
    schema = "org.gnome.settings-daemon.plugins.xsettings"
    ensure(Gio.SettingsSchemaSource.get_default().lookup(schema, True), "未找到 GNOME XSettings。")
    settings = Gio.Settings.new(schema)
    value = settings.get_value("overrides")
    old = value.unpack().get("Gtk/IMModule")
    if change and old != new:
        ensure(settings.is_writable("overrides"), "当前用户不能修改 GNOME XSettings。")
        changed = GLib.VariantDict.new(value)
        if new is None:
            changed.remove("Gtk/IMModule")
        else:
            changed.insert_value("Gtk/IMModule", GLib.Variant("s", new))
        result = changed.end()
        if result.unpack():
            ensure(settings.set_value("overrides", result), "无法写入 XSettings。")
        else:
            settings.reset("overrides")
        Gio.Settings.sync()
        ensure(settings.get_value("overrides").unpack().get("Gtk/IMModule") == new,
               "无法保存 GTK 设置。请在 GNOME 图形会话中安装。")
    return old


def fcitx_running():
    return bool(shutil.which("fcitx5-remote")) and subprocess.run(
        ["fcitx5-remote", "--check"], capture_output=True).returncode == 0


def controller(method, *args):
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    payload = GLib.Variant("(s)", args) if args else None
    bus.call_sync("org.fcitx.Fcitx5", "/controller", "org.fcitx.Fcitx.Controller1",
                  method, payload, None, Gio.DBusCallFlags.NO_AUTO_START, 5000, None)


@contextmanager
def session_change(paths):
    """Prevent the previous process from rewriting its old profile on exit."""
    if not paths or all(wps_path(p) for p in paths):
        yield
        return
    active = fcitx_running()
    restart = active and any(path == CFG / "fcitx5/profile" or path.suffix in (".so", ".tsv", ".bin")
                             or path.parent == DATA / "fcitx5/addon" for path in paths)
    if restart:
        controller("Save")
        print("正在保存输入记录并重启 Fcitx5，以更换输入法列表和模块。", flush=True)
        subprocess.run(["fcitx5-remote", "-e"], check=True)
        for _ in range(50):
            time.sleep(0.1)
            if not fcitx_running():
                break
        ensure(not fcitx_running(), "原有 Fcitx5 仍在运行，未覆盖配置。")
    try:
        yield
    finally:
        if restart and not fcitx_running():
            subprocess.run(["fcitx5", "-d"], check=True, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
            for _ in range(30):
                if fcitx_running():
                    break
                time.sleep(0.1)
            else:
                print("Fcitx5 暂未注册到桌面会话，请注销并重新登录后检查。")
        elif active and fcitx_running():
            controller("ReloadConfig")
            # A global reload alone leaves old Pinyin state in memory.
            for addon in ADDONS:
                controller("ReloadAddonConfig", addon)


def backup(changes, gtk, adjust):
    ensure(STATE.resolve().is_relative_to(HOME), "备份目录需要位于当前用户目录内。")
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%d-%H%M%S-"), dir=STATE))
    manifest = {"settings": adjust, "gtk": gtk, "files": {}}
    for i, (path, new) in enumerate(changes.items()):
        original = read(path)
        mode = path.stat().st_mode & 0o777 if original is not None else None
        if original is not None:
            atomic(folder / str(i), original)
        manifest["files"][str(path)] = dict(slot=i, mode=mode, old=digest(original), new=setting_hash(path, new))
    atomic(folder / "backup.json", json.dumps(manifest, indent=2, ensure_ascii=False).encode())
    return folder


def restore(folder, rollback=False):
    folder = Path(folder).expanduser().resolve()
    ensure(folder.is_relative_to(HOME) and folder.parent == STATE.resolve() and folder.is_dir(),
           "请选择该安装器生成的备份目录。")
    manifest = read(folder / "backup.json")
    ensure(manifest, "未找到有效的备份清单。")
    saved = json.loads(manifest)
    allowed = targets(include_wps=False)
    changes = {}
    for label, item in saved["files"].items():
        path = Path(label)
        ensure(path in allowed or wps_path(path), f"备份目录或用户已变更 {path}")
        original = None if item["old"] is None else read(folder / str(int(item["slot"])))
        ensure(digest(original) == item["old"], f"备份校验失败 {path}")
        if wps_path(path) and path != WPS_HELPER:
            ensure(original and local_file(path, 65536), f"WPS 入口已变更 {path}")
            wrapped = patched_wps(path, original, restoring=True)
            ensure(wrapped and wrapped != original and digest(wrapped) == item["new"],
                   "WPS 入口备份校验失败。")
        content = read(path)
        current = digest(content)
        ensure(current == item["old"] or setting_hash(path, content) == item["new"], f"有后续修改，已停止恢复 {path}")
        if current != item["old"]:
            changes[path] = (original, item["mode"])
    if WPS_HELPER in changes and changes[WPS_HELPER][0] is None:
        # A newer installation may have added another private launcher.
        # Keep its shared helper until there are no dependants.
        for entry in APPS.glob("*.desktop"):
            if entry not in changes and local_file(entry, 65536) and WPS_PREFIX in entry.read_bytes():
                del changes[WPS_HELPER]
                break
    if saved["settings"]:
        ensure(gtk_override() in ("fcitx", saved["gtk"]), "GTK 设置已另行修改。")

    def restore_files():
        if saved["settings"]:
            gtk_override(saved["gtk"], change=True)
        for path, (data, mode) in changes.items():
            atomic(path, data, mode)

    if rollback:
        restore_files()
    else:
        with session_change(changes):
            restore_files()
    print("已恢复", len(changes), "个文件。系统软件包和个人词库保留。")
    if saved["files"] and all(wps_path(Path(p)) for p in saved["files"]):
        print("重新打开相应的 WPS 窗口即可。")
    else:
        print("请保存工作，注销后重新登录一次。无需重启电脑。")


def check_session(fix=False):
    command = ["/usr/bin/python3", "-I", "-B", str(ROOT / "config/session.py")]
    return subprocess.call(command + (["--fix"] if fix else []))


def post_install():
    if fcitx_running() and check_session(fix=True):
        print("请在重新登录后用 --check-session 复查桌面连接。")


def report():
    print("Fcitx5 运行中" if fcitx_running() else "未发现运行中的 Fcitx5")
    for key in ("XDG_SESSION_TYPE", "GTK_IM_MODULE", "QT_IM_MODULE", "XMODIFIERS"):
        print(key, os.environ.get(key, "未设置"))
    print("GNOME Gtk/IMModule", gtk_override())
    problems = []
    for path, expected in targets().items():
        data = read(path)
        if path == MODEL:
            if not data or not supports_model():
                print("当前使用基础纠错，未启用可选语义模型。")
            elif digest(data) == MODEL_SHA:
                print("中文语义模型校验通过。")
            else:
                print("模型与发布版不一致，请重新安装。")
                problems.append(path)
            continue
        if not data:
            print("缺少", path)
            problems.append(path)
        elif expected is not None and setting_hash(path, expected) != setting_hash(path, data):
            print("与预设有差异", path)
            problems.append(path)
    failed = fcitx_running() and check_session()
    print("仅检查文件、WPS 独立入口与会话。个人词库不在检查范围内。")
    return int(bool(problems) or bool(failed))


def main():
    parser = argparse.ArgumentParser(description="FlowPinyin · 畅拼 | Ubuntu 24.04 GNOME 的 Fcitx5 拼音预设")
    parser.add_argument("--version", action="version", version="FlowPinyin " + VERSION)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="只列出安装计划")
    mode.add_argument("--check", action="store_true", help="检查文件及当前会话")
    mode.add_argument("--check-session", action="store_true", help="只检查当前 GNOME 和 Qt 输入法连接")
    mode.add_argument("--fix-session", action="store_true", help="补全当前会话缺失的 GNOME 输入法地址")
    mode.add_argument("--fix-wps", action="store_true", help="只修复匹配的 WPS 演示独立会话入口")
    mode.add_argument("--words", choices=("enable", "update", "status", "pause", "disable", "rollback"),
                      help="管理可选的公共词典，独立于安装和个人词库")
    mode.add_argument("--restore", metavar="BACKUP", help="从指定备份还原")
    parser.add_argument("--no-model", action="store_true", help="跳过模型下载，保留已安装的模型")
    parser.add_argument("--no-apt", action="store_true", help="使用已准备好的依赖")
    parser.add_argument("--allow-untested", action="store_true", help="允许在其他 Ubuntu 版本试用")
    args = parser.parse_args()
    ensure(os.geteuid() != 0, "请用普通用户运行安装器，去掉命令开头的 sudo。")
    os.umask(0o077)
    if args.check_session or args.fix_session:
        return check_session(args.fix_session)
    if args.fix_wps:
        return fix_wps()
    if args.words:
        return subprocess.call(["/usr/bin/python3", "-I", "-B",
                                str(ROOT / "modules/online_words.py"), args.words])
    if args.check:
        return report()
    if args.restore:
        restore(args.restore)
        return 0
    plan = targets(no_model=args.no_model)
    for path in plan:
        read(path)
    if args.dry_run:
        print("未写入任何文件。默认安装时会检查以下缺少的依赖", *missing_packages())
        if not args.no_model:
            print("支持 AVX2 和 FMA 的 x86-64 电脑会尝试下载并校验中文模型，约 35 MB。")
        print("GNOME XSettings 中将设置 Gtk/IMModule 为 fcitx。目标文件如下")
        for path in plan:
            print(path)
        return 0
    osinfo = platform.freedesktop_os_release()
    ensure(osinfo.get("ID") == "ubuntu" and (osinfo.get("VERSION_ID") == "24.04" or args.allow_untested),
           "已验证 Ubuntu 24.04。其他 Ubuntu 版本请先查看 README 的试用说明。")
    ensure("GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")
           and os.environ.get("XDG_SESSION_TYPE") == "wayland",
           "请在 Ubuntu GNOME Wayland 桌面的终端中执行。")
    if os.environ.get("GTK_IM_MODULE"):
        print("当前会话已有 GTK_IM_MODULE。请在重新登录后检查是否仍有外部覆盖。")
    for name in ("fcitx5.desktop", "org.fcitx.Fcitx5.desktop"):
        if (CFG / "autostart" / name).exists():
            print("检测到已有的自启动项，请核对是否重复", name)
    if not args.no_apt:
        install_deps()
    previous_gtk = gtk_override()
    print("正在本机编译大写直通、鼠标选词、纠错和 ToDesk 按键直通模块，生成系统词典索引…", flush=True)
    with tempfile.TemporaryDirectory() as build_dir:
        desired = targets(Path(build_dir), no_model=args.no_model)
    if fcitx_running():
        controller("Save")
    changes = {path: data for path, data in desired.items() if setting_hash(path, read(path)) != setting_hash(path, data)}
    if not changes and previous_gtk == "fcitx":
        print("配置与预设一致，无需重复安装。")
        post_install()
        return 0
    with session_change(changes):
        # Take the snapshot after the daemon has finished saving its state.
        changes = {path: data for path, data in desired.items()
                   if setting_hash(path, read(path)) != setting_hash(path, data)}
        folder = backup(changes, previous_gtk, previous_gtk != "fcitx")
        print("已备份至", folder, flush=True)
        try:
            for path, data in changes.items():
                write_target(path, data)
            gtk_override("fcitx", change=True)
            ensure(all(setting_hash(path, read(path)) == setting_hash(path, data)
                       for path, data in desired.items()), "安装文件校验失败。")
        except (Exception, KeyboardInterrupt):
            restore(folder, rollback=True)
            raise
    print("已安装并核对", len(desired), "个文件。个人词库已保留。")
    post_install()
    if any(wps_path(path) for path in changes):
        print("已修复 WPS 演示独立会话的中文输入，相关入口已备份。")
    print("请保存工作，注销后重新登录一次。无需重启电脑。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError, ImportError, ValueError) as ex:
        print("操作未完成。", ex, file=sys.stderr)
        sys.exit(1)
