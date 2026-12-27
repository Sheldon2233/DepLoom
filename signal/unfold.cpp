// Hold the serial decision tree fixed. First save 12 ms on its original
// actions, then decode again, then use the spare endpoint's actual reply.
// Two control branches can have identical addresses. Comparisons of
// three distinct sites use only trees whose second address changes.
#define TEST_PAID
#include "control.cpp"
using namespace paid;

struct Breakout {
    double earlier=0.,redecode=0.,all=0.;
};
Breakout unfold(const Setup &p,const Design &d){
    Breakout r;
    auto mass=[&](int i,Mask a){return double(p.sum(i,a))/p.total[i];};
    auto pass=[&](const array<Mask,S>& test){
        for(const auto &a:p.actions[1]){
            bool fits=true;
            for(int i=0;i<S;++i)if(test[i]&~a.valid[i])fits=false;
            if(fits)return val(p,a,1).p;
        }
        throw runtime_error("no fallback");
    };
    double check=0;
    for(size_t l=0;l<d.rows.size();++l){
        const auto &branch=d.rows[l];
        const auto &target=branch.second;
        const auto &other=d.rows[d.rows.size()-1-l].second;
        for(const auto &leaf:target.list){
            auto cell=p.all;
            cell[d.i]=branch.first;cell[target.j]=leaf.valid;
            double w=mass(d.i,branch.first)*mass(target.j,leaf.valid);
            double e=double(p.score(leaf.ms-12))/(2*p.jitter+1);
            double a=pass(cell);
            if(a<e-1.e-9)throw runtime_error("earlier launch");
            r.earlier+=w*e;r.redecode+=w*a;
            check+=w*double(p.score(leaf.ms))/(2*p.jitter+1);
            double u=0.;
            for(const auto &answer:other.list){
                auto t=cell;t[other.j]&=answer.valid;
                if(!t[other.j])continue;
                double v=mass(other.j,t[other.j])/mass(other.j,cell[other.j]);
                u+=v*pass(t);
            }
            if(u<a-1.e-9)throw runtime_error("lost with extra bit");
            r.all+=w*u;
        }
    }
    if(abs(d.mean.p-check)>1.e-9)throw runtime_error("serial check");
    return r;
}
int main(int argc,char **argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int kinds=stoi(argv[2]);
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,changes,serial,earlier,redecode,all\n";
    while(h.read(cin,t))for(int k=0;k<4;++k)if(kinds>>k&1){
        if(t.fee!=12)throw runtime_error("nominal cost required");
        auto p=generate(t,shifts.at(t.block),k);
        auto d=paid::Split(p,t).route;
        bool change=d.rows.size()==2&&d.rows[0].second.j!=d.rows[1].second.j;
        auto q=unfold(p,d);
        cout<<t.block<<','<<t.id<<','<<k<<','<<change<<','<<d.mean.p<<','
            <<q.earlier<<','<<q.redecode<<','<<q.all<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
