// Arbitrary first messages on ordered local observations. Crossing cells
// cannot occur after assigning each symbol to its best supported branch.
// The holes of the cell that owns the left endpoint form disjoint subproblems.
#pragma once
#include "allocate.hpp"
namespace nc {
using namespace alloc;

struct Score {
    double p=-1, r=0, t=0;
    Score operator+(const Score&v)const{return {p+v.p,r+v.r,t+v.t};}
    Score operator-(const Score&v)const{return {p-v.p,r-v.r,t-v.t};}
    Score operator*(double a)const{return {p*a,r*a,t*a};}
    bool improves(const Score&b)const{
        if(abs(p-b.p)>1e-9)return p>b.p;
        if(abs(r-b.r)>1e-9)return r<b.r;
        return t<b.t-1e-6;
    }
};
struct Step{int x,y,k;};
struct Entry{
    Score score;
    int split=-1,budget=0,used=0;
    Step holes[3];
};

struct Solver {
    int n, i, count;
    const Setup&p;
    int cum[64]{};
    Mask pre[64]{};
    vector<Row> rows;
    vector<int> ids;
    vector<Score> gains;
    vector<Entry> dp;
    int terms=0;
    Solver(Cache&c,int options=4):i(c.i),count(options),p(c.p){
        // Collapse aligned local symbols with identical supports. Assign
        // the same highest-priority branch to the entire run.
        vector<Mask> bands;
        auto &order=c.order[i];
        int last=-1;
        for(int z:order){
            int tag=c.find(unit(z));
            if(tag==last)bands.back()|=unit(z);
            else {bands.push_back(unit(z));last=tag;}
        }
        n=int(bands.size());
        for(int h=0;h<n;++h){
            pre[h+1]=pre[h]|bands[h];
            cum[h+1]=cum[h]+p.sum(i,bands[h]);
        }
        ids.resize((n+1)*(n+1),-1);
        for(int l=0;l<n;++l)for(int r=l+1;r<=n;++r)ids[ix(l,r)]=c.find(pre[r]^pre[l]);
        rows=std::move(c.rows);
        dp.resize((count+1)*(n+1)*(n+1));
        gains.resize(rows.size());
    }
    int ix(int l,int r)const{return l*(n+1)+r;}
    Entry& get(int k,int l,int r){return dp[k*(n+1)*(n+1)+ix(l,r)];}
    Score gain(int l,int r)const{return gains[ids[ix(l,r)]];}
    Score mass(int l,int r,Score v)const{return v*(cum[r]-cum[l]);}

    // Mandatory endpoint-sharing candidate or a split. For a shared
    // outer cell use a weighted interval schedule over its interior.
    void run(int bits,bool mandatory,int j=-1){
        for(size_t h=0;h<rows.size();++h){
            auto &row=rows[h];
            const auto&v=j<0?row.forced[bits]:row.fixed[j];
            auto u=(mandatory||better(v.value,row.early.value))?v.value:row.early.value;
            gains[h]={u.p,u.r,u.t};
        }
        for(int a=0;a<n;++a)for(int b=a+1;b<=n;++b){
            auto &v=get(1,a,b);
            v.score=mass(a,b,gain(a,b));v.used=0;v.split=-1;
        }
        for(int k=2;k<=count;++k){
            for(int a=0;a<n;++a)for(int b=a+1;b<=n;++b){
                Entry& best=get(k,a,b);
                best=get(k-1,a,b);
                if(b-a<k)continue;
                // A noncrossing partition either admits a disjoint split
                // or contains both endpoints in the same message.
                for(int r=a+1;r<b;++r)for(int q=1;q<k;++q){
                    auto z=get(q,a,r).score+get(k-q,r,b).score;
                    if(z.improves(best.score)){
                        best.score=z;best.split=r;best.budget=q;best.used=0;
                    }
                }
                // Full revelation upper bound. Equal probability can still
                // change time or read count, so use all comparison fields.
                if(b-a==k)continue;
                Score outside=gain(a,b);
                Score upper=mass(a,a+1,outside)+mass(b-1,b,outside);
                for(int r=a+1;r<b-1;++r)upper=upper+get(1,r,r+1).score;
                if(!upper.improves(best.score))continue;
                // If the same continuation is already available at a
                // cheaper endpoint it can be split there. This optional
                // pruning is deliberately omitted to cover ties.
                ++terms;
                Score cur[4][64];
                Step pick[4][64];
                for(int h=a+1;h<=b-1;++h)cur[0][h]={0,0,0};
                for(int z=1;z<k;++z){
                    cur[z][a+1]={0,0,0};
                    for(int y=a+2;y<b;++y){
                        Score value=cur[z][y-1];
                        Step back{y-1,y,0};
                        for(int x=a+1;x<y;++x){
                            auto u=mass(x,y,outside);
                            for(int q=1;q<=z;++q){
                                auto v=cur[z-q][x]+(get(q,x,y).score-u);
                                if(v.improves(value)){value=v;back={x,y,q};}
                            }
                        }
                        cur[z][y]=value;pick[z][y]=back;
                    }
                }
                auto value=mass(a,b,outside)+cur[k-1][b-1];
                if(value.improves(best.score)){
                    best.score=value;best.split=-1;best.used=0;
                    int z=k-1,y=b-1;
                    while(z&&y>a+1){
                        Step s=pick[z][y];
                        if(s.k)best.holes[best.used++]=s;
                        y=s.x;z-=s.k;
                    }
                }
            }
        }
    }
    void decode(int a,int b,int k,int bits,bool must,int j,Design&d){
        auto &e=get(k,a,b);
        if(e.split!=-1){
            decode(a,e.split,e.budget,bits,must,j,d);
            decode(e.split,b,k-e.budget,bits,must,j,d);
        }else{
            Mask m=pre[b]^pre[a];
            for(int h=0;h<e.used;++h){
                auto s=e.holes[h];
                m^=pre[s.y]^pre[s.x];
                decode(s.x,s.y,s.k,bits,must,j,d);
            }
            d.rows.emplace_back(m,rows[ids[ix(a,b)]].use(bits,must,j));
        }
    }
    Design answer(int k,int bits,bool mandatory,int j=-1){
        auto score=get(k,0,n).score*(1./cum[n]);
        Design d;d.i=i;d.mean={score.p,score.r,score.t};
        decode(0,n,k,bits,mandatory,j,d);
        return d;
    }
};
} // namespace nc
