// C++17. All decisions depend only on Problem, state and the public clock.
// The hidden part of an input row never enters Planner.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>
#include <unordered_map>
#include <iostream>
#include <sstream>
#include <iomanip>
#include <chrono>
#include <numeric>
namespace crossing {
using namespace std;
using Mask = unsigned;
constexpr int N=6, A=2*N, T=200, D=80, INF=100000;
constexpr double eps=1.e-11;
struct Output { int y, weight; };
struct Local { int lo; vector<Output> law; };
struct Problem {
    int block,trial,pitch,n,b,fee,due,jitter;
    int start=40;
    array<Local,A> tile{};
    int a() const {return 2*n;}
    double success(int t) const {
        if(!jitter) return double(t<=due);
        return clamp(double(due-t+jitter+1)/(2*jitter+1),0.,1.);
    }
};
struct Replay {
    int noise;
    array<int,A> y{};
    bool load(istream &in,Problem &p){
        if(!(in>>p.block>>p.trial>>p.pitch>>p.n>>p.b>>p.fee>>p.due>>p.jitter))return false;
        if(p.n>N||p.b>A||p.n<=0||p.b<0||p.fee<0)throw runtime_error("Bad dimensions");
        for(int i=0;i<p.a();++i){
            auto &r=p.tile[i];int m;in>>r.lo>>m;
            if(m<=0||m>100)throw runtime_error("Bad local support");
            r.law.resize(m);
            for(auto &v:r.law) in>>v.y>>v.weight;
        }
        in>>noise;
        for(int i=0;i<p.a();++i)in>>y[i];
        if(!in)throw runtime_error("Truncated row");
        return true;
    }
};
struct Terminal {
    int time=0;
    Mask code=0;
};
struct Value {
    double p=0,reads=0,time=0;
    int q=-1;
    void add(const Value &r,double mass){
        p+=mass*r.p; reads+=mass*r.reads; time+=mass*r.time;
    }
};
inline bool better(const Value &v,const Value &x){
    if(abs(v.p-x.p)>eps)return v.p>x.p;
    if(abs(v.reads-x.reads)>eps)return v.reads<x.reads;
    if(abs(v.time-x.time)>1.e-7)return v.time<x.time;
    return v.q<x.q;
}
inline int pop(Mask m){
    int x=0;
    while(m){x++;m&=m-1;}
    return x;
}
// For offset -18,0,+18, compare each slider to its own side of the load.
// M=34.04 mm outward-rounded. All dimensions in the predicate are .01 mm.
inline bool clears(int y,int offset,int t){
    return (16-offset>30) || 100*(y-offset)>3404+4*t;
}
inline int stage(int t,int a,int b){
    if(clears(a,0,t)&&clears(b,0,t))return 0;
    if(clears(a,18,t+40)&&clears(b,-18,t+40))return 1;
    if(clears(a,-18,t+40)&&clears(b,18,t+40))return 2;
    return 3;
}
inline int delay(int choice){return choice==0?0:(choice==3?160:80);}
using Y=array<int,A>;
inline Terminal dispatch(const Problem &p,const Y &current,int k){
    Terminal out{p.start+k*p.fee,0};
    for(int i=0;i<p.n;++i){
        int u=stage(out.time,current[2*i],current[2*i+1]);
        out.code|=Mask(u)<<(2*i);
        out.time+=T+delay(u);
    }
    return out;
}

struct Counter {
    uint64_t nodes=0,expanded=0,pruned=0,terminal=0,branches=0,memo=0,dead=0;
};
struct Atom {int y; double prob;};
struct Planner {
    const Problem &p;
    bool bound=true, cache=true;
    Y y{},hi{};
    array<vector<Atom>,A> law;
    array<array<uint64_t,201>,A> keys{};
    Mask informative=0;
    Counter counts{};
    unordered_map<uint64_t,Value> memo;
    vector<int> order;
    int cap;
    explicit Planner(const Problem &p,bool merge=true,bool bound=true,bool cache=true)
        :p(p),bound(bound),cache(cache),cap(p.b){
        for(int i=0;i<p.a();++i){
            auto &tile=p.tile[i]; int last=-1,mark=-1,sum=0;
            for(auto r:tile.law)sum+=r.weight;
            if(tile.law.front().y!=tile.lo||sum<=0)throw runtime_error("Invalid law");
            // The tests below are nested in y. Equal ranks imply equal truth
            // values for every achievable arrival and every low primitive.
            vector<int> ranks;
            if(merge){
                int j=i/2;
                for(int k=1;k<=p.b;++k)
                    for(int h=0;h<=2*j;++h){
                        int t=p.start+k*p.fee+j*T+h*D;
                        for(int off:{-18,0,18})ranks.push_back(3404+4*(t+(off?40:0))+100*off);
                    }
                sort(ranks.begin(),ranks.end());
            }
            for(auto r:tile.law){
                if(r.y<0||r.y>200||r.weight<=0)throw runtime_error("Invalid clearance");
                int rank=merge?int(lower_bound(ranks.begin(),ranks.end(),100*r.y)-ranks.begin()):r.y;
                if(rank!=last){
                    last=rank;mark=r.y;
                    law[i].push_back({r.y,0.});
                    if(law[i].size()>31&&cache)throw runtime_error("Increase key width");
                }
                int id=int(law[i].size());
                keys[i][mark]=uint64_t(id)<<(5*i);
                law[i].back().prob+=double(r.weight)/sum;
            }
            hi[i]=law[i].back().y;
            y[i]=tile.lo;
            if(hi[i]>tile.lo)informative|=Mask(1)<<i;
        }
    }
    Value stop(int k){
        ++counts.terminal;
        int end=dispatch(p,y,k).time;
        return {p.success(end),double(k),double(end),-1};
    }
    // Earliest reachable finish over all favorable answers and allocations
    // of exactly r further reads. dp[c] is the best arrival at this cell
    // after c reads from the prefix, with the entire r charged at dispatch.
    int optimistic(int k,Mask avail,int r){
        int dp[A+1],next[A+1];
        fill(dp,dp+r+1,INF);
        dp[0]=p.start+(k+r)*p.fee;
        for(int i=0;i<p.n;++i){
            int a=2*i,b=a+1;
            fill(next,next+r+1,INF);
            int options=(avail>>a)&3;
            for(int m=0;m<=options;++m){
                if(m&~options)continue;
                int cost=(m==3?2:(m?1:0));
                int u=m&1?hi[a]:y[a],v=m&2?hi[b]:y[b];
                for(int j=0;j+cost<=r;++j)if(dp[j]<INF){
                    next[j+cost]=min(next[j+cost],dp[j]+T+delay(stage(dp[j],u,v)));
                }
            }
            copy(next,next+r+1,dp);
        }
        return dp[r];
    }
    bool dead(int k,Mask avail,double base,int limit){
        if(base>1-eps||k==limit||!avail)return true;
        if(!bound)return false;
        int rmax=min(limit-k,pop(avail));
        for(int r=1;r<=rmax;r++)
            if(p.success(optimistic(k,avail,r))>base+eps)return false;
        ++counts.pruned;
        return true;
    }
    Value solve(int k,Mask avail,uint64_t key,int limit){
        counts.nodes++;
        if(cache&&k>0&&k<limit){
            auto it=memo.find(key);
            if(it!=memo.end()){++counts.memo;return it->second;}
        }
        auto s=stop(k);
        if(dead(k,avail,s.p,limit))return s;
        ++counts.expanded;
        Value ans=s;
        for(int i=0;i<p.a();++i)if(avail&(Mask(1)<<i)){
            int was=y[i];
            Value curr{};curr.q=i;
            for(auto z:law[i]){
                ++counts.branches;
                y[i]=z.y;
                Value child=solve(k+1,avail^(Mask(1)<<i),key|keys[i][z.y],limit);
                curr.add(child,z.prob);
            }
            y[i]=was;
            if(better(curr,ans))ans=curr;
        }
        if(cache&&k>0&&k<limit)memo.emplace(key,ans);
        return ans;
    }
    // A prescribed order can stop optimally after any prefix. The choice
    // of that order maximizes its complete pre-observation expected value.
    Value fixed(int k){
        auto s=stop(k);
        if(k>=int(order.size())||s.p>1-eps)return s;
        int i=order[k],old=y[i];
        Value cur{};cur.q=i;
        for(auto z:law[i]){
            y[i]=z.y;
            cur.add(fixed(k+1),z.prob);
        }
        y[i]=old;
        return better(cur,s)?cur:s;
    }
    void permute(int k,Mask avail,Value &x,vector<int>&out){
        if(k==cap||avail==0){
            auto v=fixed(0);
            if(better(v,x)){x=v;out=order;}
            return;
        }
        for(int i=0;i<p.a();++i)if(avail&(Mask(1)<<i)){
            order.push_back(i);
            permute(k+1,avail^(Mask(1)<<i),x,out);
            order.pop_back();
        }
    }
    Value best_order(){
        Value best=stop(0);
        vector<int> pick;
        if(!dead(0,informative,best.p,cap))permute(0,informative,best,pick);
        order=pick;
        return best;
    }
};
}
