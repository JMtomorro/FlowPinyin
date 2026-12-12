# FlowPinyin · 畅拼

[中文](README.md) · [Download](https://github.com/JMtomorro/FlowPinyin/raw/refs/heads/main/dist/flowpinyin.pyz) · [Changelog](CHANGELOG.md) · [Report a problem](https://github.com/JMtomorro/FlowPinyin/issues/new/choose)

![The first candidate stays selected when the pointer crosses the panel](docs/candidates.png)

FlowPinyin brings familiar Microsoft Pinyin shortcuts to Ubuntu using [Fcitx 5](https://github.com/fcitx/fcitx5) and its [Pinyin engine](https://github.com/fcitx/fcitx5-chinese-addons). It includes a light theme, a settings preset, two small C++ modules and a reversible installer.

**Target**  Ubuntu 24.04 LTS with GNOME and Wayland. Tested on Ubuntu 24.04.4 x86-64 with Fcitx 5.1.7 and Pinyin 5.1.3. The installer currently displays messages in Chinese.

## Install

Download [flowpinyin.pyz](https://github.com/JMtomorro/FlowPinyin/raw/refs/heads/main/dist/flowpinyin.pyz) and [SHA256SUMS](https://github.com/JMtomorro/FlowPinyin/raw/refs/heads/main/dist/SHA256SUMS) into the same empty folder. Keep the filenames and open a terminal there in your graphical session.

```bash
sha256sum -c SHA256SUMS && /usr/bin/python3 -I flowpinyin.pyz
```

To preview the plan, run `/usr/bin/python3 -I flowpinyin.pyz --dry-run` first. From a [source archive](https://github.com/JMtomorro/FlowPinyin/archive/refs/heads/main.zip), extract the files and run `bash install.sh` from the project root.

Run as your regular desktop user. The installer asks for sudo only if missing dependencies require APT. It refreshes package lists and installs the required packages with removals disabled. It keeps IBus. Save any text you are composing before installation. Fcitx may restart to load new modules. **Log out and sign back in** when installation finishes.

## Try it

| Action | Result |
| --- | --- |
| Tap left Shift or press Ctrl + Space | Toggle English and Pinyin. Shift acts on release. Ordinary input fields share the mode and start in English |
| Type `hello` in Pinyin mode, then tap left Shift | Commit the raw spelling and switch to English |
| Caps Lock or Shift + letter | Type capitals directly. Password protection stays enabled |
| Press semicolon in Pinyin mode | Enter a Chinese semicolon in one keystroke |
| Left / Right | Move one candidate at a time and continue across page boundaries. Outside composition the editor receives both keys |
| Up / Down, wheel or 48 × 56 buttons | Page through candidates |
| Ctrl + Left / Right | Move the composition caret by syllable |
| Space, a number or a click | Commit the current or specified candidate |

The compact panel shows seven candidates horizontally in Noto Sans CJK SC at 11 pt. Menus and tray labels use 12 pt. Local learning stays on. Cloud Pinyin, post-commit prediction and English spelling suggestions in the Pinyin list are off.

### Pointer over the second item

| Default hover | Click selection |
| --- | --- |
| ![Hover moves the highlight](docs/hover-before.png) | ![Keyboard highlight stays in place](docs/candidates.png) |

The [click module](modules/click-select.cpp) affects Fcitx's own ClassicUI popup on X11/XWayland. Native Wayland or application-rendered panels may handle highlighting, fonts and position differently. These images use a clean test profile.

## Changes and recovery

The [installer](setup_pinyin.py) compiles both modules locally. It backs up and replaces matching user settings, the theme, modules, `~/.xinputrc`, user environment and the per-user `im-launch.desktop`. The input order is US keyboard followed by Simplified Chinese Pinyin. It updates only `Gtk/IMModule` in GNOME XSettings, sets `QT_IM_MODULE=fcitx` and `XMODIFIERS=@im=fcitx`, and lets GTK use native Wayland input when available. It leaves system fonts, scaling and `/etc/environment` alone.

The bundle contains no personal dictionary, typing history, account details or compiled modules. Existing learning data stays on the machine. A new machine starts learning from its own selections.

```bash
/usr/bin/python3 -I flowpinyin.pyz --check
/usr/bin/python3 -I flowpinyin.pyz --restore "$HOME/.local/state/fcitx5-ubuntu-pinyin/BACKUP_FOLDER"
```

Use the actual backup path printed during installation. Repeating an unchanged install creates no extra backup. Restore stops on later edits and leaves packages and learning data in place. Sign out and back in after restoring.

The check reports file differences, the current process and the environment inherited by the terminal. Test typing in each application separately. Use `--no-apt` only with dependencies already present. The experimental `--allow-untested` option relaxes the Ubuntu version check only.

## Credits

Created and maintained by [JMtomorro](https://github.com/JMtomorro). [Contributions and tests](CONTRIBUTING.md) are welcome. Original work is licensed under [GPL-3.0-or-later](LICENSE). The adapted im-config entry retains GPL-2.0-or-later. See [credits and license details](THIRD_PARTY_NOTICES.md).
