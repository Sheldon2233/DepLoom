// Small independent exhaustive checks for every simultaneous subset and
// every first site at several credit prices. Enumerate physical symbol tuples.
#define TEST_BYTES
#include "bytes.cpp"
#include "recycle.hpp"
#include <random>
using namespace recycle;
int main()try{
    mt19937 rng(904899);
    long long subsets=0, cases=0, comparisons=0;
    double errors=0.;
    auto close=[&](double a,double b){
        ++comparisons;
        errors=max(errors,abs(a-b));
        if(abs(a-b)>2.e-9)throw runtime_error("exhaustive disagreement");
    };
    for(int trial=0;trial<500;++trial){
        Setup p{};p.jitter=60;p.due=68+int(rng()%70);
        int size=1;Hidden h{};
        for(int i=0;i<S;++i){
            int n=2+rng()%2;p.all[i]=unit(n)-1;size*=n;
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
        auto parallel=bytes::menu(p);
        double prob[32]{},early[S][3]{},late[S][3][S]{};
        for(int a=0;a<size;++a){
            int z=a;double mass=1.;
            for(int j=0;j<S;j++){
                int n=int(p.mass[j].size());
                h.z[j]=z%n;z/=n;
                mass*=double(p.mass[j][h.z[j]])/p.total[j];
            }
            auto reward=[&](int subset,int clock){
                double best=0;
                for(auto&m:p.actions[clock]){
                    bool ok=true;
                    for(int j=0;j<S;++j){
                        if(subset>>j&1){if(!fits(m.valid[j],h.z[j]))ok=false;}
                        else if(m.valid[j]!=p.all[j])ok=false;
                    }
                    if(ok)best=max(best,val(p,m,clock).p);
                }
                return best;
            };
            for(int u=0;u<32;++u)prob[u]+=mass*reward(u,u?1:0);
            for(int i=0;i<S;i++){
                early[i][h.z[i]]+=mass*reward(1<<i,1);
                for(int j=0;j<S;j++)if(j!=i)late[i][h.z[i]][j]+=mass*reward((1<<i)|(1<<j),2);
            }
            ++cases;
        }
        double costs[6]{};
        for(int a=0;a<32;++a){
            ++subsets;
            costs[pop(a)]=max(costs[pop(a)],prob[a]);
        }
        for(int k=0;k<6;k++){
            close(parallel[k].value.p,costs[k]);close(prob[parallel[k].mask],costs[k]);
        }
        for(int cond=0;cond<=1;++cond){
            vector<Line> v;
            for(int i=0;i<S;++i){
                auto w=words(p,i);
                if(cond)lines(p,i,-1,w,v);
                else for(int j=0;j<S;++j)if(j!=i)lines(p,i,j,w,v);
            }
            auto frontier_set=frontier(v,costs[1],costs[2]);
            for(auto &d:frontier_set){
                double best=-1.,opened=0.,what=0.,e=0.;
                for(int j=0;j<S;++j)if(j!=d.i){
                    double u=0.;
                    for(int x=0;x<int(p.mass[d.i].size());x++)
                        u+=fits(d.more,x)?late[d.i][x][j]:early[d.i][x];
                    best=max(best,u);
                }
                for(int x=0;x<int(p.mass[d.i].size());x++){
                    double top=*max_element(late[d.i][x],late[d.i][x]+S);
                    opened+=fits(d.more,x)?top:early[d.i][x];
                    what+=fits(d.more,x)?late[d.i][x][d.held]:early[d.i][x];
                    if(fits(d.more,x))e+=double(p.mass[d.i][x])/p.total[d.i];
                }
                close(what,d.matched);close(e,d.extra);close(opened,d.opened);
                if(cond){close(best,d.matched);close(opened,d.p);}
                else close(d.p,d.matched);
            }
            for(double price:{0.,.001,.025,.05,.1,.15,.25,.45,.65,.9,1.}){
                double brute=max(costs[1],costs[2]-price),fast=brute;
                for(int i=0;i<S;++i)for(int j=0;j<S;++j)if(i!=j){
                    int n=int(p.mass[i].size());
                    for(int m=0;m<(1<<n);m++){
                        double score=0;
                        for(int x=0;x<n;++x){
                            double rv=cond?*max_element(late[i][x],late[i][x]+S):late[i][x][j];
                            score+=(m>>x)&1?rv-price*p.mass[i][x]/p.total[i]:early[i][x];
                        }
                        brute=max(brute,score);
                    }
                }
                for(auto &d:frontier_set)fast=max(fast,d.p-price*d.extra);
                close(fast,brute);
            }
        }
    }
    cout<<"menus,subsets,tuples,prices,checks\n500,"<<subsets<<','<<cases<<",11000,"<<comparisons<<'\n';
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
