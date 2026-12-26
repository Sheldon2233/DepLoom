// Exact matching at the level of an individual dispatch.
#include "controls.hpp"
using namespace forkbank;

#include "mask.hpp"

int main(int argc,char**argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    Task p{};Hidden h;
    p.calibrated=argc>1&&string(argv[1])=="planar";
    cout<<setprecision(14)<<"block,id,swap_p,swap_win,swap_j,swap_t,locked_p,locked_win,locked_j,locked_t\n";
    while(h.read(cin,p)){
        Solver s(p);
        auto set=s.optimize();
        Plan swap=change(s,set.fixed,false),locked=change(s,set.adaptive,true);
        if(swap.v.p+EPS<set.fixed.v.p||swap.v.p>set.adaptive.v.p+EPS||
           locked.v.p>set.fixed.v.p+EPS)throw runtime_error("monotonicity");
        auto f=act(p,h,set.fixed),a=act(p,h,set.adaptive);
        auto m=act(p,h,swap),n=act(p,h,locked);
        if(f.i!=m.i||a.i!=n.i||f.reads!=m.reads||a.reads!=n.reads)
            throw runtime_error("unpaired");
        cout<<p.block<<','<<p.id<<','<<swap.v.p<<','<<m.success<<','<<m.j<<','<<m.finish
            <<','<<locked.v.p<<','<<n.success<<','<<n.j<<','<<n.finish<<'\n';
    }
}
