# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the optional updater with synthetic HTTP replies and the real libime compiler."""
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch


def refused(fn):
    try:
        fn()
    except (RuntimeError, OSError):
        return
    raise AssertionError("unsafe update was accepted")


def run(home):
    # Import only after redirecting the complete profile. Never access the desktop bus.
    os.environ.update(HOME=str(home), XDG_CONFIG_HOME=str(home / "cfg"),
                      XDG_DATA_HOME=str(home / "data"), XDG_STATE_HOME=str(home / "state"))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
    import online_words as w

    for path in (w.DICT, w.STATE, w.SERVICE, w.SCRIPT, w.TIMER):
        assert path.is_relative_to(home)
    w.STATE.mkdir(parents=True)
    w.DICT.parent.mkdir(parents=True)
    personal = [w.DICT.parent.parent / name for name in ("user.dict", "user.history", "flow-initials.tsv")]
    for path in personal:
        path.write_bytes(b"private-data")
    table = {
        "yiren": "单依纯\tshàn yī chún\t300\n周杰伦\tzhōu jié lún\t1000\n",
        "mingren": "黄仁勋\thuáng rén xūn\t90\n假名\txxxx ming\t600\n",
        "jichu": "宇树科技\tyǔ shù kē jì\t110\n普通词语\tpu tong ci yu\t5000\n"
                 "下载恶意科技\trm /bin/foo\t100000\n",
    }
    w.SOURCES = {name: (1, 4096, 1) for name in table}
    w.MINIMUM = 3
    requests = []
    broken = set()

    def download(url, path, maximum):
        payload = {key: ("---\nname: " + key + "\n...\n" + rows).encode() for key, rows in table.items()}
        if url == "https://api.github.com/repos/amzxyz/rime-wanxiang-data/contents/dicts?ref=wanxiang":
            requests.append("meta")
            records = []
            for key, data in payload.items():
                sha = hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()
                records.append({"path": f"dicts/{key}.dict.yaml", "sha": sha, "size": len(data), "type": "file"})
            path.write_text(json.dumps(records))
        else:
            key = path.name
            assert url == f"https://raw.githubusercontent.com/amzxyz/rime-wanxiang-data/wanxiang/dicts/{key}.dict.yaml"
            requests.append(key)
            assert maximum == len(payload[key])
            path.write_bytes(payload[key][:-1] if key in broken else payload[key])

    with (patch.object(w, "download", download), patch.object(w, "systemctl", return_value=True),
          patch.object(w, "reload_dict") as reload):
        w.SCRIPT.parent.mkdir(parents=True)
        w.SCRIPT.write_bytes(b"foreign")
        refused(w.enable)
        assert not requests and w.SCRIPT.read_bytes() == b"foreign"
        w.SCRIPT.unlink()
        w.DICT.symlink_to(personal[0])
        refused(w.enable)
        w.DICT.unlink()
        w.enable()
        original = w.DICT.read_bytes()
        assert w.current()["count"] == 3 and w.ENABLED.exists() and reload.call_count == 1
        assert (w.STATE / "active.json").stat().st_mode & 0o777 == 0o600
        assert json.loads((w.STATE / "mingren.json").read_bytes()) == [["黄仁勋", "huang'ren'xun", 90]]
        assert json.loads((w.STATE / "jichu.json").read_bytes()) == [["宇树科技", "yu'shu'ke'ji", 110]]
        requests.clear()
        w.update()
        assert requests == ["meta"] and reload.call_count == 1
        with patch.object(w, "download", side_effect=OSError("offline")):
            refused(w.update)
        table["yiren"] += "张颂文\tzhāng sòng wén\t160\n"
        broken.add("yiren")
        refused(w.update)
        assert original == w.DICT.read_bytes() and reload.call_count == 1
        broken.clear()
        requests.clear()
        w.update()
        assert requests == ["meta", "yiren"] and w.current()["count"] == 4
        assert original != w.DICT.read_bytes() and reload.call_count == 2
        w.rollback()
        assert w.DICT.read_bytes() == original and not w.ENABLED.exists()
        w.disable()
        assert not w.DICT.exists()
        w.rollback()
        assert w.DICT.read_bytes() == original
        w.DICT.write_bytes(b"edited")
        refused(w.update)
        refused(w.disable)
        assert w.DICT.read_bytes() == b"edited"
        assert all(p.read_bytes() == b"private-data" for p in personal)
    print("PASS data filters, one-source updates, outages, corrupt downloads, conflict and rollback")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        run(Path(folder))
