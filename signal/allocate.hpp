// Exact communication allocation for an ordered reply support. The
// second answer may select one of 2, 4 or all feasible terminal motions.
// The two sites are distinct. At the first site the unrestricted binary
// split and a small menu of ordered bins have separate solvers.
#pragma once
#include "library.hpp"

namespace alloc {
using namespace binary;
struct Leaf {
    int ms=0,y=0;
    Mask valid=0;
};
struct Cont {
    int j=-1;
    vector<Leaf> list;
    Utility value;
};
struct Design {
    int i=-1;
    vector<std::pair<Mask,Cont>> rows;
    Utility mean;
    int bits=0;
};
struct Result {
    int i,j,ms,y,win,bits;
    Mask first,second;
};

inline bool cover(Mask x,Mask y){return (x&y)==y;}
inline Cont stop(const Motion&a,int k){
    return {-1,{{a.ms,a.y,0}},{}};
}
inline Design now(const Setup&p){
    auto& a=p.actions[0].back();Cont v=stop(a,0);v.value=val(p,a,0);
    return {-1,{{0,v}},v.value,0};
}

inline Result replay(const Setup&p,const Design&d,const Hidden&h,int a,int b){
    for(auto &c:d.rows)if(d.i<0||fits(c.first,h.z[d.i])){
        int j=c.second.j;
        for(auto &r:c.second.list)if(j<0||fits(r.valid,h.z[j])){
            int send=d.i<0?0:a+(j<0?0:b);
            return {d.i,j,r.ms,r.y,int(r.ms+h.noise<=p.due),send,c.first,r.valid};
        }
    }
    throw runtime_error("decoder has no entry");
}

struct Node {
    double p=-1,t=0;
    int next=0, motion=-1;
    bool superior(const Node &b)const{
        return p>b.p+1e-8||(abs(p-b.p)<=1e-8&&t<b.t);
    }
};

// Supports for a queried endpoint are prefixes or suffixes. A terminal
// policy partitions the ordered support into intervals. At each interval,
// the first eligible motion in the priority list is optimal. One can
// also arrive at this frontier by assigning each z to the fastest of
// at most K selected trajectories that accepts it.
struct Choices {
    Cont bit, two, raw;
};
struct Option {
    Mask bits;
    int t,y,score;
};
inline bool strict(const Utility&a,const Utility&b){return better(a,b);}

inline Choices leaves(const Setup&p,int j,const vector<int>&order,const vector<Option>&v){
    const int n=int(order.size());
    int weight[64]={};
    Mask pre[64]={};
    for(int x=0;x<n;++x){
        weight[x+1]=weight[x]+p.mass[j][order[x]];
        pre[x+1]=pre[x]|unit(order[x]);
    }
    // Best terminal option covering [a,b]. Since every route accepts a
    // prefix or a suffix, the fastest such option is the better of two
    // one-sided minima. This also handles a constant fallback.
    int pref[64],suf[64];
    fill(pref,pref+n,999999);fill(suf,suf+n,999999);
    for(int h=int(v.size())-1;h>=0;--h){
        auto m=v[h].bits;
        int z=pop(m);
        if(pre[z]==m)pref[z-1]=h;
        else if((p.all[j]^pre[n-z])==m)suf[n-z]=h;
        else throw runtime_error("unimodal support violated");
    }
    for(int x=n-1;x>0;--x)pref[x-1]=min(pref[x-1],pref[x]);
    for(int x=0;x+1<n;++x)suf[x+1]=min(suf[x+1],suf[x]);
    auto best=[&](int a,int b){return min(pref[b-1],suf[a]);};
    auto form=[&](const vector<std::pair<int,int>>&intervals){
        Cont u{j,{}, {0,2,0}};
        for(auto [a,b]:intervals){
            auto &r=v.at(best(a,b));
            u.list.push_back({r.t,r.y,pre[b]^pre[a]});
            double f=double(weight[b]-weight[a])/weight[n];
            u.value.p += f*r.score/(2*p.jitter+1);
            u.value.t += f*r.t;
        }
        return u;
    };
    vector<std::pair<int,int>> raw;
    for(int x=0;x<n;){
        int y=x+1;
        while(y<n&&best(x,x+1)==best(y,y+1))++y;
        raw.emplace_back(x,y);x=y;
    }
    Cont full=form(raw);
    if(raw.size()<=2)return {full,full,full};
    Node dp[5][64];
    for(int k=0;k<=4;++k)dp[k][n]={0,0,n,-1};
    for(int k=1;k<=(raw.size()<=4?2:4);++k){
        for(int x=n-1;x>=0;--x){
            Node score;
            for(int y=(k==1?n:x+1);y<=n;++y){
                int h=best(x,y);
                const auto &a=v[h];
                double w=weight[y]-weight[x];
                Node now{w*a.score+dp[k-1][y].p,w*a.t+dp[k-1][y].t,y,h};
                if(now.superior(score))score=now;
            }
            dp[k][x]=score;
        }
    }
    auto recover=[&](int k){
        vector<std::pair<int,int>> list;
        for(int x=0;x<n;--k){
            int y=dp[k][x].next;
            if(y<=x)throw runtime_error("interval table");
            list.emplace_back(x,y);x=y;
        }
        return form(list);
    };
    return {recover(2),raw.size()<=4?full:recover(4),full};
}

// A row is any supported set of first replies. The best continuation
// for that row is computed using only actions covering the entire set.
struct Row {
    Mask support;
    Cont early;
    array<Cont,3> forced;
    array<Cont,S> fixed;
    Cont use(int b,bool mandatory,int other=-1)const{
        Cont z=(other<0?forced[b]:fixed[other]);
        if(!mandatory&&(!strict(z.value,early.value)))return early;
        return z;
    }
};

struct Cache {
    int i;
    const Setup &p;
    array<vector<int>,S> order;
    // Query results only depend on which routes remain eligible. The
    // intersection of all eligible supports is a canonical cache key.
    vector<Mask> unique;
    vector<Row> rows;
    array<vector<Mask>,S> terminal_keys;
    array<vector<Choices>,S> alternatives;
    int count=0;
    Cache(int root,const Setup&setup,const Task&t):i(root),p(setup){
        for(int j=0;j<S;++j)order[j]=order_by_position(t.cell[j]);
    }
    int find(Mask m){
        if(!m)throw runtime_error("empty query");
        Mask h=p.all[i];
        for(int k=1;k<=2;++k)for(auto &a:p.actions[k])
            if(cover(a.valid[i],m))h&=a.valid[i];
        auto it=std::find(unique.begin(),unique.end(),h);
        if(it!=unique.end())return int(it-unique.begin());
        unique.push_back(h);
        Row out{};out.support=h;
        for(auto &a:p.actions[1])if(!(a.need&~(1<<i))&&cover(a.valid[i],m)){
            out.early=stop(a,1);out.early.value=val(p,a,1);break;
        }
        for(int j=0;j<S;++j)if(i!=j){
            Mask key=p.all[i];
            for(auto&a:p.actions[2])if(!(a.need&~((1<<i)|(1<<j)))&&cover(a.valid[i],h))key&=a.valid[i];
            auto &keys=terminal_keys[j];
            size_t k=std::find(keys.begin(),keys.end(),key)-keys.begin();
            if(k==keys.size()){
                vector<Option> v;
                for(auto&a:p.actions[2])if(!(a.need&~((1<<i)|(1<<j)))&&cover(a.valid[i],key)){
                    v.push_back({a.valid[j],a.ms,a.y,p.score(a.ms)});
                    if(a.valid[j]==p.all[j])break;
                }
                keys.push_back(key);
                alternatives[j].push_back(leaves(p,j,order[j],v));
                ++count;
            }
            const auto &z=alternatives[j][k];
            out.fixed[j]=z.bit;
            if(strict(z.bit.value,out.forced[0].value))out.forced[0]=z.bit;
            if(strict(z.two.value,out.forced[1].value))out.forced[1]=z.two;
            if(strict(z.raw.value,out.forced[2].value))out.forced[2]=z.raw;
        }
        rows.push_back(std::move(out));
        return int(rows.size())-1;
    }
};

struct Policies {
    // First site: one or two bits, or unrestricted. Last site:
    // one, two or unrestricted. F means fixed addresses, M both reads.
    enum {B11,B12,B21,B22,B1R,BR1,BRR,F21,M11,M12,M21,M22,M1R,MR1,MRR,MF21,
          Three,Balanced,Equal,Other,Count};
    vector<Design> plans;
    int tests=0;
    Policies(const Setup&p){
        plans.assign(Count,now(p));
        for(int j=M11;j<=MF21;++j)plans[j]=Design{};
    }
    void add(int tag,Design&&v){
        if(strict(v.mean,plans[tag].mean))plans[tag]=std::move(v);
    }
};
using P=Policies;

// Exact arbitrary two-cell quantization on ordered supports. A cell that
// covers both extremes offers the unconditional continuation. Its other
// cell is an interval and the remaining states can return to this cell.
inline void first(Cache&cache,Policies&out){
    int i=cache.i;
    auto &o=cache.order[i];
    auto &p=cache.p;
    int n=int(o.size());
    int map[64][64];Mask pre[64]={};int w[64]={};
    for(int j=0;j<n;++j){
        pre[j+1]=pre[j]|unit(o[j]);w[j+1]=w[j]+p.mass[i][o[j]];
    }
    // Cache one continuation for each possible interval of first answers.
    for(int l=0;l<n;++l)for(int r=l+1;r<=n;++r)map[l][r]=cache.find(pre[r]^pre[l]);
    out.tests+=cache.count;
    auto &rows=cache.rows;
    auto put=[&](int tag,int x,int y,Mask a,int b,bool must){
        auto u=rows[x].use(b,must),v=rows[y].use(b,must);
        double m=double(p.sum(i,a))/p.total[i];
        Utility value=u.value*m+v.value*(1.-m);
        if(strict(value,out.plans[tag].mean))
            out.add(tag,{i,{{a,u},{p.all[i]^a,v}},value});
    };
    for(int b=0;b<3;++b)for(int must=0;must<2;++must){
        int tag=(must?P::M11:P::B11)+(b==2?4:b);
        for(int r=1;r<=n;++r)put(tag,map[0][r],map[r==n?0:r][n],pre[r],b,must);
        for(int l=1;l<n-1;++l)for(int r=l+1;r<n;++r)
            put(tag,map[l][r],map[0][n],pre[r]^pre[l],b,must);
    }
    // Ordered initial bins. First to last messages are sorted by observed
    // offset. The terminal rule is exact even for unrestricted second bits.
    auto order=[&](int b,bool must,int fixed,int tag){
        struct Cell{Utility mean;int left;};
        Cell dp[5][64];
        for(int k=0;k<=4;++k)dp[k][0]={{0,0,0},0};
        for(int r=1;r<=n;++r){
            auto x=rows[map[0][r]].use(b,must,fixed);
            dp[1][r]={x.value*w[r],0};
        }
        for(int k=2;k<=4;++k){
            for(int r=1;r<=n;++r){
                Cell best{{-1,0,0},0};
                for(int l=0;l<r;++l){
                    auto &row=rows[map[l][r]];
                    auto &u=fixed>=0?row.fixed[fixed]:row.forced[b];
                    Utility v=u.value;
                    if(!must&&!strict(v,row.early.value))v=row.early.value;
                    auto value=dp[k-1][l].mean+v*(w[r]-w[l]);
                    if(strict(value,best.mean))best={value,l};
                }
                dp[k][r]=best;
            }
            if(tag==P::B21&&k==3&&strict(dp[k][n].mean*(1./w[n]),out.plans[P::Three].mean)){
                Design d;d.i=i;d.mean=dp[k][n].mean*(1./w[n]);
                for(int a=k,r=n;r>0;--a){
                    int l=dp[a][r].left;
                    d.rows.emplace_back(pre[r]^pre[l],rows[map[l][r]].use(b,must,fixed));
                    r=l;
                }
                out.add(P::Three,std::move(d));
            }
        }
        auto value=dp[4][n].mean*(1./w[n]);
        if(strict(value,out.plans[tag].mean)){
            Design d;d.i=i;d.mean=value;
            for(int a=4,r=n;r>0;--a){
                int l=dp[a][r].left;
                d.rows.emplace_back(pre[r]^pre[l],rows[map[l][r]].use(b,must,fixed));
                r=l;
            }
            out.add(tag,std::move(d));
        }
    };
    for(int must=0;must<2;++must){
        order(0,must,-1,must?P::M21:P::B21);
        order(1,must,-1,must?P::M22:P::B22);
        for(int j=0;j<S;++j)if(i!=j)order(0,must,j,must?P::MF21:P::F21);
        for(int b=0;b<=2;b+=2){
            int tag=(must?P::MR1:P::BR1)+(b/2);
            Design d;d.i=i;d.mean={0,0,0};
            for(int t=0;t<n;++t){
                auto v=rows[map[t][t+1]].use(b,must);
                d.mean=d.mean+v.value*(double(w[t+1]-w[t])/w[n]);
                d.rows.emplace_back(unit(o[t]),std::move(v));
            }
            out.add(tag,std::move(d));
        }
    }
    // Three scalar quantizers. Equal rank uses the ordered local symbol index.
    // Balanced bins minimize the sum of squared cell probabilities.
    double bin[5][64]={};
    int cut[5][64]={};
    for(int r=0;r<=n;++r)bin[1][r]=double(w[r])*w[r];
    for(int k=2;k<=4;++k)for(int r=1;r<=n;++r){
        bin[k][r]=1e15;
        for(int l=0;l<r;++l){
            auto s=bin[k-1][l]+double(w[r]-w[l])*(w[r]-w[l]);
            if(s<bin[k][r]){bin[k][r]=s;cut[k][r]=l;}
        }
    }
    Design d;d.i=i;d.mean={0,0,0};
    for(int a=4,r=n;r>0;--a){
        int l=cut[a][r];
        auto v=rows[map[l][r]].use(0,false);
        d.mean=d.mean+v.value*(double(w[r]-w[l])/w[n]);
        d.rows.emplace_back(pre[r]^pre[l],std::move(v));
        r=l;
    }
    out.add(P::Balanced,std::move(d));
    for(int rule=0;rule<2;++rule){
        Design e;e.i=i;e.mean={0,0,0};
        int prev=0;
        for(int k=1;k<=4;++k){
            int r=rule==0?(k*n)/4:(k*w[n])/4;
            if(rule)r=int(std::upper_bound(w,w+n+1,r)-w)-1;
            if(r<=prev)continue;
            auto v=rows[map[prev][r]].use(0,false);
            e.mean=e.mean+v.value*(double(w[r]-w[prev])/w[n]);
            e.rows.emplace_back(pre[r]^pre[prev],std::move(v));
            prev=r;
        }
        out.add(rule?P::Other:P::Equal,std::move(e));
    }
}
} // namespace alloc
