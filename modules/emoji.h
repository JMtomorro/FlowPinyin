// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <string_view>

namespace flow {
// Exact spellings only. Avoid short, ambiguous initials and partial matches
// inside sentences. These are Unicode strings, not a separate emoji font.
inline std::string_view emojiFor(std::string_view key) {
    struct Entry { std::string_view key, symbol; };
    static constexpr Entry entries[] = {
        {"xiaolian", "😀"}, {"weixiao", "😊"}, {"kaixin", "😄"},
        {"haha", "😂"}, {"xiaoku", "😂"}, {"daxiao", "😆"},
        {"haixiu", "😳"}, {"tiaopi", "😛"}, {"wuyu", "😑"},
        {"liulei", "😢"}, {"daku", "😭"}, {"shengqi", "😠"},
        {"ok", "👌"}, {"ouke", "👌"}, {"okshoushi", "👌"},
        {"dianzan", "👍"}, {"zan", "👍"}, {"guzhang", "👏"},
        {"jiayou", "💪"}, {"woshou", "🤝"}, {"xiexie", "🙏"},
        {"huishou", "👋"}, {"baibai", "👋"}, {"zaijian", "👋"},
        {"aixin", "❤️"}, {"hongxin", "❤️"}, {"aini", "❤️"},
        {"bixin", "🫶"}, {"qinqin", "😘"}, {"baobao", "🤗"},
        {"meigui", "🌹"}, {"qingzhu", "🎉"}, {"shengri", "🎂"},
        {"shengrikuaile", "🎂"}, {"dangao", "🎂"}
    };
    for (auto &entry : entries) if (key == entry.key) return entry.symbol;
    return {};
}
}
