#include "audit.hpp"
// Allocate the response budget between an initial observation and
// a conditional second one. All policies observe the same current preview.
#include "allocate.hpp"
using namespace alloc;
const array<string,P::Count> labels={"b11","b12","b21","b22","b1r","br1","brr","f21",
    "m11","m12","m21","m22","m1r","mr1","mrr","mf21","three","balanced","equal","other"};
const int first_bits[]={1,1,2,2,1,0,0,2,1,1,2,2,1,0,0,2,2,2,2,2};
const int last_bits[]={1,2,1,2,0,1,0,1,1,2,1,2,0,1,0,1,1,1,1,1};
inline int ceiling_bits(int n){return n<=1?0:32-__builtin_clz(n-1);}

int main(int argc,char**argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc<2||argc>4)return 1;
    Task t{};t.calibrated=true;t.rate=stoi(argv[1]);
    int kinds=argc>2?stoi(argv[2]):15;
    int fee=argc>3?stoi(argv[3]):-1;
    int n;cin>>n;vector<int> shifts(n);
    for(auto &s:shifts)cin>>s;
    for(auto &a:table)cin>>a[0]>>a[1];
    Hidden h;
    cout<<setprecision(14)<<"block,id,kind,subproblems";
    for(auto &key:labels)for(auto col:{"p","er","i","j","t","y","win","bits","first","second"})
        cout<<','<<key<<'_'<<col;
    cout<<'\n';
    int count=0;
    while(h.read(cin,t)){
        if(fee>=0)t.fee=fee;
        ++count;
        for(int k=0;k<=3;++k){
            if(!(kinds&(1<<k)))continue;
            auto p=generate(t,shifts.at(t.block),k);
            Policies plans(p);
            for(int i=0;i<S;++i){Cache cache(i,p,t); first(cache,plans);}
            auto test=[&](int a,int b){
                if(plans.plans[a].mean.p>plans.plans[b].mean.p+1.e-9)
                    throw runtime_error("order "+labels[a]+" "+labels[b]);
            };
            for(int q:{0,8}){
                test(q+0,q+1);test(q+1,q+4);test(q+4,q+6);test(q+2,q+5);test(q+5,q+6);
                test(q+2,q+3);test(q+3,q+6);test(q+7,q+2);
                test(q,q+2);test(q+1,q+3);
            }
            for(int z=0;z<8;++z)test(z+8,z);
            for(int z=P::Three;z<P::Count;++z)test(z,P::B21);
            cout<<t.block<<','<<t.id<<','<<k<<','<<plans.tests;
            for(int z=0;z<P::Count;++z){
                auto &m=plans.plans[z];
                int a=first_bits[z],b=last_bits[z];
                audit(p,m,z>=P::M11&&z<=P::MF21,a,b);
                auto r=replay(p,m,h,a,b);
                if(r.i>=0&&!a)r.bits+=ceiling_bits(int(p.mass[r.i].size()));
                if(r.j>=0&&!b)r.bits+=ceiling_bits(int(p.mass[r.j].size()));
                cout<<','<<m.mean.p<<','<<m.mean.r<<','<<r.i<<','<<r.j<<','<<r.ms
                    <<','<<r.y<<','<<r.win<<','<<r.bits<<','<<r.first<<','<<r.second;
            }
            cout<<'\n';
        }
    }
    return !count;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
