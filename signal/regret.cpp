#include "regret.hpp"
using namespace sensitivity;
int main(int argc,char **argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int kinds=stoi(argv[2]);
    int n;cin>>n;vector<int> shifts(n);
    for(auto&v:shifts)cin>>v;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,route,win,skip,skip_win,skip_y,radius,lower0,lower1,lower5,lower10,lower20\n";
    while(h.read(cin,t))for(int k=0;k<4;++k)if(kinds>>k&1){
        auto p=generate(t,shifts.at(t.block),k);
        auto d=paid::Split(p,t).route;
        auto s=compare(p,d);
        if(s.nominal>1e-10&&(d.rows.size()!=2||d.rows[0].second.j==d.rows[1].second.j))
            throw runtime_error("dominance needs two neighbors");
        auto r=replay(p,d,h,1,1);
        auto a=now(p);auto b=replay(p,a,h,0,0);
        cout<<t.block<<','<<t.id<<','<<k<<','<<d.mean.p<<','<<r.win<<','<<a.mean.p
            <<','<<b.win<<','<<b.y<<','<<s.radius;
        for(double e:{0.,.01,.05,.10,.20}){
            auto z=s.lower(e);
            if(z>1.e-9&&s.radius<e-1.e-9)throw runtime_error("contamination radius");
            cout<<','<<z;
        }
        cout<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
