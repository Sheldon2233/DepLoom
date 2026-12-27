#pragma once
#include "ask.hpp"
using namespace binary;
using namespace std;
inline int table[801][2];

inline Setup generate(const Task &p,int offset,int kind,int cap_mm=-1,int rail=16){
    Setup x{};
    x.due=p.due;x.jitter=p.jitter;
    for(int i=0;i<S;++i){
        const auto&c=p.cell[i];
        if(c.law.empty()||c.law.size()>62)throw runtime_error("support width");
        x.all[i]=unit(int(c.law.size()))-1;
        for(auto z:c.law)x.mass[i].push_back(z.w);
        x.total[i]=c.count;
    }
    if(p.L!=S-1)throw runtime_error("expected five sites");
    int P=p.pitch,H=P/2,B=H-rail;
    for(int g=-1;g<S;++g){
        int mid=(2*g-3)*H-offset + (g==-1?-16:g==4?16:0);
        int w=cap_mm>=0?min(cap_mm,H):(kind==0?0:kind==1?8:H);
        // Keep the two external rails fixed except for the all-lateral
        // library, which reproduces the earlier moving-exterior control.
        int lo=mid,hi=mid;
        if(g>=0&&g<4){lo-=w;hi+=w;}
        if(kind==3&&g==-1)hi+=H+16;
        if(kind==3&&g==4)lo-=H+16;
        for(int y=lo;y<=hi;++y){
            if(y < -343 || y>343)throw runtime_error("outside library");
            auto [ms,c]=table[y+400];
            for(int k=0;k<=2;++k){
                int delay=p.base+k*p.fee;
                Motion a{ms+delay,y,x.all};
                for(int j:{g,g+1}){
                    if(j<0||j>=S)continue;
                    int delta=(y-((j-2)*P-offset))*(j==g?1:-1);
                    if(delta>B+30 && (kind||g<0||g==4))continue;
                    a.valid[j]=0;
                    const auto&law=p.cell[j].law;
                    for(size_t z=0;z<law.size();++z){
                        int worst=j==g?law[z].x.h:-law[z].x.l;
                        if(100*(delta-worst)>c+delay*p.rate)a.valid[j]|=unit(z);
                    }
                }
                x.add(k,a);
            }
        }
    }
    x.finalize();
    return x;
}

inline vector<int> order_by_position(const Local &a){
    vector<int> o(a.law.size());iota(o.begin(),o.end(),0);
    stable_sort(o.begin(),o.end(),[&](int i,int j){
        Span x=a.law[i].x,y=a.law[j].x;
        return tie(x.l,x.h)<tie(y.l,y.h);
    });
    return o;
}
