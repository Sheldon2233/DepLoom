// Unconstrained public menus of second-round subsets. Charge the stop
// signal exactly like any other symbol. Optimize each permitted alphabet
// size per preview, with the same public future value as the list methods.
#define TEST_ORDERS
#include "orders.cpp"
using namespace forkchoice;

namespace arbitrary {
constexpr int types=8;
constexpr int sizes[types]={2,3,4,5,8,16,2,4};
using Result=array<Policy,types>;

struct Candidate {
    double v[64]{};
    double u=0.;
    int mask=0;
};

struct Free {
    const Search &s;
    explicit Free(const Search&t):s(t){}
    Result solve(const vector<double>&prior,int b)const{
        auto&v=s.v;
        int cap=min(5,b);
        double f[6]{};
        int k0=0;double baseline=v.parallel[0];
        for(int k=1;k<=cap;++k){
            f[k]=prior[b-k]-prior[b];
            if(v.parallel[k]+f[k]>baseline+EPS0){k0=k;baseline=v.parallel[k]+f[k];}
        }
        Result res;
        for(auto&q:res){q.score=baseline;q.parallel=k0;}
        if(cap<2 || v.parallel[5]+f[1]<=baseline+EPS0)return res;
        for(int i=0;i<S;i++){
            auto&o=v.site[i];
            int n=s.bank[i].len;
            if(!n)continue;
            // Upper bound before constructing the undominated alternatives.
            double ub=0.;
            for(int x=0;x<n;++x){
                double t=o.values[x][1]+f[1];
                for(int k=2;k<=cap;++k)t=max(t,o.values[x][k]+f[k]);
                ub+=o.prob[x]*t;
            }
            if(ub<=min(res[6].score,res[7].score)+EPS0)continue;
            Candidate rows[16];
            int count=0;
            for(int k=1;k<=cap;++k)for(int a=1;a<32;++a)if((a>>i&1)&&pop(a)==k){
                auto &z=rows[count++];z.mask=a;
                for(int x=0;x<n;++x){
                    z.v[x]=(k==1?o.values[x][1]:v.data[a][i][x])+f[k];
                    z.u+=z.v[x]*o.prob[x];
                }
            }
            // Strict stop/one-site comparator. Either stop, or ask one
            // preselected other site. All parallel alternatives remain.
            auto try_subset=[&](const int *ix,int m,int target){
                double score=0.;int masks[64];
                for(int x=0;x<n;++x){
                    int a=ix[0];
                    for(int k=1;k<m;k++){
                        int z=ix[k];double delta=rows[z].v[x]-rows[a].v[x];
                        if(delta>1.e-13||(abs(delta)<1.e-13&&z<a))a=z;
                    }
                    masks[x]=rows[a].mask;score+=o.prob[x]*rows[a].v[x];
                }
                if(target>=6){
                    if(res[target].score+EPS0<score){
                        auto&r=res[target];r.score=score;r.pivot=i;r.size=n;
                        copy(masks,masks+n,r.m.begin());
                    }
                    return;
                }
                for(int t=0;t<6;t++)if(sizes[t]>=m && res[t].score+EPS0<score){
                    auto&r=res[t];r.score=score;r.pivot=i;r.size=n;
                    copy(masks,masks+n,r.m.begin());
                }
            };
            for(int j=1;j<5;j++){
                int ix[]={0,j};try_subset(ix,2,6);
            }
            // A two-bit spatial baseline: stop, lower neighbor, upper
            // neighbor or both. A missing endpoint or low balance shrinks it.
            int local[4];int nl=0;
            int near=(1<<i)|(i?(1<<(i-1)):0)|(i+1<S?(1<<(i+1)):0);
            for(int j=0;j<count;j++)if(!(rows[j].mask&~near))local[nl++]=j;
            try_subset(local,nl,7);
            if(ub<=res[0].score+EPS0)continue;
            int ids[16],z=0;
            for(int a=0;a<count;++a){
                bool use=true;
                for(int j=0;j<count&&use;++j){
                    if(a==j||rows[j].u+1.e-14<rows[a].u)continue;
                    bool all=true,strict=false;
                    for(int x=0;x<n&&all;++x){
                        double t=rows[j].v[x]-rows[a].v[x];
                        if(t< -1.e-14)all=false;
                        if(t>1.e-14)strict=true;
                    }
                    if(all&&(j<a||strict))use=false;
                }
                if(use)ids[z++]=a;
            }
            if(z==0)throw runtime_error("no subsets");
            // All named subsets together give the full envelope. If at
            // most m are used by an optimizer, it is also feasible at m.
            int ix[16],num=0;
            for(int l=0;l<z;++l){
                bool useful=false;
                for(int x=0;x<n&&!useful;++x){
                    int k=ids[0];
                    for(int t=1;t<z;t++)if(rows[ids[t]].v[x]>rows[k].v[x]+1.e-13)k=ids[t];
                    useful=k==ids[l];
                }
                if(useful)ix[num++]=ids[l];
            }
            try_subset(ix,num,0);
            for(int t=0;t<5;++t){
                int m=sizes[t];
                if(m>=num||m>z||ub<=res[t].score+EPS0)continue;
                int a[16],set[16];for(int j=0;j<m;j++)a[j]=j;
                for(;;){
                    for(int j=0;j<m;j++)set[j]=ids[a[j]];
                    try_subset(set,m,0);
                    if(ub<=res[t].score+EPS0)break;
                    int j=m-1;
                    while(j>=0&&a[j]==z-m+j)--j;
                    if(j<0)break;
                    ++a[j];for(int k=j+1;k<m;k++)a[k]=a[k-1]+1;
                }
            }
        }
        if(res[6].score>res[0].score+1.e-9||res[7].score>res[2].score+1.e-9)throw runtime_error("restricted menu");
        for(int j=1;j<6;++j)if(res[j-1].score>res[j].score+1.e-9)throw runtime_error("capacity");
        for(auto&r:res){
            r.widths=res[5].score>res[0].score+1.e-9;
            r.unique=res[5].score>res[1].score+1.e-9;
        }
        return res;
    }
};
} // namespace arbitrary

#ifndef TEST_ARBITRARY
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
        array<vector<forkchoice::Stats>,arbitrary::types> u,next;
        for(auto &z:u)z.resize(B+1);
        for(auto &z:next)z.resize(B+1);
        // Backward pass: future rewards never enter solve().
        // Keep only observed dispatch records for the forward pass.
        using Tape=array<Actual,arbitrary::types>;
        vector<Tape> tapes(H*(B+1));
        for(int h=0;h<H;h++){
            const Job &q=work[H-h-1];
            Menu m(q.p);
            auto par=bytes::menu(q.p);
            auto s=std::make_unique<Search>(m);
            arbitrary::Free menu(*s);
            int cap=min(B,5*(h+1));
            for(int b=0;b<=cap;b++){
                auto plans=menu.solve(price[h],b);
                for(int k=0;k<arbitrary::types;k++){
                    next[k][b]=s->integrate(plans[k],b,u[k]);
                    tapes[h*(B+1)+b][k]=q.act(plans[k],par);
                }
            }
            for(int k=0;k<arbitrary::types;++k){
                for(int b=cap+1;b<=B;b++){
                    next[k][b]=next[k][cap];
                    tapes[h*(B+1)+b][k]=tapes[h*(B+1)+cap][k];
                }
                u[k].swap(next[k]);
            }
        }
        for(int k=0;k<arbitrary::types;k++)for(int cap:caps){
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
