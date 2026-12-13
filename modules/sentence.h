// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "scene.h"
#include <array>

namespace flow {
// Two bounded searches. Consonant runs are segmented by initials. Full spelling
// travels through a pronunciation trie with a shared edit budget per sentence.
class Sentence {
    enum Role { Start,Person,Time,Adverb,Modal,Helper,At,Query,Verb,Activity,
                State,Link,Object,Place,End,Other };
    struct Term { string text; Role role; float freq; };
    struct Node { int first=-1, next=-1; char key=0; vector<int> ids; };
    vector<Node> trie{1};
    vector<Term> terms;
    std::unordered_map<string,vector<int>> codes;
    const Engine &e;
    int child(int n,char c) const {
        for(int i=trie[n].first;i>=0;i=trie[i].next)if(trie[i].key==c)return i;
        return -1;
    }
    void add(const string &key,const string &word,Role role,float freq,const string &code={}){
        if(key.empty() || key.size()>22 || key.find_first_not_of("abcdefghijklmnopqrstuvwxyz")!=string::npos)return;
        int n=0;
        for(char c:key){
            int i=child(n,c);
            if(i<0){
                i=int(trie.size());
                trie.push_back({-1,trie[n].first,c,{}});
                trie[n].first=i;
            }
            n=i;
        }
        for(int i:trie[n].ids)if(terms[i].text==word){
            if(role==Other||role==terms[i].role)return;
        }
        if(!code.empty())codes[code].push_back(int(terms.size()));
        trie[n].ids.push_back(int(terms.size()));
        terms.push_back({word,role,freq});
    }
    static float transition(Role a,Role b){
        if(a==Other || b==Other)return 0;
        if(a==End)return -6;
        // Rows are previous roles. Prefer complete verb phrases and questions.
        static constexpr int t[][15]={
         // _ 人 时 副 能 助 介 疑 动 事 态 连 物 地 尾
          {0, 5, 4, 1, 2, 2,-1, 2, 0, 1, 1, 0,-2,-2,-8},
          {0,-6, 3, 3, 4, 3, 4, 3, 2, 2, 3, 2,-4,-4,-4},
          {0, 3, 1, 2, 3, 2, 2, 2, 2, 3, 2, 1,-3,-3,-2},
          {0,-4,-1, 0, 3, 2, 2, 1, 2, 3, 3, 2,-5,-5,-4},
          {0,-2, 0, 1,-2, 3, 3,-1, 3, 4, 1, 0,-3,-4,-3},
          {0, 2,-1, 0,-3,-4, 0,-1, 3, 3, 0,-2, 0,-2, 1},
          {0,-3, 1,-2,-4,-5,-4, 2, 2, 4,-3,-4,-2, 5,-2},
          {0, 1,-1,-1, 3, 1, 2,-4, 3, 3, 2, 1, 0,-2, 0},
          {0, 2,-1,-2, 1, 0, 1, 1,-2, 0, 0, 1, 4,-1, 3},
          {0,-3,-4,-2,-3,-3,-2, 0,-4,-4,-2,-2,-3,-4, 4},
          {0,-3,-3,-2,-2,-3,-3, 1,-3,-2,-4, 0, 1,-4, 4},
          {0, 0, 1, 0, 2,-1, 0, 1, 1, 1, 3, 0, 3, 1,-2},
          {0,-2,-1, 0, 1,-2, 0, 0,-1,-2, 2, 2, 0,-3, 2},
          {0,-3,-1,-2,-1,-3,-2, 1, 1, 2,-2,-1,-4,-4, 3}
        };
        return .42f*t[a][b];
    }
    struct Path { string value; int id=-1; float score=0; int edits=0; };
    using Beam=vector<Path>;
    static void push(Beam &beam,const Path &p,const Term &term,int id,float score,int edits,size_t limit){
        if(beam.size()>=limit && score<=beam.back().score)return;
        for(auto it=beam.begin();it!=beam.end();++it)if(it->id==id && it->edits==edits){
            if(it->score>=score)return;
            beam.erase(it);break;
        }
        auto it=std::lower_bound(beam.begin(),beam.end(),score,[](const Path &x,float y){return x.score>y;});
        beam.insert(it,{p.value+term.text,id,score,edits});
        if(beam.size()>limit)beam.pop_back();
    }
    static float priority(const Term &t){
        auto &s=t.text;
        if(is(s,{"我","你","我们","你们","现在","今天","明天","在","想","也","去","什么","什么时候","一下","帮我","一起","吗","了吗","了","吃饭","知道","不知道","有空","有时间"}))return 1.1f;
        if(is(s,{"怎么","觉得","就","马上","到","吃","干嘛","可以","是","这个","没有","一起去","很好","看看","再","什么事","能不能","吧","呢","来","要","想去","用","发","一个","问题","时间","回来","走"}))return .62f;
        return 0;
    }
    Choice initials(const string &s,const string &top,const string &l,const string &r) const {
        if(s.size()<3||s.size()>12)return {};
        // Preserve standalone lexical entries and established idioms.
        bool known=e.lm.index(top)!=e.lm.unknown() && top.size()==3*s.size();
        if(known && s.size()>3)return {};
        if(top.size()==3*s.size() && (head(top,{"我的","他的","她的","你的","中国","我们都","你们都"}) ||
                 (head(top,{"我","你","他"}) && has(top,{"一个","不是","什么","哪儿","哪里","时候","为什么"}))))return {};
        vector<Beam> dp(s.size()+1);
        dp[0].push_back({});
        for(size_t i=0;i<s.size();i++){
            if(dp[i].empty())continue;
            for(size_t j=i+1;j<=std::min(i+5,s.size());j++){
                auto it=codes.find(s.substr(i,j-i));
                if(it==codes.end())continue;
                bool done=j==s.size();
                for(int id:it->second){
                    auto &t=terms[id];
                    if((!done && t.role==End) || (i==0 && j==1 && (t.role==Object||t.role==Place)))continue;
                    float base=1.66f*int(j-i-1)-1.45f+priority(t)+.16f*(t.freq+4.3f);
                    if(top.size()==s.size()*3 && top.compare(i*3,t.text.size(),t.text)==0)
                        base+=.53f*(j-i);
                    if(t.role==Query && j-i>1)base+=.56f;
                    if(t.role==Person && i && s[i]!='w' && s[i]!='n' && s[i]!='t')base-=1.6f;
                    if(t.role==Place && j-i>=3)base+=.92f;
                    if(i==0 && t.role==Verb && j==1)base+=.58f;
                    if(done){
                        if(t.role==End)base+=.32f;
                        if(t.role==Modal || t.role==At || t.role==Link || t.role==Adverb || t.role==Helper)base-=3;
                        if(t.role==Time || t.role==Person)base-=1;
                        if(t.role==Activity || t.role==State || t.role==Query)base+=.65f;
                        if(!r.empty())base+=.5f*e.context({},t.text,r);
                    }
                    if(!i&&!l.empty())base+=.5f*e.context(l,t.text,{});
                    for(auto &p:dp[i]){
                        auto prev=p.id<0?Start:terms[p.id].role;
                        float a=transition(prev,t.role);
                        if(prev==Person && t.role==Object && is(t.text,{"一下","一个"}) &&
                           tail(p.value,{"等我","等你","帮我","帮你","问我","问你","看我","看你"}))a=1.25f;
                        if(a< -1.6f)continue;
                        float v=p.score+base+a;
                        if(p.id>=0){
                            auto &u=terms[p.id].text;
                            if(u==t.text)continue;
                            if(t.role==Person && prev==Time && is(u,{"今天","明天","昨天"}) && j-i==1)v-=.2f;
                            if(prev==Time && done && is(t.text,{"见","来","去","到","走","好","好啊"}))v+=1.2f;
                            if(prev==Time && t.role==Verb && done && !is(t.text,{"见","来","去","到","走","看","做","学"}))v-=1.f;
                            if(prev==Adverb && t.role==At && is(u,{"再","正在"}) && t.text=="在")continue;
                            if(prev==Modal && t.role==End)v+=.42f;
                            if(prev==Verb && t.role==Person && done && t.text.size()>3)v-=.82f;
                            if(prev==Verb && t.role==End && u.size()>3)v+=.55f;
                            if(t.role==Verb && prev==Modal && is(t.text,{"看看","问问","试试","等等","想想"}))v+=.73f;
                            if(t.role==End && prev==Query)v-=2;
                            if(t.role==End && prev==Object && u.size()==3)v-=1.6f;
                            if(t.role==Verb && prev==Adverb && is(u,{"就","马上","一起"}))v+=1.05f;
                            if(t.role==State && prev==Adverb && is(u,{"就","马上","一起"}))v-=1.f;
                            if(prev==Modal && t.role==At && t.text=="在")v-=1.4f;
                            if(prev==At && t.role==Query)v+=1.f;
                            if(prev==Adverb && u=="正在" && t.role==Query && head(t.text,{"干","做"}))v+=2.2f;
                            if(prev==Verb && t.role==Object && is(t.text,{"什么","一下","一个"}))v+=1.14f;
                            if(prev==Verb && t.role==Person)v+=.84f;
                            if(t.role==End && j-i>1)v+=1.35f;
                            if(t.role==Object && prev==State && j-i>=3)v+=2.f;
                            if(t.role==Object && prev==Link)v+=.85f;
                            if(t.role==Verb && prev==Link && u=="不")v+=1.18f;
                            if(t.role==Object && prev==Adverb && u!="一起")v-=1.4f;
                            if(t.role==Verb && prev==Time && u=="马上" && t.text.size()==3)v+=.4f;
                            if(t.role==Object && prev==State && is(u,{"懂","不懂","不知道","不明白","想知道"}))v+=1.3f;
                            if(t.role==End && prev==Place && is(u,{"哪","哪儿","哪里"}))v-=3;
                            if(prev==Verb && t.role==Person && is(u,{"问","请","帮","叫","等","等等","告诉","看","找","给","联系","发给","带给","留给","交给"}))v+=1.3f;
                            if(prev==Verb && t.role==Person && is(u,{"吃","喝","到","去","睡","走"}))v-=2;
                            if(prev==Verb && t.role==Object && is(u,{"走","来","回","睡"}))v-=2;
                            if(prev==Verb && t.role==Object && t.text=="什么" && is(u,{"做","说","干","吃","喝","用","想"}))v+=.76f;
                            if(t.role==At && prev==Helper)v-=1.25f;
                            if(t.role==State && prev==Object)v-=.5f;
                            if(prev==Person && t.role==Object && is(t.text,{"一下","一个"}))v+=1.42f;
                            v+=.52f*e.pair(u,t.text);
                        }
                        push(dp[j],p,t,id,v,0,12);
                    }
                }
            }
        }
        if(dp.back().empty())return {};
        const auto &best=dp.back().front();
        if(best.value==top)return {};
        if(s.size()==3){
            // Three letters are highly ambiguous. Offer compact conversational
            // combinations only, leaving established native entries accessible.
            bool question=terms[best.id].role==End && tail(best.value,{"吗","吧","呢","了","啊","没"});
            bool basic=(head(best.value,{"我","你","他","她","咱"}) &&
                         is(terms[best.id].text,{"知道","明白","喜欢","觉得","想要","认为","希望","需要","同意","收到","到了","回家","有空","在家","在哪"}));
            bool time=head(best.value,{"明天","今天","晚上","早上","下午","明早","下次","一会","中午"}) &&
                         tail(best.value,{"见","去","来","走","好"});
            if(!question && !basic && !time)return {};
            if(best.score<2.45f)return {};
            return {best.value,known||best.score<3.2f?1:0,true};
        }
        if(best.score<.91f*s.size())return {};

        int slot=best.score<1.20f*s.size();
        if(s.size()<=5 && !head(best.value,{"我","你","咱","他","她","请","帮","给","能","可以","有","没","吃","到","去","来","在","等","好","是","这","那","马上","已经","怎么","什么","一起","现在","今天","明天","晚上","中午","早上","下午","最近","什么时候","一会","上","下","回","想","还","要","不","知道","看"}))slot=1;
        return {best.value,slot,true};
    }
    struct Hit {int id,end,edits;float penalty;};
    // Only explore nearby keys, double taps, dropped letters and transpositions.
    // Paths share the trie. Bound both the number of visits and the beam width.
    void visit(const string &s,int start,int pos,int node,int depth,int edits,
               float cost,int budget,int &fuel,vector<Hit> &hits)const{
        if(--fuel<0)return;
        int n=int(s.size()),len=pos-start;
        if(len>0 && (!edits || (depth>=2 && len>=1 && (edits==1 || depth>=5)))){
            for(int id:trie[node].ids){
                if(edits>1 && terms[id].text.size()<6)continue;
                hits.push_back({id,pos,edits,cost});
            }
        }
        if(pos==n || fuel<=0 || depth>=22)return;
        char c=s[pos];
        int exact=child(node,c);
        if(exact>=0)visit(s,start,pos+1,exact,depth+1,edits,cost,budget,fuel,hits);
        if(edits==budget || fuel<=0)return;
        if(pos+1<n && s[pos+1]!=c){
            int a=child(node,s[pos+1]),b=a<0?-1:child(a,c);
            if(b>=0)visit(s,start,pos+2,b,depth+2,edits+1,cost+1.45f,budget,fuel,hits);
        }
        auto &near=e.adjacent[c-'a'];
        bool repeat=(pos && c==s[pos-1]) || (pos+1<n && c==s[pos+1]);
        if(pos && (repeat || near.find(s[pos-1])!=string::npos ||
                      (pos+1<n && near.find(s[pos+1])!=string::npos)))
            visit(s,start,pos+1,node,depth,edits+1,cost+(repeat?1.16f:1.88f),budget,fuel,hits);
        for(int a=trie[node].first;a>=0 && fuel>0;a=trie[a].next){
            if(a!=exact && near.find(trie[a].key)!=string::npos)
                visit(s,start,pos+1,a,depth+1,edits+1,cost+1.8f,budget,fuel,hits);
            if(pos && a!=exact)
                visit(s,start,pos,a,depth+1,edits+1,cost+2.1f,budget,fuel,hits);
        }
    }
    Choice repair(const string &s,const string &top,bool valid,const string &l,const string &r) const {
        int n=int(s.size()),budget=n>=14?3:2;
        if(n<8 || n>36 || e.words.count(s))return {};
        // Keep the existing erhua and transposed dui rules in core.h.
        if(head(s,{"yihuir","yihuier"}) || ends(s,"buud") || ends(s,"buudi"))return {};
        if(valid || (top.size()>=9 && e.lm.index(top)!=e.lm.unknown()))return {};
        // Do not complete a pending initial at the end.
        if(string("aeiouvngr").find(s.back())==string::npos && (n<10 || string("aeiouvngr").find(s[n-2])==string::npos))return {};
        vector<Beam> dp(n+1);
        dp[0].push_back({});
        vector<Hit> hits;
        int total=0;
        for(int i=0;i<n;i++){
            if(dp[i].empty())continue;
            int minUsed=budget;
            for(auto &p:dp[i])minUsed=std::min(minUsed,p.edits);
            int fuel=9000;
            hits.clear();
            visit(s,i,i,0,0,0,0,std::min(2,budget-minUsed),fuel,hits);
            total+=9000-fuel;
            if(total>95000 || hits.size()>3000)return {};
            std::sort(hits.begin(),hits.end(),[](auto &a,auto &b){
                if(a.end!=b.end)return a.end<b.end;
                if(a.id!=b.id)return a.id<b.id;
                return a.penalty<b.penalty;
            });
            int last=-1,lastEnd=-1;
            for(auto &h:hits){
                if(last==h.id && lastEnd==h.end)continue;
                last=h.id;lastEnd=h.end;
                auto &t=terms[h.id];
                float base=t.freq+2.62f+.94f*int(t.text.size()/3-1)-h.penalty;
                if(t.role!=Other)base+=.41f+.23f*priority(t);
                if(t.text.size()==3){
                    base-=.19f;
                    if(h.edits)base-=.28f;
                    if(t.role==End && h.end<n)base-=2.f;
                }
                if(t.role==End && h.end==n && t.text.size()>3)base+=.3f;
                if(i==0&&!l.empty())base+=.58f*e.context(l,t.text,{});
                if(h.end==n&&!r.empty())base+=.58f*e.context({},t.text,r);
                for(auto &p:dp[i]){
                    int edits=p.edits+h.edits;
                    if(edits>budget)continue;
                    float score=p.score+base;
                    if(p.id>=0){
                        auto &prev=terms[p.id];
                        score+=.45f*transition(prev.role,t.role);
                        if(prev.text==t.text)score-=2;
                        if(dp[h.end].size()>=14 && score+2.5f<=dp[h.end].back().score)continue;
                        score+=.81f*e.pair(prev.text,t.text);
                    }
                    push(dp[h.end],p,t,h.id,score,edits,14);
                }
            }
        }
        if(dp.back().empty())return {};
        auto &p=dp.back().front();
        if(p.value==top || p.value.size()<9 || p.value.size()>36)return {};
        if(!p.edits || p.score < -2.15f*p.edits-2.f)return {};

        return {p.value,0,false};
    }
public:
    explicit Sentence(const Engine &base):e(base){
        struct Entry{const char *py,*word;Role role;};
        static constexpr Entry entries[]={
#include "chat.inc"
        };
        trie.reserve(100000);
        terms.reserve(35000);
        for(auto &x:entries){
            string k,code;
            bool first=true;
            for(char c:string(x.py)){
                if(c==39){first=true;continue;}
                if(first)code+=c;
                first=false;k+=c;
            }
            auto freq=e.lm.index(x.word)==e.lm.unknown()?-4.95f:e.lm.singleWordScore(x.word);
            add(k,x.word,x.role,std::clamp(freq,-5.35f,-3.45f),code);
        }
        for(auto &dict:{&e.singles,&e.words})for(auto &bucket:*dict)
            for(auto &w:bucket.second)add(bucket.first,w.text,Other,w.freq);
    }
    Choice propose(const string &pre,const string &top,const string &l={},const string &r={})const{
        if(pre.size()<5 || pre.size()>56 || pre.find_first_not_of("abcdefghijklmnopqrstuvwxyz ")!=string::npos)return {};
        std::istringstream ss(pre);
        string raw,item;
        bool valid=true;
        while(ss>>item){
            // A stray interior "o" can be a neighbouring-key insertion.
            if(!e.syllables.count(item) || (item=="o" && !raw.empty() && pre.back()!='o'))valid=false;
            raw+=item;
        }
        if(raw.find_first_of("aeiouv")==string::npos)return initials(raw,top,l,r);
        return repair(raw,top,valid,l,r);
    }
};
}
