// Wall-clock cost of constructing the action menu for a stream decision.
// Positions, trajectory filters and all code maps are recomputed. Table
// lookups, observation model fitting and actual transport are excluded.
#define TEST_SINGLE
#include "single.cpp"
#define TEST_TRIPLE
#include "triple.cpp"
#define TEST_PAID
#include "control.cpp"
#include <chrono>
using namespace separate;
using Timer=std::chrono::steady_clock;
int main(int argc,char**argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int kinds=stoi(argv[2]);
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,single,pair,triple,route,first_ms,pair_ms,three_ms,route_ms\n";
    while(h.read(cin,t)){
        if(t.id!=t.block%21)continue;
        for(int k=0;k<4;++k)if(kinds>>k&1)for(int rep=0;rep<3;rep++){
            auto start=Timer::now();
            auto p=generate(t,shifts.at(t.block),k);
            double x=best(p,t).val0.p;
            auto one=Timer::now();
            double f;
            {
                Setup a=p;a.actions[2]=a.actions[1];
                Design fixed;
                for(int i=0;i<S;++i){
                    Cache c(i,a,t);Root root(c,t);
                    for(int j=0;j<S;++j)if(i!=j)root.branch(fixed,j);
                }
                inspect(a,fixed,2);
                f=fixed.mean.p;
            }
            auto two=Timer::now();
            double z=triple::solve(p,t).p;
            auto three=Timer::now();
            double r=paid::Split(p,t).route.mean.p;
            auto last=Timer::now();
            auto ms=[](auto a,auto b){return chrono::duration<double,milli>(b-a).count();};
            cout<<t.block<<','<<t.id<<','<<k<<','<<x<<','<<f<<','<<z<<','<<r<<','
                <<ms(start,one)<<','<<ms(one,two)<<','<<ms(two,three)<<','<<ms(three,last)<<'\n';
        }
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
