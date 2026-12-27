// Audit the cost of passing the first reply to a second reader.
// Keep the first address, first partition and second addresses. All second
// encoders here see the public preview, the target address and at most
// one additional bit, unless explicitly checking the original policy.
#include "noncrossing.hpp"
#include "audit.hpp"
using namespace nc;
namespace relay {
struct Box {
    int i,j,n,m;
    const Setup&p;
    vector<int> order;
    vector<std::pair<Mask,Cont>> rows;
    // Maximum score per interval, then earlier motion.
    struct Cell {double p=0,t=0;};
    vector<vector<int>> hit;
    int cum[64]={};
    Mask pre[64]={};
    int payload=0, feedback=0;
    vector<Mask> refinement;
    Box(const Setup&parent,const Task&t,const Design&d,int target,int terminal)
        :i(d.i),j(target),p(parent),order(order_by_position(t.cell[target])){
        n=int(order.size());
        for(auto&r:d.rows)if(r.second.j==j)rows.push_back(r);
        m=int(rows.size());
        if(m<1||m>4)throw runtime_error("rows");
        for(int k=0;k<n;++k){
            int z=order[k];
            cum[k+1]=cum[k]+p.mass[j][z];pre[k+1]=pre[k]|unit(z);
        }
        // Equivalence classes for exact action reproduction. Every
        // combination in a row has positive conditional support.
        vector<vector<std::pair<int,int>>> signatures;
        for(int z:order){
            vector<std::pair<int,int>> signature;
            for(auto&r:rows){
                for(auto&v:r.second.list)if(fits(v.valid,z))signature.push_back({v.y,v.ms});
            }
            if(int(signature.size())!=m)throw runtime_error("coverage");
            int k=int(find(signatures.begin(),signatures.end(),signature)-signatures.begin());
            if(k==int(signatures.size())){signatures.push_back(signature);refinement.push_back(0);}
            refinement[k]|=unit(z);
        }
        payload=int(refinement.size());
        if(payload>1+m*(terminal-1))throw runtime_error("cut bound");
        // A bit of feedback selects a codebook. Exact feasibility for
        // this address using 0, 1 or 2 feedback bits, with padding.
        vector<int> needed(1<<m);
        for(int b=1;b<(1<<m);++b){
            vector<vector<std::pair<int,int>>> seen;
            for(auto&v:signatures){
                vector<std::pair<int,int>> s;
                for(int k=0;k<m;++k)if(b>>k&1)s.push_back(v[k]);
                if(find(seen.begin(),seen.end(),s)==seen.end())seen.push_back(s);
            }
            needed[b]=int(seen.size());
        }
        if(payload>terminal){
            feedback=2;
            for(int b=1;b<(1<<m)-1;++b)if(max(needed[b],needed[((1<<m)-1)^b])<=terminal)feedback=1;
        }
        if(terminal==2 && (feedback!=(payload<=2?0:payload<=3?1:2)))throw runtime_error("binary relay");
        if(terminal==4 && feedback>1)throw runtime_error("reverse relay");
        for(auto s:refinement)for(auto&r:rows){
            Mask seen=0;
            std::pair<int,int> motion;
            for(auto&leaf:r.second.list)if(s&leaf.valid){
                if(seen && motion!=make_pair(leaf.y,leaf.ms))throw runtime_error("different outputs");
                motion=make_pair(leaf.y,leaf.ms);
                seen|=s&leaf.valid;
            }
            if(seen!=s)throw runtime_error("ambiguous refinement");
        }
    }
    int ix(int a,int b)const{return a*(n+1)+b;}
    // Best action for the whole second interval, separately per first cell.
    void prepare(){
        for(auto&r:rows){
            vector<int> tab((n+1)*(n+1),-1);
            int low[64],high[64];
            fill(low,low+n+1,-1);fill(high,high+n+1,-1);
            for(int h=int(p.actions[2].size())-1;h>=0;--h){
                auto&a=p.actions[2][h];
                if((a.need&~((1<<i)|(1<<j)))||!contains(a.valid[i],r.first))continue;
                Mask s=a.valid[j];
                if(s==pre[pop(s)])low[pop(s)]=h;
                else if(s==(p.all[j]^pre[n-pop(s)]))high[n-pop(s)]=h;
                else throw runtime_error("threshold");
            }
            auto take=[](int a,int b){return a<0?b:b<0?a:min(a,b);};
            for(int k=n;k>0;--k)low[k-1]=take(low[k-1],low[k]);
            for(int k=0;k<n;++k)high[k+1]=take(high[k+1],high[k]);
            for(int l=0;l<n;++l)for(int b=l+1;b<=n;++b){
                tab[ix(l,b)]=take(low[b],high[l]);
                if(tab[ix(l,b)]<0)throw runtime_error("no route");
            }
            hit.push_back(std::move(tab));
        }
    }
    struct Group {double prob=-1,clock=0;vector<Mask> parts;};
    // Shared, ordered binary or quaternary encoder for a subset of rows.
    // The controller knows the first label, so its motion may depend on it.
    Group solve(int subset,int cap)const{
        if(!subset)return {0,0,{}};
        struct Item {double prob=-1,clock=0;int prev=-1;};
        Item dp[5][64];
        for(int a=0;a<=cap;++a)dp[a][0]={0,0,-1};
        vector<Cell> sums((n+1)*(n+1));
        for(int k=0;k<m;++k)if(subset>>k&1){
            double w=double(p.sum(i,rows[k].first))/p.total[i]/p.total[j];
            for(int b=1;b<=n;++b)for(int l=0;l<b;++l){
                auto&a=p.actions[2][hit[k][ix(l,b)]];
                auto&x=sums[ix(l,b)];
                x.p+=w*p.score(a.ms);x.t+=w*a.ms;
            }
        }
        for(int a=1;a<=cap;++a)for(int b=1;b<=n;++b){
            auto&x=dp[a][b];
            for(int l=0;l<b;++l){
                if(dp[a-1][l].prob<0)continue;
                auto&s=sums[ix(l,b)];
                double v=dp[a-1][l].prob+s.p*(cum[b]-cum[l]);
                double c=dp[a-1][l].clock+s.t*(cum[b]-cum[l]);
                if(v>x.prob+1e-10||(abs(v-x.prob)<=1e-10&&c<x.clock-1e-9))x={v,c,l};
            }
        }
        Group best{dp[cap][n].prob/(2*p.jitter+1),dp[cap][n].clock,{}};
        for(int h=cap,b=n;b;--h){
            int l=dp[h][b].prev;
            if(h<=0||l<0||l>=b)throw runtime_error("bad split");
            best.parts.push_back(pre[l]^pre[b]);
            b=l;
        }
        return best;
    }
    void insert(Design&out,int mask,const Group&g)const{
        for(int k=0;k<m;++k)if(mask>>k&1){
            Cont v{j,{}, {0,0,0}};
            for(auto s:g.parts){
                int l=0;
                while(l<n&&!fits(s,order[l]))++l;
                int b=l+pop(s);
                if(b>n||(pre[l]^pre[b])!=s)throw runtime_error("interval");
                auto&a=p.actions[2][hit[k][ix(l,b)]];
                v.list.push_back({a.ms,a.y,s});
                v.value=v.value+val(p,a,2)*(double(p.sum(j,s))/p.total[j]);
            }
            out.rows.emplace_back(rows[k].first,v);
            out.mean=out.mean+v.value*(double(p.sum(i,rows[k].first))/p.total[i]);
        }
    }
    // A common codebook, or the better of all splits into two codebooks.
    void solve_all(Design&one,Design&two,Design&side){
        prepare();
        int all=(1<<m)-1;
        Group first=solve(all,2),both=solve(all,4);
        insert(one,all,first);insert(two,all,both);
        Group left=first,right{0,0,{}};
        int keep=all;
        for(int b=1;b<(1<<(m-1));++b){
            Group u=solve(b,2),v=solve(b^all,2);
            double gap=u.prob+v.prob-left.prob-right.prob;
            if(gap>1e-11||(abs(gap)<=1e-11&&u.clock+v.clock<left.clock+right.clock-1e-8)){
                keep=b;left=std::move(u);right=std::move(v);
            }
        }
        insert(side,keep,left);insert(side,all^keep,right);
    }
};
int bits(int x){return x<=1?0:32-__builtin_clz(x-1);}
void emit(const Setup&p,const Task&t,const Hidden&h,Design&d,int a,int b){
    audit(p,d,true,a,b);
    Design x{d.i,{}, {0,0,0}},y=x,z=x;
    int largest=0,feedback=0;
    double expwidth=0,expback=0;
    for(int j=0;j<S;++j){
        int w=0;
        for(auto&r:d.rows)if(r.second.j==j)w+=p.sum(d.i,r.first);
        if(!w)continue;
        Box box(p,t,d,j,1<<b);
        largest=max(largest,box.payload);feedback=max(feedback,box.feedback);
        expwidth+=bits(box.payload)*double(w)/p.total[d.i];
        expback+=box.feedback*double(w)/p.total[d.i];
        box.solve_all(x,y,z);
    }
    if(x.mean.p>z.mean.p+1.e-9||z.mean.p>y.mean.p+1.e-9||
       (largest<=2&&x.mean.p<d.mean.p-1.e-9)||
       (largest<=4&&y.mean.p<d.mean.p-1.e-9)||
       (feedback<=1&&b==1&&z.mean.p<d.mean.p-1.e-9)||
       (b==1&&z.mean.p>d.mean.p+1.e-9)||(b==2&&y.mean.p>d.mean.p+1.e-9))
        throw runtime_error("relay hierarchy");
    cout<<','<<d.mean.p<<','<<largest<<','<<feedback<<','<<expwidth<<','<<expback;
    for(auto&k:{&x,&y,&z}){
        audit(p,*k,true,a,k==&y?2:1);
        auto r=replay(p,*k,h,a,k==&y?2:1);
        cout<<','<<k->mean.p<<','<<r.win;
    }
}
} // namespace relay
int main(int argc,char**argv)try{
    if(argc!=2)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind";
    for(string name:{"force21","force12","fixforce","fixforce12"})
        for(auto z:{"p","width","feedback","ew","ef","one","w1","two","w2","side","ws"})cout<<','<<name<<'_'<<z;
    cout<<'\n';
    while(h.read(cin,t))for(int k=0;k<4;++k){
        auto p=generate(t,shifts.at(t.block),k);
        Design d[4];
        for(int i=0;i<S;++i){
            Cache c(i,p,t);nc::Solver q(c);
            q.run(0,true);
            auto put=[&](int ix,Design v){if(better(v.mean,d[ix].mean))d[ix]=std::move(v);};
            put(0,q.answer(4,0,true));q.count=2;
            q.run(1,true);put(1,q.answer(2,1,true));
            for(int j=0;j<S;++j)if(j!=i){
                q.count=4;q.run(0,true,j);put(2,q.answer(4,0,true,j));
                for(auto &row:q.rows){
                    Mask key=p.all[i];
                    for(auto&a:p.actions[2])
                        if(!(a.need&~((1<<i)|(1<<j)))&&cover(a.valid[i],row.support))key&=a.valid[i];
                    auto &ks=c.terminal_keys[j];
                    int w=int(find(ks.begin(),ks.end(),key)-ks.begin());
                    row.fixed[j]=c.alternatives[j].at(w).two;
                }
                q.count=2;q.run(1,true,j);put(3,q.answer(2,1,true,j));
            }
        }
        cout<<t.block<<','<<t.id<<','<<k;
        for(int j=0;j<4;++j)relay::emit(p,t,h,d[j],j%2?1:2,j%2?2:1);
        cout<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
