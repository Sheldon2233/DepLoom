// Cross-check conditional path probabilities against complete tuples,
// lists against all permutations, and free menus against all subsets.
#define TEST_ARBITRARY
#include "menus.cpp"
#include <random>
int main()try{
    using namespace forkchoice;
    mt19937 rng(884909);
    long long cases=0,conditional_checks=0,values=0,examined=0;
    auto close=[&](double a,double b){
        if(abs(a-b)>2.e-9)throw runtime_error("independent check failed");
    };
    for(int trial=0;trial<320;++trial){
        Setup p{};p.jitter=60;p.due=68+int(rng()%70);
        int size=1;Hidden h{};
        for(int i=0;i<S;++i){
            int n=2+rng()%3;p.all[i]=unit(n)-1;size*=n;
            for(int j=0;j<n;++j){
                int w=1+rng()%9;
                p.mass[i].push_back(w);p.total[i]+=w;
            }
        }
        auto bound=[&](int j){
            int n=int(p.mass[j].size()),m=1+rng()%n;
            Mask a=unit(m)-1;
            return rng()%2?a:a<<(n-m);
        };
        for(int i=0;i<17;++i){
            int j=rng()%4;
            auto v=p.all;
            v[j]=bound(j);v[j+1]=bound(j+1);
            int t=30+rng()%105;
            for(int k=0;k<3;++k)p.add(k,{t+12*k,i,v});
        }
        for(int k=0;k<=2;++k)p.add(k,{153+12*k,24,p.all});
        p.finalize();
        double exact[5][32][4]{};
        for(int a=0;a<size;++a){
            int z=a;double mass=1.;
            for(int j=0;j<S;++j){
                int n=int(p.mass[j].size());
                h.z[j]=z%n;z/=n;
                mass*=double(p.mass[j][h.z[j]])/p.total[j];
            }
            for(int u=1;u<32;++u){
                double best=0.;
                for(auto&m:p.actions[pop(u)==1?1:2]){
                    bool ok=true;
                    for(int j=0;j<S;++j){
                        if(u>>j&1){if(!fits(m.valid[j],h.z[j]))ok=false;}
                        else if(m.valid[j]!=p.all[j])ok=false;
                    }
                    if(ok)best=max(best,val(p,m,1).p);
                }
                for(int j=0;j<S;j++)if(u>>j&1)
                    exact[j][u][h.z[j]]+=mass*best;
            }
            ++cases;
        }
        Menu m(p);
        for(int u=1;u<32;u++)if(pop(u)>1){
            Columns q;listtest::conditional(p,u,q);
            for(int j=0;j<S;++j)if(u>>j&1){
                for(int x=0;x<int(p.mass[j].size());x++){
                    close(q[j][x]*p.mass[j][x]/p.total[j],exact[j][u][x]);++conditional_checks;
                }
            }
        }
        auto search=std::make_unique<Search>(m);
        arbitrary::Free fit(*search);
        for(int b=0;b<=6;++b){
            vector<double> u{0.};
            for(int z=0;z<b;++z)u.push_back(u.back()+double(rng()%135)/500.);
            auto lists=search->solve(u,b);
            auto menus=fit.solve(u,b);
            double init=m.parallel[0];
            for(int k=1;k<=min(5,b);++k)init=max(init,m.parallel[k]+u[b-k]-u[b]);
            double single=init,pair=init,full=init,stop=init,geo=init;
            double best[6]={init,init,init,init,init,init};
            for(int i=0;i<S&&b>0;i++){
                int n=int(p.mass[i].size());
                double row[32][4]{};
                vector<int> legal;
                for(int s=1;s<32;s++)if((s>>i&1)&&pop(s)<=b){
                    legal.push_back(s);
                    for(int x=0;x<n;x++)row[s][x]=exact[i][s][x]+
                        double(p.mass[i][x])/p.total[i]*(u[b-pop(s)]-u[b]);
                }
                double z[24][4];int seq=0;
                vector<int> choices;
                for(int j=0;j<S;++j)if(i!=j)choices.push_back(j);
                do{
                    int a=1<<i;
                    double v=0,binary=0;
                    for(int x=0;x<n;x++)z[seq][x]=row[a][x];
                    for(int j:choices){
                        a|=1<<j;
                        if(pop(a)>b)break;
                        for(int x=0;x<n;x++)z[seq][x]=max(z[seq][x],row[a][x]);
                    }
                    for(int x=0;x<n;x++){
                        v+=z[seq][x];
                        binary+=b>=2?max(row[1<<i][x],row[(1<<i)|(1<<choices[0])][x]):row[1<<i][x];
                    }
                    stop=max(stop,binary);single=max(single,v);
                    for(int l=0;l<=seq;++l){
                        double y=0;
                        for(int x=0;x<n;x++)y+=max(z[l][x],z[seq][x]);
                        pair=max(pair,y);
                    }
                    ++seq;
                }while(next_permutation(choices.begin(),choices.end()));
                double q=0;
                for(int x=0;x<n;++x){
                    double v=-1.e9;
                    for(int j=0;j<24;j++)v=max(v,z[j][x]);
                    q+=v;
                }
                full=max(full,q);
                // Recompute the equally sized spatial control independently.
                double spatial=0.;
                for(int x=0;x<n;x++){
                    double v=-1.e9;
                    for(int sites:legal){
                        bool local=true;
                        for(int j=0;j<S;j++)if((sites>>j&1)&&abs(j-i)>1)local=false;
                        if(local)v=max(v,row[sites][x]);
                    }
                    spatial+=v;
                }
                geo=max(geo,spatial);
                int count=int(legal.size());
                for(int set=1;set<(1<<count);++set){
                    int cap=pop(set);
                    if(cap>n)continue; // at most n distinct winners
                    double value=0;
                    for(int x=0;x<n;++x){
                        double a=-1.e9;
                        for(int l=set;l;l&=l-1)a=max(a,row[legal[low(l)]][x]);
                        value+=a;
                    }
                    ++examined;
                    for(int l=0;l<6;++l)if(arbitrary::sizes[l]>=cap)best[l]=max(best[l],value);
                }
            }
            close(lists[0].score,single);close(lists[1].score,pair);close(lists[3].score,full);
            close(menus[6].score,stop);close(menus[7].score,geo);
            for(int j=0;j<6;++j)close(menus[j].score,best[j]);
            close(lists[3].score,menus[5].score);
            values+=11;
        }
    }
    cout<<"menus,tuples,conditional,alphabets,checks,local_checks\n320,"<<cases<<','<<conditional_checks<<','<<examined<<','<<values<<','<<values/11<<'\n';
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
