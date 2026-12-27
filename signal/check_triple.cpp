// Independent enumeration of all binary partitions at three sites.
#define TEST_TRIPLE
#include "triple.cpp"
#define TEST_PAID
#include "control.cpp"
#include <random>
int main()try{
    mt19937 rng(529141);
    long long n=0,distinct=0;
    for(int h=0;h<1000;++h){
        Setup p{};Task t{};t.L=4;
        p.due=40+rng()%60;p.jitter=10+rng()%40;
        for(int i=0;i<S;++i){
            int m=1+rng()%4;
            p.all[i]=unit(m)-1;
            for(int x=0;x<m;++x){
                int w=1+rng()%12;
                p.total[i]+=w;p.mass[i].push_back(w);
                t.cell[i].law.push_back({{x,x},w});
            }
        }
        auto test=[&](int i){
            Mask a=unit(1+rng()%p.mass[i].size())-1;
            return rng()%2?a:(a<<(pop(p.all[i])-pop(a)));
        };
        for(int v=0;v<20;++v){
            int a=rng()%(S-1);
            auto r=p.all;
            r[a]=test(a);r[a+1]=test(a+1);
            int ms=35+rng()%74;
            for(int u=0;u<=2;++u)p.add(u,{ms+12*u,v,r});
        }
        for(int u=0;u<=2;++u)p.add(u,{112+12*u,21,p.all});
        p.finalize();
        double best=0.;
        for(int a=0;a<S;++a)for(int b=a+1;b<S;++b)for(int c=b+1;c<S;++c){
            for(Mask i=1;i<=p.all[a];i+=2)for(Mask j=1;j<=p.all[b];j+=2)for(Mask k=1;k<=p.all[c];k+=2){
                ++n;
                double value=0;
                for(Mask x:{i,p.all[a]^i})for(Mask y:{j,p.all[b]^j})for(Mask z:{k,p.all[c]^k}){
                    if(!x||!y||!z)continue;
                    auto domain=p.all;domain[a]=x;domain[b]=y;domain[c]=z;
                    double pass=0,mass=1.;
                    for(int l=0;l<S;++l)mass*=double(p.sum(l,domain[l]))/p.total[l];
                    for(auto&act:p.actions[1]){
                        bool ok=true;
                        for(int l=0;l<S;++l)if(domain[l]&~act.valid[l])ok=false;
                        if(ok)pass=max(pass,val(p,act,1).p);
                    }
                    value+=mass*pass;
                }
                best=max(best,value);
            }
        }
        auto exact=triple::solve(p,t);
        if(abs(exact.p-best)>1.e-9)throw runtime_error("triple partition mismatch");
        auto d=paid::Split(p,t).route;
        if(d.rows.size()==2&&d.rows[0].second.j!=d.rows[1].second.j){
            ++distinct;
            if(best<d.mean.p-1.e-9)throw runtime_error("unfolding failed");
        }
    }
    cout<<"menus,partition_triples,distinct_branches\n1000,"<<n<<','<<distinct<<'\n';
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
