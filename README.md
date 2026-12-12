# FlowPinyin · 畅拼

**Ubuntu 上，轻按左 Shift 切换中英文，鼠标路过也不会抢走选词高亮。**

[English](README.en.md) · [下载安装包](https://github.com/JMtomorro/FlowPinyin/raw/refs/heads/main/dist/flowpinyin.pyz) · [版本记录](CHANGELOG.md) · [反馈问题](https://github.com/JMtomorro/FlowPinyin/issues/new/choose)

![输入 ganghao 时，第一项「刚好」保持橙色高亮，右侧是翻页按钮](docs/candidates.png)

畅拼是一套基于 [Fcitx 5](https://github.com/fcitx/fcitx5) 和[自带拼音引擎](https://github.com/fcitx/fcitx5-chinese-addons)的输入方案。它把从 Windows 微软拼音迁移到 Ubuntu 时常用的按键、候选框和本地学习配置放在一起，配有两个小型 C++ 模块和可回退的安装器。

目标环境为 **Ubuntu 24.04 LTS · GNOME · Wayland**。首版在 Ubuntu 24.04.4、Fcitx 5.1.7、拼音 5.1.3、x86-64 环境中验证。安装器的提示为中文。

## 先试这三件事

1. 刚登录时默认英文。轻按左 Shift，输入 `nihao`，按空格确认「你好」。上屏后不会继续弹出预测词。
2. 中文状态下输入 `hello`，轻按左 Shift。原样输入 `hello`，同时切回英文。按住 Shift 输入大写字母仍可使用。
3. 输入 `ganghao`。用 → 移动到第 7 项，再按一下到下一页第 1 项。按 ← 回到前一页末尾。没有候选框时，两键仍然移动文本光标。

## 安装

在 Ubuntu 图形桌面登录后，下载 [flowpinyin.pyz](https://github.com/JMtomorro/FlowPinyin/raw/refs/heads/main/dist/flowpinyin.pyz) 和 [SHA256SUMS](https://github.com/JMtomorro/FlowPinyin/raw/refs/heads/main/dist/SHA256SUMS)，放到同一个空文件夹，打开该目录的终端。保留两个文件的原名。

```bash
sha256sum -c SHA256SUMS && /usr/bin/python3 -I flowpinyin.pyz
```

安装前想看会改动哪些文件，可以先运行 `/usr/bin/python3 -I flowpinyin.pyz --dry-run`。单文件包无需解压。也可以下载 [源码 ZIP](https://github.com/JMtomorro/FlowPinyin/archive/refs/heads/main.zip)，解压后在项目目录执行 `bash install.sh`。

- 请用普通用户运行。只有缺少依赖时才调用 sudo，让 APT 更新索引、安装输入法、字体及编译依赖。安装器禁止 APT 移除软件包，不执行全系统升级，保留 IBus。
- 安装前保存未确认的输入。需要更换模块或输入法列表时，安装器会保存数据并重启正在运行的 Fcitx5。普通设置变更会重新加载配置。
- 安装完保存工作，**注销并重新登录一次**，让应用继承新环境。无需重启电脑。

## 操作习惯

| 操作 | 效果 |
| --- | --- |
| 单独轻按左 Shift，或 Ctrl + Space | 切换中英文，单独的 Shift 在松手时触发。普通输入框全局共享模式 |
| Caps Lock 或 Shift + 字母 | 大写直通。密码框保留安全输入行为 |
| 中文下单按分号 | 直接输入「；」，不进入快捷短语 |
| ← / → | 逐词选中，跨页连续移动 |
| ↑ / ↓、滚轮或右侧按钮 | 按页翻动，两个按钮各为 48 × 56 |
| Ctrl + ← / → | 按音节移动还在编辑的拼音光标 |
| 空格、数字键、鼠标左键 | 确认选词。鼠标悬停时保留键盘选中的位置 |

使用简体全拼，每页横排 7 项。候选字体为 Noto Sans CJK SC 11 pt，菜单和托盘为 12 pt。保留本地词频学习，关闭上屏后预测、云拼音、加载动画和英文拼写插位。常用词的顺序由本机选词记录逐步调整。

### 鼠标正好停在第二项上时

| 原有悬停行为 | 开启畅拼的点击选词模块 |
| --- | --- |
| ![第二项钢号被悬停高亮](docs/hover-before.png) | ![第一项刚好保留高亮](docs/candidates.png) |

你仍可以单击「钢号」直接选中。图为独立测试环境中的真实候选框。悬停优化只作用于 Fcitx5 自己绘制的 X11/XWayland ClassicUI 窗口。部分 Wayland 原生界面或应用自绘面板会自行处理高亮、字体和位置。

### 第 7 项再按一次 →

![选中第一页第七项](docs/page-one.png)

![切到第二页第一项](docs/page-two.png)

示例使用测试词库，个人候选顺序会随学习记录变化。

## 改动范围和隐私

- [安装器](setup_pinyin.py)先在本机编译 [latin-direct](modules/latin-direct.cpp) 和 [click-select](modules/click-select.cpp)，再备份和写入当前用户的配置、主题、模块、`~/.xinputrc`、用户环境及同名 `im-launch.desktop` 启动项。输入法顺序为美式键盘、拼音。安装会替换同名配置文件，包括其中自行修改的设置。
- GNOME XSettings 中只更新 `Gtk/IMModule`，保留其他键。Qt 使用 `QT_IM_MODULE=fcitx`，XIM 使用 `XMODIFIERS=@im=fcitx`。原生 GTK 3/4 优先使用 Wayland 协议，安装器不会全局写入 `GTK_IM_MODULE` 或修改 `/etc/environment`。
- 不调整系统字体、桌面缩放和鼠标速度。安装包不含预编译模块、个人词库、输入历史或登录信息。安装和恢复都会保留本机词库，换机后从新环境的选词重新学习。

## 检查和恢复

```bash
/usr/bin/python3 -I flowpinyin.pyz --check
/usr/bin/python3 -I flowpinyin.pyz --restore "$HOME/.local/state/fcitx5-ubuntu-pinyin/备份目录名"
```

把第二行中的目录换成安装结束时打印的实际备份路径。备份目录沿用早期名称，以便识别已有备份。文件相同的重复安装不会多存一份。恢复时检测到后续修改会停止，请先另存这些改动。恢复会保留已安装的软件包，完成后请注销再登录。

`--check` 报告当前终端继承的环境、进程和文件差异。若只有一个应用无法输入中文，先彻底退出并重开该应用，再检查它使用的显示协议、沙箱和外部环境覆盖。检测结果不能代替在应用里实际打字。

`--no-apt` 适用于已备齐依赖的环境。`--allow-untested` 仅放宽 Ubuntu 版本检查，其他版本的包名和接口可能不同。

## 参与项目

由 [JMtomorro](https://github.com/JMtomorro) 发起并维护。欢迎带上匿名复现步骤提交反馈，尤其是不同应用中的输入表现。参见[贡献与测试说明](CONTRIBUTING.md)。

原创部分采用 [GPL-3.0-or-later](LICENSE)。`im-launch.desktop` 沿用 GPL-2.0-or-later。感谢 Fcitx、libime、im-config、Noto 和 Ubuntu Yaru 社区。完整来源、改动和开发协助说明见[第三方声明](THIRD_PARTY_NOTICES.md)。
