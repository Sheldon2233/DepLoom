// Enumerate endpoint supports for many paths per gap. No grouping by
// flags. A precomputed 2D table holds the best crossing for each gap.
#include "bank.hpp"
using namespace forkbank;
struct Path {int t=1000000,y=0;};
inline Path choose(Path a,Path b){return b.t<a.t?b:a;}
struct Library {
    static constexpr int D=71;
    Path route[7][4][6][D][D];
    int old_p=0,old_u=0;
    int coeff[801][2];
    int index(int x)const{return (x+35);}
    void build(const Task &p,int u){
        int P=p.pitch,H=P/2,m=H-16;
        if(P==old_p&&u==old_u)return;
        old_p=P;old_u=u;
        if(P>102||abs(u)>72||p.L!=4)throw runtime_error("library out of range");
        for(int kind=0;kind<4;++kind)for(int k=0;k<=2;++k)for(int g=0;g<6;++g){
            int h=(g==0||g==5)?16:0;
            int center=(2*g-5)*H-u+(g==0?-h:h);
            int lo=center,hi=center;
            if(kind>1){
                int reach=kind==2?8:H+h;
                if(g>0)lo-=reach;
                if(g<5)hi+=reach;
            }
            // For a fixed upper endpoint, a suffix of all lower endpoints
            // passes. Bucket by largest allowed value and sweep backwards.
            int left=(g-3)*P-u,right=(g-2)*P-u;
            auto &tab=route[k][kind][g];
            for(int a=-m;a<=m;++a)for(int b=-m;b<=m;++b)tab[index(a)][index(b)]={};
            for(int y=lo;y<=hi;++y){
                auto item=coeff[y+400];
                int c=item[1]+p.rate*(p.base+k*p.fee);
                // Keep strict inequalities. Each support is integer mm.
                auto last=[&](int d,bool outer){
                    if(outer)return m;
                    if((kind>0||g==0||g==5)&&d>m+30)return m;
                    int z=100*d-c-1;
                    return min(m,int(floor(z*.01+1.e-9)));
                };
                int A=last(y-left,g==0),B=last(right-y,g==5);
                if(A< -m||B< -m)continue;
                auto &x=tab[index(A)][index(B)];
                x=choose(x,{item[0],y});
            }
            for(int a=m;a>=-m;--a)for(int b=m;b>=-m;--b){
                auto &v=tab[index(a)][index(b)];
                if(a<m)v=choose(v,tab[index(a+1)][index(b)]);
                if(b<m)v=choose(v,tab[index(a)][index(b+1)]);
            }
        }
    }
    inline Path best(int k,int kind,const State&x)const{
        const auto &a=route[k][kind];
        Path v=a[0][35][index(-x[0].l)];
        for(int g=1;g<=4;++g)v=choose(v,a[g][index(x[g-1].h)][index(-x[g].l)]);
        return choose(v,a[5][index(x[4].h)][35]);
    }
};
static Library lib;
struct Outcome {
    Plan f,a,s,ff,aa,free,op;
};
Outcome decide(const Task&p,int kind){
    auto x=initial(p);
    auto after=[&](int k){
        auto t=p.base+p.fee*k+lib.best(k,kind,x).t;
        return Val{p.value(t),double(k),double(t),-1};
    };
    Outcome out{};
    out.free.v=out.f.v=out.a.v=out.s.v=out.op.v=after(0);
    out.ff.v.p=out.aa.v.p=-1;
    for(int i=0;i<5;++i){
        Plan first{{0,0,0,i},{}},single=first,force=first;
        Plan fixed[5],both[5];
        for(int j=0;j<5;++j){fixed[j]=both[j]=first;}
        auto &c=p.cell[i];
        bool open=false;
        double base=after(1).t;
        for(auto &r:c.law){
            x[i]=r.x;
            double w=double(r.w)/c.count;
            auto stop1=after(1),b=stop1;
            if(stop1.t<base)open=true;
            Val hard{-1,0,0,-1};
            for(int j=0;j<5;++j)if(j!=i){
                const auto&h=p.cell[j];
                Val u{0,0,0,j};
                for(auto &z:h.law){
                    x[j]=z.x;
                    u.add(after(2),double(z.w)/h.count);
                }
                x[j]=h.prior;
                if(better(u,hard))hard=u;
                if(better(u,b))b=u;
                Val p2=better(u,stop1)?u:stop1;
                fixed[j].v.add(p2,w);
                fixed[j].next.push_back(p2.q);
                both[j].v.add(u,w);
                both[j].next.push_back(j);
            }
            first.v.add(b,w);first.next.push_back(b.q);
            single.v.add(stop1,w);single.next.push_back(-1);
            force.v.add(hard,w);force.next.push_back(hard.q);
        }
        x[i]=c.prior;
        if(better(first.v,out.a.v))out.a=first;
        if(open&&better(first.v,out.op.v))out.op=first;
        if(better(force.v,out.aa.v))out.aa=force;
        if(better(single.v,out.s.v))out.s=single;
        if(better(single.v,out.f.v))out.f=single;
        for(int j=0;j<5;++j)if(j!=i){
            if(better(fixed[j].v,out.f.v))out.f=fixed[j];
            if(better(both[j].v,out.ff.v))out.ff=both[j];
        }
    }
    return out;
}
int main(int argc,char**argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=2)return 1;
    Task p{};p.calibrated=true;p.rate=stoi(argv[1]);
    Hidden h;
    int n;
    cin>>n;
    vector<int> shifts(n);
    for(auto &u:shifts)cin>>u;
    for(int j=0;j<=800;++j)cin>>lib.coeff[j][0]>>lib.coeff[j][1];
    cout<<setprecision(14)<<"block,id,kind";
    for(string pol:{"free","single","fixed","adaptive","always_fixed","always_adapt","opening"})
        for(string tag:{"p","er","i","j","y","t","win"})cout<<','<<pol<<'_'<<tag;
    cout<<'\n';
    int nrow=0;
    while(h.read(cin,p)){
        lib.build(p,shifts.at(p.block));
        ++nrow;
        double last=-1;
        for(int kind=0;kind<=3;++kind){
            Outcome out=decide(p,kind);
            if(out.a.v.p<last-EPS||out.a.v.p+EPS<out.f.v.p||out.a.v.p+EPS<out.aa.v.p||
               out.f.v.p+EPS<out.s.v.p||out.aa.v.p+EPS<out.ff.v.p)
                throw runtime_error("invalid nesting");
            last=out.a.v.p;
            cout<<p.block<<','<<p.id<<','<<kind;
            for(auto *q:{&out.free,&out.s,&out.f,&out.a,&out.ff,&out.aa,&out.op}){
                int i=q->v.q,j=i<0?-1:q->second(h.z[i]),k=(i>=0)+(j>=0);
                auto x=initial(p);
                for(int a:{i,j})if(a>=0)x[a]=p.cell[a].law[h.z[a]].x;
                Path path=lib.best(k,kind,x);
                int t=p.base+p.fee*k+path.t;
                if(path.t>=1000000)throw runtime_error("missing fallback");
                cout<<','<<q->v.p<<','<<q->v.r<<','<<i<<','<<j<<','<<path.y<<','<<t<<','<<(t+h.noise<=p.due);
            }
            cout<<'\n';
        }
    }
    return !nrow?1:0;
}
