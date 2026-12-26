// Index the four best second addresses at each distinct fallback time.
// For a realized first read only the two neighboring addresses need new
// effects. Remaining addresses see exactly the updated fallback time.
#pragma once
#include "bank.hpp"
namespace forkbank {
struct Ranked {
    Val v[4]={{-2,0,0,-1},{-2,0,0,-1},{-2,0,0,-1},{-2,0,0,-1}};
    void add(Val cur){
        for(auto &z:v)if(better(cur,z))swap(cur,z);
    }
    Val outside(int i)const{
        for(auto z:v)if(z.q>=0&&abs(z.q-i)>1)return z;
        return {-2,0,0,-1};
    }
};
inline bool priced(Val a,Val b,double cost){
    if(cost){
        a.p-=cost*a.r;b.p-=cost*b.r;
    }
    return better(a,b);
}
inline Plan indexed(Solver &s,double price=0.){
    auto &p=s.p;
    auto &x=s.x;
    Plan opt{s.base(),{}};
    if(opt.v.p>=1.-EPS)return opt;
    int root1=winner(p,x,1),root2=winner(p,x,2);
    array<int,N> index{},slot{};
    array<Ranked,N+1> top;
    int size=1;
    // Only times reachable by a single first read at clock 2 are needed.
    slot[0]=root2;
    for(int g=0;g<p.L;++g){
        if(p.fastest(2,g)>=p.fastest(2,root2))continue;
        if(DEN*x[g].h>=p.margin(2,g)&&-DEN*x[g+1].l>=p.margin(2,g))continue;
        int j=1;
        while(j<size&&p.rest(g)!=p.rest(slot[j]))++j;
        if(j==size)slot[size++]=g;
        index[g]=j;
    }
    for(int v=0;v<size;++v)for(int j=0;j<=p.L;++j)top[v].add(s.last(j,slot[v]).value);
    auto update=[&](int i,int k,int g){
        for(int a=max(0,i-1);a<=min(i,p.L-1);++a)
            if(pass(p,a,x,k)&&p.fastest(k,a)<p.fastest(k,g))g=a;
        return g;
    };
    for(int i=0;i<=p.L;++i){
        const auto &u=s.h[i];
        Val a{0,0,0,i};
        int choice[16]{};
        int c=0;
        for(const auto &row:u.groups){
            ++s.c.branches;
            x[i]=row.x;
            auto best=stop(p,1,update(i,1,root1));
            if(best.p<1.-EPS){
                int g=update(i,2,root2);
                Val remote=top[g<0?0:index[g]].outside(i);
                if(remote.q>=0&&priced(remote,best,price))best=remote;
                for(int j:{i-1,i+1})if(j>=0&&j<=p.L){
                    auto v=s.last(j,g).value;
                    if(priced(v,best,price))best=v;
                }
            }
            choice[c++]=best.q;
            a.add(best,double(row.w)/u.total);
        }
        x[i]=p.cell[i].prior;
        if(priced(a,opt.v,price)){
            opt.v=a;
            opt.next.clear();
            for(int r:u.gid)opt.next.push_back(choice[r]);
        }
    }
    return opt;
}

// When every low lane needs both bordering crops, a second read helps
// only next to the first. Use the posterior probability of clearing
// the opposite boundary and the improvement over the paid fallback.
inline Plan covered(Solver &s){
    const Task &p=s.p;
    for(int i=0;i<=p.L;++i)
        if(flags(p,i,s.x[i],0))throw runtime_error("nonempty side in covered subproblem");
    Plan opt{s.base(),{}};
    for(int i=0;i<=p.L;++i){
        Val first{0,0,0,i};
        const auto &u=s.h[i];
        vector<int> choice;
        for(auto &r:u.groups){
            Val best=stop(p,1,-1);
            for(int sign:{-1,1}){
                int j=i+sign;
                int g=min(i,j);
                if(j<0||j>p.L||!(r.tag&(sign<0?1:2))||p.rest(g)>=p.rest(-1))continue;
                auto &v=s.h[j];
                double w=double(v.w[3]+v.w[sign<0?2:1])/v.total;
                Val z{0,0,0,j};
                z.add(stop(p,2,g),w);
                z.add(stop(p,2,-1),1-w);
                if(better(z,best))best=z;
            }
            first.add(best,double(r.w)/u.total);
            choice.push_back(best.q);
        }
        if(better(first,opt.v)){
            opt={first,{}};
            for(auto a:u.gid)opt.next.push_back(choice[a]);
        }
    }
    return opt;
}

// Independent reference, no grouping, no incident-gap shortcuts, no cache.
// The caller supplies only predicted response lists and the free preview.
inline Plan brute(const Task&p,bool fixed=false,bool forced=false){
    auto x=initial(p);
    Plan opt{stop(p,0,winner(p,x,0)),{}};
    if(forced)opt.v.p=-1.;
    else if(opt.v.p>=1.-EPS)return opt;
    for(int i=0;i<=p.L;++i){
        Val a{0,0,0,i};
        Val list[N]{};
        vector<vector<int>> follow(p.L+1);
        vector<int> chosen;
        for(auto &r:p.cell[i].law){
            x[i]=r.x;
            double w=double(r.w)/p.cell[i].count;
            auto s=stop(p,1,winner(p,x,1));
            if(forced)s.p=-1.;
            else if(s.p>=1.-EPS){
                if(fixed)for(int j=0;j<=p.L;++j)if(i!=j){list[j].add(s,w);follow[j].push_back(-1);}
                a.add(s,w);chosen.push_back(-1);continue;
            }
            Val b=s;
            for(int j=0;j<=p.L;++j)if(j!=i){
                Val v{0,0,0,j};
                for(const auto &z:p.cell[j].law){
                    x[j]=z.x;
                    v.add(stop(p,2,winner(p,x,2)),double(z.w)/p.cell[j].count);
                }
                x[j]=p.cell[j].prior;
                if(better(v,b))b=v;
                if(fixed){
                    auto h=better(v,s)?v:s;
                    list[j].add(h,w);
                    follow[j].push_back(h.q);
                }
            }
            a.add(b,w);
            chosen.push_back(b.q);
        }
        x[i]=p.cell[i].prior;
        if(fixed){
            for(int j=0;j<=p.L;++j)if(j!=i){
                list[j].q=i;
                if(better(list[j],opt.v))opt={list[j],follow[j]};
            }
        }else if(better(a,opt.v))opt={a,chosen};
    }
    return opt;
}
inline void same(const Plan &a,const Plan &b,const string &name,bool decisions=true){
    if(abs(a.v.p-b.v.p)>EPS||abs(a.v.r-b.v.r)>EPS||abs(a.v.t-b.v.t)>1.e-7||
       (decisions&&(a.v.q!=b.v.q||a.next!=b.next))){
        cerr<<name<<" expected "<<a.v.p<<"/"<<a.v.r<<"/"<<a.v.q<<" got "
            <<b.v.p<<"/"<<b.v.r<<"/"<<b.v.q<<'\n';
        throw runtime_error("inconsistent policy");
    }
}
}
