// SPDX-License-Identifier: GPL-3.0-or-later
// Rebuild only from Ubuntu's system dictionary. Never load the user's files.
#include <libime/core/languagemodel.h>
#include <iostream>
#include <algorithm>
#include <set>
#include <string>
int main() {
    auto file=libime::DefaultLanguageModelResolver::instance().languageModelFileForLanguage("zh_CN");
    if (!file) return 1;
    libime::LanguageModel lm(file);
    std::string word,py;
    std::set<std::string> syllables;
    float cost;
    while(std::cin>>word>>py>>cost) {
        if (py.find_first_not_of("abcdefghijklmnopqrstuvwxyz'")!=std::string::npos) continue;
        auto n=std::count(py.begin(),py.end(),char(39))+1;
        if(n==1) {
            syllables.insert(py);
            auto value=lm.singleWordScore(word);
            if(word.size()==3 && value>-4.6f)
                std::cout<<py<<' '<<word<<' '<<value<<'\n';
            continue;
        }
        if(n>5 || py.size()>24 || word.size()!=3*size_t(n)) continue;
        float score=lm.singleWordScore(word);
        if (score>=(n==2 ? -5.12f : -5.46f))
            std::cout<<py<<' '<<word<<' '<<score<<'\n';
    }
    for(auto &s:syllables)std::cout<<s<<" - 0\n";
    return syllables.size()<350;
}
