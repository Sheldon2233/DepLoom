// Exact charged three-bit decision from nested incident motion tests.
// Improvements must require both endpoints, with a common direction per
// endpoint of each gap. These are properties of the public motion table.
#include "library.hpp"
#include <chrono>
using namespace binary;
namespace coverrule {
struct Item {
    Mask accept;
    double p, other, reward;
    int site;
    double gain() const {return other*reward;}
};
struct Answer {
    bool eligible=true,cover=false;
    int count=0,examined=0;
    double fallback=0,single=0,fixed=0,routed=0,paid=0;
};
Answer solve(const Setup&p){
    Answer out;
    double base=val(p,p.actions[2].back(),2).p;
    out.fallback=base;
    array<array<vector<Item>,2>,S> edge;
    for(auto&a:p.actions[2]){
        double r=val(p,a,2).p-base;
        if(r<=0)continue;
        int g=a.need?low(a.need):-1;
        if(g<0||g>=S-1||a.need!=(3<<g)){out.eligible=false;return out;}
        ++out.count;
        for(int i=g;i<=g+1;++i){
            int j=2*g+1-i;
            auto probability=[&](int k){return double(p.sum(k,a.valid[k]))/p.total[k];};
            double u=probability(i),v=probability(j);
            edge[i][j>i].push_back({a.valid[i],u,v,r,j});
            out.single=max(out.single,u*v*r);
        }
    }
    // One binary terminal message. An extreme forces a null on each
    // side. Enumerate up to three actions on the first reader. Their
    // common last acceptance has the mass of the narrowest test.
    for(int i=0;i<S;++i)for(auto&d:edge[i]){
        int n=int(d.size());
        for(int k=0;k<n;++k)for(int h=k;h<n;++h)
            if(!contains(d[k].accept,d[h].accept)&&!contains(d[h].accept,d[k].accept))
                throw runtime_error("unnested tests within an edge");
        // d is already in nonincreasing reward order.
        for(int a=0;a<n;++a){
            double u=d[a].p*d[a].reward;
            for(int b=a;b<n;++b){
                double t=max(d[a].p,d[b].p);
                double v=u+(t-d[a].p)*d[b].reward;
                double w=min(d[a].other,d[b].other);
                for(int c=b;c<n;++c){
                    double z=v+max(0.,d[c].p-t)*d[c].reward;
                    out.fixed=max(out.fixed,z*min(w,d[c].other));
                }
            }
        }
    }
    out.routed=out.single;
    // For each choice of which neighbor has priority, greedily allocate
    // overlap to it and search for the best complementary other test.
    // Each opposite list is sorted once by increasing acceptance mass.
    for(int i=1;i<S-1;++i)for(int side=0;side<2;++side){
        auto&left=edge[i][side];
        auto&right=edge[i][1-side];
        if(left.empty()||right.empty())continue;
        sort(right.begin(),right.end(),[](const Item&u,const Item&v){return u.p<v.p;});
        int n=int(right.size());
        vector<double> largest(n+1);
        for(int h=n-1;h>=0;--h)largest[h]=max(largest[h+1],right[h].gain());
        for(auto&a:left){
            int lo=0,hi=n;
            while(lo<hi){
                int m=(lo+hi)/2;
                ++out.examined;
                if((a.accept|right[m].accept)==p.all[i])hi=m;
                else lo=m+1;
            }
            if(lo==n)continue;
            out.cover=true;
            out.routed=max(out.routed,a.p*a.gain()+(1.-a.p)*largest[lo]);
        }
    }
    out.single+=base;out.fixed+=base;out.routed+=base;
    out.paid=max(out.routed,out.fixed);
    if(out.single>min(out.fixed,out.routed)+1.e-10||
       (!out.cover&&out.routed>out.fixed+1.e-10))
        throw runtime_error("one-path inequality");
    return out;
}
} // namespace coverrule

#ifndef TEST_SWITCH
int main(int argc,char **argv)try{
    if(argc!=2)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,eligible,cover,actions,iterations,base,single,fixed,route,paid\n";
    while(h.read(cin,t))for(int k=0;k<4;++k){
        auto p=generate(t,shifts.at(t.block),k);
        auto x=coverrule::solve(p);
        cout<<t.block<<','<<t.id<<','<<k<<','<<x.eligible<<','<<x.cover<<','
            <<x.count<<','<<x.examined<<','<<x.fallback<<','<<x.single<<','
            <<x.fixed<<','<<x.routed<<','<<x.paid<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
#endif
