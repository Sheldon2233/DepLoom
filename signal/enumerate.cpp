// Independent finite oracle. Generate all set partitions, including
// crossing cells, and evaluate their Cartesian action rectangles.
// Does not call any response grouping or optimized selection routine.
#define DEPLOOM_TEST_ORACLE
#include "extensions.cpp"
#include <random>
#include <functional>
using namespace nc;

struct Brute {
    const Setup&p;
    vector<vector<Mask>> split[9][5];
    int leaves=0;
    Utility costs[2][3][128];
    Brute(const Setup &q):p(q){
        for(int n=1;n<=7;++n)for(int cap:{1,2,3,4}){
            vector<Mask> groups;
            function<void(int)> expand=[&](int z){
                if(z==n){split[n][cap].push_back(groups);return;}
                for(size_t x=0;x<groups.size();++x){
                    groups[x]|=unit(z);expand(z+1);groups[x]^=unit(z);
                }
                if(int(groups.size())<cap){
                    groups.push_back(unit(z));expand(z+1);groups.pop_back();
                }
            };
            expand(0);
        }
    }
    Utility evaluate(int i,int first,int last,bool force,int fixed=-1){
        vector<Utility> value(1<<p.mass[i].size());
        auto choose=[&](int k,Mask a,int j,Mask b){
            Utility u;
            for(auto &m:p.actions[k]){
                bool usable=true;
                for(int g=0;g<S;++g){
                    Mask need=g==i?a:g==j?b:p.all[g];
                    if(need&~m.valid[g]){usable=false;break;}
                }
                if(usable&&better(val(p,m,k),u))u=val(p,m,k);
            }
            return u;
        };
        for(Mask a=1;a<=p.all[i];++a){
            Utility v=force?Utility{}:choose(1,a,-1,0);
            for(int j=0;j<S;++j)if(j!=i&&(fixed<0||fixed==j)){
                vector<Utility> disjoint(1<<p.mass[j].size());
                for(Mask b=1;b<=p.all[j];++b)disjoint[b]=choose(2,a,j,b);
                for(auto&partition:split[p.mass[j].size()][last]){
                    Utility y{0,0,0};
                    for(auto b:partition)y=y+disjoint[b]*(double(p.sum(j,b))/p.total[j]);
                    if(better(y,v))v=y;
                    ++leaves;
                }
            }
            value[a]=v;
            if(fixed<0){
                costs[force][last==2?1:2][a]=v;
                if(!force)costs[0][0][a]=choose(1,a,-1,0);
            }
        }
        Utility best;
        for(auto&partition:split[p.mass[i].size()][first]){
            Utility v{0,0,0};
            for(auto a:partition)v=v+value[a]*(double(p.sum(i,a))/p.total[i]);
            if(better(v,best))best=v;
        }
        return best;
    }
    Utility kraft(int i,bool mandatory,int capacity=8){
        // Buried inside the oracle are all subsets, without ordering
        // or a noncrossing restriction. For each subset containing its
        // first element, try all feasible first codeword lengths.
        Utility dp[9][128];
        for(int k=0;k<=capacity;++k)dp[k][0]={0,0,0};
        for(int k=1;k<=capacity;++k){
            for(Mask a=1;a<=p.all[i];++a){
                for(Mask m=a;m;m=(m-1)&a){
                    if((m&unit(low(a)))==0)continue;
                    for(int h=mandatory;h<=2&&(1<<h)<=k;++h){
                        auto u=dp[k-(1<<h)][a^m];
                        if(u.p<0)continue;
                        u=u+costs[mandatory][h][m]*double(p.sum(i,m));
                        if(better(u,dp[k][a]))dp[k][a]=u;
                    }
                }
            }
        }
        return dp[capacity][p.all[i]]*(1./p.total[i]);
    }
    Utility full()const{
        Utility u{0,0,0};
        Mask z[S]={};
        function<void(int,double)> assign=[&](int i,double prob){
            if(i<S){
                for(int r=0;r<int(p.mass[i].size());++r){
                    z[i]=unit(r);
                    assign(i+1,prob*p.mass[i][r]/p.total[i]);
                }
                return;
            }
            for(auto&a:p.actions[1]){
                bool ok=true;
                for(int j=0;j<S;++j)ok&=(z[j]&a.valid[j])!=0;
                if(ok){u=u+val(p,a,1)*prob;return;}
            }
            throw runtime_error("full coverage");
        };
        assign(0,1.);
        return u;
    }
};

int main()try{
    mt19937 gen(739551);
    int checks=0,plans=0,arbitrary=0,prefix_checks=0,bank_checks=0;
    auto match=[](Utility x,Utility y){
        if(abs(x.p-y.p)>1e-9||abs(x.r-y.r)>1e-9||abs(x.t-y.t)>1e-7)
            throw runtime_error("extension oracle");
    };long long branches=0;
    for(int trial=0;trial<600;++trial){
        Task t{};t.L=4;
        Setup p{};
        p.due=51+int(gen()%82);
        p.jitter=int(gen()%35);
        for(int i=0;i<S;++i){
            int n=(i==trial%S?2+gen()%6:1+gen()%4);
            p.all[i]=unit(n)-1;
            for(int h=0;h<n;++h){
                int w=1+gen()%12;
                t.cell[i].law.push_back({{h,h},w});
                p.mass[i].push_back(w);p.total[i]+=w;
            }
        }
        auto side=[&](int g,bool high){
            Mask m=unit(1+gen()%p.mass[g].size())-1;
            return high?m<<(pop(p.all[g])-pop(m)):m;
        };
        for(int l=0;l<15;++l){
            int g=gen()%4;
            int t0=30+gen()%70;
            auto a=p.all;
            a[g]=side(g,false);a[g+1]=side(g+1,true);
            for(int k=0;k<=2;++k){
                p.add(k,{t0+6*k,l,a});
                if(gen()%4==0)a[g]&=side(g,false);
                if(gen()%4==0)a[g+1]&=side(g+1,true);
            }
        }
        for(int k=0;k<=2;++k)p.add(k,{102+6*k,-1,p.all});
        p.finalize();
        Brute ref(p);
        match(bank(p),ref.full());++bank_checks;
        Policies opt(p);
        Utility global=now(p).mean;
        for(int i=0;i<S;++i){
            Cache ordered(i,p,t);first(ordered,opt);
            Cache cache(i,p,t);
            nc::Solver q(cache);
            for(int mode=0;mode<6;++mode){
                int last=(mode/2)%2;
                bool force=mode%2;
                int fixed=(mode<4?-1:(i+1)%S);
                q.run(last,force,fixed);++plans;
                for(int b:{2,3,4}){
                    auto truth=ref.evaluate(i,b,last?4:2,force,fixed);
                    auto full=q.answer(b,last,force,fixed);
                    audit(p,full,force,b==2?1:2,last?2:1);
                    if(abs(full.mean.p-truth.p)>1e-9||abs(full.mean.r-truth.r)>1e-9||
                       abs(full.mean.t-truth.t)>1e-7)throw runtime_error("noncrossing optimum");
                    ++checks;
                    if(mode==0&&b==4&&strict(truth,global))global=truth;
                }
            }
            for(bool force:{false,true}){
                auto a=flexible::Prefix(q,force).answer();
                auto b=ref.kraft(i,force);
                match(a.plan.mean,b);
                ++prefix_checks;
            }
        }
        branches+=ref.leaves;
        if(global.p+1.e-11<opt.plans[P::B21].mean.p)throw runtime_error("ordered");
        arbitrary+=(global.p-opt.plans[P::B21].mean.p>1.e-9);
    }
    cout<<"menus,conditioned_cases,partitions_scored,checks,unrestricted_better,prefix_checks,bank_checks\n";
    cout<<600<<','<<plans<<','<<branches<<','<<checks<<','<<arbitrary<<','<<prefix_checks<<','<<bank_checks<<'\n';
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
