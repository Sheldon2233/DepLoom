// Print a codebook before looking up the realized symbol. Inspector for
// the public examples and counterexamples, with zero-based tile numbers.
#include "noncrossing.hpp"
#include "audit.hpp"
using namespace nc;
int main(int argc,char**argv)try{
    if(argc!=5)return 1;
    Task t{};t.calibrated=true;t.rate=stoi(argv[1]);
    int block=stoi(argv[2]),id=stoi(argv[3]),kind=stoi(argv[4]);
    int n;cin>>n;vector<int> shifts(n);
    for(auto &s:shifts)cin>>s;
    for(auto &a:table)cin>>a[0]>>a[1];
    Hidden h;cout<<setprecision(14);
    while(h.read(cin,t)){
        if(t.block!=block||t.id!=id)continue;
        auto p=generate(t,shifts.at(t.block),kind);
        vector<Design> best(5,now(p));
        best[2]=best[3]=Design{};
        auto update=[&](int key,Design d){
            if(better(d.mean,best[key].mean))best[key]=std::move(d);
        };
        for(int i=0;i<S;++i){
            Cache c(i,p,t);nc::Solver s(c);
            for(int must=0;must<=1;++must){
                s.run(0,must);update(must*2,s.answer(4,0,must));
                s.run(1,must);update(must*2+1,s.answer(2,1,must));
            }
        }
        Policies pol(p);
        for(int i=0;i<S;++i){Cache c(i,p,t);first(c,pol);}
        best[4]=pol.plans[P::B21];
        vector<string>names={"free21","free12","force21","force12","b21"};
        cout<<"method,expected,reads,site,branch,positions,mask,partner,leaf,second_mask,finish,y,observed\n";
        for(int k=0;k<5;++k){
            auto &d=best[k];
            if(d.i<0)continue;
            audit(p,d,k==2||k==3,(k%2)?1:2,(k%2)?2:1);
            int b=-1;
            for(auto &r:d.rows){
                ++b;int j=r.second.j,leaf=-1;
                string positions;
                for(int z:order_by_position(t.cell[d.i]))positions+=fits(r.first,z)?"1":"0";
                for(auto &a:r.second.list){
                    bool observed=fits(r.first,h.z[d.i])&&(j<0||fits(a.valid,h.z[j]));
                    cout<<names[k]<<','<<d.mean.p<<','<<d.mean.r<<','<<d.i<<','<<b<<','<<positions
                        <<','<<r.first<<','<<j<<','<<++leaf<<','<<a.valid<<','<<a.ms<<','<<a.y<<','<<observed<<'\n';
                }
            }
        }
        return 0;
    }
    return 1;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
