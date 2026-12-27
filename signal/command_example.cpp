// Reconstruct a matched decision for Fig. 9. Hold preview, balance and time fixed.
#define TEST_ARBITRARY
#include "menus.cpp"
using namespace forkchoice;
int main(){
    int h,b;cin>>h>>b;
    vector<double> prior(253);
    for(auto&u:prior)cin>>u;
    for(auto&v:table)cin>>v[0]>>v[1];
    int env[3][801];
    for(auto&row:env)for(auto&v:row)cin>>v;
    Job q;q.read(cin,env);
    Menu m(q.p);
    auto par=bytes::menu(q.p);
    auto s=std::make_unique<Search>(m);
    arbitrary::Free model(*s);
    auto four=model.solve(prior,b)[2];
    auto prefix=s->solve(prior,b)[0];
    cout<<setprecision(15);
    for(auto d:{prefix,four}){
        auto a=q.act(d,par);
        int i=d.pivot;
        if(i<0)throw runtime_error("expected serial");
        int v=q.truth.z[i],mask=d.m[v];
        cout<<h<<' '<<b<<' '<<d.score<<' '<<i<<' '<<v<<' '<<mask<<' '<<a.y<<' '<<a.delay<<' '<<a.win;
        for(int k=2;k<=5;k++)cout<<' '<<(d.list1>=0?s->bank[i].sets[d.list1][k]^(1<<i):-1);
        for(int r=0;r<d.size;r++)cout<<' '<<(d.m[r]^(1<<i));
        cout<<'\n';
    }
}
