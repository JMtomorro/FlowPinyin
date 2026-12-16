# FlowPinyin · 畅拼

[中文](README.md) · [Download](https://github.com/JMtomorro/FlowPinyin/raw/refs/heads/main/dist/flowpinyin.pyz) · [Changelog](CHANGELOG.md) · [Report a problem](https://github.com/JMtomorro/FlowPinyin/issues/new/choose)

![The first candidate stays selected when the pointer crosses the panel](docs/candidates.png)

FlowPinyin brings familiar Microsoft Pinyin shortcuts to Ubuntu using [Fcitx 5](https://github.com/fcitx/fcitx5) and its [Pinyin engine](https://github.com/fcitx/fcitx5-chinese-addons). It includes a light theme, a settings preset, four local C++ modules and a reversible installer.

**Target**  Ubuntu 24.04 LTS with GNOME and Wayland. Tested on Ubuntu 24.04.4 x86-64 with Fcitx 5.1.7 and Pinyin 5.1.3. The installer currently displays messages in Chinese.

## Quick install

Paste this block into a GNOME Wayland terminal on Ubuntu 24.04. It uses a temporary directory and checks the download before installation.

```bash
(
  set -e
  cd "$(mktemp -d)"
  base=https://raw.githubusercontent.com/JMtomorro/FlowPinyin/main/dist
  wget -q --show-progress "$base/flowpinyin.pyz" "$base/SHA256SUMS"
  sha256sum -c SHA256SUMS
  /usr/bin/python3 -I flowpinyin.pyz
)
```

### Manual download

Download [flowpinyin.pyz](https://github.com/JMtomorro/FlowPinyin/raw/refs/heads/main/dist/flowpinyin.pyz) and [SHA256SUMS](https://github.com/JMtomorro/FlowPinyin/raw/refs/heads/main/dist/SHA256SUMS) into the same empty folder. Keep the filenames and open a terminal there in your graphical session.

```bash
sha256sum -c SHA256SUMS && /usr/bin/python3 -I flowpinyin.pyz
```

To preview the plan, run `/usr/bin/python3 -I flowpinyin.pyz --dry-run` first. From a [source archive](https://github.com/JMtomorro/FlowPinyin/archive/refs/heads/main.zip), extract the files and run `bash install.sh` from the project root.

Run as your regular desktop user. The installer asks for sudo only if missing dependencies require APT. It refreshes package lists and installs the required packages with removals disabled. It keeps IBus. Save any text you are composing before installation. Fcitx may restart to load new modules. **Log out and sign back in** when installation finishes.

## Browser and WPS input after login

FlowPinyin uses the existing `im-launch` entry. After im-config starts Fcitx5, a [one-time check](config/session.py) verifies that the desktop bus, user, display and Fcitx5 process match. It fills in missing or empty IBus address files only when that same process owns the IBus compatibility service. It exits after login, captures no keystrokes and starts no new input method.

If a web text field still shows Latin letters after tapping Shift, run this read-only check in the download folder.

```bash
/usr/bin/python3 -I flowpinyin.pyz --check-session
```

If an address is missing or empty, run `/usr/bin/python3 -I flowpinyin.pyz --fix-session` and refocus the field. This repairs the current session only. The helper skips custom addresses, other sessions, symlinks and conflicting services. Test the actual field after checking the connection.

### WPS Presentation text boxes and Save As

Some custom font launchers use a private D-Bus session and lose the desktop input method. Setup checks WPS Presentation entries in the per-user application directory, usually `~/.local/share/applications/`. For launchers added later, run the targeted repair from the download folder.

```bash
/usr/bin/python3 -I flowpinyin.pyz --fix-wps
```

- Supported `dbus-run-session -- /usr/bin/wpp` entries and Python launchers get a wrapper that preserves the desktop input method address.
- Since version 1.3.2, setup also checks registered Python launchers already wrapped by 1.3.1. When a shared `profile()` copies the environment, isolates the home and configuration directories and removes the session bus address before returning the environment to WPS, setup inserts a small block preserving `FCITX_DBUS_ADDRESS`. This also covers callers that import the function directly. Detection uses static analysis and runs no launcher code.
- Setup skips scripts with their own address handling, unregistered scripts and ordinary WPS entries. It leaves presentations, fonts and system settings alone. Preview changes with `--dry-run` and restore a local backup with `--restore`.

Save your work and reopen a test presentation. Type `zhongwen` in a text box, select 中文 and repeat in the F12 file name field. Cancel with Esc. Try the same input on a web page without submitting the form.

## Typing in Windows through ToDesk

Version 1.3.3 includes a [key passthrough module](modules/todesk-direct.cpp) for sessions where digits reach Windows but letters bring up a local candidate list. Setup leaves ToDesk installation and remote access permissions alone.

1. Keep Pinyin active on Ubuntu. Click the Microsoft Pinyin indicator on the **remote Windows** taskbar to select Chinese (`中`).
2. Type `zhongwen` and press Space in a blank remote Notepad window. Windows should show the candidates and enter 中文. The remote input method controls Shift in this window.
3. Return to the ToDesk home screen or another Ubuntu app to use FlowPinyin as usual.

Tested with ToDesk Linux 5.2.4.0 on GTK3 and XWayland. The module checks the focused ToDesk window class and the `Windows-` title prefix. Native Wayland windows and custom titles without this prefix are outside its scope. The module logs no keystrokes, text or remote device names.

## Emoji and punctuation

In Chinese mode, type a complete shortcut and press `2` to insert an emoji. Space still chooses text. Repeated emoji selections keep the emoji below the first position. Tap either Shift key to output the letters instead.

| Input | Second candidate | Input | Second candidate |
| --- | --- | --- | --- |
| `xiaolian` | 😀 | `weixiao` | 😊 |
| `ok` | 👌 | `dianzan` | 👍 |
| `aixin` | ❤️ | `bixin` | 🫶 |
| `xiaoku` | 😂 | `xiexie` | 🙏 |

See [all 35 shortcuts](modules/emoji.h). Use Shift + 6 or type `slh` and press `2` for the Chinese ellipsis `……`.

## Local correction and initials

Version 1.3.3 includes the 0.4.1 correction module. It handles common keyboard errors and ranks homophones before commitment. Where available, it uses up to 16 Chinese characters before the cursor and 10 after it. It skips fields marked as sensitive or password fields. Choose another candidate when a suggestion is wrong.

Confirm a word using two to eight initials to teach a shortcut. For example, choose 拼音 with `py`. Typing 朋友 with `pengyou` will leave that shortcut intact. A local table named `flow-initials.tsv` stores codes, words and weights with mode 0600. It stays with the local Pinyin dictionary and history across updates and restores.

The module also tries to compose short phrases from 3 to 12 consonant initials. For example, `wxqcf` can yield 我想去吃饭. For full spellings of 8 to 36 letters, it can search for two typing errors at once, or up to three from 14 letters onward. Valid spellings and ambiguous inputs may keep their original ranking.

The installer builds the index from the system dictionary. On x86-64 CPUs with AVX2 and FMA, it fetches about 35 MB of [UER model data](https://huggingface.co/uer/chinese_roberta_L-4_H-256) from Hugging Face and checks pinned SHA-256 hashes before conversion. Input stays offline. Use `--no-model` to skip the download and keep any existing model. Basic correction and initials learning also work if the download fails. Run the installer again when online to retry.

## Optional public vocabulary

After installing FlowPinyin, run the following with a 1.3.0 or newer bundle to get more company names, brands, artists and public figures. You can also run it with an existing 1.2.1 profile. Normal installation leaves this feature off.

```bash
/usr/bin/python3 -I flowpinyin.pyz --words enable
```

The updater fetches three [Wanxiang tables](https://github.com/amzxyz/rime-wanxiang-data/tree/wanxiang/dicts) from public GitHub endpoints, about 52 MB of text initially. It filters names, deduplicates against the system dictionary and builds a separate libime dictionary locally. Try `yushukeji` for 宇树科技 or `shanyichun` for 单依纯. Short homophones may appear further down the list.

A user systemd timer checks on Sundays between 14:00 and 14:30 local time, catching up at login. It checks metadata first and normally downloads only changed tables. The server sees normal HTTP request metadata such as your IP address. The updater does not read personal dictionaries, history or keystrokes. Typing stays offline. Size, Git blob, entry count and compilation checks protect the last working copy if downloads fail. The updater requests a dictionary reload without restarting Fcitx.

Run `~/.local/bin/flowpinyin-words status` for details. Use `update` for a one-time check, `pause` to keep the current vocabulary offline, `enable` to resume, `disable` to stop updates and remove the active dictionary, or `rollback` to pause and recover a previous version when available. The bundle accepts the same actions via `--words`. The main installer's `--restore` is independent of this feature.

The default dictionary path is `~/.local/share/fcitx5/pinyin/dictionaries/flowpinyin-online.dict`. Metadata, filtered caches and the previous dictionary live under `~/.local/state/flowpinyin-words/`. Timer and service files use the prefix `~/.config/systemd/user/flowpinyin-words`. See [data credits](THIRD_PARTY_NOTICES.md#optional-public-pinyin-vocabulary).

## Try it

| Action | Result |
| --- | --- |
| Tap either Shift key or press Ctrl + Space | Toggle English and Pinyin. Shift acts on release. Ordinary input fields share the mode and start in English |
| Type `hello` in Pinyin mode, then tap either Shift key | Commit the raw spelling and switch to English |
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

The [installer](setup_pinyin.py) compiles all four modules locally. It backs up and replaces matching user settings, the theme, modules, `~/.xinputrc`, user environment and the per-user `im-launch.desktop`. The input order is US keyboard followed by Simplified Chinese Pinyin. It updates only `Gtk/IMModule` in GNOME XSettings, sets `QT_IM_MODULE=fcitx` and `XMODIFIERS=@im=fcitx`, and lets GTK use native Wayland input when available. It leaves system fonts, scaling and `/etc/environment` alone.

The bundle contains no personal dictionary, typing history, account details or compiled modules. Existing learning data stays on the machine. A new machine starts learning from its own selections.

```bash
/usr/bin/python3 -I flowpinyin.pyz --check
/usr/bin/python3 -I flowpinyin.pyz --restore "$HOME/.local/state/fcitx5-ubuntu-pinyin/BACKUP_FOLDER"
```

Use the actual backup path printed during installation. Repeating an unchanged install creates no extra backup. Restore stops on later edits and leaves packages and learning data in place. Sign out and back in after restoring.

The check reports file differences, the current process and the environment inherited by the terminal. Test typing in each application separately. Use `--no-apt` only with dependencies already present. The experimental `--allow-untested` option relaxes the Ubuntu version check only.

## Credits

Created and maintained by [JMtomorro](https://github.com/JMtomorro). [Contributions and tests](CONTRIBUTING.md) are welcome. Original work is licensed under [GPL-3.0-or-later](LICENSE). The adapted im-config entry retains GPL-2.0-or-later. See [credits and license details](THIRD_PARTY_NOTICES.md).
