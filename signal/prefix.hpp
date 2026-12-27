// First reply uses a binary prefix code. Every root message of length
// l costs 2^(3-l) units in the Kraft budget. Only stops can spend all
// three bits. Mandatory purchases leave at least one bit at each sensor.
#pragma once
#include "noncrossing.hpp"
#include "audit.hpp"
namespace flexible {
using namespace nc;

struct State {
    Score score{-1,0,0};
    int split=-1, q=0, used=0;
    Step sub[7]{};
};
struct Tree {
    Design plan;
    vector<int> length;
    double payload=0;
};
struct Prefix {
    nc::Solver &s;
    int n, mincost, cap;
    bool must;
    vector<State> states;
    int schedules=0;
    Prefix(nc::Solver&source,bool required,int budget=8)
        :s(source),n(s.n),mincost(required?2:1),cap(budget),must(required),
         states((cap+1)*(n+1)*(n+1)){}
    State &at(int k,int l,int r){return states[k*(n+1)*(n+1)+s.ix(l,r)];}
    const Cont& choice(int c,int l,int r)const{
        auto&row=s.rows[s.ids[s.ix(l,r)]];
        if(c==1)return row.early;
        auto &v=row.forced[c==2?0:1];
        return must||better(v.value,row.early.value)?v:row.early;
    }
    Score whole(int c,int l,int r)const{
        auto &v=choice(c,l,r).value;
        return {v.p,v.r,v.t};
    }
    void compute(){
        for(int k=mincost;k<=cap;k+=mincost){
            for(int l=0;l<n;++l)for(int r=l+1;r<=n;++r){
                auto &best=at(k,l,r);
                int high=k>=4?4:k>=2?2:1;
                best.score=s.mass(l,r,whole(high,l,r));
                best.q=high;
                if(k==mincost||r-l<2)continue;
                for(int cut=l+1;cut<r;++cut)
                    for(int q=mincost;q<k;q+=mincost){
                        auto z=at(q,l,cut).score+at(k-q,cut,r).score;
                        if(z.improves(best.score)){
                            best.score=z;best.split=cut;best.q=q;
                        }
                    }
                if(r-l<3)continue;
                for(int c=mincost;c<=4&&c<k;c*=2){
                    auto u=whole(c,l,r);
                    Score upper=s.mass(l,l+1,u)+s.mass(r-1,r,u);
                    int b=k-c;
                    for(int x=l+1;x<r-1;++x)upper=upper+at(b,x,x+1).score;
                    if(!upper.improves(best.score))continue;
                    // Paying c for the outer message leaves b units
                    // for any collection of disjoint interior intervals.
                    ++schedules;
                    Score a[8][64];Step way[8][64];
                    for(int y=l+1;y<=r-1;++y)a[0][y]={0,0,0};
                    for(int h=mincost;h<=b;h+=mincost){
                        a[h][l+1]={0,0,0};
                        for(int y=l+2;y<r;++y){
                            Score gain=a[h][y-1];Step path{y-1,y,0};
                            for(int x=l+1;x<y;++x){
                                auto base=s.mass(x,y,u);
                                for(int q=mincost;q<=h;q+=mincost){
                                    auto v=a[h-q][x]+(at(q,x,y).score-base);
                                    if(v.improves(gain)){gain=v;path={x,y,q};}
                                }
                            }
                            a[h][y]=gain;way[h][y]=path;
                        }
                    }
                    auto z=s.mass(l,r,u)+a[b][r-1];
                    if(z.improves(best.score)){
                        best.score=z;best.split=-1;best.q=c;best.used=0;
                        for(int h=b,y=r-1;h&&y>l+1;){
                            Step p=way[h][y];
                            if(p.k)best.sub[best.used++]=p;
                            y=p.x;h-=p.k;
                        }
                    }
                }
            }
        }
    }
    void decode(int k,int l,int r,Tree&x){
        auto&a=at(k,l,r);
        if(a.split>=0){
            decode(a.q,l,a.split,x);
            decode(k-a.q,a.split,r,x);return;
        }
        Mask m=s.pre[r]^s.pre[l];
        for(int z=0;z<a.used;++z){
            auto e=a.sub[z];
            decode(e.k,e.x,e.y,x);m^=s.pre[e.x]^s.pre[e.y];
        }
        auto &v=choice(a.q,l,r);
        int length=a.q==4?1:a.q==2?2:3;
        if(v.j>=0 && (length==3||int(v.list.size())>(1<<(3-length))))
            throw runtime_error("invalid prefix depth");
        x.plan.rows.emplace_back(m,v);
        x.length.push_back(length);
        x.payload+=double(s.p.sum(s.i,m))*(v.j<0?length:3)/s.cum[n];
    }
    Tree answer(){
        compute();
        auto w=at(cap,0,n).score*(1./s.cum[n]);
        Tree x;x.plan.i=s.i;x.plan.mean={w.p,w.r,w.t};
        decode(cap,0,n,x);
        int sum=0;
        for(int v:x.length)sum+=1<<(3-v);
        if(sum>cap)throw runtime_error("prefix cannot be decoded");
        audit(s.p,x.plan,must,3,2);
        return x;
    }
};
} // namespace flexible
