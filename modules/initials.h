// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "core.h"
#include <fcitx-utils/standardpath.h>
#include <fcitx-utils/event.h>
#include <map>
#include <cerrno>
#include <sys/stat.h>
#include <unistd.h>

namespace flow {
// A separate, small local dictionary only for confirmed initial-code selections.
// Full spelling, the application, surrounding text and timestamps are never stored.
class Initials {
    using Path=fcitx::StandardPath;
    static constexpr auto type=Path::Type::PkgData;
    static constexpr const char *filename="pinyin/flow-initials.tsv";
    static constexpr size_t limit=1024;
    struct WordScore {string word;int weight;};
    using Row=vector<WordScore>;
    std::map<string,Row> rows_;
    vector<string> recent_;
    std::unique_ptr<fcitx::EventSourceTime> flush_;
    bool dirty_=false;
    static bool valid(const string &key,const string &word){
        if(key.size()<2 || key.size()>8 || key.find_first_not_of("abcdefghijklmnopqrstuvwxyz")!=string::npos ||
           word.size()!=key.size()*3)return false;
        for(size_t i=0;i<word.size();i+=3)if(!han(word,i))return false;
        return true;
    }
    void load(){
        auto root=Path::global().userDirectory(type);
        if(root.empty())return;
        string path=root+"/"+filename;
        struct stat st{};
        if(lstat(path.c_str(),&st)||!S_ISREG(st.st_mode)||st.st_uid!=geteuid()||st.st_size>256*1024)return;
        std::ifstream file(path);
        string line;
        while(std::getline(file,line)){
            std::istringstream in(line);string code,word,extra;int weight;
            if(!(in>>code>>word>>weight)||(in>>extra)||weight<1||weight>5||!valid(code,word))continue;
            auto found=rows_.find(code);
            if(found==rows_.end()){
                if(rows_.size()>=limit)break;
                recent_.push_back(code);
            }
            auto &row=rows_[code];
            if(row.size()>=3||std::any_of(row.begin(),row.end(),[&](auto &x){return x.word==word;}))continue;
            row.push_back({word,weight});
        }
    }
public:
    // Parse syllables supplied by the Pinyin engine, never arbitrary raw keys.
    // "j s" and "j sh" are both initials. "ji shi" is full spelling.
    static string parse(const string &pre){
        if(pre.size()<3||pre.size()>23||pre.find_first_not_of("abcdefghijklmnopqrstuvwxyz ")!=string::npos)return {};
        string key,part;
        std::istringstream in(pre);
        while(in>>part){
            if(part.size()!=1 && part!="sh" && part!="ch" && part!="zh")return {};
            key+=part[0];
        }
        if(key.size()<2||key.size()>8||key.find_first_not_of("aeo")==string::npos)return {};
        return key;
    }
    void init(fcitx::EventLoop &loop){
        load();
        flush_=loop.addTimeEvent(CLOCK_MONOTONIC,fcitx::now(CLOCK_MONOTONIC)+2000000,100000,
            [this](fcitx::EventSourceTime *timer,uint64_t){
                timer->setEnabled(false);save();return true;
            });
        if(flush_)flush_->setEnabled(false);
    }
    void learn(const string &code,const string &word){
        if(!valid(code,word))return;
        auto i=std::find(recent_.begin(),recent_.end(),code);
        if(i!=recent_.end())recent_.erase(i);
        if(recent_.size()>=limit){rows_.erase(recent_.front());recent_.erase(recent_.begin());}
        recent_.push_back(code);
        auto &row=rows_[code];
        int score=2;
        for(auto &x:row){
            if(x.word==word){score=std::min(5,x.weight+2);x.weight=0;}
            else --x.weight;
        }
        row.erase(std::remove_if(row.begin(),row.end(),[](const auto &x){return x.weight<=0;}),row.end());
        // Ties favor the latest confirmed choice. One unusual use cannot
        // immediately displace a repeatedly confirmed preference.
        auto slot=std::find_if(row.begin(),row.end(),[score](auto &x){return x.weight<=score;});
        row.insert(slot,{word,score});
        if(row.size()>3)row.resize(3);
        dirty_=true;
        if(flush_&&!flush_->isEnabled()){
            flush_->setTime(fcitx::now(CLOCK_MONOTONIC)+1500000);flush_->setOneShot();
        }
    }
    const string &preferred(const string &code)const{
        static const string empty;
        auto i=rows_.find(code);
        return i==rows_.end()||i->second.empty()?empty:i->second.front().word;
    }
    void save(){
        if(!dirty_)return;
        std::ostringstream out;
        for(auto &key:recent_)for(const auto &entry:rows_.at(key))
            out<<key<<'\t'<<entry.word<<'\t'<<entry.weight<<'\n';
        const auto data=out.str();
        if(Path::global().safeSave(type,filename,[&](int fd){
            if(fchmod(fd,0600))return false;
            size_t offset=0;
            while(offset<data.size()){
                auto n=::write(fd,data.data()+offset,data.size()-offset);
                if(n<0&&errno==EINTR)continue;
                if(n<=0)return false;
                offset+=size_t(n);
            }
            return true;
        }))dirty_=false;
    }
};
}
