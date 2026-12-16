// SPDX-License-Identifier: GPL-3.0-or-later
// Leave Windows remote-session keys to ToDesk. No key codes, character
// data, clipboard, or destination identifiers are read or stored.
#include <fcitx/addonfactory.h>
#include <fcitx/addonmanager.h>
#include <fcitx/instance.h>
#include <fcitx/inputcontext.h>
#include <fcitx-utils/standardpath.h>
#include <fcitx-module/xcb/xcb_public.h>
#include <cstdlib>
#include <cstring>
#include <map>
#include <memory>

namespace {
using namespace fcitx;

template <class T> auto owned(T *reply) {
    return std::unique_ptr<T, decltype(&std::free)>(reply, &std::free);
}

bool remoteFocus(xcb_connection_t *conn) {
    if (!conn || xcb_connection_has_error(conn)) return false;
    auto focus = owned(xcb_get_input_focus_reply(conn, xcb_get_input_focus(conn), nullptr));
    if (!focus) return false;
    auto win = focus->focus;
    constexpr char app[] = "ToDesk\0ToDesk";
    constexpr char prefix[] = "Windows-";
    // GTK may focus a child window. Stop at the first WM_CLASS.
    for (int depth = 0; depth < 5 && win > XCB_INPUT_FOCUS_POINTER_ROOT; ++depth) {
        auto request = xcb_get_property(conn, 0, win, XCB_ATOM_WM_CLASS, XCB_ATOM_STRING, 0, 4);
        auto cls = owned(xcb_get_property_reply(conn, request, nullptr));
        if (!cls) return false;
        if (cls->type != XCB_ATOM_NONE) {
            if (cls->format != 8 || cls->bytes_after ||
                xcb_get_property_value_length(cls.get()) != int(sizeof(app)) ||
                std::memcmp(xcb_get_property_value(cls.get()), app, sizeof(app))) return false;
            // Request just the fixed prefix, never the machine name.
            auto query = xcb_get_property(conn, 0, win, XCB_ATOM_WM_NAME, XCB_ATOM_STRING, 0, 2);
            auto name = owned(xcb_get_property_reply(conn, query, nullptr));
            return name && name->format == 8 &&
                   xcb_get_property_value_length(name.get()) == int(sizeof(prefix)-1) &&
                   !std::memcmp(xcb_get_property_value(name.get()), prefix, sizeof(prefix)-1);
        }
        auto tree = owned(xcb_query_tree_reply(conn, xcb_query_tree(conn, win), nullptr));
        if (!tree || tree->parent == tree->root) break;
        win = tree->parent;
    }
    return false;
}

class ToDeskDirect final : public AddonInstance {
    std::map<FocusGroup *, xcb_connection_t *> connections_;
    std::unique_ptr<HandlerTableEntry<XCBConnectionCreated>> opened_;
    std::unique_ptr<HandlerTableEntry<XCBConnectionClosed>> closed_;
    std::unique_ptr<HandlerTableEntry<EventHandler>> keys_;
    bool enabled_ = true;
public:
    void reloadConfig() override {
        enabled_ = !StandardPath::global().locate(StandardPath::Type::PkgData,
                                                  "addon/todesk-direct.conf").empty();
    }
    explicit ToDeskDirect(AddonManager *manager) {
        auto *xcb = manager->addon("xcb");
        if (!xcb) return;
        opened_ = xcb->call<IXCBModule::addConnectionCreatedCallback>(
            [this](const std::string &, xcb_connection_t *c, int, FocusGroup *g) {
                if (c && g) connections_[g] = c;
            });
        closed_ = xcb->call<IXCBModule::addConnectionClosedCallback>(
            [this](const std::string &, xcb_connection_t *c) {
                for (auto it = connections_.begin(); it != connections_.end();) {
                    if (it->second == c) it = connections_.erase(it);
                    else ++it;
                }
            });
        keys_ = manager->instance()->watchEvent(
            EventType::InputContextKeyEvent, EventWatcherPhase::PreInputMethod,
            [this](Event &ev) {
                if (!enabled_ || ev.accepted()) return;
                auto &key = static_cast<KeyEvent &>(ev);
                auto *ic = key.inputContext();
                if (!ic || ic->program() != "ToDesk" || !ic->hasFocus() ||
                    std::strcmp(ic->frontend(), "dbus") != 0 ||
                    ic->capabilityFlags().testAny(CapabilityFlag::PasswordOrSensitive)) return;
                auto it = connections_.find(ic->focusGroup());
                if (it != connections_.end() && remoteFocus(it->second)) {
                    // Stop local IM handling without accepting the event.
                    // The original GTK event continues to the remote client.
                    key.filter();
                }
            });
    }
};
class Factory final : public AddonFactory {
public:
    AddonInstance *create(AddonManager *m) override { return new ToDeskDirect(m); }
};
}
FCITX_ADDON_FACTORY(Factory)
