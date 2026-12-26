// Exploratory control. Independent passage boundaries and variable order length.
#include "policy.hpp"
using namespace crossing;
int main(){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    cout<<setprecision(14)<<"block,trial,pitch,due,skip_p,fixed_p,adaptive_p,fixed_r,adaptive_r\n";
    Problem p{}; Replay tape;
    while(tape.load(cin,p)){
        Planner s(p);
        auto z=s.stop(0);
        Value fixed=s.best_order();
        Value adaptive=s.solve(0,s.informative,0,p.b);
        if(fixed.p+eps<z.p||adaptive.p+eps<fixed.p)throw runtime_error("bad ordering");
        cout<<p.block<<','<<p.trial<<','<<p.pitch<<','<<p.due<<','<<z.p<<','<<fixed.p<<','
            <<adaptive.p<<','<<fixed.reads<<','<<adaptive.reads<<'\n';
    }
}
