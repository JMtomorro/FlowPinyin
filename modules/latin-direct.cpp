// SPDX-License-Identifier: GPL-3.0-or-later
// Fcitx 5.1, user-only. Hand Latin capitals to the client, without toggling
// the active input method or touching the keyboard layout or Caps Lock LED.
#include <fcitx/addonfactory.h>
#include <fcitx/addonmanager.h>
#include <fcitx/inputcontext.h>
#include <fcitx/inputmethodengine.h>
#include <fcitx/inputpanel.h>
#include <fcitx/instance.h>
using namespace fcitx;

class LatinDirect final : public AddonInstance {
    std::unique_ptr<HandlerTableEntry<EventHandler>> handler_;
public:
    explicit LatinDirect(Instance *instance) {
        handler_ = instance->watchEvent(EventType::InputContextKeyEvent,
            EventWatcherPhase::PreInputMethod, [instance](Event &event) {
                auto &k = static_cast<KeyEvent &>(event);
                if (k.isRelease() || k.isVirtual() || k.accepted()) return;
                auto *ic = k.inputContext();
                if (ic->capabilityFlags().testAny(CapabilityFlag::PasswordOrSensitive)) return;
                const auto sym = k.origKey().sym();
                const auto mods = k.origKey().states();
                if (mods.testAny(KeyStates({KeyState::Ctrl, KeyState::Alt, KeyState::Super,
                                 KeyState::Super2, KeyState::Meta, KeyState::Hyper,
                                 KeyState::Mod3, KeyState::Mod5}))) return;
                const bool caps = mods.test(KeyState::CapsLock);
                const bool letter = (sym >= FcitxKey_A && sym <= FcitxKey_Z) ||
                                    (sym >= FcitxKey_a && sym <= FcitxKey_z);
                const bool upper = (sym >= FcitxKey_A && sym <= FcitxKey_Z);
                const bool latin = upper || (letter && mods.test(KeyState::Shift));
                if (!(latin || (caps && sym >= FcitxKey_exclam && sym <= FcitxKey_asciitilde))) return;
                if (instance->inputMethod(ic) != "pinyin") return;
                // Complete a pending spelling through the pinyin engine only.
                // No key is injected into the application or desktop.
                auto &panel = ic->inputPanel();
                if (!panel.clientPreedit().empty() || !panel.preedit().empty()) {
                    auto *engine = instance->inputMethodEngine(ic);
                    auto *entry = instance->inputMethodEntry(ic);
                    if (!engine || !entry) return;
                    KeyEvent finish(ic, Key(FcitxKey_Return));
                    engine->keyEvent(*entry, finish);
                    if (!panel.clientPreedit().empty() || !panel.preedit().empty()) return;
                }
                // Leave origKey unchanged for Fcitx's modifier-release detection.
                // Only hide the printable symbol from the composing engine. An
                // unaccepted event lets the toolkit handle the physical key.
                k.setKey(Key(FcitxKey_VoidSymbol));
                k.setForward(false);
            });
    }
};

class LatinDirectFactory final : public AddonFactory {
public:
    AddonInstance *create(AddonManager *manager) override {
        return new LatinDirect(manager->instance());
    }
};
FCITX_ADDON_FACTORY(LatinDirectFactory)
