// Charge the control message that selects an address and its question.
// Also allow the fixed pair two uncompressed replies, even in parallel.
#include "noncrossing.hpp"
#include "audit.hpp"
using namespace nc;

namespace paid {
struct Pair {
    Utility best;
    int i=-1,j=-1,ms=-1,y=0;
};
// Equal read count. With two readers in parallel the dispatch clock
// advances by only one slot. The best pair is selected without hidden data.
Pair full(const Setup&p,int k){
    Pair w;
    for(int i=0;i<S;++i)for(int j=i+1;j<S;++j){
        vector<const Motion*> acts;
        for(auto&a:p.actions[k])if(!(a.need&~((1<<i)|(1<<j))))acts.push_back(&a);
        Utility v{0,2,0};
        for(size_t x=0;x<p.mass[i].size();++x){
            Mask pending=p.all[j];
            for(auto a:acts)if(fits(a->valid[i],int(x))){
                Mask yes=a->valid[j]&pending;
                if(yes){
                    double f=double(p.mass[i][x])*p.sum(j,yes)/p.total[i]/p.total[j];
                    v.p+=f*val(p,*a,k).p;v.t+=f*a->ms;
                    pending^=yes;
                }
                if(!pending)break;
            }
            if(pending)throw runtime_error("bank did not exhaust the support");
        }
        if(better(v,w.best)){w.best=v;w.i=i;w.j=j;}
    }
    return w;
}
void play(Pair&w,const Setup&p,int k,const Hidden&h){
    for(auto&a:p.actions[k])if(!(a.need&~((1<<w.i)|(1<<w.j)))&&
        fits(a.valid[w.i],h.z[w.i])&&fits(a.valid[w.j],h.z[w.j])){
        w.ms=a.ms;w.y=a.y;return;
    }
    throw runtime_error("no path for fixed pair");
}
// One first bit, one control bit (reader and test), one final bit.
// Compare an optimized cut, the most balanced cut, and a fixed reader
// allowed to adapt its binary test to a single control bit.
struct Split {
    Design route,threshold,median,feedback;
    Split(const Setup&p,const Task&t){
        for(int i=0;i<S;++i){
            Cache c(i,p,t);
            auto&o=c.order[i];int n=int(o.size());
            Mask pre[64]={};int weight[64]={};
            for(int z=0;z<n;++z){
                pre[z+1]=pre[z]|unit(o[z]);
                weight[z+1]=weight[z]+p.mass[i][o[z]];
            }
            int balance=weight[n];
            for(int r=1;r<n;++r)balance=min(balance,abs(2*weight[r]-weight[n]));
            for(int l=0;l<n;++l)for(int r=l+1;r<=n;++r){
                if(l>0&&r==n)continue;
                Mask a=pre[r]^pre[l],b=p.all[i]^a;
                int u=c.find(a),v=b?c.find(b):u;
                const auto&x=c.rows[u];const auto&y=c.rows[v];
                double w=double(weight[r]-weight[l])/weight[n];
                auto consider=[&](Design&d,const Cont&A,const Cont&B){
                    auto z=A.value*w+B.value*(1.-w);
                    if(better(z,d.mean)){
                        d={i,{{a,A}},z};
                        if(b)d.rows.emplace_back(b,B);
                    }
                };
                consider(route,x.forced[0],y.forced[0]);
                if(!l){
                    consider(threshold,x.forced[0],y.forced[0]);
                    if(balance==abs(2*weight[r]-weight[n]))
                        consider(median,x.forced[0],y.forced[0]);
                }
                for(int j=0;j<S;++j)if(i!=j)consider(feedback,x.fixed[j],y.fixed[j]);
            }
        }
        for(auto d:{&route,&threshold,&median,&feedback})audit(p,*d,true,1,1);
        if(better(median.mean,threshold.mean)||better(threshold.mean,route.mean)||
           better(feedback.mean,route.mean))throw runtime_error("first-cut ordering");
    }
};
} // namespace paid

#ifndef TEST_PAID
int main(int argc,char **argv)try{
    if(argc!=2)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,changes";
    for(string name:{"route","cut","median","feedback","fixedraw","parallel"})
        for(auto z:{"p","win","i","j","ms","y"})cout<<','<<name<<'_'<<z;
    cout<<'\n';
    while(h.read(cin,t))for(int k=0;k<4;++k){
        auto p=generate(t,shifts.at(t.block),k);
        paid::Split x(p,t);
        auto slow=paid::full(p,2),fast=paid::full(p,1);
        if(slow.best.p>fast.best.p+1.e-9||slow.best.p<x.feedback.mean.p-1.e-9)
            throw runtime_error("raw ordering");
        bool change=x.route.rows.size()==2&&x.route.rows[0].second.j!=x.route.rows[1].second.j;
        cout<<t.block<<','<<t.id<<','<<k<<','<<change;
        for(auto d:{&x.route,&x.threshold,&x.median,&x.feedback}){
            auto r=replay(p,*d,h,1,1);
            cout<<','<<d->mean.p<<','<<r.win<<','<<r.i<<','<<r.j<<','<<r.ms<<','<<r.y;
        }
        for(auto z:{&slow,&fast}){
            paid::play(*z,p,z==&slow?2:1,h);
            cout<<','<<z->best.p<<','<<(z->ms+h.noise<=p.due)<<','<<z->i<<','<<z->j<<','<<z->ms<<','<<z->y;
        }
        cout<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
#endif
