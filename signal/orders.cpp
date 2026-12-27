#include <memory>
// Compare a single list, two public lists, two spatial lists and all
// follow-up subsets. A common future value removes the cost-model fit as
// an explanation. Expected evaluation integrates over all credit states.
#define TEST_LIST
#include "list.cpp"
#include <chrono>
using namespace listtest;
namespace forkchoice {
constexpr int K=4;
constexpr double EPS0=1.e-11;
struct Policy {
    double score=-1.;
    int pivot=-1;
    int parallel=0;
    int list1=-1,list2=-1;
    int size=0;
    array<int,64> m{};
    int widths=0;
    int unique=0;
};
struct Stats {
    double value=0,reads=0,first=0,need=0,more=0,many=0;
};
struct Actual {
    int win=0,reads=0,first=0,need=0,more=0,many=0,y=0,delay=0;
};
struct PivotBank{
    int geo[2]{};
    int len=0;
    array<array<int,6>,24> sets{};
    array<array<array<double,64>,6>,24> score{};
    array<array<int,6>,64> top{};
    PivotBank()=default;
    void build(const Menu &v,int i){
        auto &o=v.site[i];
        if(!o.useful)return;
        len=int(o.prob.size());
        for(int l=0;l<24;++l){
            auto &q=o.lists[l];
            for(int k=1;k<=5;++k){
                sets[l][k]=q[k];
                for(int x=0;x<len;++x){
                    double a=k==1?o.values[x][1]:v.data[q[k]][i][x];
                    score[l][k][x]=a;
                    if(abs(a-o.values[x][k])<1.e-12)top[x][k]=q[k];
                }
            }
        }
        for(int r=0;r<2;++r){
            vector<int> j;
            for(int z=0;z<S;++z)if(z!=i)j.push_back(z);
            sort(j.begin(),j.end(),[&](int a,int b){
                if(abs(a-i)==abs(b-i))return r?a>b:a<b;
                return abs(a-i)<abs(b-i);
            });
            int p=1<<i;
            for(int l=0;l<24;++l){
                p=1<<i;
                int k=2;
                for(int a:j){p|=1<<a;if(p!=sets[l][k])break;++k;}
                if(k==6)geo[r]=l;
            }
        }
    }
};
using Bundle=array<Policy,K>;
struct Search{
    const Menu &v;
    array<PivotBank,S> bank;
    explicit Search(const Menu&m):v(m){
        for(int i=0;i<S;++i)bank[i].build(v,i);
    }
    // 0 = best single permutation, 1 = best pair, 2 = spatial pair, 3 = subset.
    Bundle solve(const vector<double>&prior,int b)const{
        int cap=min(5,b);
        double f[6]={};
        int k0=0;double baseline=v.parallel[0];
        for(int k=1;k<=cap;++k){
            f[k]=prior[b-k]-prior[b];
            if(v.parallel[k]+f[k]>baseline+EPS0){k0=k;baseline=v.parallel[k]+f[k];}
        }
        Bundle best;
        for(auto&q:best){q.score=baseline;q.parallel=k0;}
        if(cap<2 || v.parallel[5]+f[1]<=baseline+EPS0)return best;
        for(int i=0;i<S;++i){
            auto &o=v.site[i];
            auto &a=bank[i];
            if(!a.len)continue;
            Policy any;any.score=0.;any.pivot=i;any.size=a.len;
            double full[64];
            for(int x=0;x<a.len;x++){
                int k=1;
                for(int z=2;z<=cap;z++)if(o.values[x][z]+f[z]>o.values[x][k]+f[k]+1.e-13)k=z;
                full[x]=o.values[x][k]+f[k];
                any.score+=o.prob[x]*full[x];
                any.m[x]=a.top[x][k];
            }
            if(any.score<=min(best[0].score,best[2].score)+EPS0)continue;
            if(any.score>best[3].score+EPS0)best[3]=any;
            double utility[24][64];
            int winner[24][64];
            double val[24]{};
            int reps[24],count=0;
            // Distinct utility vectors suffice for optimizing a pair.
            for(int l=0;l<24;++l){
                for(int x=0;x<a.len;++x){
                    int k=1;
                    for(int z=2;z<=cap;z++)
                        if(a.score[l][z][x]+f[z]>a.score[l][k][x]+f[k]+1.e-13)k=z;
                    winner[l][x]=a.sets[l][k];
                    utility[l][x]=a.score[l][k][x]+f[k];
                    val[l]+=o.prob[x]*utility[l][x];
                }
                bool dup=false;
                for(int u=0;u<count;u++){
                    int j=reps[u];
                    if(abs(val[l]-val[j])>1.e-13)continue;
                    int x=0;
                    while(x<a.len&&abs(utility[l][x]-utility[j][x])<=1.e-13)++x;
                    if(x==a.len){dup=true;break;}
                }
                if(!dup)reps[count++]=l;
            }
            auto trylist=[&](int l,int r,int k){
                double u=0;
                if(l==r)u=val[l];
                else for(int x=0;x<a.len;x++)u+=o.prob[x]*max(utility[l][x],utility[r][x]);
                if(u<=best[k].score+EPS0)return;
                Policy p;p.score=u;p.pivot=i;p.size=a.len;p.list1=l;p.list2=r;
                for(int x=0;x<a.len;x++)p.m[x]=winner[utility[l][x]+1.e-13>=utility[r][x]?l:r][x];
                best[k]=p;
            };
            trylist(a.geo[0],a.geo[1],2);
            for(int u=0;u<count;u++)trylist(reps[u],reps[u],0);
            if(best[0].score>best[1].score+EPS0)best[1]=best[0];
            for(int u=0;u<count&&best[1].score<any.score-EPS0;u++)
                for(int z=0;z<u;z++)trylist(reps[z],reps[u],1);
        }
        if(best[0].score>best[1].score+1.e-9||best[2].score>best[1].score+1.e-9||
           best[1].score>best[3].score+1.e-9)throw runtime_error("list order");
        bool need=best[3].score>best[0].score+1.e-9;
        bool more=best[3].score>best[1].score+1.e-9;
        for(auto&q:best){q.widths=need;q.unique=more;}
        return best;
    }

    Stats integrate(const Policy&p,int b,const vector<Stats>&next)const{
        if(p.pivot<0){
            auto z=next[b-p.parallel];
            z.value+=v.parallel[p.parallel];z.reads+=p.parallel;
            z.need+=p.widths;z.more+=p.unique;z.many+=p.parallel>=3;
            return z;
        }
        int i=p.pivot;
        auto &s=v.site[i];Stats z{};
        z.first=1.;z.need=p.widths;z.more=p.unique;
        for(int x=0;x<p.size;x++){
            int mask=p.m[x],k=pop(mask);
            if(!(mask>>i&1)||k<1||k>b)throw runtime_error("budget");
            auto &u=next[b-k];double f=s.prob[x];
            z.value+=f*((k==1?s.values[x][1]:v.data[mask][i][x])+u.value);
            z.reads+=f*(k+u.reads);z.first+=f*u.first;z.need+=f*u.need;
            z.more+=f*u.more;z.many+=f*(u.many+(k>=3));
        }
        return z;
    }
};
struct Job {
    Setup p;
    Hidden truth;
    Task t;
    int idx=0;
    void read(istream&in,const int env[3][801]){
        int shift=0;
        in>>shift>>idx;
        if(!in||idx<0||idx>2)throw runtime_error("speed");
        for(int x=0;x<801;x++)table[x][1]=env[idx][x];
        t=Task{};t.calibrated=true;t.rate=1<<idx;
        if(!truth.read(in,t))throw runtime_error("read task");
        p=ordered(generate(t,shift,1),t);
        for(int i=0;i<S;i++){
            auto v=order_by_position(t.cell[i]);
            truth.z[i]=int(find(v.begin(),v.end(),truth.z[i])-v.begin());
            if(truth.z[i]>=int(v.size()))throw runtime_error("hidden rank");
        }
    }
    Actual act(const Policy&d,const array<bytes::Decision,6>&par)const{
        int mask=d.pivot<0?par[d.parallel].mask:d.m[truth.z[d.pivot]];
        int k=pop(mask);
        int clock=d.pivot<0?(k?1:0):(k==1?1:2);
        for(auto&a:p.actions[clock]){
            if(a.need&~mask)continue;
            int z=a.need;
            while(z&&fits(a.valid[low(z)],truth.z[low(z)]))z&=z-1;
            if(!z)return {int(a.ms+truth.noise<=p.due),k,int(d.pivot>=0),d.widths,
                          d.unique,int(k>=3),a.y,40+clock*12};
        }
        throw runtime_error("dispatch");
    }
};
} // namespace forkchoice
#ifndef TEST_ORDERS
int main()try{
    using namespace forkchoice;
    ios::sync_with_stdio(false);cin.tie(nullptr);
    int count,H,B;
    if(!(cin>>count>>H>>B)||H!=126||B!=252)return 1;
    int caps[4]={63,126,189,252};
    vector<vector<double>> price(H,vector<double>(B+1));
    for(auto&r:price)for(auto&u:r)cin>>u;
    for(auto&v:table)cin>>v[0]>>v[1];
    int env[3][801];
    for(auto &row:env)for(int &v:row)cin>>v;
    cout<<setprecision(15);
    for(int g=0;g<count;g++){
        int id;cin>>id;
        vector<Job> work(H);
        for(auto&j:work)j.read(cin,env);
        array<vector<forkchoice::Stats>,K> u,next;
        for(auto &z:u)z.resize(B+1);
        for(auto &z:next)z.resize(B+1);
        // Backward pass: future rewards never enter solve().
        // Keep only observed dispatch records for the forward pass.
        using Tape=array<Actual,K>;
        vector<Tape> tapes(H*(B+1));
        for(int h=0;h<H;h++){
            const Job &q=work[H-h-1];
            Menu m(q.p);
            auto par=bytes::menu(q.p);
            auto s=std::make_unique<Search>(m);
            int cap=min(B,5*(h+1));
            for(int b=0;b<=cap;b++){
                auto plans=s->solve(price[h],b);
                for(int k=0;k<K;k++){
                    next[k][b]=s->integrate(plans[k],b,u[k]);
                    tapes[h*(B+1)+b][k]=q.act(plans[k],par);
                }
            }
            for(int k=0;k<K;++k){
                for(int b=cap+1;b<=B;b++){
                    next[k][b]=next[k][cap];
                    tapes[h*(B+1)+b][k]=tapes[h*(B+1)+cap][k];
                }
                u[k].swap(next[k]);
            }
        }
        for(int k=0;k<K;k++)for(int cap:caps){
            auto &t=u[k][cap];
            if(t.reads>cap+1.e-8)throw runtime_error("expected allowance");
            cout<<id<<' '<<k<<' '<<cap<<' '<<t.value<<' '<<t.reads<<' '<<t.first
                <<' '<<t.need<<' '<<t.more<<' '<<t.many;
            int b=cap;
            for(int h=H-1;h>=0;--h){
                auto &r=tapes[h*(B+1)+b][k];
                b-=r.reads;
                if(b<0)throw runtime_error("spending");
                cout<<' '<<r.win<<' '<<r.reads<<' '<<r.first<<' '<<r.need<<' '<<r.more
                    <<' '<<r.many<<' '<<r.y<<' '<<r.delay;
            }
            cout<<'\n';
        }
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
#endif
