// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "core.h"
#include <cstdint>
#include <array>
#include <stdexcept>
#include <limits>
#include <string_view>
#if defined(__x86_64__)
#include <immintrin.h>
#endif
namespace flow {
// A bounded, synchronous masked-LM scorer. Only compares the proposed tokens,
// never generates text, never holds references to a user's document.
class Semantic {
    using Buf=vector<float>;
    struct Matrix { Buf w,b; };
    struct Norm { Buf g,b; };
    struct Block { Matrix q,k,v,out,up,down; Norm n1,n2; };
    std::array<uint16_t,65536> ids{};
    int d=0;
    Buf word,bias,position,type;
    Norm first,last;
    Matrix transform;
    vector<Block> layers;
    static int code(std::string_view s,size_t i) {
        return ((s[i]&15)<<12)|((s[i+1]&63)<<6)|(s[i+2]&63);
    }
    static void norm(float *x,int d,const Norm &n){
        float avg=0,var=0;
        for(int k=0;k<d;k++)avg+=x[k];
        avg/=d;
        for(int k=0;k<d;k++)var+=(x[k]-avg)*(x[k]-avg);
        float scale=1/std::sqrt(var/d+1e-12f);
        for(int k=0;k<d;k++)x[k]=(x[k]-avg)*scale*n.g[k]+n.b[k];
    }
    static float gelu(float x){
        // Approximate Gaussian CDF with a bounded rational tanh.
        if(x>=5)return x;
        if(x<=-5)return 0;
        float u=.79788456f*x*(1+.044715f*x*x),z=u*u;
        float t=u*(135135+z*(17325+z*(378+z)))/(135135+z*(62370+z*(3150+28*z)));
        return x*.5f*(1+t);
    }
#if defined(__x86_64__)
    // Dimensions and strides are checked on load. Process 4 tokens x 16 outputs
    // at a time, loading each row of weights only once per tile.
    __attribute__((target("avx2,fma")))
    static void dense(const float *x,float *y,const Matrix &m,int rows,int a,int b) {
        for(int i=0;i<rows;i+=4){
            int count=std::min(4,rows-i);
            const float *xx[4];
            for(int r=0;r<4;++r)xx[r]=x+(i+std::min(r,count-1))*a;
            for(int j=0;j<b;j+=16){
                __m256 u[4],v[4];
                for(int r=0;r<4;r++){
                    u[r]=_mm256_loadu_ps(m.b.data()+j);
                    v[r]=_mm256_loadu_ps(m.b.data()+j+8);
                }
                for(int k=0;k<a;k++){
                    const float *w=m.w.data()+j*a+k*16;
                    auto lo=_mm256_loadu_ps(w),hi=_mm256_loadu_ps(w+8);
                    for(int r=0;r<4;r++){
                        auto s=_mm256_set1_ps(xx[r][k]);
                        u[r]=_mm256_fmadd_ps(s,lo,u[r]);
                        v[r]=_mm256_fmadd_ps(s,hi,v[r]);
                    }
                }
                for(int r=0;r<count;r++){
                    _mm256_storeu_ps(y+(i+r)*b+j,u[r]);
                    _mm256_storeu_ps(y+(i+r)*b+j+8,v[r]);
                }
            }
        }
    }
#else
    static void dense(const float*,float*,const Matrix&,int,int,int){}
#endif
    void run(Buf &x,int length,int start,int width,Buf &hidden) const {
        int size=length*d;
        Buf q(size),k(size),v(size),tmp(size),wide(4*size);
        for(const auto &layer:layers){
            dense(x.data(),q.data(),layer.q,length,d,d);
            dense(x.data(),k.data(),layer.k,length,d,d);
            dense(x.data(),v.data(),layer.v,length,d,d);
            std::fill(tmp.begin(),tmp.end(),0);
            for(int row=0;row<length;row++)for(int head=0;head<d;head+=64){
                float weights[MaxTokens],highest=-std::numeric_limits<float>::infinity();
                int off=row*d+head;
                for(int j=0;j<length;j++){
                    float t=0;
                    for(int i=0;i<64;i++)t+=q[off+i]*k[j*d+head+i];
                    weights[j]=t*.125f;highest=std::max(highest,weights[j]);
                }
                float sum=0;
                for(int j=0;j<length;j++)sum+=(weights[j]=std::exp(weights[j]-highest));
                for(int j=0;j<length;j++){
                    float factor=weights[j]/sum;
                    for(int i=0;i<64;i++)tmp[off+i]+=factor*v[j*d+head+i];
                }
            }
            dense(tmp.data(),q.data(),layer.out,length,d,d);
            for(int i=0;i<size;i++)x[i]+=q[i];
            for(int i=0;i<size;i+=d)norm(x.data()+i,d,layer.n1);
            dense(x.data(),wide.data(),layer.up,length,d,4*d);
            for(float &f:wide)f=gelu(f);
            dense(wide.data(),tmp.data(),layer.down,length,4*d,d);
            for(int i=0;i<size;i++)x[i]+=tmp[i];
            for(int i=0;i<size;i+=d)norm(x.data()+i,d,layer.n2);
        }
        dense(x.data()+start*d,hidden.data(),transform,width,d,d);
        for(float &f:hidden)f=gelu(f);
        for(int p=0;p<width;p++)norm(hidden.data()+p*d,d,last);
    }
public:
    static constexpr int MaxTokens=32;
    explicit Semantic(const string &file) {
#if defined(__x86_64__)
        if(!__builtin_cpu_supports("avx2")||!__builtin_cpu_supports("fma"))
#endif
            throw std::runtime_error("unsupported CPU");
        std::ifstream f(file,std::ios::binary);
        f.exceptions(std::ios::badbit|std::ios::failbit);
        char magic[4];uint32_t dim,n,vocab;
        auto read=[&](auto *p,size_t len=1){f.read(reinterpret_cast<char*>(p),len*sizeof(*p));};
        read(magic,4);read(&dim);read(&n);read(&vocab);
        if(std::string_view(magic,4)!="FP03" || !((dim==128&&n==2)||(dim==256&&n==4)) || vocab!=7325)
            throw std::runtime_error("unknown weights");
        d=dim;
        for(unsigned i=0;i<vocab;i++){
            uint16_t token;read(&token);
            if(i>=4)ids[token]=i;
        }
        auto tensor=[&](Buf &a,int len){a.resize(len);read(a.data(),len);};
        auto denseIn=[&](Matrix &m,int a,int b){// Pack each output tile contiguously for sequential reads by dense().
            Buf temp;tensor(temp,a*b);m.w.resize(a*b);tensor(m.b,b);
            for(int j=0;j<b;j+=16)for(int k=0;k<a;k++)
                std::copy_n(temp.data()+k*b+j,16,m.w.data()+j*a+k*16);};
        auto normIn=[&](Norm &layer){tensor(layer.g,d);tensor(layer.b,d);};
        tensor(word,vocab*d);tensor(bias,vocab);tensor(position,512*d);tensor(type,2*d);normIn(first);
        layers.resize(n);
        for(auto &layer:layers){
            for(auto m:{&layer.q,&layer.k,&layer.v,&layer.out})denseIn(*m,d,d);
            normIn(layer.n1);denseIn(layer.up,d,4*d);denseIn(layer.down,4*d,d);normIn(layer.n2);
        }
        denseIn(transform,d,d);normIn(last);
        if(f.peek()!=std::char_traits<char>::eof())throw std::runtime_error("trailing data");
    }
    bool known(const string &term)const {
        for(size_t i=0;i<term.size();i+=3)
            if(!han(term,i)||!ids[code(term,i)])return false;
        return !term.empty();
    }
    // Each string consists of aligned three-byte Hanzi. The same masked context
    // is encoded once for every competing spelling, independent of list length.
    Buf score(const string &left,const string &right,const vector<string>&terms)const{
        if(terms.empty() || terms.front().empty() || terms.front().size()>9)return {};
        int width=terms.front().size()/3;
        if(!width || left.size()%3 || right.size()%3)return {};
        vector<int> tokens{1};
        auto add=[&](const string &s){for(size_t p=0;p<s.size();p+=3)tokens.push_back(ids[code(s,p)]);};
        add(left);
        int start=tokens.size();tokens.insert(tokens.end(),width,3);
        add(right);tokens.push_back(2);
        int size=tokens.size();
        if(size>MaxTokens)return {};
        Buf x(size*d),hidden(width*d);
        for(int i=0;i<size;i++){
            float *p=x.data()+i*d;
            for(int j=0;j<d;j++)p[j]=word[tokens[i]*d+j]+position[i*d+j]+type[j];
            norm(p,d,first);
        }
        run(x,size,start,width,hidden);
        Buf out;
        for(const auto &term:terms){
            if(term.size()!=3u*width)return {};
            float score=0;
            for(int i=0;i<width;i++){
                int token=ids[code(term,i*3)];if(!token)return {};
                score+=bias[token];
                for(int j=0;j<d;j++)score+=hidden[i*d+j]*word[token*d+j];
            }
            if(!std::isfinite(score))return {};
            out.push_back(score);
        }
        return out;
    }
};
} // namespace flow
