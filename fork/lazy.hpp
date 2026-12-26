#pragma once
#include "shortlist.hpp"
// Preserve probability, expected spending, finish time and deterministic
// address ties. Compute a new ranking only if its certified upper bound
// can tie or beat the best remaining local action.
namespace forkbank {
struct Trigger{int could=0, unresolved=0, ranks=0, direct=0;};
inline Plan lazy(Solver&s,Trigger*info=nullptr){
    auto &p=s.p;
    auto &x=s.x;
    Plan ans{s.base(),{}};
    if(ans.v.p>=1-EPS)return ans;
    int b1=winner(p,x,1),b2=winner(p,x,2);
    double b=stop(p,2,b2).p;
    array<Ranked,N+1> rank;
    bool ready[N+1]{};
    // Access in the free evidence state. Leave a realized pivot unchanged.
    auto build=[&](int g,int i){
        if(ready[g+1])return;
        if(info)++info->ranks;
        auto &top=rank[g+1];
        Span prev=x[i];
        x[i]=p.cell[i].prior;
        for(int j=0;j<=p.L;++j)top.add(s.last(j,g).value);
        x[i]=prev;
        ready[g+1]=true;
    };
    auto advance=[&](int i,int k,int g){
        for(int a=max(0,i-1);a<=min(i,p.L-1);++a)
            if(p.rest(a)<p.rest(g)&&pass(p,a,x,k))g=a;
        return g;
    };
    build(b2,0);
    for(int i=0;i<=p.L;++i){
        Val baseline=rank[b2+1].outside(i);
        Val a{0,0,0,i};
        int edges[16]{},n=0;
        const auto &u=s.h[i];
        for(const auto&r:u.groups){
            x[i]=r.x;
            auto best=stop(p,1,advance(i,1,b1));
            if(best.p<1-EPS){
                int g=advance(i,2,b2);
                for(int j:{i-1,i+1})if(j>=0&&j<=p.L){
                    auto v=s.last(j,g).value;
                    if(better(v,best))best=v;
                }
                if(baseline.q>=0){
                    if(info)++info->could;
                    Val far=baseline;
                    if(p.rest(g)!=p.rest(b2)){
                        if(info)++info->direct;
                        double xg=stop(p,2,g).p;
                        double hi=b>=1-EPS?1:baseline.p+(1-baseline.p)*(xg-b)/(1-b);
                        if(hi+EPS<best.p||(best.q<0&&hi<=best.p+EPS/2))far.q=-1;
                        else {
                            if(info)++info->unresolved;
                            build(g,i);
                            far=rank[g+1].outside(i);
                        }
                    }
                    if(far.q>=0&&better(far,best))best=far;
                }
            }
            edges[n++]=best.q;
            a.add(best,double(r.w)/u.total);
        }
        x[i]=p.cell[i].prior;
        if(better(a,ans.v)){
            ans={a,{}};
            for(int g:u.gid)ans.next.push_back(edges[g]);
        }
    }
    return ans;
}
}
