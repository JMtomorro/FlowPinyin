# 版本记录 · Changelog

## v1.3.3 · 2026-12-16

- 修复 ToDesk 远控 Windows 时能输入数字、选中本地候选词却无法在远端上屏的问题。匹配的远控窗口由 Windows 输入法处理按键，切回本地继续使用畅拼。
- 一键安装包包含新模块的源码，沿用本机编译、备份和回退流程。新增虚拟窗口测试，检查焦点切换、子窗口和同名窗口的处理。

The installer now builds a ToDesk key passthrough module for supported
Windows sessions on XWayland. Xvfb tests check that only matching remote
windows receive the original keystrokes and local Pinyin still works.

## v1.3.2 · 2026-12-15

- GNOME Wayland 登录后检查当前会话，确认 IBus 兼容服务由同一个 Fcitx5 进程提供时，补全缺失或为空的地址文件。新增只读检查 `--check-session` 和当次修复 `--fix-session`。
- WPS 演示修复覆盖正文和「另存为」。对结构匹配的已登记 Python 启动器，备份并修复共享的 `profile()`，兼容通过其他脚本直接调用的情形。
- 新增隔离测试，验证 GNOME IBus 和旧版 Qt 两条通道都能提交中文，并检查重复执行、冲突保护和回退。

Adds a one-time GNOME login check and repairs supported shared WPS launchers.
The isolated tests commit Chinese text through both the IBus and Qt interfaces.

## v1.3.1 · 2026-12-15

- 安装和升级时自动修复受支持的 WPS 演示独立会话入口，解决「另存为」文件名只能输入英文的问题。普通 WPS 入口保持不变。
- 新增 `--fix-wps`，支持只修复 WPS、自动备份、重复执行和冲突检测。无需重新配置输入法。
- 本次发布同时包含下方 1.3.0 的可选公共词典功能。定时下载需单独启用，输入过程保持离线。

Setup now keeps Fcitx5 reachable from supported WPS Presentation launchers
that start a private D-Bus session. Use `--fix-wps` for a targeted repair.
This release also includes the optional public vocabulary updates described below.

## v1.3.0 · 2026-12-14

- 新增可选的公共词典更新，筛选公司、品牌、艺人和公众人物词条。使用新版安装包的 `--words enable` 独立启用。
- 每周检查公开词表，更新成功后热加载。支持暂停、停用和回退，下载失败时沿用本地词典。
- 输入、纠错和个人词频学习保持离线。安装包不含下载数据及个人词库。

Adds opt-in weekly updates for a local names dictionary. The updater can run
independently of setup. Typing, correction and personal learning stay offline.

## v1.2.1 · 2026-12-13

- 单独轻按左 Shift 或右 Shift，松手时切换中英文。保留 Ctrl + Space 备用切换。
- 有未确认的拼音时，轻按任一 Shift 键即可原样输出字母并切回英文。使用 Shift 组合键时保持当前输入模式。
- 更新一键安装包，新增左右 Shift 连续切换、组合键、升级和回退测试。

Either Shift key now toggles Pinyin on release. With a pending spelling,
either key commits the original letters and switches to English. Ctrl + Space
remains available.

## v1.2.0 · 2026-12-13

- 35 种拼法可以选用 25 个常用表情。输入 `xiaolian`、`ok` 或 `aixin`，按 `2` 选择 😀、👌 或 ❤️。首项留给文字，左 Shift 保留原始字母。
- 中文省略号支持 `slh` 后按 `2`，保留 Shift + 6。
- 畅拼本地模块 0.4.1 支持多词简拼组合和同一句内多处键盘纠错。个人词库、简拼偏好和模型文件留在本机。
- 安装器新增系统 Emoji 字体依赖，覆盖无模型安装、重复选表情、词库保护和回退测试。

Adds 35 shortcuts for 25 emoji, Chinese ellipsis selection, phrase initials and
multi-edit correction. Text keeps the first slot. The installer includes source
code and builds locally.

## v1.1.0 · 2026-12-13

- 增加畅拼纠错模块 0.3.1。处理部分错键、漏键和同音词，保留 Shift 英文直出及原候选。仅调整尚未提交的输入。
- 简拼选词独立学习。手动用 `py` 选中「拼音」后，全拼输入「朋友」不会直接覆盖该偏好。原生词库自动保存间隔改为 5 分钟。
- 安装器从系统词典创建索引，按处理器能力获取并校验可选中文模型。支持 `--no-model`。安装、更新和恢复都保留本机已有的词库和简拼偏好。
- 打包仅使用明确列出的源文件。新增纠错、简拼与恢复测试。

Adds FlowPinyin correction 0.3.1, separate initial-code preferences and optional
on-device sentence scoring. Builds the index from Ubuntu's system dictionary.
User selections and learning data stay on the local computer.

## v1.0.0 · 2026-12-12

首个公开版本面向 Ubuntu 24.04 LTS、GNOME、Wayland 和 Fcitx 5.1.7。

First release for Ubuntu 24.04 LTS, GNOME, Wayland and Fcitx 5.1.7.

- 轻按左 Shift 或 Ctrl + Space 切换，中文下输入英文后可按左 Shift 原样上屏。大写锁定下直接输入字母。
- 11 pt 浅色面板，横排七项。左右键逐词跨页，保留鼠标单击和滚轮翻页。X11/XWayland ClassicUI 下悬停不改变高亮。
- 保留本地学习，关闭云拼音、英文拼写插位和上屏后预测。安装包不包含个人词库。
- 单文件安装、依赖检查、按用户备份和恢复。支持安装前预览、文件差异检查和重复执行。
- 支持范围与实际验证步骤见[测试说明](CONTRIBUTING.md)。

Tap left Shift to switch modes or commit raw spelling. Navigate seven horizontal candidates across pages, click to select and scroll to change pages. Local learning stays enabled. The Python bundle builds two modules on the target machine and supports preview, backup and conflict-aware restore.
