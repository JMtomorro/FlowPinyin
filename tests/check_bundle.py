#!/usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check archive contents against source and rebuild without modifying the checkout."""
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

BASE = Path(__file__).resolve().parents[1]
BUNDLE = BASE / "dist/flowpinyin.pyz"
DOCS = ["README.md", "README.en.md", "THIRD_PARTY_NOTICES.md", "CONTRIBUTING.md", "CHANGELOG.md"]


def check(valid, detail):
    if not valid:
        raise SystemExit(f"FAIL {detail}")


def main():
    checksum = sha256(BUNDLE.read_bytes()).hexdigest() + "  " + BUNDLE.name + "\n"
    check(checksum == (BUNDLE.parent / "SHA256SUMS").read_text(), "SHA256SUMS")
    required = {"LICENSE", "LICENSES/GPL-2.0-or-later.txt", "THIRD_PARTY_NOTICES.md",
                "setup_pinyin.py", "modules/online_words.py", "config/wps-ime.sh",
                "config/session.py", "modules/todesk-direct.cpp",
                "modules/todesk-direct.conf.in", "__main__.py"}
    with ZipFile(BUNDLE) as archive:
        names = set(archive.namelist())
        check(len(names) == len(archive.namelist()), "duplicate paths")
        check(required <= names, "license texts, credits and entry points")
        forbidden = (".tsv", ".bin", ".msgpack", ".dict", ".history", ".so", ".log", ".db")
        for name in names:
            check(not name.endswith(forbidden) and not re.search(
                r"(^|/)(user[.](dict|history)|flow-initials|backup|cached_layouts|[.]local|[.]config)", name), name)
        check({"modules/initials.h", "modules/flow-correct.cpp", "modules/pack.py",
               "modules/sentence.h", "modules/chat.inc", "modules/emoji.h"} <= names, "offline correction sources")
        for name in sorted(names - {"__main__.py"}):
            source = BASE / name
            check(not Path(name).is_absolute() and ".." not in Path(name).parts, name)
            check(name in required or name.startswith(("config/", "modules/", "theme/")), name)
            check(source.resolve().is_relative_to(BASE) and not source.is_symlink(), name)
            check(archive.read(name) == source.read_bytes(), f"stale file {name}")
    with tempfile.TemporaryDirectory() as root:
        dest = Path(root)
        for name in (names - {"__main__.py"}) | {"make_bundle.py"}:
            (dest / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(BASE / name, dest / name)
        subprocess.run([sys.executable, "-B", "make_bundle.py"], cwd=dest,
                       check=True, stdout=subprocess.DEVNULL)
        check(BUNDLE.read_bytes() == (dest / "dist" / BUNDLE.name).read_bytes(), "rebuild")
    for name in DOCS:
        for url in re.findall(r"\]\(([^)]+)\)", (BASE / name).read_text()):
            if url.startswith(("https://", "#")):
                continue
            file = (BASE / url.partition("#")[0]).resolve()
            check(file.is_relative_to(BASE) and file.exists(), f"{name} -> {url}")
    print(f"PASS {len(names)} entries, licenses, checksum, byte-identical rebuild and doc links")


if __name__ == "__main__":
    main()
