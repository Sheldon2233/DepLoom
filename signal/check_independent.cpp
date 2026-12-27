// Exhaustive zero-relay oracle. The second encoder must use the same
// (possibly noncontiguous) partition for each first cell reaching it.
// In this small oracle even the simulation's pruning of paths is optional.
#define TEST_SEPARATE
#include "independent.cpp"
#define TEST_PAID
#include "control.cpp"
#define TEST_SWITCH
#include "switch.cpp"
#include <random>
using namespace separate;

namespace exhaustive {
struct Test {
    const Setup&p;
    vector<vector<Groups>> options;
    int64_t tried=0;
    explicit Test(const Setup&x):p(x){
        options.resize(15);
        for(int n=1;n<=7;++n)for(int cap:{2,4}){
            Groups seq;
            function<void(int)> go=[&](int b){
                if(b==n){options[2*n+(cap==4)-1].push_back(seq);return;}
                for(int k=0;k<int(seq.size());++k){
                    seq[k]|=unit(b);go(b+1);seq[k]^=unit(b);
                }
                if(int(seq.size())<cap){seq.push_back(unit(b));go(b+1);seq.pop_back();}
            };
            go(0);
        }
    }
    const vector<Groups>&codes(int i,int a)const{return options[2*p.mass[i].size()+(a==2)-1];}
    // For a fixed root partition and a fixed assignment of its rows to
    // destinations, each reader can optimize its own static code separately.
    // Enumerate including second labels that mix distant observations.
    tuple<double,double,double> charged()const{
        double route=0,feedback=0,full=0;
        for(int i=0;i<S;++i){
            auto evaluate=[&](Mask u,int j,Mask w,int k){
                double value=0;
                for(const auto&r:p.actions[k]){
                    bool pass=true;
                    for(int h=0;h<S;++h){
                        auto set=h==i?u:(h==j?w:p.all[h]);
                        if(set&~r.valid[h])pass=false;
                    }
                    if(pass)value=max(value,val(p,r,k).p);
                }
                return value*(double(p.sum(i,u))/p.total[i])*(double(p.sum(j,w))/p.total[j]);
            };
            for(int j=i+1;j<S;++j){
                double prob=0;
                for(size_t k=0;k<p.mass[i].size();++k)for(size_t l=0;l<p.mass[j].size();++l)
                    prob+=evaluate(unit(k),j,unit(l),2);
                full=max(full,prob);
            }
            for(auto&first:codes(i,1)){
                double value=0,parallel[S]={};
                for(auto u:first){
                    double best=0;
                    for(int j=0;j<S;++j)if(i!=j){
                        double here=0;
                        for(auto&second:codes(j,1)){
                            double z=0;
                            for(auto w:second)z+=evaluate(u,j,w,2);
                            here=max(z,here);
                        }
                        best=max(best,here);
                        parallel[j]+=here;
                    }
                    value+=best;
                }
                route=max(route,value);
                feedback=max(feedback,*max_element(parallel,parallel+S));
            }
        }
        return {route,feedback,full};
    }
    std::pair<Utility,Utility> solve(int a){
        Utility adapt,fixed;
        for(int i=0;i<S;++i)for(auto&x:codes(i,a)){
            int m=int(x.size());
            array<vector<Utility>,S> records;
            for(int j=0;j<S;++j)if(j!=i){
                auto&best=records[j];best.resize(1<<m);best[0]={0,0,0};
                for(auto&y:codes(j,3-a)){
                    vector<Utility> parts;
                    for(auto u:x){
                        Utility v{0,0,0};
                        for(auto w:y){
                            Utility z;
                            for(auto&r:p.actions[2]){
                                bool ok=true;
                                for(int h=0;h<S;++h){
                                    Mask available=h==i?u:(h==j?w:p.all[h]);
                                    if(available&~r.valid[h])ok=false;
                                }
                                if(ok&&better(val(p,r,2),z))z=val(p,r,2);
                            }
                            if(z.p<0)throw runtime_error("no oracle route");
                            v=v+z*(double(p.sum(j,w))/p.total[j]);
                        }
                        parts.push_back(v*(double(p.sum(i,u))/p.total[i]));
                    }
                    for(int b=1;b<(1<<m);++b){
                        Utility v{0,0,0};
                        for(int k=0;k<m;++k)if(b>>k&1)v=v+parts[k];
                        if(better(v,best[b]))best[b]=v;
                    }
                    ++tried;
                }
                if(better(best.back(),fixed))fixed=best.back();
            }
            int dest[S]={};
            function<void(int)> order=[&](int k){
                if(k<m){
                    for(int j=0;j<S;++j)if(i!=j){dest[j]|=1<<k;order(k+1);dest[j]^=1<<k;}
                }else{
                    Utility u{0,0,0};
                    for(int j=0;j<S;++j)if(j!=i)u=u+records[j][dest[j]];
                    if(better(u,adapt))adapt=u;
                }
            };
            order(0);
        }
        return {adapt,fixed};
    }
};
}
int main()try{
    mt19937 gen(3145498);
    int checked=0,earlier=0,later=0;
    int geometries=0,control=0,cover=0,better_switch=0;
    auto agree=[](double x,double y){if(abs(x-y)>1.e-9)throw runtime_error("charged optimum");};
    long long partitions=0;
    auto match=[&](Utility x,Utility y){
        if(abs(x.p-y.p)>1e-9||abs(x.r-y.r)>1e-9||abs(x.t-y.t)>1e-7)
            throw runtime_error("zero-relay optimum");
        ++checked;
    };
    for(int trial=0;trial<600;++trial){
        Task t{};t.L=4;
        Setup p{};p.due=40+gen()%92;p.jitter=gen()%36;
        for(int i=0;i<S;++i){
            int n=i==trial%S?2+gen()%5:1+gen()%4;
            p.all[i]=unit(n)-1;
            for(int h=0;h<n;++h){
                int w=1+gen()%13;
                p.mass[i].push_back(w);p.total[i]+=w;
                t.cell[i].law.push_back({{h,h},w});
            }
        }
        auto side=[&](int g,bool high){
            Mask m=unit(1+gen()%p.mass[g].size())-1;
            return high?m<<(pop(p.all[g])-pop(m)):m;
        };
        for(int l=0;l<18;++l){
            int g=gen()%4;
            auto a=p.all;
            a[g]=side(g,gen()%2);a[g+1]=side(g+1,gen()%2);
            int duration=30+gen()%70;
            for(int k=0;k<=2;++k)p.add(k,{duration+6*k,l,a});
        }
        for(int k=0;k<=2;++k)p.add(k,{102+6*k,-1,p.all});
        p.finalize();
        exhaustive::Test brute(p);
        auto first=brute.solve(2),last=brute.solve(1);
        auto x=Answers(p,t);
        match(x.first.mean,first.first);match(x.last.mean,last.first);
        match(x.common.mean,first.second);match(x.reverse.mean,last.second);
        earlier+=first.first.p>last.first.p+1.e-9;
        later+=last.first.p>first.first.p+1.e-9;
        partitions+=brute.tried;
        auto [route,feedback,full]=brute.charged();
        auto plan=paid::Split(p,t);
        agree(plan.route.mean.p,route);agree(plan.feedback.mean.p,feedback);
        agree(paid::full(p,2).best.p,full);
        control+=3;
        // Replace the raw menu with one-direction nested tests at
        // each endpoint, with at least two symbols and a genuine null.
        Task h{};h.L=4;
        Setup q{};q.due=80;q.jitter=45;
        mt19937 rand2(671321+trial);
        for(int j=0;j<S;++j){
            int n=2+rand2()%3;
            q.all[j]=unit(n)-1;
            for(int k=0;k<n;++k){
                int w=1+rand2()%17;
                q.mass[j].push_back(w);q.total[j]+=w;
                h.cell[j].law.push_back({{k,k},w});
            }
        }
        for(int a=0;a<14;++a){
            int g=rand2()%4;
            auto v=q.all;
            v[g]=unit(1+rand2()%(q.mass[g].size()-1))-1;
            v[g+1]^=unit(1+rand2()%(q.mass[g+1].size()-1))-1;
            int duration=20+rand2()%85;
            for(int k=0;k<=2;++k)q.add(k,{duration+6*k,a,v});
        }
        for(int k=0;k<=2;++k)q.add(k,{105+6*k,-1,q.all});
        q.finalize();
        auto geo=coverrule::solve(q);
        if(!geo.eligible)throw runtime_error("unexpected unary predicate");
        exhaustive::Test test(q);
        auto [v,w,c]=test.charged();
        double u=test.solve(2).second.p;
        agree(geo.fixed,u);agree(geo.routed,v);agree(geo.paid,max(u,v));
        auto z=paid::Split(q,h);agree(z.threshold.mean.p,v);
        if(w>u+1.e-9)throw runtime_error("static feedback more valuable than fixed");
        cover+=geo.cover;
        better_switch+=v>u+1.e-9;
        ++geometries;
    }
    cout<<"menus,partition_pairs,checks,earlier_better,later_better,charged_checks,nested_menus,covered,routing_wins\n"
        <<600<<','<<partitions<<','<<checked<<','<<earlier<<','<<later<<','<<control<<','<<geometries<<','<<cover<<','<<better_switch<<'\n';
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
