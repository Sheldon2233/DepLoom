// Compare the leaf-intersection certificate against every state and
// every fixed pair on small random menus, including unary constraints.
#include "regret.hpp"
#include <random>
#include <functional>
using namespace sensitivity;
int main()try{
    mt19937 rng(8655321);
    long long points=0,tests=0,positive=0;
    for(int sample=0;sample<1000;++sample){
        Task t{};t.L=4;
        Setup p{};p.due=70+rng()%45;p.jitter=20+rng()%55;
        for(int i=0;i<S;++i){
            int n=2+rng()%3;
            p.all[i]=unit(n)-1;
            for(int z=0;z<n;++z){
                int mass=1+rng()%7;
                p.mass[i].push_back(mass);p.total[i]+=mass;
                t.cell[i].law.push_back({{z,z},mass});
            }
        }
        for(int iter=0;iter<12;++iter){
            int g=rng()%4;
            auto m=p.all;
            for(int j=g;j<=g+1;++j){
                int n=int(p.mass[j].size()),k=1+rng()%(n-sample%2);
                m[j]=(unit(k)-1)<<((sample%2?j==g+1:rng()%2)?n-k:0);
            }
            int dur=10+rng()%84;
            for(int k=0;k<=2;++k)p.add(k,{dur+5*k,iter,m});
        }
        for(int k=0;k<=2;++k)p.add(k,{102+5*k,12,p.all});
        p.finalize();
        auto plan=paid::Split(p,t).route;
        auto test=compare(p,plan);
        vector<double> avg(11),lo(11,2.);
        Hidden h{};
        function<void(int,double)> visit=[&](int i,double prob){
            if(i<S){
                for(size_t v=0;v<p.mass[i].size();++v){
                    h.z[i]=int(v);
                    visit(i+1,prob*p.mass[i][v]/p.total[i]);
                }return;
            }
            ++points;
            auto trip=replay(p,plan,h,1,1);
            double left=double(p.score(trip.ms))/(2*p.jitter+1);
            int c=0;
            for(auto row:test.rows){
                int k=row.i<0?0:1;
                double other=-1;
                for(auto&a:p.actions[k]){
                    bool ok=true;
                    for(int j=0;j<S;++j){
                        if(j==row.i||j==row.j){
                            if(!fits(a.valid[j],h.z[j]))ok=false;
                        }else if(a.valid[j]!=p.all[j])ok=false;
                    }
                    if(ok)other=max(other,val(p,a,k).p);
                }
                if(other<0)throw runtime_error("oracle action");
                avg[c]+=prob*(left-other);
                lo[c]=min(lo[c],left-other);++c;
            }
        };
        visit(0,1.);
        if(test.rows.size()!=11)throw runtime_error("count");
        for(int h=0;h<11;++h){
            ++tests;
            if(abs(avg[h]-test.rows[h].avg)>1e-10||abs(lo[h]-test.rows[h].worst)>1e-10)
                throw runtime_error("wrong gap");
        }
        positive+=test.nominal>1e-10;
        for(int k=0;k<=20;++k){
            double e=k/20.,lower=1.;
            for(int h=0;h<11;++h)lower=min(lower,(1-e)*avg[h]+e*lo[h]);
            if(abs(lower-test.lower(e))>1e-10)throw runtime_error("wrong bound");
            if((test.radius>e+1e-9&&lower<=-1e-9)||(test.radius<e-1e-9&&lower>1e-9))
                throw runtime_error("wrong radius");
        }
    }
    cout<<"menus,states,comparators,perturbations,positive\n1000,"<<points<<','<<tests<<",21000,"<<positive<<'\n';
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
