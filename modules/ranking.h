// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "semantic.h"
namespace flow {
// Context model over native complete candidates. No term- or spelling-specific
// cases. Per keystroke, compare one ambiguous span with at most one encoder pass.
struct Ranking {
    const Engine &e;
    const Semantic *model;
    struct Entry {int index; string word; float link,prior,score=0;};
    static bool chinese(const string &s) {
        for(size_t i=0;i<s.size();i+=3)if(!han(s,i))return false;
        return !s.empty();
    }
    // Bridge character boundaries with dictionary compounds that span an edit.
    // Standalone likelihood of a compound is more useful than a pair of rare characters.
    float bridge(const string &a,const string &b)const{
        float best=0;
        for(size_t i=3;i<=a.size() && i<=6;i+=3)for(size_t j=3;j<=b.size() && j<=6;j+=3){
            auto phrase=a.substr(a.size()-i)+b.substr(0,j);
            if(e.lm.index(phrase)==e.lm.unknown())continue;
            float freq=e.lm.singleWordScore(phrase);
            best=std::max(best,std::clamp((freq+5.8f)*1.4f+.35f*(float(i+j)/3-2),0.f,2.5f));
        }
        return best;
    }
    float links(const string &l,const string &s,const string &r)const{
        float a=e.context(l,s,{}),b=e.context({},s,r);
        return std::max(a,bridge(l,s))+std::max(b,bridge(s,r));
    }
    int best(const string &pre,const vector<string> &opts,string l,string r,string *rescue=nullptr)const {
        if(opts.size()<2 || pre.empty() || pre.size()>70 ||
           pre.find_first_not_of("abcdefghijklmnopqrstuvwxyz ")!=string::npos)return 0;
        const auto &top=opts[0];
        size_t n=top.size()/3;
        if(!chinese(top)||!n||n>12)return 0;
        std::istringstream split(pre);string unit;vector<string> py;
        while(split>>unit){
            if(!e.syllables.count(unit))return 0; // never disturb initials or pending spelling
            py.push_back(unit);
        }
        if(py.size()!=n)return 0;
        // Don't reinterpret a whole, out-of-vocabulary personal word when typed alone.
        bool external=!l.empty()||!r.empty();
        if(!external && n<3)return 0;
        if(n==2 && e.lm.index(top)==e.lm.unknown())return 0;
        // A sentence sometimes contains a rare, isolated symbol even though
        // the correct full-length phrase is absent from the native list.
        // Consider at most one internal full-spelling substitution. Skip
        // known phrases, partial syllables and stand-alone short names.
        if(rescue && n>=4 && model && e.lm.index(top)==e.lm.unknown()){
            size_t weak=n;
            float lowest=-4.6f;
            for(size_t j=1;j+1<n;j++){
                string ch=top.substr(j*3,3);
                float f=e.lm.singleWordScore(ch);
                auto hit=e.singles.find(py[j]);
                if(f>=lowest || !model->known(ch) || hit==e.singles.end() ||
                   e.lm.index(ch)==e.lm.unknown() || py[j].size()<2)continue;
                bool bound=false;
                for(size_t a=(j>=3?j-3:0);!bound && a<=j;a++){
                    string key;
                    for(size_t b=a;b<n && b<a+5;b++){
                        key+=py[b];
                        if(b<=a || b<j)continue;
                        auto match=e.words.find(key);
                        if(match!=e.words.end())for(auto &w:match->second)
                            if(!top.compare(a*3,(b+1-a)*3,w.text)){bound=true;break;}
                    }
                }
                if(bound)continue;
                weak=j;lowest=f;
            }
            if(weak<n){
                auto before=l+top.substr(0,weak*3),after=top.substr((weak+1)*3)+r;
                if(before.size()>48)before.erase(0,before.size()-48);
                if(after.size()>30)after.resize(30);
                vector<string> options{top.substr(weak*3,3)};
                for(const auto &item:e.singles.at(py[weak]))
                    if(item.text!=options[0] && model->known(item.text))options.push_back(item.text);
                if(options.size()>=2){
                    auto logits=model->score(before,after,options);
                    if(logits.empty())return 0;
                    float runner=logits[0];size_t winner=0;
                    for(size_t j=1;j<logits.size();j++){
                        if(logits[j]>logits[winner]){runner=logits[winner];winner=j;}
                        else runner=std::max(runner,logits[j]);
                    }
                    if(winner && logits[winner]-logits[0]>8.5f && logits[winner]-runner>1.6f &&
                       links(before,options[winner],after)>.85f){
                        auto text=top;text.replace(weak*3,3,options[winner]);
                        auto match=std::find(opts.begin(),opts.end(),text);
                        if(match!=opts.end())return int(match-opts.begin());
                        *rescue=text;
                    }
                    return 0;
                }
            }
        }
        size_t begin=0,end=n;
        if(n>2){
            // Pick the most competitive *local* alternative. Its common prefix
            // and suffix are language context even in clients without surrounding text.
            bool found=false;
            for(size_t k=1;k<opts.size();k++){
                const auto &s=opts[k];
                if(s.size()!=top.size()||s==top||!chinese(s))continue;
                size_t a=0,b=n;
                while(a<n && !s.compare(a*3,3,top,a*3,3))++a;
                while(b>a && !s.compare((b-1)*3,3,top,(b-1)*3,3))--b;
                if(b-a<=2 && (external||n-(b-a)>=2)){
                    begin=a;end=b;found=true;break;
                }
            }
            if(!found || (!external && e.lm.index(top)!=e.lm.unknown()))return 0;
        }
        l+=top.substr(0,3*begin);r=top.substr(3*end)+r;
        if(l.size()>48)l.erase(0,l.size()-48);
        if(r.size()>30)r.resize(30);
        if(l.empty() && r.empty())return 0;
        const auto len=(end-begin)*3;
        vector<Entry> items;vector<string> terms;
        for(size_t k=0;k<opts.size();k++){
            const auto &s=opts[k];
            if(s.size()!=top.size() || !chinese(s) ||
                s.compare(0,3*begin,top,0,3*begin)||s.compare(3*end,string::npos,top,3*end,string::npos))continue;
            auto w=s.substr(begin*3,len);
            if((model && !model->known(w)) || e.lm.index(w)==e.lm.unknown()){
                if(!k)return 0;
                continue;
            }
            if(std::find(terms.begin(),terms.end(),w)!=terms.end())continue;
            terms.push_back(w);
            items.push_back({int(k),w,links(l,w,r),e.lm.singleWordScore(w)});
        }
        if(items.size()<2)return 0;
        auto logits=model ? model->score(l,r,terms):vector<float>{};
        const bool semantic=logits.size()==items.size();
        float high=0,second=-100;
        int result=0;
        for(size_t i=1;i<items.size();i++){
            auto &it=items[i];
            float link=it.link-items[0].link;
            float prior=std::clamp(it.prior-items[0].prior,-2.5f,2.5f);
            float gain=semantic?(logits[i]-logits[0])/std::sqrt(float(len/3)):0;
            // Prior correction for very common function characters. Require
            // stronger evidence for uncommon words, distant ranks and weak context.
            float adj=len==3 && it.prior>-4.6f ? -.46f*prior : .35f*prior;
            float value=link*1.6f+std::clamp(gain,-6.f,6.f)+adj-.22f*(it.index-1);
            if(!semantic)value=link*1.6f+.36f*prior-.18f*(it.index-1);
            it.score=value;
            if(value>high){second=high;high=value;result=it.index;}
            else second=std::max(second,value);
        }
        float threshold=semantic?1.65f:2.6f;
        if(r.empty())threshold+=.85f;
        if(l.size()+r.size()<=3)threshold+=1.f;
        if(n>2)threshold+=1.1f;
        if(high<threshold)return 0;
        // Two very strong alternatives can agree that the native first
        // choice is unlikely. Resolve that tie in native frequency order.
        if(high-second<.65f){
            if(!semantic||high<6.f||n>2)return 0;
            for(auto &it:items)if(it.score>=high-.65f)return it.index;
        }
        return result;
    }
};
}
