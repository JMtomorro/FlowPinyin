#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Isolated installation test. Requires build dependencies, but never invokes APT.
set -euo pipefail
repo="$(cd -- "$(dirname -- "$0")/.." && pwd)"
box="$(mktemp -d)"
trap 'rm -rf -- "$box"' EXIT
export HOME="$box/home" XDG_RUNTIME_DIR="$box/run"
export XDG_DATA_HOME="$HOME/.local/share" XDG_CONFIG_HOME="$HOME/.config"
export XDG_CACHE_HOME="$HOME/.cache" XDG_STATE_HOME="$HOME/.local/state"
export XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=ubuntu:GNOME
export GSETTINGS_BACKEND=keyfile NO_AT_BRIDGE=1 GIO_USE_VFS=local
unset DISPLAY WAYLAND_DISPLAY WAYLAND_SOCKET SESSION_MANAGER DBUS_SESSION_BUS_ADDRESS IBUS_ADDRESS
unset GTK_IM_MODULE QT_IM_MODULE XMODIFIERS XAUTHORITY FCITX_DBUS_ADDRESS IBUS_ADDRESS_FILE
mkdir -m 700 "$HOME" "$XDG_RUNTIME_DIR"
export repo PINYIN_TEST_HOME="$HOME" XDG_CONFIG_DIRS=/etc/xdg XDG_DATA_DIRS=/usr/share
dbus-run-session --config-file="$repo/tests/bus.conf" -- bash -eu <<'TEST'
[[ "$HOME" == /tmp/*/home || "$HOME" == "${TMPDIR:-/tmp}"/*/home ]]
[[ "$DBUS_SESSION_BUS_ADDRESS" != *"/run/user/"* ]]
run() { /usr/bin/python3 -I "$repo/dist/flowpinyin.pyz" "$@"; }
run --version | grep -Fx 'FlowPinyin 1.3.3'
run --words status
/usr/bin/python3 -I -B "$repo/tests/words.py"
/usr/bin/python3 -I -B "$repo/tests/wps.py"
/usr/bin/python3 -I -B "$repo/tests/session.py"
[[ ! -e "$XDG_STATE_HOME/flowpinyin-words" ]]
mkdir -p "$XDG_CONFIG_HOME/fcitx5/conf" "$XDG_DATA_HOME/fcitx5/pinyin" "$XDG_DATA_HOME/applications"
launcher="$XDG_DATA_HOME/applications/slides.desktop"
bridge="$HOME/.local/lib/flowpinyin/wps-ime.sh"
printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Name=Slides' \
    'Exec=/usr/bin/dbus-run-session -- /usr/bin/wpp -multiply %f' > "$launcher"
chmod 700 "$launcher"
cp -p "$launcher" "$HOME/old.desktop"
touch "$HOME/keep-me"
ln -s "$HOME/keep-me" "$HOME/.xinputrc"
if run --dry-run; then exit 1; fi
unlink "$HOME/.xinputrc"
echo 'run_im ibus' > "$HOME/.xinputrc"
# Simulate upgrading an existing left-Shift-only preset.
printf '[Hotkey/TriggerKeys]\n0=Shift_L\n1=Control+space\n' > "$XDG_CONFIG_HOME/fcitx5/config"
cp "$XDG_CONFIG_HOME/fcitx5/config" "$HOME/previous-config"
echo 'PageSize=4' > "$XDG_CONFIG_HOME/fcitx5/conf/pinyin.conf"
echo example > "$XDG_DATA_HOME/fcitx5/pinyin/user.history"
echo synthetic > "$XDG_DATA_HOME/fcitx5/pinyin/flow-initials.tsv"
gsettings set org.gnome.settings-daemon.plugins.xsettings overrides "{'Gtk/EnableAnimations': <false>}"
run --dry-run | grep -F "$launcher" >/dev/null
cmp "$HOME/old.desktop" "$launcher"
[[ ! -e "$bridge" ]]
[[ ! -e "$XDG_STATE_HOME/fcitx5-ubuntu-pinyin" ]]
run --no-apt --no-model
cmp "$HOME/.local/lib/flowpinyin/session.py" "$repo/config/session.py"
grep -Fxq "Exec=/bin/sh \"$bridge\" /usr/bin/dbus-run-session -- /usr/bin/wpp -multiply %f" "$launcher"
cmp "$bridge" "$repo/config/wps-ime.sh"
[[ "$(stat -c %a "$launcher")" == 700 ]]
desktop-file-validate "$launcher"
[[ ! -e "$XDG_STATE_HOME/flowpinyin-words" && ! -e "$HOME/.local/bin/flowpinyin-words" ]]
cmp "$repo/config/fcitx5/config" "$XDG_CONFIG_HOME/fcitx5/config"
grep -qx '1=Right' "$XDG_CONFIG_HOME/fcitx5/conf/pinyin.conf"
grep -qx 'Prediction=False' "$XDG_CONFIG_HOME/fcitx5/conf/pinyin.conf"
grep -qx 'Font="Noto Sans CJK SC 11"' "$XDG_CONFIG_HOME/fcitx5/conf/classicui.conf"
for module in latin-direct click-select flow-correct todesk-direct; do
    test -s "$HOME/.local/lib/fcitx5-$module/lib$module.so"
    grep -Fxq "Library=$HOME/.local/lib/fcitx5-$module/lib$module" "$XDG_DATA_HOME/fcitx5/addon/$module.conf"
done
printf '\n# Example of a translated Fcitx comment\n' >> "$XDG_CONFIG_HOME/fcitx5/conf/pinyin.conf"
bash "$repo/install.sh" --no-apt --no-model
mapfile -t backups < <(find "$XDG_STATE_HOME/fcitx5-ubuntu-pinyin" -name backup.json)
[[ ${#backups[@]} == 1 ]]
folder="$(dirname "${backups[0]}")"
run --check
# Reject rollback if the user has made a real edit.
echo 'PageSize=6' >> "$XDG_CONFIG_HOME/fcitx5/conf/pinyin.conf"
if run --check; then exit 1; fi
if run --restore "$folder"; then exit 1; fi
sed -i '$d' "$XDG_CONFIG_HOME/fcitx5/conf/pinyin.conf"
# The installer must keep an existing marker intact. Remove it before
# starting the real Pinyin engine, which writes binary learning data.
history_dir="$XDG_DATA_HOME/fcitx5/pinyin"
grep -qx example "$history_dir/user.history"
grep -qx synthetic "$history_dir/flow-initials.tsv"
unlink "$history_dir/flow-initials.tsv"
test -s "$HOME/.local/lib/fcitx5-flow-correct/words.tsv"
test ! -e "$HOME/.local/lib/fcitx5-flow-correct/semantic.bin"
unlink "$history_dir/user.history"
set +u
. /etc/profile.d/im-config_wayland.sh
set -u
[[ -z "${GTK_IM_MODULE:-}" && "$QT_IM_MODULE" == fcitx && "$XMODIFIERS" == @im=fcitx ]]
fcitx5 --keep --disable wayland,waylandim,xim,ibusfrontend,notifications,notificationitem,kimpanel,clipboard,portal > "$HOME/session.log" 2>&1 &
daemon=$!
trap 'kill "$daemon" 2>/dev/null || true' EXIT
gdbus wait --session --timeout 8 org.fcitx.Fcitx5 || { cat "$HOME/session.log"; exit 1; }
sleep 0.3
/usr/bin/python3 -I -B "$repo/tests/keyboard.py"
fcitx5-remote -e
wait "$daemon"
trap - EXIT
if command -v xvfb-run >/dev/null && command -v xauth >/dev/null; then
    xvfb-run -a -s "-screen 0 900x600x24 -nolisten tcp -noreset" /usr/bin/python3 -I -B "$repo/tests/todesk.py"
else
    echo "SKIP ToDesk window checks (requires xvfb and xauth)"
fi
test -s "$history_dir/user.history"
test -s "$history_dir/user.dict"
grep -q '^py[[:space:]]拼音' "$history_dir/flow-initials.tsv"
test "$(stat -c %a "$history_dir/flow-initials.tsv")" = 600
sha256sum "$history_dir/flow-initials.tsv" "$history_dir/user.history" "$history_dir/user.dict" > "$HOME/history.sha256"
run --restore "$folder"
test ! -e "$HOME/.local/lib/flowpinyin/session.py"
cmp "$launcher" "$HOME/old.desktop"
[[ ! -e "$bridge" && "$(stat -c %a "$launcher")" == 700 ]]
echo "PASS automatic private WPS launcher installation and restore"
cmp "$HOME/previous-config" "$XDG_CONFIG_HOME/fcitx5/config"
grep -qx 'PageSize=4' "$XDG_CONFIG_HOME/fcitx5/conf/pinyin.conf"
grep -qx 'run_im ibus' "$HOME/.xinputrc"
sha256sum -c "$HOME/history.sha256"
[[ ! -e "$XDG_DATA_HOME/fcitx5/addon/click-select.conf" ]]
[[ ! -e "$XDG_DATA_HOME/fcitx5/addon/flow-correct.conf" ]]
[[ ! -e "$XDG_DATA_HOME/fcitx5/addon/todesk-direct.conf" ]]
[[ ! -e "$HOME/.local/lib/fcitx5-todesk-direct/libtodesk-direct.so" ]]
[[ ! -e "$HOME/.local/lib/fcitx5-todesk-direct/todesk-direct.cpp" ]]
[[ ! -e "$HOME/.local/lib/fcitx5-flow-correct/words.tsv" ]]
[[ "$(gsettings get org.gnome.settings-daemon.plugins.xsettings overrides)" = "{'Gtk/EnableAnimations': <false>}" ]]
echo "PASS install, repeat, conflict detection, rollback and user history"
TEST
