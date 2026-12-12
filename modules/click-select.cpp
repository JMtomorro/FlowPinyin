// SPDX-License-Identifier: GPL-3.0-or-later
// Fcitx5 ClassicUI on X11/XWayland. Do not change keyboard selection on hover.
// Changes only our own candidate popup's subscription to pointer motion.
// No motion, key, click or input text is read by this module.
#include <fcitx/addonfactory.h>
#include <fcitx/addonmanager.h>
#include <fcitx/instance.h>
#include <fcitx-utils/event.h>
#include <fcitx-module/xcb/xcb_public.h>
#include <cstdlib>
#include <cstring>
#include <map>
#include <memory>
#include <string>
using namespace fcitx;
namespace {
template<class T> auto own(T *p) {
    return std::unique_ptr<T, decltype(&std::free)>(p, &std::free);
}
bool clickOnly(xcb_connection_t *conn, int screen) {
    if (!conn || xcb_connection_has_error(conn)) return false;
    auto *setup = xcb_get_setup(conn);
    if (!setup || !setup->resource_id_base || screen < 0) return false;
    auto it = xcb_setup_roots_iterator(setup);
    for (int i=0; i<screen && it.rem; ++i) xcb_screen_next(&it);
    if (!it.rem) return false;
    auto tree = own(xcb_query_tree_reply(conn, xcb_query_tree(conn,it.data->root),nullptr));
    if (!tree) return false;
    const auto *wins = xcb_query_tree_children(tree.get());
    constexpr char input[]="Fcitx5 Input Window";
    for (int i=xcb_query_tree_children_length(tree.get())-1;i>=0;--i) {
        auto w=wins[i];
        // Discard other connections' XIDs before fetching any window property.
        if ((w & ~setup->resource_id_mask) != setup->resource_id_base) continue;
        auto req=xcb_get_property(conn,0,w,XCB_ATOM_WM_NAME,XCB_ATOM_STRING,0,8);
        auto name=own(xcb_get_property_reply(conn,req,nullptr));
        if (!name || name->format!=8 || name->bytes_after ||
            xcb_get_property_value_length(name.get())!=int(sizeof(input)-1) ||
            std::memcmp(xcb_get_property_value(name.get()),input,sizeof(input)-1)) continue;
        auto attr=own(xcb_get_window_attributes_reply(conn,xcb_get_window_attributes(conn,w),nullptr));
        if (!attr || !attr->override_redirect || !(attr->your_event_mask & XCB_EVENT_MASK_BUTTON_PRESS)) continue;
        const uint32_t mask=attr->your_event_mask & ~uint32_t(XCB_EVENT_MASK_POINTER_MOTION);
        if (mask==attr->your_event_mask) return true;
        auto change=xcb_change_window_attributes_checked(conn,w,XCB_CW_EVENT_MASK,&mask);
        return !own(xcb_request_check(conn,change));
    }
    return false;
}

struct Panel {
    std::unique_ptr<EventSourceTime> timer;
    std::unique_ptr<HandlerTableEntry<XCBSelectionNotifyCallback>> selection;
    int attempts=0;
    void schedule() {
        attempts=0;
        timer->setNextInterval(80000);
        timer->setOneShot();
    }
};
class ClickSelect final : public AddonInstance {
    std::map<std::string,Panel> panels_;
    std::unique_ptr<HandlerTableEntry<XCBConnectionCreated>> opened_;
    std::unique_ptr<HandlerTableEntry<XCBConnectionClosed>> closed_;
public:
    explicit ClickSelect(AddonManager *manager) {
        auto *x=manager->addon("xcb");
        if (!x) return;
        opened_=x->call<IXCBModule::addConnectionCreatedCallback>(
            [this,x,manager](const std::string &name,xcb_connection_t *conn,int screen,FocusGroup *) {
                auto &panel=panels_[name];
                // ClassicUI builds its window asynchronously. Bound retries to
                // startup and compositor changes. No polling during typing.
                panel.timer=manager->instance()->eventLoop().addTimeEvent(
                    CLOCK_MONOTONIC,now(CLOCK_MONOTONIC)+80000,10000,
                    [conn,screen,&panel](EventSourceTime *t,uint64_t) {
                        t->setEnabled(false);
                        if (!clickOnly(conn,screen) && ++panel.attempts<5) {
                            t->setNextInterval(250000*panel.attempts);
                            t->setOneShot();
                        }
                        return true;
                    });
                panel.timer->setOneShot();
                panel.selection=x->call<IXCBModule::addSelection>(
                    name,"_NET_WM_CM_S"+std::to_string(screen),
                    [&panel](xcb_atom_t){panel.schedule();});
            });
        closed_=x->call<IXCBModule::addConnectionClosedCallback>(
            [this](const std::string &name,xcb_connection_t *){panels_.erase(name);});
    }
};
class ClickSelectFactory final : public AddonFactory {
public:
    AddonInstance *create(AddonManager *manager) override {return new ClickSelect(manager);}
};
}
FCITX_ADDON_FACTORY(ClickSelectFactory)
