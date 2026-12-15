#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a deterministic Python zip application from a fixed list of sources."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from setup_pinyin import ADDONS, MODULES, EXTRA_SOURCES

BASE = Path(__file__).resolve().parent
MAIN = b'''# SPDX-License-Identifier: GPL-3.0-or-later
import sys, subprocess, tempfile, zipfile
from pathlib import Path
with tempfile.TemporaryDirectory(prefix="fcitx5-preset-") as work:
    with zipfile.ZipFile(sys.argv[0]) as files:
        files.extractall(work)
    command = ["/usr/bin/python3", "-I", "-B", str(Path(work) / "setup_pinyin.py")]
    sys.exit(subprocess.call(command + sys.argv[1:]))
'''


def build():
    names = ["LICENSE", "LICENSES/GPL-2.0-or-later.txt", "THIRD_PARTY_NOTICES.md",
             "setup_pinyin.py", "modules/online_words.py", "config/wps-ime.sh", "config/session.py",
             "config/xinputrc", "config/environment.conf",
             "config/im-launch.desktop", "config/fcitx5/config", "config/fcitx5/profile"]
    names += ["config/fcitx5/conf/" + addon + ".conf" for addon in ADDONS]
    names += ["modules/" + name + ext for name in MODULES for ext in (".cpp", ".conf.in")]
    names += ["modules/" + name for name in EXTRA_SOURCES]
    names += ["theme/yaru-compact/" + name for name in
              ("theme.conf", "arrow.svg", "check.svg", "hover.svg", "next.svg",
               "previous.svg", "selected.svg", "surface.svg")]
    out = BASE / "dist/flowpinyin.pyz"
    out.parent.mkdir(exist_ok=True)
    with ZipFile(out, "w") as z:
        for rel in ["__main__.py", *sorted(names)]:
            info = ZipInfo(rel)
            info.external_attr = 0o100644 << 16
            data = MAIN if rel == "__main__.py" else (BASE / rel).read_bytes()
            z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    checksum = sha256(out.read_bytes()).hexdigest() + "  " + out.name + "\n"
    (out.parent / "SHA256SUMS").write_text(checksum)
    print(checksum, end="")


if __name__ == "__main__":
    build()
