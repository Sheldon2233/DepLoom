// Frozen comparison with an optional parallel address pair.
#include "controls.hpp"
using namespace forkbank;

int main(int argc,char**argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=2)return 1;
    Task p{};p.calibrated=true;p.rate=stoi(argv[1]);Hidden h;
    if(p.rate!=1&&p.rate!=2&&p.rate!=4)return 2;
    cout<<setprecision(14);
    int rows=0;
    while(h.read(cin,p)){
        Solver s(p);
        auto f=s.optimize();
        same(f.adaptive,indexed(s),"index");
        same(f.adaptive,brute(p),"reference");
        same(f.fixed,brute(p,true),"fixed");
        auto free=Plan{s.base(),{}};
        Task q=p;q.base+=q.fee;q.fee=0;
        Solver x(q);
        auto pf=x.optimize();
        Plan pair=prefer(f.single,pf.force_fixed);
        // f.single includes the option to skip. A bought single has
        // identical timing under both service models.
        bool pooled=pair.v.q>=0;
        bool parallel=better(pair.v,f.adaptive.v);
        vector<std::pair<string,Plan>> plan={
            {"free",free},{"single",f.single},{"fixed",f.fixed},{"adaptive",f.adaptive},
            {"always_fixed",f.force_fixed},{"always_adapt",f.force_adapt},
            {"gate",myopic(s,f,.025)},{"sides",partial(s,f,adjacent_root(s,true,true))},
            {"neighbor",neighbor(s)},{"ec",partial(s,f,ecroot(s))},{"opening",screen(s,f,true)},
            {"fixedroot",partial(s,f,f.fixed.v.q)},{"parallel",pair},
            {"choose",parallel?pair:f.adaptive}};
        if(!rows++){
            cout<<"block,id,stream_p,stream_win,stream_g,stream_t,bulk_p,bulk_win,bulk_g,bulk_t,bulk_r,switch,openers,silent";
            for(auto &a:plan)for(auto tag:{"p","er","i","j","r","g","t","win"})cout<<','<<a.first<<'_'<<tag;
            cout<<'\n';
        }
        auto stream0=stream(p),stream1=stream(q);
        auto z0=act(p,h,{},true),z1=stream1>free.v.p+EPS?act(q,h,{},true):act(p,h,free);
        int op=0;
        for(auto& z:f.early)op+=z.open>EPS;
        int a=f.adaptive.v.q;
        cout<<p.block<<','<<p.id<<','<<stream0<<','<<z0.success<<','<<z0.lane<<','<<z0.finish
            <<','<<max(stream1,free.v.p)<<','<<z1.success<<','<<z1.lane<<','<<z1.finish<<','<<z1.reads
            <<','<<parallel<<','<<op<<','<<(a>=0&&f.early[a].open<=EPS);
        for(auto &[key,policy]:plan){
            auto z=act(pooled&&(key=="parallel"||(key=="choose"&&parallel))?q:p,h,policy);
            if(z.reads>2||policy.v.p>stream0+EPS)throw runtime_error("invalid policy");
            cout<<','<<policy.v.p<<','<<policy.v.r<<','<<z.i<<','<<z.j<<','<<z.reads<<','<<z.lane<<','<<z.finish<<','<<z.success;
        }
        cout<<'\n';
    }
    return rows>0?0:1;
}
