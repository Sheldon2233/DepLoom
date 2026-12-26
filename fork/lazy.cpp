// Paired exact search test. No access delay is inferred from this benchmark.
#include "lazy.hpp"
#include "envelope.hpp"
#include <random>
#include <numeric>
#include <map>
using namespace forkbank;
volatile double consume=0;
static Plan plan(const Task&p,int method){
    Solver s(p);
    if(method==0)return s.optimize(true).adaptive;
    if(method==1)return indexed(s);
    if(method==2)return envelope(s);
    if(method==3)return lazy(s);
    throw runtime_error("mode");
}
int main(int argc,char **argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    int r=stoi(argv[1]),wide=stoi(argv[2]);
    Task p{};Hidden h;
    if(r){p.calibrated=true;p.rate=r;}
    mt19937 rng(8713);
    int n=0,target=wide?256:768;
    vector<Task> bank;
    long long calls=0,items=0,miss=0,uncertain=0,dec=0,c0=0,adj=0,shortage=0;
    double regret=0;
    while(h.read(cin,p)){
        int j=n<target?n:uniform_int_distribution<int>(0,n)(rng);++n;
        if(wide&&j>=target)continue;
        auto m=p;
        if(wide){
            if(wide>=N||wide<4||r)throw runtime_error("shape");
            m.L=wide;
            // Repeated local laws, but 64 distinct gap times. Stress case
            // for indexing only. No geometric arm claim on this instance.
            for(int a=0;a<=wide;++a){
                m.cell[a]=p.cell[a%5];
                m.d[a]=12+2*((37*a+19)%wide);
            }
        }
        if(j<target){
            if(j>=int(bank.size()))bank.emplace_back();
            bank[j]=m;
        }
        if(wide)continue;
        Solver s(m);
        Trigger v;
        auto got=lazy(s,&v);
        calls+=v.ranks;items+=v.could;miss+=v.direct;uncertain+=v.unresolved;
        if(v.ranks>1)++dec;
        if(!v.ranks)++c0;
        auto exact=s.optimize(true).adaptive;
        same(exact,got,"lazy rule");
        auto local=shortlist(s,true).rule;
        if(local.v.p<got.v.p-EPS)++adj;
        if(got.v.p>shortlist(s).rule.v.p+EPS)++shortage;
        regret+=got.v.p-local.v.p;
    }
    if(bank.empty())return 1;
    if(!wide)cerr<<n<<','<<c0<<','<<dec<<','<<calls<<','<<items<<','<<miss<<','<<uncertain<<','<<adj<<','<<shortage<<','<<setprecision(14)<<regret/n<<'\n';
    for(auto &t:bank)for(int m=1;m<4;++m)same(plan(t,0),plan(t,m),"timed plans");
    string names[]={"grouped","index","envelope","lazy"};
    vector<int> order(bank.size());
    iota(order.begin(),order.end(),0);
    for(int z=0;z<8;++z){
        shuffle(order.begin(),order.end(),rng);
        for(int m=0;m<4;++m){
            int mode=(m+z)%4;
            vector<long long> times;
            for(int j:order){
                auto begin=chrono::steady_clock::now();
                auto v=plan(bank[j],mode);
                auto end=chrono::steady_clock::now();
                consume+=v.v.q+v.v.p+v.next.size();
                times.push_back(chrono::duration_cast<chrono::nanoseconds>(end-begin).count());
            }
            sort(times.begin(),times.end());
            auto q=[&](int p){return times[(times.size()*p+99)/100-1];};
            cout<<z<<','<<names[mode]<<','<<order.size()<<','<<q(50)<<','<<q(95)<<','<<q(99)<<'\n';
        }
    }
}
