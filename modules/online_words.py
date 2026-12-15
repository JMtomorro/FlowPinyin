#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fetch only public Wanxiang text data. Compile an independent libime dictionary.

Data: amzxyz and contributors, https://github.com/amzxyz/rime-wanxiang-data
CC BY 4.0, https://creativecommons.org/licenses/by/4.0/
Local changes: select a subset, remove tones, deduplicate and weight for libime.
"""
import argparse
import datetime as dt
import fcntl
import gzip
import hashlib
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request
from collections import Counter
from pathlib import Path

HOME = Path.home()
DATA = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share")
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
STATE = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local/state") / "flowpinyin-words"
DICT = DATA / "fcitx5/pinyin/dictionaries/flowpinyin-online.dict"
LIBIME = "/usr/bin/libime_pinyindict"
SYSTEM = Path("/usr/share/libime/sc.dict")
REPO = "amzxyz/rime-wanxiang-data"
BRANCH = "wanxiang"
# Source size bounds and minimum number of selected terms before deduplication.
SOURCES = {"yiren": (120000, 3000000, 4000), "mingren": (200000, 4000000, 6500),
           "jichu": (16000000, 85000000, 500)}
MINIMUM = 12000
LABELS = {"yiren": "艺人", "mingren": "名人", "jichu": "企业、品牌及科技相关词"}
# Short brands with no corporate suffix must occur in the downloaded data too.
BRANDS = frozenset("""
字节跳动 字节 抖音 抖音集团 今日头条 飞书 剪映 豆包 火山引擎 阿里巴巴 阿里云 蚂蚁集团 支付宝 淘宝 天猫
菜鸟网络 腾讯 微信 微信支付 腾讯云 腾讯音乐 腾讯视频 腾讯游戏 百度 百度云 百度网盘 百度地图 百度智能云
京东 京东物流 美团 美团外卖 拼多多 小红书 哔哩哔哩 网易 网易云音乐 网易游戏 快手 知乎 携程 途牛
去哪儿 同程旅行 滴滴出行 货拉拉 爱奇艺 优酷 芒果超媒 芒果电视 米哈游 莉莉丝 叠纸游戏 完美世界
华为 华为云 海思 海思半导体 鸿蒙 小米 小米汽车 荣耀 魅族 联想 联想集团 一加 中兴通讯 传音控股
大疆 大疆创新 宇树 宇树科技 优必选 智元 智元机器人 云深处 云深处科技 众擎机器人 银河通用 逐际动力
波士顿动力 科沃斯 追觅 石头科技 九号公司 影石创新 海康威视 大华股份 科大讯飞 商汤科技 旷视科技
深度求索 智谱 智谱清言 智谱华章 月之暗面 零一万物 百川智能 阶跃星辰 通义千问 文心一言 硅基流动
芯原股份 中芯国际 寒武纪 海光信息 中科曙光 摩尔线程 沐曦 壁仞科技 长江存储 长鑫存储 上海微电子
英伟达 英特尔 微软 谷歌 苹果公司 特斯拉 亚马逊 脸书 甲骨文 高通 博通 台积电 联发科 阿斯麦 三星
三星电子 索尼 任天堂 松下 佳能 尼康 富士康 华硕 宏碁 微星 戴尔 惠普 西门子 施耐德 博世 空客
福特 丰田 宝马 奔驰 奥迪 保时捷 法拉利 比亚迪 蔚来 理想汽车 蔚来汽车 小鹏 小鹏汽车 小鹏汇天
吉利汽车 吉利控股 大众汽车 零跑汽车 哪吒汽车 长城汽车 长安汽车 北汽集团 广汽集团 上汽集团
宁德时代 比亚迪电子 亿纬锂能 隆基绿能 通威股份 格力电器 海尔智家 海信集团 富途控股
中国移动 中国电信 中国联通 中国铁塔 中国中车 中国商飞 中国航天 中国平安 中国人寿 中国石油 中国石化
中国海油 招商银行 工商银行 建设银行 农业银行 中信证券 东方财富 同花顺 蚂蚁金服 陆金所
安克创新 顺丰 顺丰速运 中通快递 圆通速递 申通快递 韵达股份 菜鸟驿站 贝壳找房 胖东来 泡泡玛特
瑞幸咖啡 星巴克 喜茶 蜜雪冰城 霸王茶姬 奈雪的茶 茶颜悦色 海底捞 麦当劳 肯德基 山姆会员店
沃尔玛 好市多 名创优品 优衣库 李宁 安踏 耐克 阿迪达斯 贵州茅台 五粮液 农夫山泉 比亚迪股份 迈瑞医疗
""".split())
# A few technology figures are indexed as general vocabulary by the source.
TECH = frozenset("""
梁文锋 王兴兴 张一鸣 任正非 李彦宏 李飞飞 黄仁勋 马化腾 吴恩达 何恺明 姚期智 苏姿丰
杨植麟 张朝阳 李书福 王小川 马斯克 何小鹏 余承东 王传福 曾毓群 周鸿祎 雷军 汪滔 王兴
""".split())
SUFFIXES = tuple("""科技 集团 控股 药业 电器 传媒 医药 光电 实业 生物 电子 汽车 航空
银行 证券 半导体 新能源 物流 速运 速递 快递 影业 机电 能源 股份 制药 置业 化工
电气 通讯 保险 软件 有限公司""".split())
SKIP = tuple("""不 没 很 我 你 他 她 把 被 新的 这个 那个 这些 那些 什么 所有 每个 任何 一些 一个
这种 那种 当前 我们 其他 通过 包括 作为 来自 主要 进入 可以 发展 使用 进行 支持 对于
基于 如何 实现 提高 研究 采用 各种 很多 提供 更多 关于 目前 现在 有关 相关 其中""".split())
HAN = re.compile(r"[\u4e00-\u9fff]{2,10}")
LATIN = re.compile(r"[a-z]{1,6}")
TONES = str.maketrans("āáǎàēéěèīíǐìōóǒòūúǔùüǖǘǚǜ", "aaaaeeeeiiiioooouuuuvvvvv")


def require(condition, error):
    if not condition:
        raise RuntimeError(error)


def wanted(category, word, freq):
    size = len(word)
    if category == "jichu":
        return word in BRANDS or word in TECH or (size >= 4 and freq >= 20 and word.endswith(SUFFIXES)
            and not word.startswith(SKIP) and "的" not in word
            and not (size == 4 and word.endswith(("新能源", "半导体"))))
    return word in TECH or freq >= (500 if size == 2 else 20)


def read_text(path, category, valid):
    """Read a small fixed TSV grammar. Never load YAML objects or run external tools from upstream."""
    selected = {}
    with path.open(encoding="utf-8-sig") as stream:
        header = []
        for _ in range(80):
            line = stream.readline(1024)
            if line.strip() == "...":
                break
            header.append(line.strip())
        require(line.strip() == "..." and "name: " + category in header, "词表头不匹配")
        for line in stream:
            if len(line) > 180 or line.startswith("#"):
                continue
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 3:
                continue
            text, coded, raw = parts
            if not raw.isascii() or not raw.isdigit() or len(raw) > 10:
                continue
            freq = int(raw)
            if not wanted(category, text, freq) or not HAN.fullmatch(text):
                continue
            syllables = unicodedata.normalize("NFC", coded).translate(TONES).split()
            if len(text) != len(syllables) or not all(LATIN.fullmatch(x) and x in valid for x in syllables):
                continue
            py = "'".join(syllables)
            key = (text, py)
            selected[key] = max(freq, selected.get(key, 0))
    return selected


def lexicon(root):
    path = root / "system.txt"
    subprocess.run([LIBIME, "-d", SYSTEM, path], check=True, timeout=30)
    valid, known = set(), set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            w, p, _ = line.split()
            if len(w) == 1:
                valid.add(p)
            else:
                known.add((w, p))
    require(len(valid) > 360 and len(known) > 50000, "本机系统词典不完整")
    return valid, known


def weight(word, freq):
    # Short homophones must compete with everyday words. Long names can stand out.
    if word in BRANDS:
        return 1.0 if len(word) == 2 else 1.4
    if len(word) == 2:
        return -0.1 if freq >= 1000 else -0.3
    if word in TECH:
        return 1.1
    if len(word) >= 4:
        return 0.5
    if freq >= 500:
        return 0.7
    return 0.3 if freq >= 100 else 0.0


def merge(groups, known):
    chosen = {}
    for name, entries in groups.items():
        for (word, pinyin), freq in entries.items():
            key = word, pinyin
            if key in known:
                continue
            if key not in chosen or freq > chosen[key][0]:
                chosen[key] = (freq, name)
    return chosen


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError("词库来源发生重定向，已停止下载")


def download(url, path, maximum):
    request = urllib.request.Request(url, headers={
        "User-Agent": "FlowPinyin-words/1", "Accept-Encoding": "gzip"})
    with urllib.request.build_opener(NoRedirect).open(request, timeout=60) as response:
        require(response.status == 200 and response.geturl() == url, "词表响应异常")
        encoding = response.headers.get("Content-Encoding", "identity").lower()
        require(encoding in ("identity", "gzip"), "未知的压缩格式")
        body = gzip.GzipFile(fileobj=response) if encoding == "gzip" else response
        with path.open("xb") as out:
            while block := body.read(131072):
                require(out.tell() + len(block) <= maximum, "下载内容超过大小限制")
                out.write(block)


def metadata(work):
    path = work / "contents.json"
    download(f"https://api.github.com/repos/{REPO}/contents/dicts?ref={BRANCH}", path, 1048576)
    files = json.loads(path.read_bytes())
    require(isinstance(files, list), "词库清单无效")
    result = {}
    for name, (minimum, maximum, _) in SOURCES.items():
        expected = f"dicts/{name}.dict.yaml"
        matches = [row for row in files if isinstance(row, dict) and row.get("path") == expected]
        require(len(matches) == 1 and matches[0].get("type") == "file", f"未找到 {name} 词表")
        sha, size = matches[0].get("sha"), matches[0].get("size")
        require(isinstance(sha, str) and re.fullmatch("[0-9a-f]{40}", sha)
                and type(size) is int and minimum <= size <= maximum, f"{name} 清单异常")
        result[name] = {"sha": sha, "size": size}
    return result


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def atomic(path, data, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    require(not path.is_symlink(), f"拒绝覆盖符号链接 {path}")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as dst:
        tmp = Path(dst.name)
        try:
            os.fchmod(dst.fileno(), mode)
            dst.write(data)
            dst.flush()
            os.fsync(dst.fileno())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def source_data(work, name, spec, valid, previous):
    cache = STATE / (name + ".json")
    if (previous.get("sources", {}).get(name) == spec and cache.is_file()
            and cache.stat().st_size < 12_000_000
            and previous.get("cache", {}).get(name) == digest(cache)):
        rows = json.loads(cache.read_bytes())
        return {(w, p): freq for w, p, freq in rows}
    print("正在获取", LABELS[name], flush=True)
    path = work / name
    download(f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/dicts/{name}.dict.yaml",
             path, spec["size"])
    # SHA-1 here identifies the Git blob advertised by GitHub over HTTPS.
    h = hashlib.sha1(f"blob {spec['size']}\0".encode(), usedforsecurity=False)
    with path.open("rb") as f:
        while block := f.read(131072):
            h.update(block)
    require(path.stat().st_size == spec["size"] and h.hexdigest() == spec["sha"],
            f"{name} 下载不完整或上游版本变动，请稍后重试")
    rows = read_text(path, name, valid)
    require(SOURCES[name][2] <= len(rows) <= 60000, f"{name} 词条数量异常")
    return rows


def compile_dict(work, chosen):
    text, binary, check = (work / f for f in ("input.txt", "new.dict", "check.txt"))
    with text.open("w", encoding="utf-8") as out:
        for (word, py), (freq, _) in sorted(chosen.items()):
            print(word, py, weight(word, freq), file=out)
    subprocess.run([LIBIME, text, binary], timeout=45, check=True)
    require(0 < binary.stat().st_size <= 6_000_000, "生成的扩展词典大小异常")
    subprocess.run([LIBIME, "-d", binary, check], timeout=45, check=True)
    with check.open(encoding="utf8") as inp:
        decoded = {(word, py) for word, py, cost in map(str.split, inp)}
    require(decoded == chosen.keys(), "词典转换往返校验未通过")
    return binary.read_bytes()


def reload_dict():
    """Use the same route as Fcitx5 Pinyin Dictionary Manager. No restart."""
    try:
        from gi.repository import Gio, GLib
    except ImportError:
        print("找不到 python3-gi，扩展词典将在下次启动 Fcitx5 时生效。")
        return False
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        args = GLib.Variant("(sv)", ("fcitx://config/addon/pinyin/dictmanager",
                                     GLib.Variant("a{sv}", {})))
        bus.call_sync("org.fcitx.Fcitx5", "/controller", "org.fcitx.Fcitx.Controller1",
                      "SetConfig", args, None, Gio.DBusCallFlags.NO_AUTO_START, 4000, None)
    except GLib.Error:
        print("词典已写入。当前无法通知 Fcitx5，将在下次启动时生效。")
        return False
    print("已通知 Fcitx5 重新加载拼音扩展词典。")
    return True


INFO = STATE / "active.json"
LAST = STATE / "previous.json"
OLD = STATE / "previous.dict"
SCRIPT = HOME / ".local/bin/flowpinyin-words"
UNIT_DIR = CONFIG / "systemd/user"
SERVICE = UNIT_DIR / "flowpinyin-words.service"
TIMER = SERVICE.with_suffix(".timer")
ENABLED = STATE / "weekly"
SERVICE_TEXT = """# Managed by FlowPinyin words v1
[Unit]
Description=Update the FlowPinyin public Pinyin dictionary

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -I %h/.local/bin/flowpinyin-words scheduled
TimeoutStartSec=5min
Nice=10
UMask=0077
NoNewPrivileges=true
"""
TIMER_TEXT = """# Managed by FlowPinyin words v1
[Unit]
Description=Weekly FlowPinyin public dictionary update

[Timer]
OnCalendar=Sun *-*-* 14:00:00
RandomizedDelaySec=30min
Persistent=true

[Install]
WantedBy=timers.target
"""


def current():
    require(not DICT.is_symlink() and not INFO.is_symlink(), "拒绝使用链接的扩展词典或状态文件")
    if not DICT.exists():
        return {}
    require(INFO.is_file() and DICT.is_file(), "同名词典已存在，未覆盖")
    info = json.loads(INFO.read_bytes())
    require(isinstance(info, dict) and info.get("sha256") == digest(DICT), "扩展词典已由其他程序修改，未覆盖")
    return info


def activate(data, info, before):
    require(current() == before, "更新期间词典发生变化，请重试")
    changed = before.get("sha256") != info["sha256"]
    backup = DICT.read_bytes() if changed and before else None
    if backup:
        atomic(OLD, backup)
        atomic(LAST, encode(before))
    if changed:
        atomic(DICT, data)
    try:
        atomic(INFO, encode(info))
    except (OSError, RuntimeError):
        if changed:
            if backup:
                atomic(DICT, backup)
            else:
                DICT.unlink()
        raise
    if changed:
        reload_dict()


def update():
    require(SYSTEM.is_file() and Path(LIBIME).is_file(), "请先安装畅拼或准备 libime-bin 和 libime-data")
    require(not DICT.with_suffix(".dict.disable").exists(), "此词典在 Fcitx5 词典管理器中已停用")
    before = current()
    build = digest(Path(__file__)) + digest(SYSTEM) + digest(Path(LIBIME))
    previous = before if before.get("build") == build else {}
    with tempfile.TemporaryDirectory(dir=STATE, prefix="build-") as folder:
        work = Path(folder)
        remote = metadata(work)
        if previous.get("sources") == remote:
            print("上游词表无变化，保留现有词典。")
            return
        valid, known = lexicon(work)
        groups = {key: source_data(work, key, spec, valid, previous)
                  for key, spec in remote.items()}
        chosen = merge(groups, known)
        require(MINIMUM <= len(chosen) <= 75000 and len(chosen) >= 0.75 * before.get("count", 0),
                "有效词条数异常，未切换词典")
        data = compile_dict(work, chosen)
        hashes = {}
        for name, entries in groups.items():
            rows = encode([(w, py, f) for (w, py), f in sorted(entries.items())])
            hashes[name] = hashlib.sha256(rows).hexdigest()
            cache = STATE / (name + ".json")
            if not cache.is_file() or hashes[name] != digest(cache):
                atomic(cache, rows)
        info = dict(count=len(chosen), sources=remote, build=build, cache=hashes,
                    groups=Counter(source for _, source in chosen.values()),
                    sha256=hashlib.sha256(data).hexdigest(),
                    time=dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                    credit="amzxyz and contributors, https://github.com/" + REPO +
                           " CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ "
                           "Filtered, normalized, deduplicated and reweighted for libime.")
        activate(data, info, before)


def systemctl(*args, check=True):
    return subprocess.run(["/usr/bin/systemctl", "--user", *args], check=check,
                          timeout=30, capture_output=not check).returncode == 0


def installation():
    files = {SCRIPT: Path(__file__).read_bytes(), SERVICE: SERVICE_TEXT.encode(), TIMER: TIMER_TEXT.encode()}
    installed = STATE / "installed.json"
    hashes = json.loads(installed.read_bytes()) if installed.is_file() else {}
    for path, data in files.items():
        require(not path.is_symlink() and (not path.exists() or
                (path.is_file() and (path.read_bytes() == data or digest(path) == hashes.get(path.name)))),
                f"检测到同名文件或手动修改，保留原文件 {path}")
    return files, installed


def enable():
    files, installed = installation()
    require(systemctl("show", "--property=Version", check=False), "未连接到用户 systemd 会话")
    for unit in (TIMER, SERVICE):
        require(not (UNIT_DIR / "timers.target.wants" / unit.name).is_symlink()
                or (UNIT_DIR / "timers.target.wants" / unit.name).resolve() == unit,
                f"已存在不同的同名系统服务 {unit.name}")
    update()
    for path, data in files.items():
        atomic(path, data, 0o700 if path == SCRIPT else 0o600)
    atomic(installed, encode({p.name: digest(p) for p in files}))
    systemctl("daemon-reload")
    atomic(ENABLED, b"enabled\n")
    try:
        systemctl("enable", "--now", TIMER.name)
        systemctl("is-active", "--quiet", TIMER.name)
    except (OSError, subprocess.SubprocessError):
        ENABLED.unlink(missing_ok=True)
        print("已保留本地词库，每周自动更新未开启。", file=sys.stderr)
        raise


def pause():
    ENABLED.unlink(missing_ok=True)
    if (STATE / "installed.json").is_file():
        installation()
        if TIMER.is_file():
            systemctl("disable", "--now", TIMER.name)
    print("已停止定期联网。")


def disable():
    pause()
    before = current()
    if before:
        atomic(OLD, DICT.read_bytes())
        atomic(LAST, encode(before))
        DICT.unlink()
        INFO.unlink()
        reload_dict()


def rollback():
    require(OLD.is_file() and LAST.is_file(), "没有上一版词典。可用 disable 移除首次下载的词典。")
    info = json.loads(LAST.read_bytes())
    require(digest(OLD) == info.get("sha256"), "上一版词典校验失败")
    pause()
    activate(OLD.read_bytes(), info, current())


def status():
    info = current()
    if info:
        print("本地扩展词典", info["count"], "条", info["time"])
        print("，".join(f"{LABELS[key]} {info['groups'].get(key, 0)}" for key in SOURCES))
        if DICT.with_suffix(".dict.disable").exists():
            print("已在 Fcitx5 词典管理器中停用。")
    else:
        print("尚未启用公共词典。")
    active = ENABLED.is_file() and systemctl("is-active", "--quiet", TIMER.name, check=False)
    print("每周更新", "已启用，周日 14:00–14:30" if active else "已暂停")


def main():
    actions = {"enable": enable, "update": update, "pause": pause,
               "disable": disable, "rollback": rollback, "scheduled": update}
    parser = argparse.ArgumentParser(description="畅拼 · 本地公共词典与每周更新")
    parser.add_argument("action", nargs="?", default="status", choices=(*actions, "status"))
    action = parser.parse_args().action
    require(os.geteuid() != 0, "请用普通用户运行")
    os.umask(0o077)
    if action == "status":
        status()
        return
    STATE.mkdir(parents=True, exist_ok=True)
    require(not STATE.is_symlink() and STATE.stat().st_uid == os.geteuid(), "词库状态目录无效")
    with (STATE / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if action == "scheduled":
                return
            raise RuntimeError("已有更新任务正在运行，请稍后重试") from None
        if action == "scheduled" and not ENABLED.is_file():
            return
        actions[action]()
        status()


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, EOFError,
            http.client.HTTPException, subprocess.SubprocessError) as exc:
        print("畅拼公共词典操作未完成。", exc, file=sys.stderr)
        sys.exit(1)
