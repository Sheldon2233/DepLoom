// Stronger comparators: one 3-bit call, prefix coding, late allocation,
// and a one-transfer full bank. Record the individual cases for checking.
#include "prefix.hpp"
using namespace flexible;
// A full bank read exposes all dense histories at the one-query clock.
// Compute the chance that each motion wins by inclusion on the chain.
Utility bank(const Setup&p){
    // Surviving probability mass by local symbol at the current site.
    // Paths can be grouped by their single edge, with unary restrictions
    // placed on either incident edge. For each distinct time find the
    // probability of avoiding all paths with duration up to that time.
    const auto &pool=p.actions[1];
    array<vector<Mask>,S-1>blocked;
    for(int i=0;i<S-1;i++)blocked[i].resize(p.mass[i].size());
    Utility answer{0,1,0};
    double left=1.;
    for(int k=0;k<int(pool.size());++k){
        const auto&a=pool[k];int i=a.need?min(S-2,low(a.need)):0;
        if(a.need&~(3<<i))throw runtime_error("not an adjacent pair");
        for(Mask x=a.valid[i];x;x&=x-1)blocked[i][low(x)]|=a.valid[i+1];
        if(k+1<int(pool.size())&&a.ms==pool[k+1].ms)continue;
        double w[64]{};
        for(int z=0;z<int(p.mass[0].size());++z)w[z]=double(p.mass[0][z])/p.total[0];
        for(int j=0;j<S-1;++j){
            double v[64]{};
            for(int z=0;z<int(p.mass[j].size());++z)if(w[z]){
                for(Mask m=p.all[j+1]^blocked[j][z];m;m&=m-1)v[low(m)]+=w[z];
            }
            for(int y=0;y<int(p.mass[j+1].size());++y)w[y]=v[y]*p.mass[j+1][y]/p.total[j+1];
        }
        double next=accumulate(w,w+p.mass[S-1].size(),0.);
        auto r=val(p,a,1);
        answer.p+=(left-next)*r.p;answer.t+=(left-next)*r.t;
        left=next;
    }
    if(abs(left)>1e-9)throw runtime_error("missing detour in bank evaluation");
    return answer;
}

Utility single(const Setup&p,int i,const vector<int>&o,int capacity){
    // Best one-query action per interval, using one field of up to 3 bits.
    int n=int(o.size()),w[64]{};
    Mask pre[64]{};
    Utility a[9][64];
    for(int r=0;r<n;++r){
        w[r+1]=w[r]+p.mass[i][o[r]];pre[r+1]=pre[r]|unit(o[r]);
    }
    for(int t=0;t<=capacity;++t)a[t][0]={0,0,0};
    for(int r=1;r<=n;++r)for(int l=0;l<r;++l){
        for(auto&act:p.actions[1])if(!(act.need&~(1<<i))&&cover(act.valid[i],pre[r]^pre[l])){
            Utility q=val(p,act,1)*double(w[r]-w[l]);
            for(int t=l?2:1;t<=capacity;++t){
                auto z=q+a[t-1][l];
                if(better(z,a[t][r]))a[t][r]=z;
            }
            break;
        }
    }
    return a[capacity][n]*(1./w[n]);
}

struct Extension {
    Utility zero,one,bulk;
    Tree forced,flex;
    bool singleless=true;
};
Extension solve_extra(const Setup&p,const Task&t){
    Extension out;
    out.zero=out.one=out.bulk=now(p).mean;
    out.flex.plan=now(p);
    auto v=bank(p);
    if(better(v,out.bulk))out.bulk=v;
    // The optional prefix policy allows a pure 3-bit one-shot message.
    int baseline=p.actions[1].back().ms;
    if(p.actions[2].back().ms-baseline!=t.fee)out.singleless=false;
    for(auto&a:p.actions[1])if(a.ms<baseline&&pop(a.need)<=1)out.singleless=false;
    for(int i=0;i<S;++i){
        Cache c(i,p,t);
        auto q=single(p,i,c.order[i],8);
        if(better(q,out.one))out.one=q;
        nc::Solver s(c);
        auto x=Prefix(s,true).answer();
        auto y=Prefix(s,false).answer();
        if(better(x.plan.mean,out.forced.plan.mean))out.forced=std::move(x);
        if(better(y.plan.mean,out.flex.plan.mean))out.flex=std::move(y);
    }
    if(out.one.p>out.flex.plan.mean.p+1.e-8||out.forced.plan.mean.p>out.flex.plan.mean.p+1.e-8||
       out.flex.plan.mean.p>out.bulk.p+1.e-8)throw runtime_error("extension hierarchy");
    return out;
}
#ifndef DEPLOOM_TEST_ORACLE
int main(int argc,char**argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc<2||argc>3)return 1;
    Task t{};t.calibrated=true;t.rate=stoi(argv[1]);
    int kinds=argc==3?stoi(argv[2]):15;
    int n;cin>>n;vector<int> shifts(n);
    for(auto &u:shifts)cin>>u;
    for(auto &a:table)cin>>a[0]>>a[1];
    Hidden h;
    cout<<setprecision(14)<<"block,id,kind,quiet,now_p,one_p,one_er,bulk_p,bulk_er";
    for(string k:{"prefixM","prefix"})for(string name:{"p","er","bits","win","i","j","ms","y","width"})
        cout<<','<<k<<'_'<<name;
    cout<<"\n";
    int count=0;
    while(h.read(cin,t)){
        ++count;
        for(int k=0;k<=3;++k)if(kinds&(1<<k)){
            auto p=generate(t,shifts.at(t.block),k);
            auto e=solve_extra(p,t);
            cout<<t.block<<','<<t.id<<','<<k<<','<<e.singleless<<','<<e.zero.p<<','<<e.one.p
                <<','<<e.one.r<<','<<e.bulk.p<<','<<e.bulk.r;
            for(auto tree:{&e.forced,&e.flex}){
                auto&m=tree->plan;
                int j=m.i;int width=0;
                if(j>=0)for(int a=0;a<int(m.rows.size());++a)
                    if(fits(m.rows[a].first,h.z[j]))width=tree->length[a];
                auto r=replay(p,m,h,width,3-width);
                cout<<','<<m.mean.p<<','<<m.mean.r<<','<<r.bits<<','<<r.win<<','<<r.i<<','<<r.j
                    <<','<<r.ms<<','<<r.y<<','<<width;
            }
            cout<<'\n';
        }
    }
    return !count;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
#endif
