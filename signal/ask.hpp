// Exact two-question planning for finite independent reply laws.
// Each answer is a bit. A message must justify the motion for every
// supported state consistent with that answer. Only the observation side
// has access to the raw symbol. No motion truth is revealed to the planner.
#pragma once
#include "../fork/bank.hpp"
#include <algorithm>
#include <numeric>
#include <map>
#include <limits>
#include <tuple>

namespace binary {
using namespace forkbank;
using Mask = uint64_t;
constexpr int S = 5;
inline Mask unit(int i) { return Mask(1)<<i; }
inline bool fits(Mask m, int z) {return m&unit(z);}
inline bool contains(Mask m,Mask s){return (m&s)==s;}
inline int pop(Mask m){return __builtin_popcountll(m);}
inline int low(Mask m){return __builtin_ctzll(m);}

struct Motion {
    int ms=0, y=0;  // dispatch included
    array<Mask,S> valid{};
    int need=0;
};
struct Setup {
    array<Mask,S> all;
    array<vector<int>,S> mass;
    array<int,S> total{};
    vector<Motion> actions[3];
    int due=0, jitter=0;
    int score(int t) const {return clamp(due+jitter+1-t,0,2*jitter+1);}
    int sum(int site, Mask m)const {
        int ans=0;
        while(m){ans+=mass[site][low(m)];m&=m-1;}
        return ans;
    }
    void add(int t, Motion a) {
        a.need=0;
        for(int i=0;i<S;++i){
            if(!a.valid[i])return;
            if(a.valid[i]!=all[i])a.need |= 1<<i;
        }
        actions[t].push_back(a);
    }
    // Remove routes dominated in every information state.
    void finalize(){
        for(auto &v: actions){
            stable_sort(v.begin(),v.end(),[](const Motion&a,const Motion&b){
                return make_pair(a.ms,a.y)<make_pair(b.ms,b.y);
            });
            vector<Motion> keep;
            for(auto &a:v){
                bool ruled=false;
                for(auto &b:keep){
                    if((b.need&a.need)!=b.need)continue;
                    bool ok=true;
                    for(int k=b.need;k;k&=k-1){
                        int i=low(k);
                        if(!contains(b.valid[i],a.valid[i])){ok=false;break;}
                    }
                    if(ok){ruled=true;break;}
                }
                if(ruled)continue;
                keep.push_back(a);
                if(a.need==0)break;
            }
            if(keep.empty()||keep.back().need)throw runtime_error("no unconditional alternative");
            v.swap(keep);
        }
    }
};

struct Utility {
    double p=-1,r=0,t=0;
    Utility operator+(const Utility &a) const {return {p+a.p,r+a.r,t+a.t};}
    Utility operator*(double a) const {return {p*a,r*a,t*a};}
};
inline bool better(Utility a,Utility b){
    if(abs(a.p-b.p)>1.e-11)return a.p>b.p;
    if(abs(a.r-b.r)>1.e-11)return a.r<b.r;
    return a.t<b.t-1.e-8;
}
inline Utility val(const Setup &p,const Motion &m,int k){
    return {double(p.score(m.ms))/(2*p.jitter+1),double(k),double(m.ms)};
}

// A branch is either a stop or a second question with two terminal
// actions. For a distinct second site its value is constant on support.
// With repeated sites the first bit restricts the second bit's domain.
struct Branch {
    Mask support=0;
    int j=-1;
    Mask question=0;
    Motion yes,no;
    Utility mean;
};
struct Plan2 {
    Utility mean;
    int i=-1;
    Mask question=0;
    Branch yes,no;
};
struct Play {
    int i,j,ms,y,win;
    Mask q1,q2;
};
inline Play act(const Setup &p,const Plan2 &plan,const Hidden &h){
    int i=plan.i;
    auto &b=i<0||fits(plan.question,h.z[i])?plan.yes:plan.no;
    auto &a=b.j<0||fits(b.question,h.z[b.j])?b.yes:b.no;
    for(int k=0;k<S;++k){
        if(!fits(a.valid[k],h.z[k]))throw runtime_error("invalid dispatch");
    }
    return {i,b.j,a.ms,a.y,int(a.ms+h.noise<=p.due),plan.question,b.question};
}

inline Plan2 initial(const Setup&p){
    Motion a=p.actions[0].back();
    Utility v=val(p,a,0);
    Branch stop{0,-1,0,a,a,v};
    return {v,-1,0,stop,stop};
}
inline void improve(Plan2 &best,const Plan2 &v){if(better(v.mean,best.mean))best=v;}

// Preserve the best constant continuation for each admissible root set.
// 'partner' restricts the non-stop branches to this second address.
inline vector<Branch> branches(const Setup &p,int i,int partner=-1,bool raw=false){
    vector<Branch> options;
    auto emit=[&](const Branch &b){
        if(!b.support)return;
        if(!raw)for(auto &a:options)if(a.support==b.support){
            if(better(b.mean,a.mean))a=b;
            return;
        }
        options.push_back(b);
    };
    for(auto &a:p.actions[1])if(!(a.need&~(1<<i)))
        emit({a.valid[i],-1,0,a,a,val(p,a,1)});
    for(int j=0;j<S;++j)if(i!=j&&(partner==-1||partner==j)){
        vector<const Motion*> list;
        int avail=(1<<i)|(1<<j);
        for(auto &a:p.actions[2])if(!(a.need&~avail))list.push_back(&a);
        for(size_t x=0;x<list.size();++x){
            auto &a=*list[x];
            // A second question with only one used reply is dominated
            // by dispatching that same trajectory at clock one.
            if(a.valid[j]==p.all[j])continue;
            for(size_t y=x+1;y<list.size();++y){
                auto &b=*list[y];
                if((a.valid[j]|b.valid[j])!=p.all[j])continue;
                Mask m=a.valid[i]&b.valid[i];
                if(!m)continue;
                double w=double(p.sum(j,a.valid[j]))/p.total[j];
                emit({m,j,a.valid[j],a,b,val(p,a,2)*w+val(p,b,2)*(1-w)});
            }
        }
    }
    return options;
}

inline Plan2 constant_pair(const Setup&p,int i,const Branch&a,const Branch&b,Mask question){
    int num=p.sum(i,question);
    double w=double(num)/p.total[i];
    return {a.mean*w+b.mean*(1-w),i,question,a,b};
}
inline Plan2 pair(const Setup&p,int i,const vector<Branch>&opts,Mask cut=0,bool force=false){
    Plan2 best=initial(p);
    for(size_t x=0;x<opts.size();++x){
        const auto&a=opts[x];
        for(size_t y=x;y<opts.size();++y){
            const auto&b=opts[y];
            if((a.support|b.support)!=p.all[i])continue;
            if(force){
                if(contains(a.support,cut)&&contains(b.support,p.all[i]^cut))
                    improve(best,constant_pair(p,i,a,b,cut));
                if(contains(b.support,cut)&&contains(a.support,p.all[i]^cut))
                    improve(best,constant_pair(p,i,b,a,cut));
            }else{
                Mask m=better(b.mean,a.mean)?(p.all[i]^b.support):a.support;
                improve(best,constant_pair(p,i,a,b,m));
            }
        }
    }
    return best;
}

// Add the option to ask a second question of the first site.
inline Plan2 repeat(const Setup&p,int i,vector<Branch> opts,const Plan2 &distinct){
    Plan2 ans=distinct;
    vector<const Motion*> list;
    for(auto &a:p.actions[2])if(!(a.need&~(1<<i)))list.push_back(&a);
    size_t n=opts.size();
    for(size_t x=0;x<list.size();++x)for(size_t y=x+1;y<list.size();++y){
        auto&a=*list[x];auto&b=*list[y];
        if(contains(a.valid[i],b.valid[i])||contains(b.valid[i],a.valid[i]))continue;
        opts.push_back({a.valid[i]|b.valid[i],i,a.valid[i],a,b,{}});
    }
    auto utility=[&](const Branch&v,int z){
        return v.j!=i ? v.mean : val(p,fits(v.question,z)?v.yes:v.no,2);
    };
    for(size_t x=n;x<opts.size();++x)for(size_t y=0;y<=x;++y){
        auto &a=opts[x],&b=opts[y];
        if((a.support|b.support)!=p.all[i])continue;
        Utility total{0,0,0};
        Mask mask=0;
        for(size_t z=0;z<p.mass[i].size();++z){
            Utility u=utility(a,z),v=utility(b,z);
            bool left=!fits(b.support,z)||(fits(a.support,z)&&better(u,v));
            if(left)mask|=unit(z);
            total=total+(left?u:v)*p.mass[i][z];
        }
        improve(ans,{total*(1./p.total[i]),i,mask,a,b});
    }
    return ans;
}

// Full replies. This also checks a protocol with a binary first answer
// and unrestricted replies from the second site.
struct Reference {
    Utility fixed,adaptive,binary_first,binary_last;
};
inline Reference reference(const Setup &p){
    Utility base=initial(p).mean;
    Reference best{base,base,base,base};
    for(int i=0;i<S;++i){
        vector<Mask> blocks;
        auto append=[&](Mask s){
            if(s&&find(blocks.begin(),blocks.end(),s)==blocks.end())blocks.push_back(s);
        };
        append(p.all[i]);
        for(int k=1;k<=2;++k)for(auto&a:p.actions[k]){
            size_t n=blocks.size();
            for(size_t z=0;z<n;++z)append(blocks[z]&a.valid[i]);
        }
        auto opts=branches(p,i);
        Utility plans[S],joint{0,0,0},last{0,0,0};
        for(auto&v:plans)v={0,0,0};
        vector<Utility> value;
        for(Mask m:blocks){
            Utility stop;
            for(auto &a:p.actions[1])if(!(a.need&~(1<<i))&&contains(a.valid[i],m)){
                stop=val(p,a,1);break;
            }
            Utility opt=stop;
            for(int j=0;j<S;++j)if(i!=j){
                Mask rest=p.all[j];
                Utility v{0,0,0};
                for(auto &a:p.actions[2]){
                    if(a.need & ~((1<<i)|(1<<j)) || !contains(a.valid[i],m))continue;
                    Mask yes=rest & a.valid[j];
                    if(yes)v=v+val(p,a,2)*p.sum(j,yes);
                    rest^=yes;
                    if(!rest)break;
                }
                v=v*(1./p.total[j]);
                if(!better(v,stop))v=stop;
                if(better(v,opt))opt=v;
            }
            value.push_back(opt);
        }
        for(size_t x=0;x<blocks.size();++x)for(size_t y=x;y<blocks.size();++y){
            if((blocks[x]|blocks[y])!=p.all[i])continue;
            bool pref=better(value[x],value[y]);
            double f=double(p.sum(i,blocks[pref?x:y]))/p.total[i];
            auto v=value[pref?x:y]*f+value[pref?y:x]*(1-f);
            if(better(v,best.binary_first))best.binary_first=v;
        }
        for(size_t z=0;z<p.mass[i].size();++z){
            double weight=double(p.mass[i][z])/p.total[i];
            Utility stop;
            for(auto&a:p.actions[1])if(!(a.need&~(1<<i))&&fits(a.valid[i],z)){
                stop=val(p,a,1);break;
            }
            Utility u=stop;
            for(int j=0;j<S;++j)if(i!=j){
                Mask rest=p.all[j];
                Utility v{0,0,0};
                for(auto&a:p.actions[2]){
                    if(a.need&~((1<<i)|(1<<j))||!fits(a.valid[i],z))continue;
                    Mask yes=rest&a.valid[j];
                    if(yes)v=v+val(p,a,2)*p.sum(j,yes);
                    rest^=yes;
                    if(!rest)break;
                }
                v=v*(1./p.total[j]);
                if(!better(v,stop))v=stop;
                if(better(v,u))u=v;
                plans[j]=plans[j]+v*weight;
            }
            joint=joint+u*weight;
            u=stop;
            for(auto &v:opts)if(fits(v.support,z)&&better(v.mean,u))u=v.mean;
            last=last+u*weight;
        }
        for(int j=0;j<S;++j)if(i!=j&&better(plans[j],best.fixed))best.fixed=plans[j];
        if(better(joint,best.adaptive))best.adaptive=joint;
        if(better(last,best.binary_last))best.binary_last=last;
    }
    return best;
}
} // namespace binary
