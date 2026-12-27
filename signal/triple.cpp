// Counterfactual hardware with one more read port. Three independent
// bits at the parallel clock. Every decision precedes the hidden replay.
#define TEST_SEPARATE
#include "independent.cpp"
using namespace separate;
namespace triple {
struct Rule{
    int site[3]{};
    Mask cell[3]{};
    int act[8]{};
    double p=-1.,t=0.;
    long long tried=0;
};
struct Cell{
    Mask group;
    int mass;
};
struct Menu{
    int site;
    vector<Cell> v,raw;
    Menu(const Setup&p,const Task&t,int i,int active):site(i){
        // Only adjacent states with distinct local decisions need separate tags.
        auto ord=order_by_position(t.cell[i]);
        vector<Mask> pre{0};
        int last=-1;Mask seen=0;
        bool left=false,right=false;
        for(int z:ord){
            bool split=false;
            for(auto&a:p.actions[1]){
                if((a.need&~active)||a.valid[i]==p.all[i])continue;
                left|=fits(a.valid[i],ord.front());
                right|=fits(a.valid[i],ord.back());
                if(last>=0&&fits(a.valid[i],last)!=fits(a.valid[i],z))split=true;
            }
            if(split)pre.push_back(seen);
            seen|=unit(z);last=z;
        }
        pre.push_back(seen);
        int n=int(pre.size()-1);
        auto put=[&](Mask m){v.push_back({m,p.sum(i,m)});};
        for(int k=0;k<n;++k){auto m=pre[k+1]^pre[k];raw.push_back({m,p.sum(i,m)});}
        if(n==1){put(seen);put(0);return;}
        for(int l=0;l<(left&&right?n-1:1);++l)for(int r=l+1;r<n;++r){
            put(pre[l]^pre[r]);put(seen^pre[l]^pre[r]);
        }
    }
};
// Earliest action available given a pair of cells and no other information.
// In the five-site problem every action has at most two active predicates.
// The maximum over the three pairs thus recovers the full decoder exactly.
vector<int> lookup(const Setup&p,const Menu&a,const Menu&b){
    int permit=(1<<a.site)|(1<<b.site);
    vector<int> answer(a.v.size()*b.v.size(),int(p.actions[1].size()-1));
    vector<int> ids;
    for(int h=0;h<int(p.actions[1].size());++h)
        if(!(p.actions[1][h].need&~permit))ids.push_back(h);
    for(size_t i=0;i<a.v.size();++i)for(size_t j=0;j<b.v.size();++j)
        for(int h:ids){
            const auto& m=p.actions[1][h];
            if(contains(m.valid[a.site],a.v[i].group)&&contains(m.valid[b.site],b.v[j].group)){
                answer[i*b.v.size()+j]=h;break;
            }
        }
    return answer;
}
Rule solve(const Setup&p,const Task&t){
    Rule best;
    for(auto&m:p.actions[1])if(pop(m.need)>2)throw runtime_error("arity");
    vector<int> score;
    for(auto&m:p.actions[1])score.push_back(p.score(m.ms));
    for(int i=0;i<S;++i)for(int j=i+1;j<S;++j)for(int k=j+1;k<S;++k){
        int act=(1<<i)|(1<<j)|(1<<k);
        Menu a(p,t,i,act),b(p,t,j,act),c(p,t,k,act);
        // Put the site with the most partitions last. Any combination
        // whose first two codes lose even with a lossless third reply
        // can be discarded. Scores and duration are integer sums.
        if(a.v.size()>b.v.size())swap(a,b);
        if(b.v.size()>c.v.size())swap(b,c);
        if(a.v.size()>b.v.size())swap(a,b);
        Menu raw=c;
        raw.v=raw.raw;
        auto ab=lookup(p,a,b);
        auto au=lookup(p,a,raw),bu=lookup(p,b,raw);
        int r=int(b.v.size()),s=int(c.v.size()),d=int(raw.v.size());
        double mass=double(p.total[i])*p.total[j]*p.total[k];
        long long denominator=llround(mass)*(2*p.jitter+1);
        auto competitive=[&](long long success,long long time){
            double v=double(success)/denominator;
            return v>best.p+1.e-11||(v>=best.p-1.e-11&&double(time)/mass<best.t-1.e-9);
        };
        vector<int> ac,bc;
        // Order the two smaller sets by the value when both other
        // sites reveal their symbols. Precompute only for large products.
        using Ids=vector<std::pair<long long,int>>;
        auto rank=[&](const Menu&target,const Menu&other,const vector<int>&tu){
            Ids ids;
            if(a.v.size()*b.v.size()*c.v.size()<20000){
                for(int x=0;x<int(target.v.size());x+=2)ids.push_back({denominator+1,x});
                return ids;
            }
            Menu exact=other;
            exact.v=exact.raw;
            auto te=lookup(p,target,exact),eu=lookup(p,exact,raw);
            int m=int(exact.v.size());
            for(int x=0;x<int(target.v.size());x+=2){
                long long gain=0;
                for(int u=x;u<x+2;++u){
                    if(!target.v[u].mass)continue;
                    long long s1=0;
                    for(int y=0;y<m;++y){
                        int sum=0,base=te[u*m+y];
                        for(int z=0;z<d;++z){
                            int l=min(base,min(tu[u*d+z],eu[y*d+z]));
                            sum+=raw.v[z].mass*score[l];
                        }
                        s1+=exact.v[y].mass*sum;
                    }
                    gain+=target.v[u].mass*s1;
                }
                if(gain>=best.p*denominator-1.e-5)ids.push_back({gain,x});
            }
            stable_sort(ids.begin(),ids.end(),[](const auto&l,const auto&r){return l.first>r.first;});
            return ids;
        };
        auto first=rank(a,b,au),second=rank(b,a,bu);
        if(first.empty()||second.empty())continue;
        for(auto [a_top,x]:first){
            if(a_top<best.p*denominator-1.e-5)break;
            for(auto [b_top,y]:second){
                if(b_top<best.p*denominator-1.e-5)break;
                long long upper=0,min_time=0;
                for(int u=x;u<x+2;++u)for(int v=y;v<y+2;++v){
                    int times=0,tally=0,base=ab[u*r+v];
                    int mult=a.v[u].mass*b.v[v].mass;
                    if(!mult)continue;
                    for(int w=0;w<d;++w){
                        int l=min(base,min(au[u*d+w],bu[v*d+w]));
                        tally+=raw.v[w].mass*score[l];
                        times+=raw.v[w].mass*p.actions[1][l].ms;
                    }
                    upper+=1LL*mult*tally;min_time+=1LL*mult*times;
                }
                if(!competitive(upper,min_time))continue;
                if(ac.empty()){ac=lookup(p,a,c);bc=lookup(p,b,c);}
                for(int z=0;z<s;z+=2){
                    long long n=0,time=0;int indexes[8];
                    for(int h=0;h<8;++h){
                        int u=x+(h&1),v=y+((h>>1)&1),w=z+(h>>2);
                        int l=min(ab[u*r+v],min(ac[u*s+w],bc[v*s+w]));
                        indexes[h]=l;
                        long long f=1LL*a.v[u].mass*b.v[v].mass*c.v[w].mass;
                        n+=f*score[l];time+=f*p.actions[1][l].ms;
                    }
                    ++best.tried;
                    if(n>upper||time<min_time)throw runtime_error("invalid upper bound");
                    if(!competitive(n,time))continue;
                    best.p=double(n)/denominator;best.t=time/mass;
                    best.site[0]=a.site;best.site[1]=b.site;best.site[2]=c.site;
                    best.cell[0]=a.v[x].group;best.cell[1]=b.v[y].group;best.cell[2]=c.v[z].group;
                    copy(indexes,indexes+8,best.act);
                    if(n==upper&&time==min_time)break;
                }
            }
        }
    }
    long double value=0;
    for(int h=0;h<8;++h){
        auto cells=p.all;
        long double f=1.;
        for(int c=0;c<3;++c){
            int i=best.site[c];
            cells[i]=(h>>c&1)?p.all[i]^best.cell[c]:best.cell[c];
            f*=double(p.sum(i,cells[i]))/p.total[i];
        }
        if(!f)continue;
        for(int l=0;l<int(p.actions[1].size());++l){
            const auto& a=p.actions[1][l];
            bool ok=true;
            for(int i=0;i<S;++i)ok&=contains(a.valid[i],cells[i]);
            if(!ok)continue;
            if(l!=best.act[h])throw runtime_error("nonoptimal decoder");
            value+=f*val(p,a,1).p;break;
        }
    }
    if(abs(value-best.p)>1.e-9)throw runtime_error("probability mismatch");
    return best;
}
} // namespace triple
#ifndef TEST_TRIPLE
int main(int argc,char **argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int kinds=stoi(argv[2]);
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,triple_p,triple_win,triple_y,tried\n";
    while(h.read(cin,t))for(int k=0;k<4;++k)if(kinds>>k&1){
        auto p=generate(t,shifts.at(t.block),k);
        auto d=triple::solve(p,t);
        int v=0;
        for(int a=0;a<3;++a)if(!fits(d.cell[a],h.z[d.site[a]]))v|=1<<a;
        const auto& m=p.actions[1][d.act[v]];
        for(int i=0;i<S;++i)if(!fits(m.valid[i],h.z[i]))throw runtime_error("replay");
        cout<<t.block<<','<<t.id<<','<<k<<','<<d.p<<','<<(m.ms+h.noise<=p.due)
            <<','<<m.y<<','<<d.tried<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
#endif
