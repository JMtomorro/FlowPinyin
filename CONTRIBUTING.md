# 参与畅拼 · Contributing

欢迎用中文或英文反馈。一个能复现的小例子往往最有用。例如「Firefox 的地址栏中，输入 ganghao，按六次 →，第七次 → 后仍停在第一页」。请记录版本、应用安装方式和显示协议。使用示例文字，裁掉聊天内容、用户名和本机路径。

Reports in English or Chinese are welcome. Please describe the keystrokes, expected result, observed result, app packaging and display backend. Avoid attaching personal dictionaries, typing history, full diagnostics or screenshots of private conversations.

## 从源码构建 · Build and verify

在 Ubuntu 24.04 GNOME 桌面使用系统 Python 3。下列操作在项目根目录执行。源码和单文件安装器使用同一个入口。

```bash
bash install.sh --dry-run
python3 -B make_bundle.py
(cd dist && sha256sum -c SHA256SUMS)
python3 -I -B tests/check_bundle.py
bash tests/smoke.sh
```

The dry run lists missing packages. Build and test on Ubuntu 24.04 with the packages listed by [the installer](setup_pinyin.py), the GNOME XSettings schema, `dbus-run-session` and `gdbus`. The smoke test uses `--no-model` and never invokes sudo or APT. To check the optional model, run a normal install in a disposable desktop profile and verify `--check` reports a valid model. Rebuild the archive after changing its inputs. Use the Ubuntu 24.04 system Python and zlib for byte comparisons.

- `make_bundle.py` 只打包明确列出的源码、配置、主题和许可文件。修改其中的内容后，请同时更新 `dist/` 下的安装包和校验文件。
- `tests/check_bundle.py` 比对安装包、源码、许可和校验值，并检查仓库内的文档链接。
- `tests/smoke.sh` 创建临时 HOME 和独立 D-Bus，使用独立的 GSettings 存储。它会编译模块，检查安装、重复安装、符号链接保护、设置差异、回退冲突、环境和个人词库保留。测试结束时删除临时目录。
- `tests/wps.py` 用模拟桌面入口与独立的 D-Bus 验证 WPS 检测、参数传递、环境隔离、可重复安装、回退和冲突保护。实测 WPS 时请使用独立显示和临时文稿，不要提交真实的启动器或文档。
- 安装了 `xvfb` 和 `xauth` 时，隔离脚本会运行 [ToDesk 测试](tests/todesk.py)。测试用虚拟窗口检查按键直通、子窗口焦点、相似标题和切回本地后的中文输入，无需安装 ToDesk 或连接远端。缺少依赖时会标明跳过。
- `tests/words.py` 使用模拟的上游响应和真实的 libime 转换工具，检查词条过滤、断网保护、增量下载、回退和个人数据隔离。测试不会向 GitHub 发起请求。
- `tests/keyboard.py` 由隔离脚本启动，在测试用 Fcitx 进程里验证中英文切换、大写直通、标点、跨页、公共词典热加载、全局状态和密码框。不要单独在日常桌面运行这个文件。

## 桌面验证 · Desktop checks

自动化测试无法代替真实桌面应用。发布前建议使用空白文档和无个人数据的测试账户，记录测试过的版本和未覆盖的情况。

| 操作 | 预期 |
| --- | --- |
| 登录后切换两个普通编辑框 | 初始英文，用任一 Shift 键切为中文后另一个框也使用中文 |
| 输入 nihao，按空格，再按分号 | 上屏「你好；」，没有下一个预测框 |
| 输入 hello，分别测试轻按左 Shift 和右 Shift | 两次都原样提交，随后使用英文 |
| 中文下分别按住左 Shift 和右 Shift 搭配 A 或 6 | 输出大写字母 A 或省略号「……」，保持中文模式 |
| 输入 ganghao，鼠标移到第二项 | X11/XWayland ClassicUI 保留键盘高亮，单击第二项立即选择 |
| 第七项按 → 再按 ← | 跨页再原路返回，退出拼音后恢复编辑器方向键 |
| 本地保持「拼」，远端微软拼音选「中」，在 ToDesk 远端记事本输入 zhongwen 加空格 | 远端输入「中文」，切回本地后仍可用畅拼 |
| 换用 GTK、Qt 或 Electron 输入框 | 分别检查预编辑光标、候选位置、组合键和焦点切换 |

For manual validation, try GNOME Wayland and XWayland clients separately. Record which candidate panel is active. The hover fix only applies to Fcitx's own X11/XWayland ClassicUI window. A passing headless test cannot guarantee behavior in every desktop app.

## 提交更改 · Pull requests

每次提交尽量解决一个明确问题，说明用户能看到的变化和测试方法。只提交项目文件，保留上游许可和改动记录。请勿上传实际的用户配置目录、备份、个人词库、密钥或预编译模块。个人简拼表、生成的词典索引和模型文件也不得进入仓库或安装包。

Keep each change focused and document its tests. Please include only material you have the right to contribute under the applicable [project licenses](THIRD_PARTY_NOTICES.md).
