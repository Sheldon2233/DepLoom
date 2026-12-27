// Byte-aligned control. Every requested site returns its full rank at the
// parallel clock. Select the best subset of each size BEFORE opening it.
#define DEPLOOM_TEST_ORACLE
#include "extensions.cpp"

namespace bytes {
struct Decision { int mask=-1; Utility value; };

array<Decision,6> menu(const Setup &p){
    array<Decision,6> result;
    result[0]={0,val(p,p.actions[0].back(),0)};
    Setup trial=p;
    int active=0;
    for(const auto &a:p.actions[1])active|=a.need;
    array<Utility,32> cache;
    // For a given subset retain exactly the actions whose every nontrivial
    // constraint is observable. Unread variables then integrate to one.
    for(int subset=1;subset<(1<<S);++subset){
        int seen=subset&active;
        int n=pop(subset);
        if(cache[seen].p<0.){
            auto &pool=trial.actions[1];
            pool.clear();
            for(const auto &a:p.actions[1])if(!(a.need&~seen))pool.push_back(a);
            if(pool.empty()||pool.back().need)throw runtime_error("missing blind motion");
            cache[seen]=pool.size()==1?val(p,pool[0],1):bank(trial);
        }
        Utility u=cache[seen];u.r=n;
        if(better(u,result[n].value))result[n]={subset,u};
    }
    for(int k=1;k<=5;k++){
        if(result[k].mask<=0 || result[k].value.p>1+1.e-9)throw runtime_error("menu");
        if(k>1 && result[k-1].value.p>result[k].value.p+1.e-9)throw runtime_error("monotonicity");
    }
    return result;
}
const Motion &choose(const Setup &p,int mask,const Hidden &h){
    for(const auto &a:p.actions[mask?1:0]){
        if(a.need&~mask)continue;
        int z=a.need;
        while(z && fits(a.valid[low(z)],h.z[low(z)]))z&=z-1;
        if(!z)return a;
    }
    throw runtime_error("empty decoder");
}
}

#ifndef TEST_BYTES
int main(int argc,char**argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int kinds=stoi(argv[2]);
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    cout<<setprecision(15)<<"block,id,kind";
    for(int k=0;k<=5;k++)for(auto y:{"p","win","mask","y"})cout<<",raw"<<k<<'_'<<y;
    cout<<'\n';
    Hidden h;
    while(h.read(cin,t))for(int k=0;k<4;++k)if(kinds>>k&1){
        auto p=generate(t,shifts.at(t.block),k);
        auto all=bytes::menu(p);
        cout<<t.block<<','<<t.id<<','<<k;
        for(auto &d:all){
            const auto &a=bytes::choose(p,d.mask,h);
            cout<<','<<d.value.p<<','<<(a.ms+h.noise<=p.due)<<','<<d.mask<<','<<a.y;
        }
        cout<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
#endif
