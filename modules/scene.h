// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "core.h"
#include <string_view>

namespace flow {
using View=std::string_view;
using Set=std::initializer_list<View>;
inline bool is(View s, Set variants) {
    for(auto v:variants)if(s==v)return true;
    return false;
}
inline bool has(View s, Set fragments) {
    for(auto v:fragments)if(s.find(v)!=View::npos)return true;
    return false;
}
inline bool tail(View s, Set suffixes) {
    for(auto v:suffixes)if(s.size()>=v.size() && s.substr(s.size()-v.size())==v)return true;
    return false;
}
inline bool head(View s, Set prefixes) {
    for(auto v:prefixes)if(s.substr(0,v.size())==v)return true;
    return false;
}
// No text is cached. These categories can also be used in a client that
// only sends commit events, with no access to surrounding text.
enum class Cue { Neutral, Object, Particle, Text, Vote, Community, Read, Reunion, Number, Ask, Explain };
inline Cue cue(View s) {
    if(tail(s,{"句尾用","句末用","句尾是","句尾用的","句尾一般用","句末一般用"}))return Cue::Particle;
    if(tail(s,{"句首用","句首是","句首用的","句首一般用"}))return Cue::Object;
    if(tail(s,{"请","请你","请大家","请先","同意的","反对的","同学们","赞成的","有问题的","想发言的","同意的人","不同意的","想回答的","举手的","表决","投票","示意","发言","全班","积极","主动","想发言的同学"}))return Cue::Ask;
    if(tail(s,{"我想","打算","帮我","你先","先","麻烦","记得","赶快","需要","不要","赶紧","想","准备","打算","要","能不能","必须","试着","你","他","我","咱们","我们","你们","他们","她"}))return Cue::Object;
    if(tail(s,{"能不能","有没有办法","没有办法","未能","不能直接","不能自动","能否","能直接"}))return Cue::Read;
    if(tail(s,{"指的","其实","也","说的","这","那","这不","意思","原因","所谓","本来","换句话说","这也","那也","问题","答案","这里","解释"}))return Cue::Explain;
    if(tail(s,{"好","可以","对","是","应该是","是的","行","走","去","去吃饭","来","看","试试","不错","算了","好了","了","的","这样","就这","没事","没问题","方便","明白","知道","休息","吃饭","回家","开始","继续","一起","应该","也行","肯定","真的","大概","不会","没错","没关系","睡觉","结束","差不多","明天","今晚","下午","再说","行吗","就行","试一下","一下","对不对","等一等","等等","再试试","可能","再见","明天见","小心","你说","这么做","那就这样","放心","今天就到这","睡","先这样","回去","去吃","你觉得","试一试","再等等","换一个","看看","你好","那就好","下次","今天就到这里"}))return Cue::Particle;
    if(tail(s,{"社区","街道","小区","居民","联系","找","当地","村委","街道办","咨询"}))return Cue::Community;
    if(tail(s,{"同学们","同意的","表决","投票","发言","想回答的","同意请","不同意的","大家请","有问题的","老师让","示意","积极","请大家","谁先","全班","请先","赞成的","想发言的"}))return Cue::Vote;
    if(tail(s,{"再","相","重","难得","朋友","老友","同窗","多年后","同学再","再次","再度","相约","多年以后"}))return Cue::Reunion;
    if(tail(s,{"直接","正确","自动","无法","能否","不能","智能","准确","重新","未能","可以被","能够","语音","文字","图像","人脸","没能","机器","输入法","没有被","已经被","可以直接","一直没","根本没","快速"}))return Cue::Read;
    if(tail(s,{"第","年满","满","一百","二百","共","总共","今年","数字","年龄"}))return Cue::Number;
    if(has(s,{"句首","句尾","句末","语法","语序","标点","句子","主语","逗号","动词","宾语","助词","连词","语气词","词语","这个字","这个词","用在","放到","放在","位于","出现在","写在","移到","加在","一般是","一般在","用于","写作","段落"}))return Cue::Text;
    return Cue::Neutral;
}
struct Choice {string label; int slot=0; bool native=true;};
inline bool typo(View a,View b) {
    // One adjacent transposition, omission, doubled or neighbouring key.
    size_t i=0;while(i<a.size() && i<b.size() && a[i]==b[i])++i;
    if(i==a.size() || i==b.size())return false;
    if(a.size()==b.size()+1)return a.substr(i+1)==b.substr(i);
    if(b.size()==a.size()+1)return a.substr(i)==b.substr(i+1);
    if(a.size()!=b.size())return false;
    if(i+1<a.size() && a[i+1]==b[i] && a[i]==b[i+1] && a.substr(i+2)==b.substr(i+2))return true;
    return false;
}
inline Choice contextual(const Engine &engine,const string &pre,const string &top,
                         const string &left,const string &right,Cue hint) {
    if(pre.size()<2||pre.size()>96||pre.find_first_not_of("abcdefghijklmnopqrstuvwxyz ")!=string::npos)return {};
    vector<string> p;string raw,x;
    std::istringstream in(pre);while(in>>x){p.push_back(x);raw+=x;}
    size_t n=p.size();if(n==0||n>24)return {};
    auto prior=left.empty()?hint:cue(left);
    bool writing=prior==Cue::Text || head(right,{"语气","标点","的用法","位置","的词","助词","和句","或句"});
    bool vote=prior==Cue::Vote || prior==Cue::Ask || tail(left,{"请","请你","先","大家","主动","集体","一起"}) ||
              head(right,{"发言","投票","回答","示意","表决","提问","的同学","之劳","赞成"});
    if(is(raw,{"jushou","jush","jus","js","jsh","jshou","jusou"})){
        if(vote)return {"举手"};
        if(prior==Cue::Reunion && !writing && raw=="jushou")return {"聚首"};
        if(head(right,{"位","榜首","第一"}))return {"居首"};
        if(writing||tail(left,{"用于","在","放到","用在","是","到"})||
           is(raw,{"jushou","jush","jshou"}))return {"句首"};
        // Leave an established abbreviation (e.g. 就是) in first place.
        if(is(raw,{"js","jsh"}) && (prior==Cue::Explain||head(right,{"这样","说","那个","这个","我","因为","为了","这么","想要"})))return {"就是"};
        if(raw!="jusou")return {"句首",1};
    }
    if(is(raw,{"juwei","juw","jwei","jw"})){
        if(prior==Cue::Community||head(right,{"会","主任","办事处","干部","工作人员"}))return {"居委"};
        if(head(right,{"己有"}))return {"据为"};
        return {"句尾",raw=="jw" && !writing && !ends(left,"在")?1:0};
    }
    if(is(raw,{"jushoujuwei","jsjw","jushjuw"}))return {"句首句尾"};
    if(is(raw,{"jushouhejuwei","jshejw","jushouhejuw"}))return {"句首和句尾"};
    if(is(raw,{"jushouhuojuwei","jshuojw"}))return {"句首或句尾"};
    if(raw=="jushouhuozhejuwei")return {"句首或者句尾"};
    if(raw=="jushoujumo")return {"句首句末"};
    if(raw=="jushouyongba")return {"句首用把"};
    if(raw=="juweiyongba")return {"句尾用吧"};
    if(raw=="ba"){
        if(head(right,{"台","友","主","唧"}))return {"吧"};
        if(head(right,{"西","黎","掌","士"}))return {"巴"};
        if(head(right,{"门","书","文件","电脑","这个","那个","这","那","他","她","你","我","它","东西","所有","数据","手机","字","手","钥匙","任务","灯","输入法","代码","钱","水","问题","话","车","图片"}))
            return {"把"};
        if(tail(left,{"十","二十","三十","四十","五十","六十","七十","八十","九十"}) || prior==Cue::Number)return {"八"};
        if(prior==Cue::Object || prior==Cue::Ask)return {"把"};
        if(tail(left,{"句末","句尾","句子结尾","语气词","语气助词"}))return {"吧"};
        if(tail(left,{"句首","句子开头"}))return {"把"};
        if(prior==Cue::Particle && (right.empty() || head(right,{"不过","然后","我们"})))return {"吧"};
        if(left.empty()&&right.empty()&&prior==Cue::Neutral)return {"把"};
        // Require a decisive difference in conditional language-model scores.
        if(!left.empty() && right.empty() && !tail(left,{"网","酒","泥","爸","嘴","一","两","几","三","曼","大","尾","巴","手","提","扫","第","十"})){
            auto a=engine.context(left,"吧",{}),b=engine.context(left,"把",{});
            if(a>b+1.05f)return {"吧"};
            if(b>a+1.05f)return {"把"};
        }
        return {};
    }
    if(raw=="shiba"){
        if(prior==Cue::Number || head(right,{"岁","年","点","个","号","章","元","位","米","大","天","次","万","种","题"}))return {"十八"};
        if(right.empty())return {"是吧"};
    }
    if(raw=="xingba" && right.empty())return {"行吧"};
    if(raw=="shideba")return {"是的吧"};
    if((raw=="jio" || raw=="jui") && (prior==Cue::Explain||tail(left,{"马上","我","他","你","她","然后","所以","立刻","好","不","这样","现在"})))return {"就",0,false};
    if(is(raw,{"jio","jiou"}) && prior==Cue::Neutral)return {"就",1,false};
    for(auto &prefix:std::initializer_list<std::pair<View,View>>{{"zhe","这"},{"na","那"},{"wo","我"},{"ni","你"},{"zhege","这个"},{"name","那么"},{"zheyang","这样"}}) {
        if(!head(raw,{prefix.first}))continue;
        auto rest=View(raw).substr(prefix.first.size());
        if(is(rest,{"jio","jiou"}))return {string(prefix.second)+"就",0,false};
        if(is(rest,{"jiusi","jisuhi","joushi","jiusih","jiuhsi","jiusji","jiushj"}))
            return {string(prefix.second)+"就是",0,false};
    }
    if(raw=="jiusi" && (writing||tail(left,{"这","那","也","意思","其实","可能","我想","说的","指的"})))return {"就是"};
    if(raw=="shibei" && tail(left,{"一块","那块","这块","古代的","碑林","刻在"}))return {"石碑"};
    if(is(raw,{"shibei","sbie","sb"}) && (prior==Cue::Read || head(right,{"出来","出","文字","图像","语音","结果","错误"})))return {"识别"};
    bool aligned=(top.size()==n*3);
    for(size_t i=0;aligned && i<n;i++)aligned=han(top,i*3);
    if(!aligned)return {};
    auto slice=[&](size_t pos,size_t len=string::npos){return top.substr(pos*3,len==string::npos?len:len*3);};
    auto join=[&](size_t a,size_t b){string s;for(;a<b;a++)s+=p[a];return s;};
    // Protect grammatical passives such as 这是被识别出来的.
    for(size_t i=0;i+2<n;i++) {
        auto l=left+slice(0,i);
        auto domain=(!i&&left.empty())?prior:cue(l);
        if(i+6<=n && is(join(i,i+6),{"shibeishibiechulai","shibieshibiechulai"}) &&
           (domain==Cue::Read || p[i+1]=="bie" || tail(l,{"不","没法","很难","能","需要","想","很容易","不应该","没办法","不能","可以","根本无法","无法根据前后文推测"})))
            return {slice(0,i)+"识别出来"+slice(i+6),0,false};
        if(p[i]!="shi" && p[i]!="si" && domain!=Cue::Read)continue;
        for(size_t j=i+3;j<=n && j<=i+5;j++) {
            string key=join(i,j);
            if(key=="shibiechulai")break;
            bool near=false;
            if(key.size()==12) {
                const string target="shibiechulai";
                size_t diff=0;
                for(size_t t=0;t<target.size();t++) if(key[t]!=target[t]){
                    if(engine.adjacent[key[t]-'a'].find(target[t])==string::npos){diff=2;break;}
                    ++diff;
                }
                near=diff==1;
            }
            if(typo(key,"shibiechulai") || near || (key.substr(0,6)=="shibei" && typo(key.substr(6),"chulai")))
                return {slice(0,i)+"识别出来"+slice(j),0,false};
        }
    }
    string result=top;
    for(size_t i=0;i+1<n;i++){
        string key=p[i]+p[i+1];
        auto l=left+slice(0,i),r=slice(i+2)+right;
        auto c=cue(l);
        if(is(key,{"jushou","juwei","js","jsh","jus","jush","jw","juw"})){
            bool start=is(key,{"jushou","js","jsh","jus","jush"});
            bool place=tail(l,{"用在","放在","用于","位于","出现在","一般是","一般在","加在","移到","写在","放到","放再","一般再","写再","位与"});
            bool writingScene=writing || place || c==Cue::Text ||
                head(r,{"的词","的字","的标点","标点","的用法","的语气","的助词","位置","和句","或句","用把","用吧"});
            if(start && (head(r,{"发言","表决","投票","回答","提问","示意","之劳"})||tail(l,{"请","请你","大家","先"})||c==Cue::Vote||c==Cue::Ask))
                result.replace(i*3,6,"举手");
            else if(!start && (head(r,{"会","主任","干部"})||c==Cue::Community))continue;
            else if(writingScene || (i==0 && key=="juwei" && head(r,{"的","处","词"}))) {
                result.replace(i*3,6,start?"句首":"句尾");
                if(i>0 && p[i-1]=="zai"&&slice(i-1,1)=="再")result.replace((i-1)*3,3,"在");
            }
        }
        if(is(key,{"jiou","jio"}) && p[i]=="ji" && tail(l,{"这","那","我","然后","她","他","你"}) && i+2==n)
            return {slice(0,i)+"就",0,false};
        if(key=="shibei" && (c==Cue::Read||(!i && prior==Cue::Read)) &&
           (r.empty()||head(r,{"出","到","的","错误","结果","这","文字","图像","不","成功","失败"})))
            result.replace(i*3,6,"识别");
        if(key=="jiusi" && tail(l,{"这","那","意思","其实","可能","也"}) && !head(r,{"一生"}))
            result.replace(i*3,6,"就是");
    }
    if(p.back()=="ba" && n>=2 && right.empty()) {
        string l=result.substr(0,(n-1)*3),last=result.substr((n-1)*3);
        if(p[n-2]=="xing" && last=="爸" && ends(l,"星"))result.replace((n-2)*3,6,"行吧");
        else if(p[n-2]=="shi" && ends(result,"十八") && tail(slice(0,n-2),{"这","那","就","这个","那个","也","应该","不","你","我","他"}))result.replace((n-2)*3,6,"是吧");
        else if(is(last,{"把","吧"}) && cue(l)==Cue::Particle && !tail(l,{"还是","要是","但是","要不要","请先","现在就"}))
            result.replace((n-1)*3,3,"吧");
    }
    return result==top?Choice{}:Choice{result};
}
} // namespace flow
