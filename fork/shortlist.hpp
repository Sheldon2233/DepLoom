#pragma once
#include "controls.hpp"

// One rank list at the free two-transaction clock. Reprice only two
// neighbors and the best remaining address after each first return.
// This policy uses O(total raw returns + number of addresses) operations.
namespace forkbank {
struct Approx{ Plan rule;double bound; };
inline Approx shortlist(Solver &s,bool local=false){
    const auto &p=s.p;
    Plan ans{s.base(),{}};
    double upper=ans.v.p;
    if(upper>=1-EPS)return {ans,0};
    int base1=winner(p,s.x,1),base2=winner(p,s.x,2);
    double b=stop(p,2,base2).p;
    Ranked top;
    if(!local)for(int j=0;j<=p.L;++j)top.add(s.last(j,base2).value);
    auto update=[&](int i,int k,int g){
        for(int m=max(0,i-1);m<=min(i,p.L-1);++m)
            if(pass(p,m,s.x,k)&&p.rest(m)<p.rest(g))g=m;
        return g;
    };
    for(int i=0;i<=p.L;++i){
        const auto &u=s.h[i];
        Val out{0,0,0,i};
        Val remote=top.outside(i);
        double ub=0;
        int q[16]{},count=0;
        for(const auto &r:u.groups){
            s.x[i]=r.x;
            Val best=stop(p,1,update(i,1,base1));
            double maybe=0;
            if(best.p<1-EPS){
                int g=update(i,2,base2);
                if(remote.q>=0){
                    double x=stop(p,2,g).p;
                    auto v=p.rest(g)==p.rest(base2)?remote:s.last(remote.q,g).value;
                    if(better(v,best))best=v;
                    maybe=b>=1-EPS?1:remote.p+(1-remote.p)*(x-b)/(1-b);
                }
                for(int j:{i-1,i+1})if(j>=0&&j<=p.L){
                    auto v=s.last(j,g).value;
                    if(better(v,best))best=v;
                }
            }
            double mass=double(r.w)/u.total;
            ub+=mass*max(maybe,best.p);
            out.add(best,mass);
            q[count++]=best.q;
        }
        s.x[i]=p.cell[i].prior;
        upper=max(upper,ub);
        if(better(out,ans.v)){
            ans={out,{}};
            for(auto j:u.gid)ans.next.push_back(q[j]);
        }
    }
    return {ans,max(0.,upper-ans.v.p)};
}

// Upper bounds and identities used in the paper.
inline void guarantee(Solver &s,const Front &f,const Approx&h){
    const auto &p=s.p;
    double b=stop(p,2,winner(p,s.x,2)).p;
    auto require=[&](bool ok){if(!ok)throw runtime_error("bound failure");};
    require(f.adaptive.v.p>=h.rule.v.p-EPS);
    require(f.adaptive.v.p-h.rule.v.p<=h.bound+EPS);
    require(h.bound<=.25*(1-b)+EPS);
    require(f.adaptive.v.p-f.fixed.v.p<=.5*(1-b)+EPS);
    require(f.force_adapt.v.p-f.force_fixed.v.p<=.5*(1-b)+EPS);
    for(int i=0;i<=p.L;++i)require(f.sw[i]<=.5*(1-b)+EPS);
}
}
