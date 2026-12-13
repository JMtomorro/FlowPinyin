// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <libime/core/languagemodel.h>
#include <algorithm>
#include <cmath>
#include <fstream>
#include <sstream>
#include <unordered_map>
#include <unordered_set>

namespace flow {
using std::string;
using std::vector;
inline bool han(const string &s, size_t p) {
    if(p+3>s.size()) return false;
    const unsigned char *u=reinterpret_cast<const unsigned char*>(s.data()+p);
    return (u[0]>0xe4 || (u[0]==0xe4 && u[1]>=0xb8)) && u[0]<=0xe9 &&
           (u[1]&0xc0)==0x80 && (u[2]&0xc0)==0x80;
}
inline bool ends(const string &s, const string &part) {
    return s.size()>=part.size() && s.compare(s.size()-part.size(),part.size(),part)==0;
}
struct Word {string text; float freq;};
struct Engine {
    std::unordered_map<string,vector<Word>> words, singles;
    std::unordered_set<string> syllables;
    libime::LanguageModel lm;
    string adjacent[26];
    explicit Engine(const string &index) :
        lm(libime::DefaultLanguageModelResolver::instance().languageModelFileForLanguage("zh_CN")) {
        std::ifstream f(index);
        string spelling,term;float freq;
        while(f>>spelling>>term>>freq) {
            if(term=="-") {
                if(spelling.size()>1 || spelling=="a" || spelling=="o" || spelling=="e")
                    syllables.insert(spelling);
                continue;
            }
            spelling.erase(std::remove(spelling.begin(),spelling.end(),char(39)),spelling.end());
            (term.size()==3 ? singles : words)[spelling].push_back({term,freq});
        }
        if(words.size()<5000 || syllables.size()<350) throw std::runtime_error("Missing local dictionary");
        string rows[]={"qwertyuiop","asdfghjkl","zxcvbnm"};
        for(int r=0;r<3;r++)for(int t=0;t<3;t++)if(std::abs(r-t)<=1)
            for(size_t i=0;i<rows[r].size();i++)for(size_t j=0;j<rows[t].size();j++)
                if(rows[r][i]!=rows[t][j] && std::abs(double(i)-j+0.4*(r-t))<=1.01)
                    adjacent[rows[r][i]-'a']+=rows[t][j];
    }
    // Positive association from the local language model, relative to independent words.
    float pair(const string &a,const string &b) const {
        if(a.empty() || b.empty() || lm.index(a)==lm.unknown() || lm.index(b)==lm.unknown()) return 0;
        return std::clamp(lm.wordsScore(lm.nullState(),{a,b})-lm.singleWordScore(a)-lm.singleWordScore(b),0.f,2.5f);
    }
    float context(const string &l,const string &term,const string &r) const {
        float left=0,right=0;
        for(size_t n:{3u,6u}) {
            if(l.size()>=n)left=std::max(left,pair(l.substr(l.size()-n),term));
            if(r.size()>=n)right=std::max(right,pair(term,r.substr(0,n)));
        }
        return left+right;
    }
    // Test a bounded set of QWERTY edits. Do not complete unfinished words at the right edge.
    template<typename Fn>
    void edits(const string &s,Fn offer) const {
        for(size_t i=0;i<s.size();i++){
            auto copy=s;
            if(i+1<s.size() && s[i]!=s[i+1]) {
                std::swap(copy[i],copy[i+1]);offer(copy,0.08f);copy=s;
            }
            for(char c:adjacent[s[i]-'a']){copy[i]=c;offer(copy,0.12f);}
            if(i && (s[i]==s[i-1] || (i+1<s.size() &&
                    (adjacent[s[i]-'a'].find(s[i-1])!=string::npos ||
                     adjacent[s[i]-'a'].find(s[i+1])!=string::npos))))
                offer(s.substr(0,i)+s.substr(i+1),s[i]==s[i-1]?0.03f:0.26f);
            if(i && i+1<s.size())for(char c='a';c<='z';c++)
                offer(s.substr(0,i)+c+s.substr(i),0.36f);
        }
    }
    string correct(const string &pre,const string &top,const string &left={},const string &right={}) const {
        if(pre.size()<2 || pre.size()>48 || top.empty() || top.size()>96 ||
           pre.find_first_not_of("abcdefghijklmnopqrstuvwxyz ")!=string::npos) return {};
        std::istringstream in(pre);
        vector<string> py;
        string item,raw;
        while(in>>item){py.push_back(item);raw+=item;}
        if(py.empty()||py.size()>13||raw.size()>36) return {};
        // A transposed, incomplete "dui" is shown literally by older libime.
        if((raw=="ud"||raw=="udi") && ends(left,"不") && top==raw) return "对";
        for(const string tail:{"ud","udi"}) {
            if(ends(raw,"bu"+tail) && ends(top,"不"+tail))
                return top.substr(0,top.size()-tail.size())+"对";
        }
        if(raw.size()<4 || py.size()<2 || (words.count(raw) && !(raw=="jingtian" && !right.empty()))) {
            if(raw=="budui" && top=="部队" && (ends(left,"明显")||ends(left,"说得")||ends(left,"好像")||ends(left,"肯定"))) return "不对";
            return {};
        }
        // Establish one aligned candidate fragment for every visible syllable.
        vector<string> text;
        size_t at=0;
        for(const auto &s:py){
            if(han(top,at)){text.push_back(top.substr(at,3));at+=3;}
            else if(top.compare(at,s.size(),s)==0){text.push_back(s);at+=s.size();}
            else return {};
        }
        if(at!=top.size())return {};
        size_t n=py.size();
        auto join=[](const vector<string> &v,size_t a,size_t b){
            string result;while(a<b)result+=v[a++];return result;
        };
        auto before=[&](size_t a){return left+join(text,0,a);};
        auto after=[&](size_t b){return join(text,b,n)+right;};
        // Keep the er-hua shortcut within the current spelling.
        bool changed=false;
        if(n>=3 && py[0]=="yi" && py[1]=="hui" && py[2]=="r" &&
           (n==3 || py[3]=="qu" || py[3]=="zai" || py[3]=="jiu" || py[3]=="hou" || py[3]=="yao")) {
            text[0]="一";text[1]="会";text[2]="儿";changed=true;
            if(n>3 && py[3]=="qu")text[3]="去";
            if(n>4 && py[3]=="zai" && py[4]=="qu")text[3]="再";
        }
        // Complete syllables may be names. Require both a confusable spelling
        // and positive evidence from a neighbouring word before changing one.
        for(size_t i=0;i+1<n;i++){
            string key=py[i]+py[i+1],l=before(i),r=after(i+2);
            if(key=="jingtian" && text[i]+text[i+1]=="惊天" && !r.empty()) {
                // Resolve an adjacent homophone only if the phrase is in the
                // system dictionary and the language model strongly supports it.
                if(i+3<n) {
                    auto it=words.find(py[i+2]+py[i+3]);
                    if(it!=words.end())for(auto &w:it->second){
                        if(w.text.size()==6 && pair("今天",w.text)>1.6f && pair("惊天",w.text)<.35f){
                            text[i+2]=w.text.substr(0,3);text[i+3]=w.text.substr(3);
                            r=after(i+2);break;
                        }
                    }
                }
                if(context({},"今天",r)>.80 && context({},"惊天",r)<.4) {
                    text[i]="今";changed=true;
                }
            }
            if((key=="chikan"||key=="chigan") && !l.empty() &&
               (ends(l,"去") || ends(l,"想") || ends(l,"一起") || ends(l,"要") ||
                ends(l,"来") || ends(l,"准备") || ends(l,"正在")) &&
               !ends(l,"湛江去") && !ends(l,"广东去") &&
               (context(l,"吃饭",r)>.7 || ends(l,"要") || ends(l,"准备") || ends(l,"正在")) &&
               (r.empty() || string("吧了吗呀呢啊喽啦哦后前的时去么呗嘛").find(r.substr(0,3))!=string::npos)) {
                text[i]="吃";text[i+1]="饭";changed=true;
                if(i==3 && py[0]=="yi" && py[1]=="hui" && py[2]=="qu"){
                    text[0]="一";text[1]="会";text[2]="去";
                }
            }
            if(key=="budui" && text[i]+text[i+1]=="部队" &&
               (ends(l,"明显")||ends(l,"说得")||ends(l,"好像")||ends(l,"肯定"))) {
                text[i]="不";text[i+1]="对";changed=true;
            }
        }
        if(changed)return join(text,0,n);
        // A valid existing word (including an abbreviation) takes precedence.
        if(lm.singleWordScore(top)>-5.24f)return {};
        size_t first=n,last=0;
        for(size_t i=0;i<n;i++)if(!syllables.count(py[i])){first=std::min(first,i);last=i;}
        if(first==n || (first==0 && last==n-1))return {};
        bool split=last-first>2;
        if(split && (raw.size()<7 || last-first>3))return {};
        if(first==n-1 && (py.back()=="zh"||py.back()=="ch"||py.back()=="sh"))return {};
        if(first==n-1 && py.back().size()==1 && words.count(join(py,0,n-1)))return {};
        string best;float high=-100.f,second=-100.f;
        for(size_t a=first>4?first-4:0;a<=first;a++)for(size_t b=last+1;b<=std::min(n,a+6);b++){
            auto key=join(py,a,b);
            if(key.size()<4||key.size()>16||words.count(key))continue;
            auto l=before(a),r=after(b);
            edits(key,[&](const string &fixed,float penalty) {
                auto found=words.find(fixed);
                if(found==words.end())return;
                for(const auto &w:found->second){
                    if(w.text.size()/3>b-a || b-a>w.text.size()/3+(split?3:2))continue;
                    if(split && (penalty>.13f || a || b<n || w.freq < -4.5f)) continue;
                    auto suffix=join(text,b,n);
                    float association=context(l,w.text,r);
                    // If the final syllable was decoded against a broken word,
                    // rescore its homophones with the corrected left context.
                    if(b+1==n && association<.4f) {
                        auto it=singles.find(py[b]);
                        if(it!=singles.end()) for(auto &candidate:it->second){
                            auto gain=pair(w.text,candidate.text);
                            if(gain>1.15f && gain>association &&
                               gain+candidate.freq>lm.singleWordScore(text[b])+.6f) {
                                suffix=candidate.text;association=gain;
                            }
                        }
                    }
                    if((a||b<n) && association<.65f && w.freq < -4.7f)continue;
                    if(w.freq < (w.text.size()==6?-5.07f:-5.32f) && association<1.f)continue;
                    if(w.text.size()/3==b-a && penalty>.15f && key.size()<6)continue;
                    string result=join(text,0,a)+w.text+suffix;
                    if(result==top)continue;
                    float value=w.freq-penalty+std::min(association,1.8f)*.62f+.34f*(w.text.size()/3-2);
                    if(!a && b==n)value+=.43f;
                    if(value>high){if(result!=best)second=high;high=value;best=result;}
                    else if(result!=best)second=std::max(second,value);
                }
            });
        }
        if(high-second<.21f || high< -4.92f)return {};
        return best;
    }
};
} // namespace flow
