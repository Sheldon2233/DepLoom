// Exact two-read policy for the transfer bank. C++17.
#pragma once
#include <vector>
#include <array>
#include <algorithm>
#include <iostream>
#include <sstream>
#include <iomanip>
#include <cstdlib>
#include <chrono>
#include <cstdint>
#include <cmath>
#include <stdexcept>
#include <string>
using namespace std;
namespace forkbank {
constexpr int N=65, DEN=100, M=3404;
constexpr int HIGH=280, BASE=40, XFER=200;
constexpr double EPS=1.e-10;
struct Span {int l,h;};
struct Atom {Span x; int w;};
struct Local {
    Span prior;
    vector<Atom> law;
    int count;
};
struct Task {
    int block,id,pitch,step,L,fee,due,jitter,base=BASE;
    int d[N];
    // Optional measured stroke times and worst-side clearance constants.
    int extension[N]{},envelope[N]{},lift_extra=0;
    bool calibrated=false;
    int rate=4;   // hundredths of mm per ms, for the separate retimed arm check
    Local cell[N];
    int rest(int g) const {return g<0?HIGH+lift_extra:2*d[g]+extension[g];}
    int fastest(int k,int g)const{return base+fee*k+XFER+rest(g);}
    double value(int t)const{
        if(!jitter)return t<=due?1.:0.;
        return clamp(double(due-t+jitter+1)/(2*jitter+1),0.,1.);
    }
    int margin(int k,int g)const{
        return 50*pitch-rate*(base+fee*k)-(calibrated?envelope[g]:M+4*d[g]);
    }
};
struct Hidden {
    int noise;
    int z[N];
    bool read(istream &in,Task &p){
        if(!(in>>p.block>>p.id>>p.pitch>>p.step>>p.L>>p.fee>>p.due>>p.jitter))return false;
        if(p.L<1||p.L>=N||p.fee<0)throw runtime_error("invalid configuration");
        for(int g=0;g<p.L;++g)in>>p.d[g];
        if(p.calibrated){
            in>>p.lift_extra;
            for(int g=0;g<p.L;++g)in>>p.extension[g]>>p.envelope[g];
        }
        for(int i=0;i<=p.L;++i){
            Local &c=p.cell[i];int m=0;
            in>>c.prior.l>>c.prior.h>>m;
            if(!in||m<=0||m>200)throw runtime_error("invalid response law");
            c.law.resize(m);
            c.count=0;
            for(auto &z:c.law){
                in>>z.x.l>>z.x.h>>z.w;
                if(!in||z.x.h<z.x.l||z.x.h>c.prior.h||z.x.l<c.prior.l||z.w<=0)
                    throw runtime_error("invalid local outcome");
                c.count+=z.w;
            }
        }
        in>>noise;
        for(int i=0;i<=p.L;++i){
            in>>z[i];if(!in||z[i]<0||z[i]>=int(p.cell[i].law.size()))
                throw runtime_error("unknown response");
        }
        return true;
    }
};
using State=array<Span,N>;
inline State initial(const Task &p){
    State x{};
    for(int i=0;i<=p.L;++i)x[i]=p.cell[i].prior;
    return x;
}
// Offset increases with slider index. A reply can certify the gap on the
// lower-index side, on the higher-index side, both, or neither.
inline int flags(const Task &p,int i,Span x,int k){
    int a=i>0&&-DEN*x.l<p.margin(k,i-1);
    int b=i<p.L&&DEN*x.h<p.margin(k,i);
    return a+2*b;
}
inline bool pass(const Task &p,int g,const State &x,int k){
    return DEN*x[g].h<p.margin(k,g)&&-DEN*x[g+1].l<p.margin(k,g);
}
inline int winner(const Task&p,const State&x,int k){
    int a=-1,t=p.fastest(k,-1);
    for(int g=0;g<p.L;++g)if(pass(p,g,x,k)&&p.fastest(k,g)<t){
        a=g;t=p.fastest(k,g);
    }
    return a;
}
struct Val {
    double p=0,r=0,t=0;int q=-1;
    void add(const Val &v,double w){p+=w*v.p;r+=w*v.r;t+=w*v.t;}
};
inline bool better(const Val &a,const Val &b){
    if(abs(a.p-b.p)>EPS)return a.p>b.p;
    if(abs(a.r-b.r)>EPS)return a.r<b.r;
    if(abs(a.t-b.t)>1.e-7)return a.t<b.t;
    return a.q<b.q;
}
inline Val stop(const Task&p,int k,int g){
    int t=p.fastest(k,g);return {p.value(t),double(k),double(t),-1};
}
struct Plan {
    Val v;
    vector<int> next;
    int second(int z)const {return v.q<0?-1:next.at(z);}
};
struct Group {
    int tag,w;
    Span x;
};
struct Kernel {
    vector<Group> groups;
    vector<int> gid;
    int w[4]={};
    int total;
};
struct Result {
    double open=0,save=0;
    Val value;
};
struct Stats {uint64_t pairs=0,branches=0,products=0,distinct=0;};
struct Solver {
    const Task &p;
    State x;
    Kernel h[N];
    Stats c{};
    explicit Solver(const Task &p):p(p),x(initial(p)){
        for(int i=0;i<=p.L;++i){
            auto &u=h[i];
            int id[16];
            fill(id,id+16,-1);
            u.total=p.cell[i].count;
            for(const auto &z:p.cell[i].law){
                int f=flags(p,i,z.x,2);
                int tag=4*flags(p,i,z.x,1)+f;
                u.w[f]+=z.w;
                if(id[tag]==-1){
                    id[tag]=int(u.groups.size());
                    u.groups.push_back({tag,0,z.x});
                }
                u.gid.push_back(id[tag]);
                u.groups[id[tag]].w+=z.w;
                c.products+=p.L;
            }
            c.distinct+=u.groups.size();
        }
    }
    Result last(int j,int g){
        auto &v=h[j];
        ++c.pairs;
        Result o;
        o.value.q=j;
        // Only gaps j-1 and j can acquire an extra certificate.
        int gl=j>0&&DEN*x[j-1].h<p.margin(2,j-1)&&p.fastest(2,j-1)<p.fastest(2,g)?j-1:g;
        int gr=j<p.L&&-DEN*x[j+1].l<p.margin(2,j)&&p.fastest(2,j)<p.fastest(2,g)?j:g;
        int both=p.fastest(2,gl)<=p.fastest(2,gr)?gl:gr;
        int act[]={g,gl,gr,both};
        for(int a=0;a<4;++a)if(v.w[a]){
            double w=double(v.w[a])/v.total;
            o.open+=w*(act[a]!=g);
            o.save+=w*(p.fastest(2,g)-p.fastest(2,act[a]));
            o.value.add(stop(p,2,act[a]),w);
        }
        return o;
    }
    Val base(){return stop(p,0,winner(p,x,0));}
    Result first(int i){
        int raw=p.fastest(1,winner(p,x,1));
        Result o;o.value.q=i;
        for(auto &r:h[i].groups){
            x[i]=r.x;
            auto s=stop(p,1,winner(p,x,1));
            double w=double(r.w)/h[i].total;
            o.open+=w*(s.t<raw);
            o.save+=w*(raw-s.t);
            o.value.add(s,w);
        }
        x[i]=p.cell[i].prior;
        return o;
    }
    // q=-1 stops. For a fixed order, only the stop/continue choice can
    // use the first answer. A forced pair has no early stopping.
    struct Front {
        Plan adaptive,fixed,pair,single,force_fixed,force_adapt;
        vector<Plan> start;
        vector<Val> line;
        vector<int> partner;
        vector<double> zero,sw;
        vector<Result> early;
    };
    Front optimize(bool just_adaptive=false){
        Front out{};
        Val b=base();
        out.force_fixed.v.p=out.force_adapt.v.p=-1;
        out.adaptive.v=out.fixed.v=out.pair.v=out.single.v=b;
        if(just_adaptive && b.p>=1.-EPS)return out;
        for(int i=0;i<=p.L;++i){
            auto &u=h[i];
            Val a{0,0,0,i},one{0,0,0,i},force{0,0,0,i};
            Val fixed[N]{},pair[N]{};
            vector<int> choice,forced;
            vector<vector<int>> next;
            double silent=0;
            for(auto &row:u.groups){
                c.branches++;
                double w=double(row.w)/u.total;
                x[i]=row.x;
                auto s=stop(p,1,winner(p,x,1));
                if(!just_adaptive)one.add(s,w);
                if(just_adaptive&&s.p>=1.-EPS){choice.push_back(-1);a.add(s,w);continue;}
                int g=winner(p,x,2);
                Val best=s,uncond{-1,0,0,-1};
                vector<int> follow;
                if(!just_adaptive)follow.assign(p.L+1,-1);
                for(int j=0;j<=p.L;++j)if(i!=j){
                    const auto v=last(j,g).value;
                    if(better(v,best))best=v;
                    if(!just_adaptive){
                        if(better(v,uncond))uncond=v;
                        const auto chosen=better(v,s)?v:s;
                        fixed[j].add(chosen,w);
                        pair[j].add(v,w);
                        follow[j]=chosen.q;
                    }
                }
                choice.push_back(best.q);
                if(!just_adaptive){forced.push_back(uncond.q);force.add(uncond,w);}
                if(!just_adaptive)next.push_back(std::move(follow));
                a.add(best,w);
                if(s.p<=b.p+EPS)silent+=w;
            }
            x[i]=p.cell[i].prior;
            auto expand=[&](const vector<int>&q){
                vector<int> v;
                for(auto r:u.gid)v.push_back(q[r]);
                return v;
            };
            if(just_adaptive){
                if(better(a,out.adaptive.v))out.adaptive={a,expand(choice)};
                continue;
            }
            Plan candidate{a,expand(choice)};
            out.start.push_back(candidate);
            if(better(force,out.force_adapt.v))out.force_adapt={force,expand(forced)};
            out.early.push_back(first(i));
            if(better(a,out.adaptive.v))out.adaptive=candidate;
            if(better(one,out.single.v))out.single={one,vector<int>(u.gid.size(),-1)};
            Val v=one;
            int fav=-1;
            for(int j=0;j<=p.L;++j)if(i!=j){
                fixed[j].q=pair[j].q=i;
                if(better(fixed[j],v)){v=fixed[j];fav=j;}
                if(better(pair[j],out.force_fixed.v))
                    out.force_fixed={pair[j],vector<int>(u.gid.size(),j)};
                if(better(pair[j],out.pair.v))
                    out.pair={pair[j],vector<int>(u.gid.size(),j)};
            }
            if(better(v,out.fixed.v)){
                vector<int> q;
                for(auto &z:next)q.push_back(fav<0?-1:z[fav]);
                out.fixed={v,expand(q)};
            }
            out.line.push_back(v);
            out.partner.push_back(fav);
            out.zero.push_back(silent);
            out.sw.push_back(a.p-v.p);
        }
        if(better(out.single.v,out.pair.v))out.pair=out.single;
        return out;
    }
};
}
