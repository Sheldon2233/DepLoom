#pragma once
#include "controls.hpp"
namespace forkbank {
// For a fixed root each return type either stops or buys the optimal
// second crop. Its conditional marginal gain is its gain per expected read.
// Sort the gains to obtain all supported points. Convexify across roots.
inline vector<Val> frontier(Solver &s){
    const auto &p=s.p;
    vector<Val> points{s.base()};
    for(int i=0;i<=p.L;++i){
        Val v=s.first(i).value;
        points.push_back(v);
        vector<pair<double,double>> increments;
        for(auto &r:s.h[i].groups){
            s.x[i]=r.x;
            auto m=stop(p,1,winner(p,s.x,1));
            auto v2=m;
            int g=winner(p,s.x,2);
            for(int j=0;j<=p.L;++j)if(i!=j){
                auto a=s.last(j,g).value;
                if(better(a,v2))v2=a;
            }
            if(v2.p>m.p+EPS)increments.push_back({v2.p-m.p,double(r.w)/s.h[i].total});
        }
        s.x[i]=p.cell[i].prior;
        sort(increments.rbegin(),increments.rend());
        for(auto dx:increments){
            v.r+=dx.second;v.p+=dx.second*dx.first;
            points.push_back(v);
        }
    }
    // Account for roundoff at r=1. Every first crop costs exactly one.
    for(auto &v:points)if(abs(v.r-1)<EPS)v.r=1;
    sort(points.begin(),points.end(),[](Val a,Val b){return a.r==b.r?a.p>b.p:a.r<b.r;});
    vector<Val> hull;
    for(Val v:points){
        if(!hull.empty()&&v.p<=hull.back().p+EPS)continue;
        while(!hull.empty()&&abs(hull.back().r-v.r)<EPS)hull.pop_back();
        while(hull.size()>=2){
            auto b=hull.back(),a=hull[hull.size()-2];
            if((v.p-b.p)*(b.r-a.r)<(b.p-a.p)*(v.r-b.r)-1.e-14)break;
            hull.pop_back();
        }
        hull.push_back(v);
    }
    return hull;
}

}
