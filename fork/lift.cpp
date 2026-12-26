// Matched lift-stroke sensitivity with common clocks and identical hidden states.
#include "controls.hpp"
using namespace forkbank;
struct Row{
    int n=0,f=0,a=0,w=0,l=0;
    double free=0,fixed=0,adaptive=0,gate=0,forced=0,fr=0,ar=0;
    void add(const Task &p,const Hidden &h){
        Solver s(p);auto z=s.optimize();
        auto x=act(p,h,z.fixed),y=act(p,h,z.adaptive);
        n++;a+=y.success;f+=x.success;
        w+=y.success>x.success;l+=y.success<x.success;
        free+=s.base().p;
        fixed+=z.fixed.v.p;adaptive+=z.adaptive.v.p;
        fr+=z.fixed.v.r;ar+=z.adaptive.v.r;
        forced+=z.force_adapt.v.p-z.force_fixed.v.p;
        gate+=myopic(s,z,.025).v.p;
        if(z.adaptive.v.p+EPS<z.fixed.v.p)throw runtime_error("fixed");
    }
};
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    Task p{};Hidden h;
    const int times[]={50,75,100,125,140,175,200};
    int prev=-1;
    Row rows[2][7];
    cout<<setprecision(13)<<"block,relative,stroke,n,free,fixed,adaptive,gate,forced_gain,fixed_er,adaptive_er,fixed_done,adaptive_done,wins,losses\n";
    auto flush=[&](){
        for(int r=0;r<2;r++)for(int i=0;i<7;i++){
            auto& z=rows[r][i];
            if(!z.n)continue;
            cout<<prev<<','<<r<<','<<times[i]<<','<<z.n<<','<<z.free/z.n<<','<<z.fixed/z.n<<','<<z.adaptive/z.n<<','
                <<z.gate/z.n<<','<<z.forced/z.n<<','<<z.fr/z.n<<','<<z.ar/z.n<<','<<z.f<<','<<z.a<<','<<z.w<<','<<z.l<<'\n';
            z=Row{};
        }
    };
    while(h.read(cin,p)){
        if(prev!=p.block){flush();prev=p.block;}
        int d=p.due;
        for(int i=0;i<7;i++){
            p.lift_extra=times[i]*2-280;
            for(int r=0;r<2;r++){
                p.due=d+r*p.lift_extra;
                rows[r][i].add(p,h);
            }
        }
    }
    flush();
}
