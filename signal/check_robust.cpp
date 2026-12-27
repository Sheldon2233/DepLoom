// Direct enumeration. The oracle does not use the continuation lists,
// leaf overlap routine, gain floor sweep or same-address pruning.
#include "robust.hpp"
#include <random>
#include <functional>
using namespace robust;
struct Trial{array<int,5> z;double p;array<double,11> other;};
struct Brute{
    const Setup&p;
    vector<Trial> states;
    double mean[11]={};
    Array best{};
    long long counted=0;
    explicit Brute(const Setup&q):p(q){
        Trial t{};
        function<void(int,double)> make=[&](int i,double u){
            if(i<S){
                for(size_t x=0;x<p.mass[i].size();++x){
                    t.z[i]=int(x);
                    make(i+1,u*p.mass[i][x]/p.total[i]);
                }
                return;
            }
            t.p=u;int h=0;
            auto other=[&](int i,int j){
                double v=-1;
                for(auto&a:p.actions[i<0?0:1]){
                    bool ok=true;
                    for(int k=0;k<S;++k){
                        Mask m=(k==i||k==j)?unit(t.z[k]):p.all[k];
                        if(m&~a.valid[k])ok=false;
                    }
                    if(ok)v=max(v,val(p,a,i<0?0:1).p);
                }
                if(v<0)throw runtime_error("unreadable fixed comparator");
                mean[h]+=u*v;t.other[h++]=v;
            };
            other(-1,-1);
            for(int i=0;i<S;++i)for(int j=i+1;j<S;++j)other(i,j);
            states.push_back(t);
        };
        make(0,1.);
    }
    struct Reply{double avg;array<double,11> low;};
    vector<Reply> branch(int i,Mask m){
        vector<Reply> result;
        if(!m){
            Reply z{};z.low.fill(2.);result.push_back(z);return result;
        }
        for(int j=0;j<S;++j)if(i!=j){
            // Pick one representative of each unlabeled binary partition,
            // including the constant map. Each label gets the fastest path
            // passing for all completions of the local symbols.
            for(Mask n=1;n<=p.all[j];n+=2){
                Reply r{};r.low.fill(2.);
                for(Mask t:{n,p.all[j]^n})if(t){
                    double value=-1.;
                    for(auto&a:p.actions[2]){
                        bool ok=true;
                        for(int k=0;k<S;++k){
                            Mask test=(k==i)?m:(k==j)?t:p.all[k];
                            if(test&~a.valid[k])ok=false;
                        }
                        if(ok)value=max(value,val(p,a,2).p);
                    }
                    if(value<0)throw runtime_error("incomplete tree");
                    for(auto&s:states)if(fits(m,s.z[i])&&fits(t,s.z[j])){
                        r.avg+=s.p*value;
                        for(int k=0;k<11;++k)r.low[k]=min(r.low[k],value-s.other[k]);
                    }
                }
                result.push_back(r);
            }
        }
        return result;
    }
    void solve(){
        for(int i=0;i<S;++i)for(Mask m=1;m<=p.all[i];m+=2){
            auto u=branch(i,m),v=branch(i,p.all[i]^m);
            for(auto&a:u)for(auto&b:v){
                ++counted;
                for(int h=0;h<E;++h){
                    double gap=1.;
                    for(int k=0;k<11;++k){
                        gap=min(gap,(1.-eps[h])*(a.avg+b.avg-mean[k])+eps[h]*min(a.low[k],b.low[k]));
                    }
                    best[h]=max(best[h],gap);
                }
            }
        }
    }
};
int main()try{
    mt19937 rng(5590321);
    long long trees=0,states=0,live=0,reoptimized=0;
    for(int sample=0;sample<1000;++sample){
        Setup p{};p.due=77+rng()%39;p.jitter=35+rng()%41;
        bool nested=sample%2;
        for(int i=0;i<S;++i){
            int n=i<3?2+rng()%3:1;
            p.all[i]=unit(n)-1;
            for(int x=0;x<n;++x){
                int w=1+rng()%9;
                p.mass[i].push_back(w);p.total[i]+=w;
            }
        }
        for(int a=0;a<9;++a){
            int g=rng()%2;
            auto m=p.all;
            for(int j=g;j<=g+1;++j){
                int n=int(p.mass[j].size()),k=1+rng()%(n-int(nested));
                m[j]=(unit(k)-1)<<((nested?j>g:rng()%2)?n-k:0);
            }
            int duration=15+rng()%79;
            for(int k=0;k<=2;++k)p.add(k,{duration+4*k,a,m});
        }
        for(int k=0;k<=2;++k)p.add(k,{123+4*k,9,p.all});
        p.finalize();
        Brute brute(p);brute.solve();
        auto out=robust::solve(p);
        for(int h=0;h<E;++h){
            auto&b=out.policy[h];
            if(abs(brute.best[h]-b.score)>1e-9)throw runtime_error("incorrect robust value");
            if(!b.d.rows.empty()){
                audit(p,b.d,true,1,1);
                if(abs(compare(p,b.d).lower(eps[h])-b.score)>1.e-9)throw runtime_error("decode");
            }
        }
        trees+=brute.counted;states+=brute.states.size();
        if(!out.policy[0].d.rows.empty()){
            ++live;auto nominal=compare(p,out.policy[0].d);
            if(out.policy[3].score>max(0.,nominal.lower(.10))+1e-9)++reoptimized;
        }
    }
    cout<<"menus,states,trees,checks,positive,reoptimized10\n1000,"<<states<<','<<trees<<",5000,"<<live<<','<<reoptimized<<'\n';
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
