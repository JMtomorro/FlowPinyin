// SPDX-License-Identifier: GPL-3.0-or-later
#include <fcitx/addonfactory.h>
#include <fcitx/addonmanager.h>
#include <fcitx/inputcontext.h>
#include <fcitx/inputpanel.h>
#include <fcitx/candidatelist.h>
#include <fcitx/instance.h>
#include <fcitx-utils/utf8.h>
#include <dlfcn.h>
#include "scene.h"
#include "ranking.h"
#include "initials.h"
#include "sentence.h"
#include "emoji.h"
#include <chrono>
#include <functional>
namespace {
using namespace fcitx;
using std::string;
bool protectedField(InputContext *ic);
class Correction final: public CandidateWord {
    std::function<void()> confirmed_;
public:
    explicit Correction(const string &text,std::function<void()> confirm={}):
        CandidateWord(Text(text)),confirmed_(std::move(confirm)) {}
    void select(InputContext *ic) const override {
        if(protectedField(ic))return;
        const auto result=text().toString();
        // Reset can release the candidate list, so retain the callback by value.
        auto confirmed=confirmed_;
        ic->reset();
        ic->commitString(result);
        if(confirmed)confirmed();
    }
};
// Read at most 16 adjacent Hanzi on the left and 10 on the right. Never retain an edit buffer.
bool nearby(InputContext *ic,string &left,string &right) {
    const auto &s=ic->surroundingText();
    if(!s.isValid() || s.cursor()!=s.anchor() || s.text().size()>32768)return false;
    const auto &v=s.text();
    size_t pos=0;
    for(unsigned int i=0;i<s.cursor();i++){
        if(pos>=v.size())return false;
        do{pos++;}while(pos<v.size() && (v[pos]&0xc0)==0x80);
    }
    for(size_t i=pos;i>=3 && left.size()<48 && flow::han(v,i-3);i-=3)left=v.substr(i-3,3)+left;
    for(size_t i=pos;i<v.size() && right.size()<30 && flow::han(v,i);i+=3)right+=v.substr(i,3);
    return true;
}
bool protectedField(InputContext *ic) {
    return !ic || ic->capabilityFlags().testAny(CapabilityFlags({CapabilityFlag::Password,
        CapabilityFlag::Sensitive,CapabilityFlag::NoSpellCheck,CapabilityFlag::Email,
        CapabilityFlag::Url,CapabilityFlag::Disable}));
}
bool startsWithEmoji(const string &s){
    if(s.empty())return false;
    const auto c=utf8::getChar(s);
    return (c>=0x1F000 && c<=0x1FAFF) || (c>=0x2600 && c<=0x27BF) ||
           (c>=0x2300 && c<=0x23FF) || c==0x2B50 || c==0x2B55 ||
           s.find("\uFE0F")!=string::npos || s.find("\u20E3")!=string::npos;
}
void offerEmoji(CommonCandidateList &list,std::string_view symbol,const string &raw){
    if(list.empty() || list.currentPage()!=0 || list.globalCursorIndex()!=0)return;
    // Also handle candidates provided by Fcitx itself. Never train the
    // Chinese language model to prefer a pictograph over an ordinary word.
    if(startsWithEmoji(list.candidate(0).text().toString())){
        int index=1;
        for(;index<list.totalSize();++index){
            const auto &candidate=list.candidateFromAll(index);
            if(candidate.isPlaceHolder())continue;
            auto text=candidate.text().toString();
            if(!text.empty() && !startsWithEmoji(text))break;
        }
        if(index<list.totalSize())list.move(index,0);
        else if(!raw.empty())list.insert(0,std::make_unique<Correction>(raw));
        list.setGlobalCursorIndex(0);
    }
    if(symbol.empty())return;
    auto same=[&](int i){
        const auto &word=list.candidateFromAll(i);
        if(word.isPlaceHolder())return false;
        auto label=word.text().toString();
        return label==symbol || (symbol=="❤️" && (label=="❤" || label=="♥" || label=="♥️"));
    };
    // Replace matching native emoji near the front. A prefix candidate
    // could otherwise commit the symbol but leave unconsumed syllables.
    for(int i=std::min(32,list.totalSize())-1;i>0;--i)
        if(same(i))list.remove(i);
    list.insert(1,std::make_unique<Correction>(string(symbol)));
    list.setGlobalCursorIndex(0);
}
class LocalCorrection final: public AddonInstance {
    std::unique_ptr<flow::Engine> engine_;
    std::unique_ptr<flow::Semantic> model_;
    flow::Initials initials_;
    std::unique_ptr<flow::Sentence> sentence_;
    struct Selection {
        InputContext *field=nullptr;
        string code;
        std::chrono::steady_clock::time_point expires{};
        bool viaFull=false;
    } selection_;
    // A full-spelling confirmation may hint at a future abbreviation. Retain
    // only short-lived, salted fingerprints, never an extra copy of the phrase.
    struct Hint {size_t code=0,word=0;};
    std::array<Hint,128> hints_{};
    size_t hintCursor_=0;
    void rememberHint(const string &key,const string &value){
        auto id=digest(key);
        for(auto &h:hints_)if(h.code==id){h={};break;}
        hints_[hintCursor_++%hints_.size()]={id,digest(key+"|"+value)};
    }
    size_t hintFor(const string &key)const{
        auto id=digest(key);
        for(auto &h:hints_)if(h.code==id)return h.word;
        return 0;
    }
    string fullKey(const string &pre)const{
        if(pre.size()<7 || pre.size()>56 || pre.find_first_not_of("abcdefghijklmnopqrstuvwxyz ")!=string::npos)return {};
        string part,key;
        std::istringstream in(pre);
        while(in>>part){
            if(!engine_->syllables.count(part))return {};
            key+=part.front();
        }
        return key.size()>=3 && key.size()<=8?key:string{};
    }
    std::weak_ptr<CommonCandidateList> lastList_;
    std::unique_ptr<HandlerTableEntry<EventHandler>> listener_;
    using Clock=std::chrono::steady_clock;
    using Watch=std::unique_ptr<HandlerTableEntry<EventHandler>>;
    std::vector<Watch> watches_;
    InputContext *active_=nullptr;
    flow::Cue cue_=flow::Cue::Neutral;
    Clock::time_point until_{};
    void forget() {active_=nullptr;cue_=flow::Cue::Neutral;}
    // Only reject a proposed change if the user explicitly confirmed the
    // displaced original in the same spelling and local context. The small
    // in-memory ring holds opaque fingerprints, not text or input history.
    struct Pending {
        InputContext *field=nullptr;
        size_t signature=0,original=0;
        Clock::time_point expiry{};
    } pending_;
    std::array<size_t,64> declined_{};
    size_t next_=0;
    const size_t salt_=size_t(Clock::now().time_since_epoch().count());
    size_t digest(const string &value)const{
        return std::hash<string>{}(std::to_string(salt_)+":"+value) | size_t(1);
    }
    bool permit(InputContext *ic,const string &pre,const string &l,const string &r,
                const string &original,const string &proposed){
        const size_t key=digest(pre+"|"+l+"|"+r+"|"+original+"|"+proposed);
        if(std::find(declined_.begin(),declined_.end(),key)!=declined_.end())return false;
        pending_={ic,key,digest(original),Clock::now()+std::chrono::seconds(20)};
        return true;
    }
public:
    void save() override {initials_.save();}
    explicit LocalCorrection(Instance *instance) {
        Dl_info info{};
        if(!dladdr(reinterpret_cast<void*>(&nearby),&info)||!info.dli_fname)return;
        string file=info.dli_fname;
        try {engine_=std::make_unique<flow::Engine>(file.substr(0,file.rfind('/')+1)+"words.tsv");}
        catch(...) {return;}
        // If weights are absent, corrupted or unsupported, use the language model alone.
        try {model_=std::make_unique<flow::Semantic>(file.substr(0,file.rfind('/')+1)+"semantic.bin");}
        catch(...) {model_.reset();}
        try {sentence_=std::make_unique<flow::Sentence>(*engine_);}
        catch(...) {sentence_.reset();}
        initials_.init(instance->eventLoop());
        // For clients without surrounding text, retain only a short-lived
        // category of the last commit within this one input field.
        for(auto type:{EventType::InputContextFocusOut,EventType::InputContextDestroyed,
                      EventType::InputContextReset,EventType::InputContextCapabilityChanged,
                      EventType::InputContextSwitchInputMethod,EventType::InputContextDeleteSurroundingText}) {
            watches_.push_back(instance->watchEvent(type, EventWatcherPhase::PreInputMethod,
                [this](Event &e){
                    auto *field=static_cast<InputContextEvent &>(e).inputContext();
                    if(field==selection_.field)selection_={};
                    if(field==active_)forget();
                    if(field==pending_.field)pending_={};
                }));
        }
        watches_.push_back(instance->watchEvent(EventType::InputContextKeyEvent,
            EventWatcherPhase::PreInputMethod,[this](Event &e) {
                auto &key=static_cast<KeyEvent &>(e);
                if(key.isRelease())return;
                auto sym=key.origKey().sym();
                if(selection_.field!=key.inputContext() || sym==FcitxKey_Escape ||
                   sym==FcitxKey_BackSpace || sym==FcitxKey_Delete ||
                   (sym>=FcitxKey_a && sym<=FcitxKey_z) || sym==FcitxKey_Shift_L ||
                   key.origKey().states().testAny(KeyStates({KeyState::Ctrl,KeyState::Alt,KeyState::Super})))
                    selection_={};
                if(pending_.field!=key.inputContext() || sym==FcitxKey_Escape ||
                   sym==FcitxKey_BackSpace || sym==FcitxKey_Delete ||
                   (sym>=FcitxKey_a && sym<=FcitxKey_z))pending_={};
                if(!active_)return;
                if(active_!=key.inputContext()||sym<FcitxKey_a||sym>FcitxKey_z||
                    key.origKey().states().testAny(KeyStates({KeyState::Ctrl,KeyState::Alt,KeyState::Super})))forget();
            }));
        watches_.push_back(instance->watchEvent(EventType::InputContextCommitString,
            EventWatcherPhase::PreInputMethod,[this,instance](Event &ev){
                forget();
                auto &e=static_cast<CommitStringEvent&>(ev);
                auto *ic=e.inputContext();
                auto selection=std::move(selection_);selection_={};
                auto pending=pending_;pending_={};
                if(protectedField(ic)||instance->inputMethod(ic)!="pinyin")return;
                const auto &str=e.text();
                if(selection.field==ic && Clock::now()<selection.expires){
                    if(!selection.viaFull)initials_.learn(selection.code,str);
                    else if(str.size()==3*selection.code.size() && flow::Ranking::chinese(str))
                        rememberHint(selection.code,str);
                }
                if(pending.field==ic && Clock::now()<pending.expiry &&
                   !str.empty() && str.size()<=36 && digest(str)==pending.original)
                    declined_[next_++%declined_.size()]=pending.signature;
                if(str.empty()||str.size()>72||str.size()%3||!flow::han(str,str.size()-3))return;
                cue_=flow::cue(str);
                active_=ic;until_=Clock::now()+std::chrono::seconds(12);
            }));
        listener_=instance->watchEvent(EventType::InputContextUpdateUI, EventWatcherPhase::PreInputMethod,
            [this,instance](Event &e) {
                auto &update=static_cast<InputContextUpdateUIEvent &>(e);
                if(update.component()!=UserInterfaceComponent::InputPanel)return;
                auto *ic=update.inputContext();
                if(protectedField(ic)||instance->inputMethod(ic)!="pinyin")return;
                auto &panel=ic->inputPanel();
                auto list=std::dynamic_pointer_cast<CommonCandidateList>(panel.candidateList());
                if(!list||list->empty()||list->globalCursorIndex()!=0||!panel.auxUp().empty()||
                    !panel.auxDown().empty()||dynamic_cast<const Correction*>(&list->candidate(0)))return;
                const Text &t=panel.clientPreedit().empty()?panel.preedit():panel.clientPreedit();
                if(t.empty())return;
                auto pre=t.toString();
                if(t.cursor()>=0 && size_t(t.cursor())!=pre.size())return;
                auto top=list->candidate(0).text().toString();
                string l,r;
                bool available=ic->capabilityFlags().test(CapabilityFlag::SurroundingText)&&nearby(ic,l,r);
                auto fallback=(!available && active_==ic && Clock::now()<until_)?cue_:flow::Cue::Neutral;
                // Avoid reordering on cursor movement, mouse hover or UI refresh.
                if(lastList_.lock()==list)return;
                lastList_=list;
                pending_={};
                string raw=pre;
                raw.erase(std::remove(raw.begin(),raw.end(),' '),raw.end());
                rankCandidates(ic,list,pre,raw,top,l,r,fallback);
                // Add a shortcut only after ordinary ranking and personal
                // preferences have settled. Space keeps its original action.
                offerEmoji(*list,flow::emojiFor(raw),raw);
            });
    }
private:
    void rankCandidates(InputContext *ic,const std::shared_ptr<CommonCandidateList> &list,
                        const string &pre,const string &raw,const string &top,
                        const string &l,const string &r,flow::Cue fallback){
        // Keep the previous rules' original, shorter window.
        const auto left=l.size()>24 ? l.substr(l.size()-24) : l;
        const auto right=r.substr(0,12);
        auto choice=flow::contextual(*engine_,pre,top,left,right,fallback);
        // Strong contextual rules still win. Neutral initial codes
        // use an independent preference, never displacing full Pinyin.
        selection_={};
        auto code=flow::Initials::parse(pre);
        const bool ellipsis=flow::is(raw,{"slh","shenglvehao","shengluehao","shenglvhao","slhao","shenglh"});
        const bool literalCode=raw.size()>=3 && raw.size()<=8 &&
            raw.find_first_not_of("bcdfghjklmnpqrstvwxyz")==string::npos;
        // With sh/ch/zh the raw initials may cover one more character
        // than libime's current segmentation. Honour both preferences.
        if(literalCode && raw!=code && !initials_.preferred(raw).empty())
            code=raw;
        if(!code.empty() && (choice.label.empty() || choice.slot>0)){
            selection_={ic,code,Clock::now()+std::chrono::seconds(60)};
            const auto &wanted=initials_.preferred(code);
            auto hint=wanted.empty() && code.size()>=3?hintFor(code):0;
            if(!wanted.empty()||hint){
                for(int i=0;i<std::min(hint?24:128,list->totalSize());++i){
                    const auto &candidate=list->candidateFromAll(i);
                    if(candidate.isPlaceHolder())continue;
                    const auto text=candidate.text().toString();
                    if(text.size()!=code.size()*3)continue;
                    if(hint ? digest(code+"|"+text)!=hint : text!=wanted)continue;
                    if(i>0){list->move(i,0);list->setGlobalCursorIndex(0);}
                    if(!ellipsis)return;
                    break;
                }
            }
        }else if(code.empty()){
            auto key=fullKey(pre);
            if(!key.empty() && initials_.preferred(key).empty())
                selection_={ic,std::move(key),Clock::now()+std::chrono::seconds(60),true};
        }
        if(ellipsis){
            if(top!="……"){
                list->insert(std::min(1,list->size()),std::make_unique<Correction>("……"));
                list->setGlobalCursorIndex(0);
            }
            return;
        }
        string learnCode;
        if(choice.label.empty() && sentence_){
            auto proposed=sentence_->propose(pre,top,l,r);
            if(!proposed.label.empty()){
                if(literalCode && proposed.label.size()==raw.size()*3){
                    learnCode=raw;
                    if(initials_.preferred(raw)==proposed.label)proposed.slot=0;
                }
                if(!proposed.slot && !permit(ic,pre,l,r,top,proposed.label))return;
                choice=std::move(proposed);
            }
        }
        if(choice.label.empty())choice={engine_->correct(pre,top,left,right),0,false};
        if(choice.label.empty()){
            // Prefer native actions so selections train the existing dictionary.
            // Only a high-confidence internal substitution may add a new candidate.
            if(pre.size()<2 || list->totalSize()<2 || list->currentPage()!=0)return;
            std::vector<string> opts{top};
            for(int k=1;k<std::min(7,list->totalSize());k++)
                opts.push_back(list->candidateFromAll(k).text().toString());
            const flow::Ranking rank{*engine_,model_.get()};
            string rescue;
            int index=rank.best(pre,opts,l,r,&rescue);
            if(index>0){
                if(!permit(ic,pre,l,r,top,opts[index]))return;
                list->move(index,0);
                list->setGlobalCursorIndex(0);
            }
            if(rescue.empty()||!permit(ic,pre,l,r,top,rescue))return;
            choice={rescue,0,false};
        }
        auto &fixed=choice.label;
        if(fixed.empty()||fixed==top)return;
        const int slot=std::min(choice.slot,list->size());
        int found=-1;
        const int limit=std::min(list->totalSize(),choice.native ? (learnCode.empty()?768:64) : 7);
        for(int i=1;i<limit;i++)if(list->candidateFromAll(i).text().toString()==fixed){
            found=i;break;
        }
        if(found==slot && (learnCode.empty() || code==learnCode))return;
        // Only native, complete candidates are moved. Preserve their
        // own actions so libime can learn from explicit confirmation.
        if(choice.native && found>0 && fixed.size()==3u*size_t(1+std::count(pre.begin(),pre.end(),' '))) {
            list->move(found,slot);
        } else {
            if(found>0)list->remove(found);
            std::function<void()> confirmed;
            if(!learnCode.empty()){
                confirmed=[this,learnCode,fixed]{
                    initials_.learn(learnCode,fixed);
                };
            }
            list->insert(slot,std::make_unique<Correction>(fixed,std::move(confirmed)));
        }
        list->setGlobalCursorIndex(0);
    }
};
class LocalFactory final:public AddonFactory {
public:
    AddonInstance *create(AddonManager *manager) override {return new LocalCorrection(manager->instance());}
};
}
FCITX_ADDON_FACTORY(LocalFactory)
