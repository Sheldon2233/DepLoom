// Sweep a nested menu without moving the exterior detours.
// Kinds are indices into caps, independent of the four primary menus.
#define TEST_SEPARATE
#define TEST_PAID
#include "independent.cpp"
#include "control.cpp"
using namespace separate;
int main(int argc,char **argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int kinds=stoi(argv[2]);
    vector<int> caps{0,1,2,4,6,8,10,12,16,20,24,28,32,40,52};
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    int rail=16;
    // Two extra runs straddle the predicted rail-stop transition.
    if(kinds==7)caps={13,14,15};
    else if(kinds==127){caps={10,11,12,13,14,15,16};cin>>rail;}
    if(rail<16||rail>20)throw runtime_error("rail inset");
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,cap,fixed,route,median,cut,raw,skip,fwin,rwin,uwin,swin\n";
    while(h.read(cin,t)){
        if(t.base!=40||t.fee!=12)throw runtime_error("clock");
        double lastF=-1,lastR=-1,lastP=-1;
        for(int k=0;k<int(caps.size());++k)if(kinds>>k&1){
            for(int i=0;i<S;++i)for(const auto&z:t.cell[i].law){
                int B=t.pitch/2-rail;
                if(z.x.l< -B||z.x.h>B)throw runtime_error("history beyond stop");
            }
            auto p=generate(t,shifts.at(t.block),1,caps[k],rail);
            paid::Split s(p,t);
            auto u=paid::full(p,1);
            paid::play(u,p,1,h);
            auto a=now(p);
            auto v=replay(p,a,h,0,0),r=replay(p,s.route,h,1,1);
            // Feed the fixed optimizer the 52 ms terminal slice.
            Task earlier=t;earlier.fee=6;
            auto q=generate(earlier,shifts.at(t.block),1,caps[k],rail);
            Design d;
            for(int i=0;i<S;++i){
                Cache c(i,q,earlier);
                Root root(c,earlier);
                for(int j=0;j<S;++j)if(i!=j)root.branch(d,j);
            }
            inspect(q,d,2);
            auto f=replay(q,d,h,2,1);
            double F=d.mean.p,R=s.route.mean.p,P=u.best.p;
            if(F+1.e-9<lastF||R+1.e-9<lastR||P+1.e-9<lastP||P+1.e-9<F)
                throw runtime_error("nesting or fixed-pair upper bound");
            lastF=F;lastR=R;lastP=P;
            cout<<t.block<<','<<t.id<<','<<k<<','<<caps[k]<<','<<F<<','<<R<<','
                <<s.median.mean.p<<','<<s.threshold.mean.p<<','<<P<<','<<a.mean.p<<','
                <<f.win<<','<<r.win<<','<<(u.ms+h.noise<=p.due)<<','<<v.win<<'\n';
        }
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
