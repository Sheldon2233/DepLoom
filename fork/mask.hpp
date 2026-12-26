#pragma once
#include "controls.hpp"
namespace forkbank {
inline Plan change(Solver&s,const Plan&mask,bool fix){
    if(mask.v.q<0)return mask;
    int i=mask.v.q;
    const auto &p=s.p;
    Plan out{{-2,0,0,-1},{}};
    for(int j=0;j<=(fix?p.L:0);++j){
        if(fix&&i==j)continue;
        Plan cur{{0,0,0,i},{}};
        for(int b=0;b<int(mask.next.size());++b){
            auto &a=p.cell[i].law[b];
            s.x[i]=a.x;
            Val z=stop(p,1,winner(p,s.x,1));
            if(mask.next[b]>=0){
                int lane=winner(p,s.x,2);
                z.p=-2;
                for(int t=0;t<=p.L;++t)if(t!=i&&(!fix||t==j)){
                    auto v=s.last(t,lane).value;
                    if(better(v,z))z=v;
                }
            }
            if((mask.next[b]<0)!=(z.q<0))throw runtime_error("stop mask");
            cur.v.add(z,double(a.w)/p.cell[i].count);
            cur.next.push_back(z.q);
        }
        s.x[i]=p.cell[i].prior;
        if(better(cur.v,out.v))out=cur;
    }
    if(abs(out.v.r-mask.v.r)>EPS)throw runtime_error("expected volume");
    return out;
}
}
