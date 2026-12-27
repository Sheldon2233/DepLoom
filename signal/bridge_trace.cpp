// One actual Grid B preview with a strict gain from the intersection.
#include "bridge.hpp"
int main()try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    Task t{};t.rate=1;t.calibrated=true;
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"layout,trial,due_ms,launch_ms,y_mm,end_ms,left,right,left_mask,"
                         "right_mask,pass_left,pass_right,reward,base,fixed,serial,three,intersection_mass\n";
    while(h.read(cin,t))if(t.block==198&&t.id==0){
        auto p=generate(t,shifts.at(t.block),0);
        auto z=bridge::plan(p,1);
        if(!z.eligible||z.optimum()<=max(z.fixed,z.serial)+1.e-9)
            throw runtime_error("check geometry");
        for(auto&a:p.actions[1]){
            if(!a.need||val(p,a,1).p<=z.base)continue;
            int i=low(a.need),j=i+1;
            cout<<t.block<<','<<t.id<<','<<p.due+t.jitter<<",52,"<<a.y<<','<<a.ms<<','<<i<<','<<j;
            cout<<','<<a.valid[i]<<','<<a.valid[j];
            cout<<','<<double(p.sum(i,a.valid[i]))/p.total[i]<<','<<double(p.sum(j,a.valid[j]))/p.total[j]
                <<','<<val(p,a,1).p<<','<<z.base<<','<<z.fixed<<','<<z.serial<<','<<z.optimum()<<','<<z.winner<<'\n';
        }
        return 0;
    }
    throw runtime_error("missing fixture");
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
