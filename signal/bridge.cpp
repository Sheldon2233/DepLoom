// Geometry-only prediction, with all values computed before reading.
#include "bridge.hpp"
int main(int argc,char **argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int kinds=stoi(argv[2]);
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,eligible,base,single,serial,intersection,fixed,three,mass,winner\n";
    while(h.read(cin,t))for(int k=0;k<4;++k)if(kinds>>k&1){
        auto p=generate(t,shifts.at(t.block),k);
        auto z=bridge::plan(p,1);
        cout<<t.block<<','<<t.id<<','<<k<<','<<z.eligible<<','<<z.base<<','<<z.single
            <<','<<z.serial<<','<<z.intersection<<','<<z.fixed<<','<<z.optimum()<<','<<z.mass<<','<<z.winner<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
