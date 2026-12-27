// Independent enumeration for Proposition 8 including rare intersection wins.
#include "bridge.hpp"
#include <random>
int main()try{
    for(int weight=1;weight<=18;++weight)for(int v=1;v<=19;++v){
        Setup x{};x.due=50;x.jitter=20;
        for(int i=0;i<S;++i){
            x.mass[i]=i==1?vector<int>{20-weight,2*weight,20-weight}:vector<int>{v,20-v};
            x.total[i]=i==1?40:20;
            x.all[i]=unit(int(x.mass[i].size()))-1;
        }
        auto a=x.all,b=x.all;
        a[0]=1;a[1]=6;b[1]=3;b[2]=1;
        for(int j=0;j<3;++j){
            x.add(j,{23,-1,a});x.add(j,{26,1,b});x.add(j,{90,5,x.all});
        }
        x.finalize();
        auto z=bridge::plan(x,1);
        double q=v/20.,m=weight/20.;
        if(abs(z.serial-q)>1.e-10||abs(z.intersection-m*q*(2.-q))>1.e-10||
           abs(z.fixed-(1.+m)*q/2)>1.e-10)throw runtime_error("symmetric example");
    }
    mt19937 rng(2849721);
    long long n=0,improves=0,strict=0,overlap=0,strict_fixed=0;
    for(int h=0;h<3000;++h){
        Setup p{};
        p.due=70+rng()%64;p.jitter=20+rng()%55;
        for(int i=0;i<S;++i){
            int m=2+rng()%3;
            p.all[i]=unit(m)-1;
            for(int x=0;x<m;++x){
                int w=1+rng()%72;
                p.total[i]+=w;p.mass[i].push_back(w);
            }
        }
        for(int v=0;v<14;++v){
            int l=rng()%4;
            auto r=p.all;
            r[l]=unit(1+rng()%(p.mass[l].size()-1))-1;
            r[l+1]^=unit(1+rng()%(p.mass[l+1].size()-1))-1;
            int ms=10+rng()%105;
            for(int u=0;u<=2;++u)p.add(u,{ms+12*u,v,r});
        }
        for(int u=0;u<=2;++u)p.add(u,{116+12*u,21,p.all});
        p.finalize();
        double best=0.;;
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
        auto v=bridge::plan(p,1);
        if(!v.eligible||abs(v.optimum()-best)>1.e-9)throw runtime_error("formula mismatch");
        improves+=best>v.fixed+1.e-9;
        strict+=best>v.serial+1.e-9;
        strict_fixed+=best>max(v.serial,v.fixed)+1.e-9;
        overlap+=v.intersection>v.single+1.e-9;
    }
    cout<<"menus,partition_triples,beats_fixed,beats_serial,beats_both,over_single\n3000,"
        <<n<<','<<improves<<','<<strict<<','<<strict_fixed<<','<<overlap<<'\n';
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
