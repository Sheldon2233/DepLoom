// Exact prefix/suffix queries for a remote second address. At a fixed
// dispatch, the value of a fallback with time t is X(t)=(U(t),-t).
// Each address contributes <=3 lines, intercept + mass * X(t). The
// lexicographic order of any two lines changes at most once as t grows.
#pragma once
#include "index.hpp"
#include <limits>
namespace forkbank {
namespace distance_index {
struct Line {
    long long value=0, time=0;
    int slope=0, total=1, address=-1;
};
struct Point {int v,t;};
inline Point point(const Task&p,int g){
    int t=p.fastest(2,g);
    return {clamp(p.due-t+p.jitter+1,0,2*p.jitter+1),t};
}
// Exact ordering for the integer times and response weights in this study.
// The comparator uses 64-bit cross products, bounded in make_lines().
inline bool above(Line a,Line b,Point x){
    if(a.address<0)return false;
    if(b.address<0)return true;
    auto pa=(a.value+1LL*x.v*a.slope)*b.total;
    auto pb=(b.value+1LL*x.v*b.slope)*a.total;
    if(pa!=pb)return pa>pb;
    auto ta=(a.time+1LL*x.t*a.slope)*b.total;
    auto tb=(b.time+1LL*x.t*b.slope)*a.total;
    if(ta!=tb)return ta<tb;
    return a.address<b.address;
}
struct Lines {
    Line item[3];int n=0;
};
inline Lines make_lines(Solver&s,int j,int b){
    auto &p=s.p;
    const auto &k=s.h[j];
    int l=j>0&&DEN*s.x[j-1].h<p.margin(2,j-1)&&p.rest(j-1)<p.rest(b)?j-1:b;
    int r=j<p.L&&-DEN*s.x[j+1].l<p.margin(2,j)&&p.rest(j)<p.rest(b)?j:b;
    int u=p.rest(l)<=p.rest(r)?l:r;
    int v=u==l?r:l;
    int a=k.w[u==l?1:2]+k.w[3],c=k.w[u==l?2:1];
    if(k.total>1000000||p.jitter>500000||p.fastest(2,b)>1000000)
        throw runtime_error("outside integer comparator range");
    Lines out;
    Line h{0,0,k.total,k.total,j};
    out.item[out.n++]=h; // keep the fallback in all outcomes
    auto extend=[&](int g,int w){
        if(!w||g==b)return;
        Point x=point(p,g);
        h.slope-=w;h.value+=1LL*x.v*w;h.time+=1LL*x.t*w;
        out.item[out.n++]=h;
    };
    extend(u,a);extend(v,c);
    return out;
}
struct Tree{
    vector<Point> x;
    vector<Line> z;
    explicit Tree(vector<Point> pts):x(std::move(pts)),z(4*x.size()+4){}
    void add(Line a,int n,int lo,int hi){
        if(z[n].address<0){z[n]=a;return;}
        int m=(lo+hi)/2;
        if(above(a,z[n],x[m]))swap(a,z[n]);
        if(lo==hi)return;
        if(above(a,z[n],x[lo]))add(a,2*n,lo,m);
        else if(above(a,z[n],x[hi]))add(a,2*n+1,m+1,hi);
    }
    void add(const Lines&ls){
        for(int r=0;r<ls.n;++r)add(ls.item[r],1,0,int(x.size())-1);
    }
    Line get(int k)const{
        Line a;
        int n=1,lo=0,hi=int(x.size())-1;
        while(z[n].address>=0){
            if(above(z[n],a,x[k]))a=z[n];
            if(lo==hi)break;
            int m=(lo+hi)/2;
            if(k<=m){n=2*n;hi=m;}
            else {n=2*n+1;lo=m+1;}
        }
        return a;
    }
};
}
inline Plan envelope(Solver&s){
    using namespace distance_index;
    const auto&p=s.p;
    Plan opt{s.base(),{}};
    if(opt.v.p>=1-EPS)return opt;
    int b1=winner(p,s.x,1),b2=winner(p,s.x,2);
    vector<int> times{p.fastest(2,b2)};
    vector<Lines> bank;
    for(int j=0;j<=p.L;++j){
        bank.push_back(make_lines(s,j,b2));
        if(j<p.L&&p.rest(j)<p.rest(b2))times.push_back(p.fastest(2,j));
    }
    sort(times.begin(),times.end());
    times.erase(unique(times.begin(),times.end()),times.end());
    vector<Point> grid;
    for(int t:times)grid.push_back({clamp(p.due-t+p.jitter+1,0,2*p.jitter+1),t});
    auto slot=[&](int g){return int(lower_bound(times.begin(),times.end(),p.fastest(2,g))-times.begin());};
    struct Lookup {Line best[3];int idx[3];};
    vector<Lookup> ready(p.L+1);
    for(int i=0;i<=p.L;++i){
        auto &h=ready[i];
        h.idx[0]=slot(b2);
        h.idx[1]=i&&p.rest(i-1)<p.rest(b2)?slot(i-1):h.idx[0];
        h.idx[2]=i<p.L&&p.rest(i)<p.rest(b2)?slot(i):h.idx[0];
    }
    for(int d:{1,-1}){
        Tree tree(grid);
        for(int i=d>0?0:p.L;i>=0&&i<=p.L;i+=d){
            int j=i-2*d;
            if(j<0||j>p.L)continue;
            tree.add(bank[j]);
            auto &h=ready[i];
            for(int a=0;a<3;++a){
                int k=h.idx[a];auto line=tree.get(k);
                if(above(line,h.best[a],grid[k]))h.best[a]=line;
            }
        }
    }
    auto update=[&](int i,int k,int g){
        for(int m=max(0,i-1);m<=min(i,p.L-1);++m)
            if(pass(p,m,s.x,k)&&p.rest(m)<p.rest(g))g=m;
        return g;
    };
    for(int i=0;i<=p.L;++i){
        const auto&u=s.h[i];
        Val out{0,0,0,i};
        int q[16]{},count=0;
        for(auto &r:u.groups){
            s.x[i]=r.x;
            Val best=stop(p,1,update(i,1,b1));
            if(best.p<1-EPS){
                int g=update(i,2,b2);
                int id=g==b2?0:(g==i-1?1:2);
                int remote=ready[i].best[id].address;
                for(int j:{i-1,i+1,remote})if(j>=0&&j<=p.L){
                    auto v=s.last(j,g).value;
                    if(better(v,best))best=v;
                }
            }
            out.add(best,double(r.w)/u.total);
            q[count++]=best.q;
        }
        s.x[i]=p.cell[i].prior;
        if(better(out,opt.v)){
            opt={out,{}};
            for(auto j:u.gid)opt.next.push_back(q[j]);
        }
    }
    return opt;
}
}
