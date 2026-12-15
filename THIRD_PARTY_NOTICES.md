# 来源与许可 · Credits and licenses

JMtomorro 发起并维护本项目，确定输入习惯、外观和测试目标。OpenAI Codex 协助编写代码、文档和测试。拼音引擎、输入法框架、桌面环境及字体属于各自的上游项目。

## Project files

Copyright © 2026 JMtomorro and contributors, where applicable.
Original code, documentation, tests, settings and artwork in this project are
available under the GNU General Public License, version 3 or any later version
(`GPL-3.0-or-later`). See [LICENSE](LICENSE). The exception below retains
its original license. The software is provided without warranty.

The Python ZIP application includes the source for its installer, the three
C++ modules, configuration templates, SVG artwork, this notice and both
license texts. Use `python3 -m zipfile -e flowpinyin.pyz unpacked`
to inspect them. Build and test scripts are included in the source repository.

## Bundled third-party file

[`config/im-launch.desktop`](config/im-launch.desktop) is adapted from the
Ubuntu package `im-config` 0.57-2, file `/etc/xdg/autostart/im-launch.desktop`.

- Copyright © 2010–2023 Osamu Aoki
- Copyright © 2012 Aron Xu
- [Upstream source](https://salsa.debian.org/input-method-team/im-config) · [copyright and license](https://sources.debian.org/src/im-config/0.57-2/debian/copyright)
- GNU General Public License, version 2 or any later version
  (`GPL-2.0-or-later`). See [GPL version 2](LICENSES/GPL-2.0-or-later.txt).
- Modified by JMtomorro on 2026-12-12. The Exec entry sets
  `IM_CONFIG_PHASE=1` and runs `im-launch true` so the per-user input
  selection can be applied when session variables already exist.

## System dependencies and design credits

- [Fcitx 5](https://github.com/fcitx/fcitx5/tree/5.1.7) provides the input framework, ClassicUI, settings format and module APIs.
- [Fcitx 5 Chinese Addons](https://github.com/fcitx/fcitx5-chinese-addons/tree/5.1.3) and [libime](https://github.com/fcitx/libime) provide Pinyin conversion, candidate ranking and learning. Local preferences use their configuration keys.
- [Noto CJK](https://github.com/notofonts/noto-cjk) provides the typeface through the system. The candidate screenshots show sample text entered in an isolated test profile.
- Ubuntu's [Yaru](https://github.com/ubuntu/yaru) inspired the light theme and orange selection. The SVG assets in this repository were drawn for this project.

System packages, shared libraries, fonts, upstream dictionaries and personal
language data are not shipped here. System packages retain their own licenses.
This independent community project is not affiliated with or endorsed by
Fcitx, Canonical, Microsoft or OpenAI.


## Optional local language model

The default installer on compatible CPUs fetches the vocabulary and Flax
weights of [UER Chinese RoBERTa, 4 layers, 256 hidden units](https://huggingface.co/uer/chinese_roberta_L-4_H-256/tree/68d674689f3c9d425e5436149c8acece077187f1)
from the UER project on Hugging Face. The model card credits UER and
CLUECorpusSmall. The installer checks the pinned SHA-256 values before
conversion. The weights, tokenizer data, converted model and generated
libime index are excluded from this repository and the ZIP application.
The project license applies to our conversion and inference code only.
Consult the upstream terms before redistributing model data.
Use `--no-model` to skip the model download. Typing never calls a remote
inference service.

## Optional public Pinyin vocabulary

The updater can fetch the `yiren`, `mingren` and `jichu` text dictionaries
from [Wanxiang data](https://github.com/amzxyz/rime-wanxiang-data/tree/wanxiang/dicts),
by amzxyz and contributors. Their [data license](https://github.com/amzxyz/rime-wanxiang-data/blob/wanxiang/LICENSE-SCOPE.md)
is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The local updater
selects names and company-related terms, normalizes Pinyin, removes duplicates
and assigns new libime weights. The package includes neither the downloaded
tables nor upstream programs. The local dictionary metadata retains credits and
Git blob identifiers. Include the attribution and changes when sharing the data.
