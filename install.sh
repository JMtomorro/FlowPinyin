#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
cd -- "$(dirname -- "$0")"
exec /usr/bin/python3 -I -B ./setup_pinyin.py "$@"
