// Rows store the frontier of one optional follow-up. The returned
// destination, stopping indicator and winner are kept out of the optimizer.
#include "recycle.hpp"
#define TEST_PAID
#include "control.cpp"
using namespace recycle;
int main(int argc,char**argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int kinds=stoi(argv[2]);
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,adaptive,extra,p,matched,reads,win,held_win,changed,destinations,y,held_y,opened,open_win,swapped,open_y\n";
    while(h.read(cin,t))for(int k=0;k<4;++k)if(kinds>>k&1){
        auto p=generate(t,shifts.at(t.block),k);
        auto second=paid::full(p,1).best.p;
        array<vector<Word>,S> w;
        vector<Line> q[2];
        double first=0.;
        for(int i=0;i<S;++i){
            w[i]=words(p,i);
            double u=0;
            for(auto &v:w[i])u+=v.weight*v.stop.p;
            first=max(first,u/p.total[i]);
            lines(p,i,-1,w[i],q[1]);
            for(int j=0;j<S;++j)if(i!=j)lines(p,i,j,w[i],q[0]);
        }
        for(int a=0;a<=1;++a){
            auto v=frontier(std::move(q[a]),first,second);
            for(auto &d:v){
                auto r=recycle::replay(p,h,d,w[d.i]);
                cout<<t.block<<','<<t.id<<','<<k<<','<<a<<','<<d.extra<<','<<d.p<<','<<d.matched<<','
                    <<r.reads<<','<<r.win<<','<<r.hold_win<<','<<r.changed<<','<<d.destinations
                    <<','<<r.y<<','<<r.held_y<<','<<d.opened<<','<<r.open_win<<','<<r.swapped<<','<<r.open_y<<'\n';
            }
        }
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
