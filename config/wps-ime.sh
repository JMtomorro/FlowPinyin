#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Capture the desktop address before a WPS launcher starts a private bus.
# The original command and arguments stay separate. Nothing is evaluated.
set -eu
case "${QT_IM_MODULE:-fcitx}" in
    fcitx|fcitx5)
        if [ -z "${FCITX_DBUS_ADDRESS:-}" ]; then
            if [ -n "${DBUS_SESSION_BUS_ADDRESS:-}" ]; then
                export FCITX_DBUS_ADDRESS="$DBUS_SESSION_BUS_ADDRESS"
            elif [ -n "${XDG_RUNTIME_DIR:-}" ] && [ -S "$XDG_RUNTIME_DIR/bus" ]; then
                export FCITX_DBUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
            fi
        fi
        if [ -z "${QT_IM_MODULE:-}" ]; then
            export QT_IM_MODULE=fcitx
        fi
        ;;
esac
exec "$@"
