// Runtime of the actual fixed-pair and routing decisions, including
// geometry filtering, measured on one preselected history per layout.
#define TEST_SEPARATE
#include "independent.cpp"
#include "robust.hpp"
using namespace separate;
using Timer=std::chrono::steady_clock;
int main(int argc,char**argv)try{
    std::ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=2)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,trial,method,ms,score\n";
    while(h.read(cin,t)){
        if(t.id!=t.block%21)continue;
        for(int k:{0,1,2,3})for(int trial=0;trial<3;++trial)for(int h0=0;h0<3;++h0){
            int method=(h0+trial+t.block)%3;
            auto start=Timer::now();
            double result=0.;
            {
                auto p=generate(t,shifts.at(t.block),k);
                if(method==0){
                    p.actions[2]=p.actions[1];
                    Design fixed;
                    for(int i=0;i<S;++i){
                        Cache c(i,p,t);Root root(c,t);
                        for(int j=0;j<S;++j)if(i!=j)root.branch(fixed,j);
                    }
                    inspect(p,fixed,2);
                    result=fixed.mean.p;
                }else if(method==1){
                    auto plan=paid::Split(p,t).route;
                    auto g=sensitivity::compare(p,plan);
                    result=max(0.,g.lower(.05));
                }else{
                    auto ans=robust::solve(p);
                    result=ans.policy[2].score;
                }
            }
            auto ms=chrono::duration<double,milli>(Timer::now()-start).count();
            cout<<t.block<<','<<t.id<<','<<k<<','<<trial<<','<<method<<','<<ms<<','<<result<<'\n';
        }
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
