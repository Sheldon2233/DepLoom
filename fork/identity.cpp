// Decision-equivalent early release under the full-scan clock.
#include "controls.hpp"
#include <numeric>
using namespace forkbank;
constexpr int D=5;
enum Method { FULL, PREFIX, SKIPS, EDGE, COUNT, BEST, TOTAL };
struct Rec {
    // Locations with a witness of relevance among remaining assignments.
    int useful=0,label=-2;
    double hist[D]{},cost[TOTAL]{};
    int pick[TOTAL]{};
    double collision()const{
        double y=1.;
        for(double v:hist)y-=v*v;
        return y;
    }
};
struct StateDP {
    const Task &p;
    const Hidden&h;
    vector<Rec> states;
    int n[D]{},stride[D]{},truth[D]{},tag[D][D]{};
    double w[D][D]{},cube[D][D]{};
    int zero=0;
    StateDP(const Task &task,const Hidden &hidden):p(task),h(hidden){
        if(p.L!=4)throw runtime_error("size");
        int size=1;
        for(int j=0;j<D;++j){
            stride[j]=size;
            int map[4]={};
            auto &c=p.cell[j];
            for(int b=0;b<int(c.law.size());++b){
                auto &r=c.law[b];
                int f=flags(p,j,r.x,D);
                if(!map[f])map[f]=++n[j];
                int a=map[f];tag[j][a]=f;
                double mass=double(r.w)/c.count;
                w[j][a]+=mass;cube[j][a]+=mass*mass*mass;
                if(h.z[j]==b)truth[j]=a;
            }
            size*=n[j]+1;
        }
        states.resize(size);
        calc(0,31);
    }
    Rec &calc(int code,int unobserved){
        auto &v=states[code];
        if(v.label!=-2)return v;
        if(!unobserved){
            int best=-1;
            for(int j=0;j<4;++j){
                int a=tag[j][(code/stride[j])%(n[j]+1)],b=tag[j+1][(code/stride[j+1])%(n[j+1]+1)];
                if((a&2)&&(b&1)&&p.rest(j)<p.rest(best))best=j;
            }
            v.label=best;v.hist[best+1]=1;return v;
        }
        int nleft=0;
        double ec[D]{},count[D]{},cost[TOTAL][D]{};
        for(int j=0;j<D;++j)if((unobserved>>j)&1){
            ++nleft;
            for(int a=1;a<=n[j];++a){
                auto &u=calc(code+stride[j]*a,unobserved^(1<<j));
                // With at least two unknowns, any witness that varying
                // one of them matters survives conditioning on another.
                v.useful|=u.useful;
                if(nleft==1){
                    if(a==1)v.label=u.label;
                    if(v.label!=u.label)v.label=-3;
                    for(int l=0;l<D;++l)v.hist[l]+=w[j][a]*u.hist[l];
                }
                for(int m:{EDGE,COUNT,BEST})cost[m][j]+=w[j][a]*u.cost[m];
                ec[j]+=cube[j][a]*u.collision();
                count[j]+=w[j][a]*__builtin_popcount(unsigned(u.useful));
            }
        }
        if(nleft==1&&v.label==-3)v.useful=unobserved;
        if((v.label==-3)!=bool(v.useful))throw runtime_error("support");
        if(!v.useful)return v;
        for(int m:{EDGE,COUNT,BEST}){
            double b=1e10;
            for(int j=0;j<D;++j)if((v.useful>>j)&1){
                double a=m==EDGE?ec[j]:m==COUNT?count[j]:cost[m][j];
                if(a<b-1.e-12){v.pick[m]=j;v.cost[m]=1+cost[m][j];b=a;}
            }
        }
        return v;
    }
    using Order=array<int,D>;
    double ordered(int code,const Order&o,int k,bool skip){
        auto &v=states[code];
        if(!v.useful)return 0;
        if(skip)while(k<D&&!((v.useful>>o[k])&1))++k;
        if(k==D)throw runtime_error("premature stop");
        int j=o[k];double cost=1;
        for(int a=1;a<=n[j];++a)cost+=w[j][a]*ordered(code+stride[j]*a,o,k+1,skip);
        return cost;
    }
    void run(){
        Order order{0,1,2,3,4},plans[3]{};
        plans[FULL]=order;
        auto &v=states[0];
        v.cost[FULL]=5;v.cost[PREFIX]=v.cost[SKIPS]=10;
        do{
            for(int m:{PREFIX,SKIPS}){
                double a=ordered(0,order,0,m==SKIPS);
                if(a<v.cost[m]-1.e-12){v.cost[m]=a;plans[m]=order;}
            }
        }while(next_permutation(order.begin(),order.end()));
        if(v.cost[SKIPS]>v.cost[PREFIX]+EPS)throw runtime_error("ordering");
        auto x=initial(p);
        for(int j=0;j<D;++j)x[j]=p.cell[j].law[h.z[j]].x;
        int g=winner(p,x,D);
        cout<<p.block<<','<<p.id<<','<<g;
        for(int m=0;m<TOTAL;++m){
            if(v.cost[BEST]>v.cost[m]+EPS)throw runtime_error("optimization");
            int k=0,r=0,code=0,mask=0;
            x=initial(p);
            while((m==FULL&&k<D)||states[code].useful){
                auto &u=states[code];
                int j=-1;
                if(m<=SKIPS){
                    if(m==SKIPS)while(k<D&&!((u.useful>>plans[m][k])&1))++k;
                    if(k==D)throw runtime_error("no next");
                    j=plans[m][k++];
                }else j=u.pick[m];
                if((mask>>j)&1)throw runtime_error("repeated query");
                code+=stride[j]*truth[j];mask|=1<<j;++r;
                x[j]=p.cell[j].law[h.z[j]].x;
            }
            if(states[code].label!=g||winner(p,x,D)!=g||
               (g>=0&&!pass(p,g,x,r)))throw runtime_error("action changed");
            int t=p.fastest(r,g);
            cout<<','<<v.cost[m]<<','<<r<<','<<mask<<','<<t<<','<<(t+h.noise<=p.due);
        }
        cout<<'\n';
    }
};
int main(int argc,char**argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    Task p{};p.calibrated=true;p.rate=stoi(argv[1]);Hidden h;
    cout<<setprecision(14)<<"block,id,g";
    for(string m:{"full","prefix","skips","ec","count","optimal"})
        for(string tag:{"er","r","bits","t","win"})cout<<','<<m<<'_'<<tag;
    cout<<'\n';
    int n=0;
    while(h.read(cin,p)){
        p.fee=stoi(argv[2]);
        StateDP(p,h).run();
        ++n;
    }
    return !n;
}
