// The same public preview, two realized histories, one three-bit policy.
#include "regret.hpp"
using namespace sensitivity;
int main()try{
    Task t{};t.rate=2;t.calibrated=true;
    int n;cin>>n;vector<int> shifts(n);for(auto&v:shifts)cin>>v;
    for(auto&v:table)cin>>v[0]>>v[1];
    cout<<setprecision(15)<<"block,id,word,tile,local_min,local_max,peer,bit,peer_min,peer_max,trajectory,finish,observed,expected,radius\n";
    Hidden h;
    while(h.read(cin,t)){
        if(t.block!=542||(t.id!=3&&t.id!=17))continue;
        auto p=generate(t,shifts[t.block],1);
        auto d=paid::Split(p,t).route;
        auto s=compare(p,d);
        int i=d.i;
        auto endpoints=[&](int b,Mask m){
            int l=10000,r=-10000,count=0;
            for(int z:order_by_position(t.cell[b])){
                if(!fits(m,z))continue;
                int q=t.pitch/2-16;
                int v=t.cell[b].law[z].x.h;
                if(v<q)v-=2;
                else if(t.cell[b].law[z].x.l<q-2)v-=2;
                l=min(l,v);r=max(r,v);++count;
            }
            if(r-l+2!=count*2)throw runtime_error("mapping to old positions");
            cout<<l<<','<<r;
        };
        if(s.nominal<0||d.rows.size()!=2)throw runtime_error("routing");
        int b=0;
        for(auto&branch:d.rows){
            auto&cont=branch.second;
            int j=cont.j;
            for(auto&leaf:cont.list){
                cout<<t.block<<','<<t.id<<','<<b<<','<<i<<',';
                endpoints(i,branch.first);
                cout<<','<<j<<','<<int(leaf.y!=-231)<<',';
                endpoints(j,leaf.valid);
                bool seen=fits(branch.first,h.z[i])&&fits(leaf.valid,h.z[j]);
                cout<<','<<leaf.y<<','<<leaf.ms<<','<<seen<<','<<d.mean.p<<','<<s.radius<<'\n';
            }
            ++b;
        }
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
