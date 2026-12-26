// Exhaustive comparison of the two clocks, shortlist and local budget.
#include "shortlist.hpp"
#include "envelope.hpp"
#include "frontier.hpp"
#include "mask.hpp"
using namespace forkbank;

pair<double,double> match(Solver&s,const Front& f){
    auto h=frontier(s);
    double limit=f.fixed.v.r;
    Val a=h[0];
    for(auto b:h){
        if(b.r>limit+EPS){
            double w=(limit-a.r)/(b.r-a.r);
            return {a.p+w*(b.p-a.p),limit};
        }
        a=b;
    }
    return {a.p,a.r};
}

int main(int argc,char**argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=2)return 1;
    Task p{};int mode=stoi(argv[1]);p.calibrated=mode>0;
    if(mode)p.rate=mode;
    Hidden h;
    cout<<setprecision(14)<<"block,id,b,free,single,fixed,adaptive,forced,er,local_er,local,root,mask,locked,neighbor,short,bound,exact,short_win,neighbor_win,fixed_win,adaptive_win,mask_win,locked_win,short_reads,changed,adjacent,branch,silent,skip,full\n";
    int n=0;
    while(h.read(cin,p)){
        Solver s(p);
        auto f=s.optimize();
        auto z=shortlist(s);
        auto a=shortlist(s,true).rule;
        same(a,neighbor(s),"adjacent");
        same(f.adaptive,envelope(s),"prefix/suffix");
        same(f.adaptive,indexed(s),"index");
        same(f.adaptive,brute(p),"full");
        same(f.fixed,brute(p,true),"committed");
        guarantee(s,f,z);
        auto [v,r]=match(s,f);
        if(v<f.fixed.v.p-EPS||v>f.adaptive.v.p+EPS||r>f.fixed.v.r+EPS)throw runtime_error("hull");
        if(z.rule.v.p+EPS<a.v.p)throw runtime_error("monotonicity");
        auto m=change(s,f.fixed,false),l=change(s,f.adaptive,true);
        auto f1=act(p,h,f.fixed),f2=act(p,h,f.adaptive);
        auto k1=act(p,h,m),k2=act(p,h,l);
        auto q1=act(p,h,z.rule),q2=act(p,h,a);
        if(f1.reads!=k1.reads||f2.reads!=k2.reads)throw runtime_error("stop mask");
        double b=stop(p,2,winner(p,s.x,2)).p;
        int i=f.adaptive.v.q;
        bool branch=false,full=true;
        for(int t=0;t<=p.L;++t)if(flags(p,t,s.x[t],0))full=false;
        if(full)same(f.adaptive,covered(s),"closed form");
        int j=-1;
        for(auto v:f.adaptive.next)if(v>=0){if(j>=0&&j!=v)branch=true;j=v;}
        if(!branch&&f.adaptive.v.p>f.fixed.v.p+EPS)throw runtime_error("common address");
        cout<<p.block<<','<<p.id<<','<<b<<','<<s.base().p<<','<<f.single.v.p<<','<<f.fixed.v.p<<','<<f.adaptive.v.p
            <<','<<f.force_adapt.v.p-f.force_fixed.v.p<<','<<f.fixed.v.r<<','<<r<<','<<v
            <<','<<partial(s,f,f.fixed.v.q).v.p<<','<<m.v.p<<','<<l.v.p<<','<<a.v.p<<','<<z.rule.v.p
            <<','<<z.bound<<','<<(z.bound<=EPS)<<','<<q1.success<<','<<q2.success<<','<<f1.success<<','<<f2.success
            <<','<<k1.success<<','<<k2.success<<','<<q1.reads<<','<<(k1.j!=f1.j)
            <<','<<(f2.j>=0&&abs(f2.i-f2.j)==1)<<','<<branch<<','<<(i>=0&&f.early[i].open<=EPS)
            <<','<<(i<0)<<','<<full<<'\n';
        ++n;
    }
    return !n;
}
