// Reconstruct the best single-query eight-label protocol for observed replay.
// Track the interval predecessor and the selected motion in each DP entry.
#include "library.hpp"
using namespace binary;
struct Single {
    Utility val0;
    int i=-1;
    vector<std::pair<Mask,Motion>> leaves;
};
Single best(const Setup&p,const Task&t){
    Single s;
    const auto&a=p.actions[0].back();
    s.val0=val(p,a,0);s.leaves={{0,a}};
    for(int i=0;i<S;++i){
        auto o=order_by_position(t.cell[i]);int n=int(o.size()),w[64]{};
        Mask pre[64]{};Utility d[9][64];
        int par[9][64]{},idx[9][64]{};
        for(int r=0;r<n;++r){
            w[r+1]=w[r]+p.mass[i][o[r]];pre[r+1]=pre[r]|unit(o[r]);
        }
        for(int h=0;h<=8;++h)d[h][0]={0,0,0};
        for(int r=1;r<=n;++r)for(int l=0;l<r;++l){
            int j=0;
            for(auto&act:p.actions[1]){
                if(!(act.need&~(1<<i))&&contains(act.valid[i],pre[r]^pre[l])){
                    auto q=val(p,act,1)*double(w[r]-w[l]);
                    for(int h=l?2:1;h<=8;++h){
                        auto z=q+d[h-1][l];
                        if(better(z,d[h][r])){d[h][r]=z;par[h][r]=l;idx[h][r]=j;}
                    }
                    break;
                }
                ++j;
            }
        }
        auto value=d[8][n]*(1./w[n]);
        if(!better(value,s.val0))continue;
        s.val0=value;s.i=i;s.leaves.clear();
        int r=n;double total=0;
        for(int h=8;r>0;--h){
            if(h<1)throw runtime_error("one-shot capacity");
            int l=par[h][r];auto m=pre[r]^pre[l];
            auto &a=p.actions[1].at(idx[h][r]);
            if(!m||a.need&~(1<<i)||!contains(a.valid[i],m))throw runtime_error("one-shot test");
            s.leaves.emplace_back(m,a);
            total+=double(p.sum(i,m))/p.total[i]*val(p,a,1).p;
            r=l;
        }
        if(abs(value.p-total)>1.e-9)throw runtime_error("one-shot value");
    }
    return s;
}

#ifndef TEST_SINGLE
int main(int argc,char**argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int kinds=stoi(argv[2]);
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,now_p,now_win,one_p,one_win,one_y,one_i\n";
    while(h.read(cin,t))for(int k=0;k<4;++k)if(kinds>>k&1){
        auto p=generate(t,shifts.at(t.block),k);
        Single d=best(p,t);
        auto &a=p.actions[0].back();
        cout<<t.block<<','<<t.id<<','<<k<<','<<val(p,a,0).p<<','<<int(a.ms+h.noise<=p.due)<<','<<d.val0.p;
        int n=0;
        for(auto &l:d.leaves)if(d.i<0||fits(l.first,h.z[d.i])){
            cout<<','<<int(l.second.ms+h.noise<=p.due)<<','<<l.second.y<<','<<d.i<<'\n';
            ++n;
        }
        if(n!=1)throw runtime_error("leaf");
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
#endif
