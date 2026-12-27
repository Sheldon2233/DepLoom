#include "robust.hpp"
using namespace robust;
int main(int argc,char**argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int kinds=stoi(argv[2]);
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,reference,candidates,pairs";
    for(int k:{0,1,5,10,20})for(auto label:{"lower","p","win","y","i","j","ms"})
        cout<<",best"<<k<<"_"<<label;
    cout<<'\n';
    while(h.read(cin,t))for(int k=0;k<4;++k)if(kinds>>k&1){
        auto p=generate(t,shifts.at(t.block),k);
        auto ans=robust::solve(p);
        cout<<t.block<<','<<t.id<<','<<k<<','<<ans.ref<<','<<ans.branches<<','<<ans.live;
        for(int e=0;e<E;++e){
            auto&r=ans.policy[e];
            if(r.score<=0){cout<<",0,0,0,0,-1,-1,0";continue;}
            if(e&&r.score>ans.policy[e-1].score+1.e-9)throw runtime_error("monotonicity");
            auto&plan=r.d;
            audit(p,plan,true,1,1);
            auto s=compare(p,plan);
            if(abs(s.lower(eps[e])-r.score)>1.e-9)throw runtime_error("mismatch");
            auto a=replay(p,plan,h,1,1);
            cout<<','<<r.score<<','<<r.mean<<','<<a.win<<','<<a.y<<','<<a.i<<','<<a.j<<','<<a.ms;
        }
        cout<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
