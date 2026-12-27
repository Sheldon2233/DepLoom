// An offline comparator with arbitrary parallel subsets or one first read
// and a second round of up to four full records in a precommitted order.
// For the flexible upper envelope a second-round subset can depend on the
// first symbol. Only public previews enter the Bellman recursion.
#define TEST_BYTES
#include "bytes.cpp"
#include "recycle.hpp"
using namespace recycle;

namespace listtest {
using Columns=array<vector<double>,S>;
using Table=array<Columns,32>;

// At each completion threshold, forward and backward chain messages give
// the probability of no faster path conditional on EACH possible pivot.
// At given neighbor symbol the passing values on a site form a prefix or
// suffix. Its complement in the unblocked interval remains an interval.
void conditional(const Setup&p,int subset,Columns &output){
    int n[S];double prob[S][64]{},L[S][64]{},R[S][64]{};
    int lo[S][64]{},hi[S][64]{},rl[S][64]{},rh[S][64]{};
    vector<const Motion*> pool;
    for(int i=0;i<S;i++){
        n[i]=int(p.mass[i].size());
        output[i].resize(n[i]);
        for(int x=0;x<n[i];++x)prob[i][x]=double(p.mass[i][x])/p.total[i];
        if(i)for(int x=0;x<n[i];++x)hi[i][x]=n[i-1];
        if(i)for(int x=0;x<n[i-1];++x)rh[i-1][x]=n[i];
    }
    for(auto&a:p.actions[2])if(!(a.need&~subset))pool.push_back(&a);
    if(pool.empty()||pool.back()->need)throw runtime_error("missing final route");
    // Remap unordered local pattern IDs to the physical position order.
    // Use disjoint bit masks for each allowed neighbor set. Prefix sums
    // apply in order after the remapping performed in ordered().
    for(int i=0;i<S;i++)fill(output[i].begin(),output[i].end(),val(p,*pool.front(),2).p);
    auto reduce=[&](Mask mask,int &a,int &b,int size){
        int m=pop(mask);
        if((unit(m)-1)==mask)a=max(a,m);
        else if(((unit(m)-1)<<(size-m))==mask)b=min(b,size-m);
        else throw runtime_error("nonmonotone constraint");
        if(a>b)b=a;
    };
    for(int k=0;k+1<int(pool.size());++k){
        auto&a=*pool[k];
        int i=min(S-2,low(a.need));
        if(a.need&~(3<<i))throw runtime_error("path locality");
        for(Mask m=a.valid[i];m;m&=m-1){
            int x=low(m);
            reduce(a.valid[i+1],rl[i][x],rh[i][x],n[i+1]);
        }
        for(Mask m=a.valid[i+1];m;m&=m-1){
            int y=low(m);
            reduce(a.valid[i],lo[i+1][y],hi[i+1][y],n[i]);
        }
        double gap=val(p,a,2).p-val(p,*pool[k+1],2).p;
        if(gap<=1.e-15)continue;
        for(int u=0;u<n[0];u++)L[0][u]=1.;
        for(int u=0;u<n[S-1];u++)R[S-1][u]=1.;
        for(int j=1;j<S;++j){
            double c[64];c[0]=0.;
            for(int u=0;u<n[j-1];u++)c[u+1]=c[u]+L[j-1][u]*prob[j-1][u];
            for(int u=0;u<n[j];u++)L[j][u]=c[hi[j][u]]-c[lo[j][u]];
        }
        for(int j=S-2;j>=0;--j){
            double c[64];c[0]=0.;
            for(int u=0;u<n[j+1];u++)c[u+1]=c[u]+R[j+1][u]*prob[j+1][u];
            for(int u=0;u<n[j];u++)R[j][u]=c[rh[j][u]]-c[rl[j][u]];
        }
        for(int j=0;j<S;j++)if(subset>>j&1)
            for(int x=0;x<n[j];x++)output[j][x]-=gap*L[j][x]*R[j][x];
    }
}
Setup ordered(Setup p,const Task&t){
    for(int i=0;i<S;i++){
        auto ids=order_by_position(t.cell[i]);
        auto w=p.mass[i];
        for(int x=0;x<int(ids.size());x++)p.mass[i][x]=w[ids[x]];
        for(int k=0;k<3;k++)for(auto&a:p.actions[k]){
            Mask m=0;
            for(int z=0;z<int(ids.size());z++)if(fits(a.valid[i],ids[z]))m|=unit(z);
            a.valid[i]=m;
        }
    }
    return p;
}

struct Pivot {
    vector<double> prob;
    vector<array<double,6>> values;
    vector<array<int,6>> lists;
    bool useful=false;
};
struct Menu {
    array<double,6> parallel{};
    Pivot site[S];
    Menu(const Setup&p){
        auto a=bytes::menu(p);
        for(int k=0;k<6;++k)parallel[k]=a[k].value.p;
        if(parallel[0]>=parallel[5]-1.e-12)return;
        Table d;
        for(int s=1;s<32;++s)if(pop(s)>=2)conditional(p,s,d[s]);
        for(int i=0;i<S;i++){
            auto words=recycle::words(p,i);
            auto &o=site[i];
            for(auto&w:words){
                int x=w.x;
                array<double,6> v{};
                o.prob.push_back(double(p.mass[i][x])/p.total[i]);
                v[1]=w.stop.p;
                for(int s=1;s<32;++s)if((s>>i&1)&&pop(s)>=2){
                    double r=d[s][i][x];
                    if(r< -1.e-9||r>1+1.e-9)throw runtime_error("range");
                    if(pop(s)==2&&abs(r-w.ask[low(s^(1<<i))].p)>1.e-9)
                        throw runtime_error("one-neighbor agreement");
                    v[pop(s)]=max(v[pop(s)],r);
                    o.useful|=r>v[1]+1.e-10;
                }
                o.values.push_back(v);
            }
            if(!o.useful)continue;
            vector<int> other;
            for(int j=0;j<S;++j)if(i!=j)other.push_back(j);
            do{
                array<int,6> list{};
                list[1]=1<<i;
                for(int k=2;k<=5;++k)list[k]=list[k-1]|(1<<other[k-2]);
                o.lists.push_back(list);
            }while(next_permutation(other.begin(),other.end()));
        }
        data=std::move(d);
    }
    Table data;
    // kind 0: stop after one or a fixed second site
    // kind 1: variable partner, at most two serial reads
    // kind 2: fixed prefix, 0..4 follow-ups in one round
    // kind 3: unrestricted 0..4 follow-ups in one round
    double best(const vector<double>&after,int b,int kind)const{
        double f[6]{},winner=parallel[0];
        int cap=min(b,5);
        for(int k=1;k<=cap;k++){
            f[k]=after[b-k]-after[b];
            winner=max(winner,parallel[k]+f[k]);
        }
        if(cap<2||parallel[5]+f[1]<=winner+1.e-12)return winner+after[b];
        if(kind<=1)cap=2;
        for(int i=0;i<S;++i){
            auto &o=site[i];
            if(!o.useful)continue;
            int size=int(o.prob.size());
            double bound=0.;
            for(int x=0;x<size;++x){
                double z=o.values[x][1]+f[1];
                for(int k=2;k<=cap;++k)z=max(z,o.values[x][k]+f[k]);
                bound+=o.prob[x]*z;
            }
            if(bound<=winner+1.e-12)continue;
            if(kind%2){winner=bound;continue;}
            int seen=0;
            for(auto &list:o.lists){
                if(cap==2){
                    if(seen&(1<<list[2]))continue;
                    seen|=1<<list[2];
                }
                double u=0;
                for(int x=0;x<size;++x){
                    double z=o.values[x][1]+f[1];
                    for(int k=2;k<=cap;++k)z=max(z,data[list[k]][i][x]+f[k]);
                    u+=o.prob[x]*z;
                }
                winner=max(winner,u);
                if(winner>=bound-1.e-12)break;
            }
        }
        return winner+after[b];
    }
};
} // namespace listtest

#ifndef TEST_LIST
int main()try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    int count,H,B;
    if(!(cin>>count>>H>>B))return 1;
    for(auto&v:table)cin>>v[0]>>v[1];
    int env[3][801];
    for(auto &row:env)for(int &v:row)cin>>v;
    cout<<setprecision(15);
    for(int g=0;g<count;g++){
        int id;cin>>id;
        array<vector<double>,4> u,next;
        for(auto &z:u)z.resize(B+1);
        for(auto &z:next)z.resize(B+1);
        for(int h=1;h<=H;h++){
            int shift,idx;cin>>shift>>idx;
            for(int x=0;x<801;x++)table[x][1]=env[idx][x];
            Task t{};t.calibrated=true;t.rate=1<<idx;
            Hidden stub{};
            if(!stub.read(cin,t))throw runtime_error("preview");
            listtest::Menu m(listtest::ordered(generate(t,shift,1),t));
            for(int j=0;j<4;++j){
                for(int b=0;b<=B;++b)next[j][b]=m.best(u[j],b,j);
                u[j].swap(next[j]);
            }
        }
        for(int j=0;j<4;j++){
            cout<<id<<' '<<j;
            for(double v:u[j])cout<<' '<<v;
            cout<<'\n';
        }
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
#endif
