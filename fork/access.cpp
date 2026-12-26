// What changes if the archive serves a precommitted pair in parallel?
// This is an alternative access model, not the two serial read comparison.
#include "controls.hpp"
using namespace forkbank;
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    cout<<setprecision(14);
    Task p{}; Hidden h;
    cout<<"block,id,fee,serial,serial_r,parallel,parallel_r,stream,bulk,five,"
          "serial_win,parallel_win,bulk_win,five_win,dual,parallel_dual\n";
    while(h.read(cin,p)){
        for(int cost:{0,2,6,12,24,40}){
            p.fee=cost;
            Solver x(p);
            auto v=x.optimize();
            auto prior=x.base();
            const double free=stream(p);
            const auto actual=act(p,h,v.adaptive);
            const auto forced=act(p,h,v.force_adapt);
            Task q=p;
            q.base+=cost;
            q.fee=0;
            Solver fast(q);
            auto all=fast.optimize();
            // Fix both addresses before seeing either answer. A single or
            // no transaction is also available at the nominal start.
            Plan pooled=prefer(Plan{prior,{}},prefer(v.single,all.force_fixed));
            double pack=stream(q);
            auto duo=pooled.v.q<0?act(p,h,pooled):act(q,h,pooled);
            auto force=act(q,h,all.force_fixed);
            int burst=pack<=prior.p+EPS?act(p,h,{}).success:act(q,h,{},true).success;
            q.base=p.base+cost*(p.L+1);
            double five=stream(q);
            int serial=five<=prior.p+EPS?act(p,h,{}).success:act(q,h,{},true).success;
            if(free+EPS<v.adaptive.v.p||free+EPS<pooled.v.p||pack+EPS<all.force_fixed.v.p)
                throw runtime_error("stream order");
            if(duo.reads>2||force.reads!=2||forced.reads!=2)throw runtime_error("cap");
            cout<<p.block<<','<<p.id<<','<<cost<<','<<v.adaptive.v.p<<','<<v.adaptive.v.r
                <<','<<pooled.v.p<<','<<pooled.v.r<<','<<free<<','<<max(pack,prior.p)<<','
                <<max(five,prior.p)<<','<<actual.success<<','<<duo.success<<','<<burst<<','
                <<serial<<','<<v.force_adapt.v.p<<','<<all.force_fixed.v.p<<'\n';
        }
    }
}
