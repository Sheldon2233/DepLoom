// Timing of a single preview. No file I/O, offline path retiming or
// simulator stepping enters this timer. A separate pass measures complete
// route generation from the precomputed per-offset timing and fee arrays.
#define DEPLOOM_TEST_ORACLE
#include "extensions.cpp"
#include <chrono>
using Ticks=std::chrono::steady_clock;
struct Summary{
    double value, reads;
    int max_size;
};
Summary schedule(const Setup&p,const Task&t,int mode){
    auto best=now(p).mean;
    int maxn=0;
    for(int i=0;i<S;++i){
        Cache c(i,p,t);
        if(mode==0){
            // Ordered 2+1. Collapse runs with the same admissible actions.
            // This implementation reports only the optimal score.
            nc::Solver s(c);
            maxn=max(maxn,s.n);
            Score a[5][64];
            for(int k=0;k<=4;++k)a[k][0]={0,0,0};
            for(int l=0;l<s.n;++l)for(int r=l+1;r<=s.n;++r){
                auto &row=s.rows[s.ids[s.ix(l,r)]];
                Utility u=row.forced[0].value;
                if(better(row.early.value,u))u=row.early.value;
                auto b=s.mass(l,r,Score{u.p,u.r,u.t});
                for(int k=l?2:1;k<=4;++k){
                    auto y=a[k-1][l]+b;
                    if(y.improves(a[k][r]))a[k][r]=y;
                }
            }
            auto z=a[4][s.n]*(1./s.cum[s.n]);
            Utility u{z.p,z.r,z.t};
            if(better(u,best))best=u;
        }else{
            nc::Solver s(c);
            maxn=max(maxn,s.n);
            Utility u;
            if(mode==1){
                s.run(0,false);
                u=s.answer(4,0,false).mean;
            }else if(mode==2)u=flexible::Prefix(s,false).answer().plan.mean;
            else throw runtime_error("mode");
            if(better(u,best))best=u;
        }
    }
    return {best.p,best.r,maxn};
}
double elapsed(Ticks::time_point start){
    return chrono::duration<double,micro>(Ticks::now()-start).count();
}
int main(int argc,char**argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=2)return 1;
    Task t{};t.calibrated=true;t.rate=stoi(argv[1]);
    int n;cin>>n;vector<int> offsets(n);
    for(auto&x:offsets)cin>>x;
    for(auto&a:table)cin>>a[0]>>a[1];
    cout<<setprecision(14)<<"block,id,kind,method,n,setup_us,solve_us,expected,reads\n";
    int trials=0;
    Hidden h;
    while(h.read(cin,t)){
        // One trial per layout. Rotate the trial ID and execution order.
        if(t.id!=t.block%21)continue;
        for(int k=0;k<4;++k){
            for(int r=0;r<3;++r){
                int mode=(r+t.block)%3;
                auto start=Ticks::now();
                auto p=generate(t,offsets.at(t.block),k);
                double setup=elapsed(start);
                auto begin=Ticks::now();
                auto u=schedule(p,t,mode);
                double solve=elapsed(begin);
                cout<<t.block<<','<<t.id<<','<<k<<','<<mode<<','<<u.max_size<<','<<setup<<','
                    <<solve<<','<<u.value<<','<<u.reads<<'\n';
            }
        }
        ++trials;
    }
    return !trials;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
