// Two informative outer bits and one pivot bit. On a line, there are
// at most two useful edges on three vertices. Compare separate pivot
// cells (cover) with the same pivot cell (intersection).
#pragma once
#define TEST_SWITCH
#include "switch.cpp"
namespace bridge {
using namespace coverrule;
struct Three {
    bool eligible=true;
    double base=0,serial=0,single=0,intersection=0,fixed=0;
    double mass=0.,winner=0.;
    double optimum()const{return max(serial,intersection);}
};
Three plan(const Setup &p,int k){
    Setup z=p;
    if(k!=2)z.actions[2]=p.actions[k];
    Answer serial=coverrule::solve(z);
    if(!serial.eligible)return {false};
    Three v{true,serial.fallback,serial.routed,serial.single,serial.fallback,serial.fixed};
    for(int i=1;i<S-1;++i){
        array<vector<Item>,2> options;
        for(const auto&a:p.actions[k]){
            double extra=val(p,a,k).p-v.base;
            if(extra<=0||!(a.need>>i&1))continue;
            int j=low(a.need^(1<<i));
            auto w=[&](int l){return double(p.sum(l,a.valid[l]))/p.total[l];};
            options[i<j].push_back({a.valid[i],w(i),w(j),extra,j});
        }
        for(auto &a:options[0])for(auto &b:options[1]){
            double m=double(p.sum(i,a.accept&b.accept))/p.total[i];
            double reward=a.gain()+b.gain()-min(a.reward,b.reward)*a.other*b.other;
            if(m>0&&(a.accept|b.accept)!=p.all[i])throw runtime_error("need opposite directions");
            v.mass=max(v.mass,m);
            if(v.base+m*reward>v.intersection){v.intersection=v.base+m*reward;v.winner=m;}
            if(m<=.5&&v.base+m*reward>v.serial+1.e-9)
                throw runtime_error("half-mass inequality");
        }
    }
    return v;
}
}
