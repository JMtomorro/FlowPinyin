# FlowPinyin · 畅拼

**Ubuntu 上，轻按左 Shift 或右 Shift 切换中英文，鼠标路过也不会抢走选词高亮。**

[English](README.en.md) · [下载安装包](https://github.com/JMtomorro/FlowPinyin/raw/refs/heads/main/dist/flowpinyin.pyz) · [版本记录](CHANGELOG.md) · [反馈问题](https://github.com/JMtomorro/FlowPinyin/issues/new/choose)

![输入 ganghao 时，第一项「刚好」保持橙色高亮，右侧是翻页按钮](docs/candidates.png)

畅拼是一套基于 [Fcitx 5](https://github.com/fcitx/fcitx5) 和[自带拼音引擎](https://github.com/fcitx/fcitx5-chinese-addons)的输入方案。它把从 Windows 微软拼音迁移到 Ubuntu 时常用的按键、候选框和本地学习配置放在一起，配有三个本地 C++ 模块和可回退的安装器。

目标环境为 **Ubuntu 24.04 LTS · GNOME · Wayland**。1.3.1 在 Ubuntu 24.04.4、Fcitx 5.1.7、拼音 5.1.3、x86-64 环境中验证。安装器的提示为中文。

## 先试这三件事

1. 刚登录时默认英文。轻按任一 Shift 键，输入 `nihao`，按空格确认「你好」。上屏后不会继续弹出预测词。
2. 中文状态下输入 `hello`，轻按任一 Shift 键。原样输入 `hello`，同时切回英文。按住 Shift 输入大写字母仍可使用。
3. 输入 `ganghao`。用 → 移动到第 7 项，再按一下到下一页第 1 项。按 ← 回到前一页末尾。没有候选框时，两键仍然移动文本光标。

## 一键安装

在 Ubuntu 24.04 GNOME Wayland 的终端里粘贴下面整段。安装器会下载到临时目录，校验通过后启动。新机器缺少依赖时需要输入一次系统管理员密码。安装完成后请保存工作并注销，再重新登录。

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

### 手动下载和安装

在 Ubuntu 图形桌面登录后，下载 [flowpinyin.pyz](https://github.com/JMtomorro/FlowPinyin/raw/refs/heads/main/dist/flowpinyin.pyz) 和 [SHA256SUMS](https://github.com/JMtomorro/FlowPinyin/raw/refs/heads/main/dist/SHA256SUMS)，放到同一个空文件夹，打开该目录的终端。保留两个文件的原名。

```bash
sha256sum -c SHA256SUMS && /usr/bin/python3 -I flowpinyin.pyz
```

安装前想看会改动哪些文件，可以先运行 `/usr/bin/python3 -I flowpinyin.pyz --dry-run`。单文件包无需解压。也可以下载 [源码 ZIP](https://github.com/JMtomorro/FlowPinyin/archive/refs/heads/main.zip)，解压后在项目目录执行 `bash install.sh`。

- 请用普通用户运行。只有缺少依赖时才调用 sudo，让 APT 更新索引、安装输入法、字体及编译依赖。安装器禁止 APT 移除软件包，不执行全系统升级，保留 IBus。
- 安装前保存未确认的输入。需要更换模块或输入法列表时，安装器会保存数据并重启正在运行的 Fcitx5。普通设置变更会重新加载配置。
- 安装完保存工作，**注销并重新登录一次**，让应用继承新环境。无需重启电脑。

## WPS 演示另存为时输入中文

从 1.3.1 起，正常安装和升级会检查当前用户应用目录（默认 `~/.local/share/applications/`）中的 WPS 演示入口。部分定制启动器为单独加载字体，用 `dbus-run-session` 另开会话，导致 Qt 输入法插件找不到桌面上的 Fcitx5。畅拼会为识别到的入口加一层启动脚本，在会话切换前为插件保留桌面连接地址。

已经装过畅拼，或在安装之后才添加定制入口，可以在新版安装包所在目录运行下面的命令。它只处理匹配的入口，无需重新安装输入法、下载词库或重启电脑。

```bash
/usr/bin/python3 -I flowpinyin.pyz --fix-wps
```

保存工作并关闭通过旧入口启动的相关窗口，重新从该入口打开演示文稿。按 F12，点击文件名，轻按 Shift 切到中文，再输入 `ceshi` 并选中「测试」。

- 支持直接运行 `dbus-run-session -- /usr/bin/wpp` 的用户级桌面入口，以及程序路径或图标带有 WPS 标识、调用用户数据目录下 Python 启动器的入口。安装器只静态检查能识别的调用形式，跳过已自行设置 `FCITX_DBUS_ADDRESS` 的脚本。
- 不改普通 WPS 入口、系统文件、原启动脚本、字体、PPT 和全局环境变量。不会安装 WPS。直接从终端运行旧脚本、未注册的快捷方式或其他自定义启动方式不经过此修复。
- 修改前自动备份。用 `--dry-run` 预览完整安装计划，按下文的 `--restore` 方法还原。只修复 WPS 时，备份只涉及改动的入口和专用辅助文件。

## 表情快捷选词

中文模式下单独输入下列拼法，按 `2` 或点第二项输入表情。空格仍确认文字，轻按任一 Shift 键仍能原样输出字母。表情不会因为多次选择而升到首位。候选显示和颜色取决于字体及应用。

| 类型 | 拼法和第二候选 |
| --- | --- |
| 笑脸 | `xiaolian` 😀 · `weixiao` 😊 · `kaixin` 😄 · `haha` / `xiaoku` 😂 · `daxiao` 😆 |
| 心情 | `haixiu` 😳 · `tiaopi` 😛 · `wuyu` 😑 · `liulei` 😢 · `daku` 😭 · `shengqi` 😠 |
| 手势 | `ok` / `ouke` / `okshoushi` 👌 · `dianzan` / `zan` 👍 · `guzhang` 👏 · `jiayou` 💪 |
| 问候 | `woshou` 🤝 · `xiexie` 🙏 · `huishou` / `baibai` / `zaijian` 👋 |
| 爱心 | `aixin` / `hongxin` / `aini` ❤️ · `bixin` 🫶 · `qinqin` 😘 · `baobao` 🤗 |
| 庆祝 | `meigui` 🌹 · `qingzhu` 🎉 · `shengri` / `shengrikuaile` / `dangao` 🎂 |

中文省略号 `……` 可以用 Shift + 6 直接输入，也可以输入 `slh`、`shenglvehao` 或 `shengluehao` 后按 `2`。

## 纠错和简拼记忆

1.3.1 内含纠错模块 0.4.1。输入 `nihap` 时，可以优先显示「你好」。如果想保留原来的字母，轻按任一 Shift 键。只有未上屏的候选会改变。

- 连续输入 3 至 12 个辅音首字母时，畅拼尝试按常用词组合短句，例如 `wxqcf` 可以得到「我想去吃饭」。三字母重码较多，部分建议会先放在第二项。
- 全拼里混入多处错键时，畅拼会尝试一起修正邻键、重复、漏键和相邻字母颠倒。新增搜索处理 8 至 36 个字母，通常最多两处改动，14 个字母起最多三处。拼法本身合法时可能保留原词。
- 全拼确认一个长词后，在同一次运行中输入其首字母试试。例如先用全拼选中「自动化」，再输入 `zdh`。识别到对应的原生候选时，畅拼会优先显示它。
- 用 2 至 8 个音节的简拼确认喜欢的词，偏好会保存到本机。例如用 `py` 选「拼音」，全拼输入 `pengyou` 仍能打「朋友」。习惯改变时，用同一个简拼重新选词即可。
- 普通编辑框允许时，纠错模块临时使用光标左侧最多 16 个、右侧最多 10 个连续汉字。应用不提供上下文时可用线索更少。模型可能选错，按数字或方向键可以换回原候选。应用标记为密码或敏感的输入框跳过纠错和额外学习。

### 安装时的联网范围

安装器会用 Ubuntu 的系统拼音词典生成索引。支持 AVX2 和 FMA 的 x86-64 机器首次安装时会通过 HTTPS 从 [Hugging Face 上的 UER 模型仓库](https://huggingface.co/uer/chinese_roberta_L-4_H-256) 下载约 35 MB 的固定版本词表和权重，验证 SHA-256 后在本机转换。再次安装会复用校验通过的模型。输入过程离线运行。

可以用 `--no-model` 跳过模型下载，保留已经安装的模型。若下载失败或处理器不支持，拼写纠错、基础搭配排序和简拼学习仍可使用。下载失败时可联网后重跑安装器。

## 公共词典更新（可选）

想在中文输入中补充公司、品牌、艺人和公众人物的名字，可以在装好畅拼之后单独启用公共词典。**默认安装不会开启定时更新**。安装包和个人词库均不包含下载的词表。

在 1.3.0 或更新版本的安装包所在目录执行一次即可。已经装好 1.2.1 的用户也可以直接用新安装包运行此命令，无需重新配置输入法。

```bash
/usr/bin/python3 -I flowpinyin.pyz --words enable
```

首次从 GitHub 下载[万象词库](https://github.com/amzxyz/rime-wanxiang-data/tree/wanxiang/dicts)的艺人、名人和基础词表，原始文本合计约 52 MB。程序在本地按读音、词频和名称筛选，排除系统词典已有的相同词音组合，用 libime 编译独立扩展词典。可试试 `yushukeji`「宇树科技」、`huangrenxun`「黄仁勋」和 `shanyichun`「单依纯」。短词同音较多，可能要从其他候选中选择。

- 每周日当地时间 14:00 至 14:30，由用户级 systemd 定时器检查版本。关机时错过的任务会在之后登录时补跑。通常只请求清单和有变动的词表，更新器或系统词典改变时会重新筛选。
- 更新只访问 GitHub 的公开目录和固定词表。服务端能看到普通下载请求的 IP 等信息。更新器不读取个人词库或输入内容。打字和候选排序在本机完成，无需联网，不启用云拼音和上屏后预测。
- 检查文件大小、Git 对象标识、词条数量和编译结果后才替换词典。断网或数据校验失败时沿用上次成功的版本。正常情况下立即热加载，若 Fcitx5 未运行则下次启动时生效。

| 启用后可用的命令 | 作用 |
| --- | --- |
| `~/.local/bin/flowpinyin-words status` | 查看条数、最近构建时间和定时器状态 |
| `~/.local/bin/flowpinyin-words update` | 立即检查并更新一次，不改变定时开关 |
| `~/.local/bin/flowpinyin-words pause` | 暂停定时联网，保留当前扩展词典 |
| `~/.local/bin/flowpinyin-words enable` | 恢复定时更新 |
| `~/.local/bin/flowpinyin-words disable` | 停止定时更新并从 Fcitx5 移除本扩展词典 |
| `~/.local/bin/flowpinyin-words rollback` | 暂停联网，恢复上一份扩展词典（若有） |

上述操作也可以使用安装包的 `--words` 参数。默认位置为 `~/.local/share/fcitx5/pinyin/dictionaries/flowpinyin-online.dict`。缓存、来源与上一版保存在 `~/.local/state/flowpinyin-words/`，用户服务位于 `~/.config/systemd/user/flowpinyin-words.{service,timer}`。主安装器的 `--restore` 独立于公共词典，若要同时撤销此功能，请另行执行 `disable`。[来源及许可说明](THIRD_PARTY_NOTICES.md#optional-public-pinyin-vocabulary)

## 操作习惯

| 操作 | 效果 |
| --- | --- |
| 单独轻按左 Shift 或右 Shift，或按 Ctrl + Space | 切换中英文，单独轻按 Shift 在松手时触发，组合键不会触发切换。普通输入框全局共享模式 |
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

- [安装器](setup_pinyin.py)先在本机编译 [latin-direct](modules/latin-direct.cpp)、[click-select](modules/click-select.cpp) 和 [flow-correct](modules/flow-correct.cpp)，再备份和写入当前用户的配置、主题、模块、`~/.xinputrc`、用户环境及同名 `im-launch.desktop` 启动项。输入法顺序为美式键盘、拼音。安装会替换同名配置文件，包括其中自行修改的设置。
- GNOME XSettings 中只更新 `Gtk/IMModule`，保留其他键。Qt 使用 `QT_IM_MODULE=fcitx`，XIM 使用 `XMODIFIERS=@im=fcitx`。原生 GTK 3/4 优先使用 Wayland 协议，安装器不会全局写入 `GTK_IM_MODULE` 或修改 `/etc/environment`。
- 不调整系统字体、桌面缩放和鼠标速度。安装包不含预编译模块、个人词库、输入历史或登录信息。安装和恢复都会保留本机词库，换机后从新环境的选词重新学习。
- 本机个人数据包括 `user.dict`、`user.history` 和 `flow-initials.tsv`。新简拼表只保存简拼、汉字词和权重，权限为 0600。不上传输入内容，也不会同步任何个人学习记录。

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
