// Optimal mandatory 2+1 and 1+2 policies without first-message relay.
// The second site can depend on the reply, but the test at a given site
// is public and common to all reaching first branches. Feedback, if any,
// comes solely from the choice of address.
#include "noncrossing.hpp"
#include "audit.hpp"
#include <functional>
using namespace nc;
namespace separate {
using Groups=vector<Mask>;

// A binary partition can be taken to be an interval and its complement.
// With action supports that are prefixes/suffixes, a cell spanning both
// ends is constrained exactly like the full support. The other cell can
// safely be extended to its hull when it has higher aggregate value.
// If opposite ends are in distinct cells, the overlap of their hulls can
// be reassigned to the better cell. Collapse identical public signatures.
vector<Groups> candidates(const Setup&p,int i,const vector<int>&o,int peer=-1){
    vector<Mask> pre={0};Mask seen=0;
    int prior=-1;
    for(int z:o){
        bool split=false;
        if(prior>=0)for(auto&a:p.actions[2]){
            if(peer>=0&&(a.need&~((1<<peer)|(1<<i))))continue;
            if(fits(a.valid[i],z)!=fits(a.valid[i],prior)){split=true;break;}
        }
        if(split)pre.push_back(seen);
        prior=z;seen|=unit(z);
    }
    pre.push_back(seen);
    int n=int(pre.size()-1);
    if(n==1)return {{p.all[i]}};
    vector<Groups> answer;
    for(int l=0;l<n-1;++l)for(int r=l+1;r<n;++r){
        Mask m=pre[l]^pre[r];
        answer.push_back({m,p.all[i]^m});
    }
    return answer;
}

// For fixed i,j and every first cell, precompute the best response to
// each second interval. Only the extreme symbols of either cell matter.
struct Values {
    int i,j,n;
    const Setup&p;
    const nc::Solver&s;
    vector<int> order;
    vector<vector<int>> index;
    Mask pre[64]={};int ranks[64]={},mass[64]={};
    Values(const nc::Solver&root,int site,const vector<int>&sorted)
        :i(root.i),j(site),n(int(sorted.size())),p(root.p),s(root),order(sorted){
        for(int h=0;h<n;++h){
            pre[h+1]=pre[h]|unit(order[h]);
            ranks[order[h]]=h;
            mass[h+1]=mass[h]+p.mass[j][order[h]];
        }
        // Per row, first admissible prefix and suffix. Index zero is the
        // fastest motion. Repeated tests use only two array accesses.
        for(auto&r:s.rows){
            vector<int> v(2*n,1000000);
            for(int k=int(p.actions[2].size())-1;k>=0;--k){
                auto&a=p.actions[2][k];
                if((a.need&~((1<<i)|(1<<j)))||!contains(a.valid[i],r.support))continue;
                Mask m=a.valid[j];
                int t=pop(m);
                if(m==pre[t])v[t-1]=k;
                else if(m==(pre[n]^pre[n-t]))v[2*n-t]=k;
                else throw runtime_error("unordered support");
            }
            for(int h=n-1;h>0;--h)v[h-1]=min(v[h-1],v[h]);
            for(int h=n;h<2*n-1;++h)v[h+1]=min(v[h+1],v[h]);
            index.push_back(std::move(v));
        }
    }
    // The exceptional complement of an interior interval spans the
    // entire support. Its only eligible motions cover every symbol.
    struct Limits{int lo,hi;double prob;Mask symbols;};
    Limits bounds(Mask m)const{
        int l=0,r=n-1;
        while(!fits(m,order[l]))++l;
        while(!fits(m,order[r]))--r;
        return {l,r,double(p.sum(j,m))/p.total[j],m};
    }
    Utility bound(int h,const vector<Limits>&limits)const{
        Utility q{0,2,0};
        for(auto&a:limits){
            int k=min(index[h][a.hi],index[h][n+a.lo]);
            auto z=val(p,p.actions[2].at(k),2);
            q.p+=a.prob*z.p;q.t+=a.prob*z.t;
        }
        return q;
    }
    Cont value(int h,const vector<Limits>&limits)const{
        Cont v{j,{}, {0,2,0}};
        for(auto&a:limits){
            int k=min(index[h][a.hi],index[h][n+a.lo]);
            auto&u=p.actions[2].at(k);
            v.list.push_back({u.ms,u.y,a.symbols});
            auto z=val(p,u,2);
            v.value.p+=a.prob*z.p;v.value.t+=a.prob*z.t;
        }
        return v;
    }
};
struct Root {
    nc::Solver s;
    const Setup&p;
    const Task&t;
    int i;
    array<vector<Cont>,S> freebin,current,wide;
    int solves=0,locks=0;
    Root(Cache&cache,const Task&task):s(cache),p(cache.p),t(task),i(cache.i){
        for(int j=0;j<S;++j)if(j!=i){
            for(auto&r:s.rows){
                freebin[j].push_back(r.fixed[j]);
                Mask key=p.all[i];
                for(auto&a:p.actions[2])if(!(a.need&~((1<<i)|(1<<j)))&&contains(a.valid[i],r.support))key&=a.valid[i];
                auto&ks=cache.terminal_keys[j];
                auto id=find(ks.begin(),ks.end(),key)-ks.begin();
                wide[j].push_back(cache.alternatives[j].at(id).two);
            }
            current[j]=freebin[j];
        }
    }
    // Optimize the first partition with some second sites locked.
    Design best(int fixed=-1){
        ++solves;
        for(size_t h=0;h<s.rows.size();++h){
            Cont&v=s.rows[h].forced[0];
            v.value=Utility{};
            for(int j=0;j<S;++j)if(j!=i&&(fixed<0||j==fixed))
                if(better(current[j][h].value,v.value))v=current[j][h];
        }
        s.run(0,true);
        return s.answer(4,0,true);
    }
    // Both addresses used by one first label each. This accounts for
    // every 1+2 policy with distinct second destinations. A common j
    // is covered exactly by reversing the best fixed 2+1 pair.
    void distinct(Design&out){
        vector<array<int,2>> top(s.rows.size(),array<int,2>{-1,-1});
        for(size_t h=0;h<top.size();++h)for(int j=0;j<S;++j)if(j!=i){
            auto&u=top[h];
            if(u[0]<0||better(wide[j][h].value,wide[u[0]][h].value)){
                u[1]=u[0];u[0]=j;
            }else if(u[1]<0||better(wide[j][h].value,wide[u[1]][h].value))u[1]=j;
        }
        for(int l=0;l<s.n;++l)for(int r=l+1;r<s.n;++r){
            int u=s.ids[s.ix(l,r)],v=s.ids[s.ix(l?0:r,s.n)];
            Mask m=s.pre[l]^s.pre[r];
            double prob=double(s.cum[r]-s.cum[l])/s.cum[s.n];
            for(int j:top[u]){
                int b=top[v][top[v][0]==j];
                auto&x=wide[j][u];auto&y=wide[b][v];
                auto val=x.value*prob+y.value*(1-prob);
                if(better(val,out.mean))out={i,{{m,x},{p.all[i]^m,y}},val};
            }
        }
        // One constant first label can always be represented as a fixed pair.
    }
    int conflict(const Design&d)const{
        Mask active[S]={};
        for(auto&row:d.rows){
            auto&u=row.second;if(u.list.size()<=1)continue;
            if(u.list.size()!=2)throw runtime_error("binary response");
            if(u.list[0].y==u.list[1].y&&u.list[0].ms==u.list[1].ms)continue;
            Mask f=min(u.list[0].valid,u.list[1].valid);
            if(active[u.j]&&active[u.j]!=f)return u.j;
            active[u.j]=f;
        }
        return -1;
    }
    void branch(Design&optimum,int fixed=-1,int restricted=0){
        Design x=best(fixed);
        if(!better(x.mean,optimum.mean))return;
        int j=conflict(x);
        if(j<0){
            // If a row has a constant output, it accepts either common
            // partition. Normalize the labels explicitly for the audit.
            for(int v=0;v<S;++v)if(v!=i){
                Groups tags{p.all[v]};
                for(auto&r:x.rows)if(r.second.j==v&&r.second.list.size()==2){
                    auto&l=r.second.list;
                    if(l[0].y!=l[1].y||l[0].ms!=l[1].ms)tags={l[0].valid,l[1].valid};
                }
                for(auto&r:x.rows)if(r.second.j==v){
                    auto&l=r.second.list;
                    if(l.size()==1||(l[0].y==l[1].y&&l[0].ms==l[1].ms)){
                        auto z=l.front();l.clear();
                        for(auto m:tags)l.push_back({z.ms,z.y,m});
                    }
                }
            }
            optimum=std::move(x);return;
        }
        if(restricted>>j&1)throw runtime_error("conflict at locked address");
        ++locks;
        auto order=order_by_position(t.cell[j]);
        Values val(s,j,order);
        auto options=candidates(p,j,order,i);
        // A second cell strictly inside the support has a complement
        // spanning both ends. If every nonconstant useful motion accepts
        // the same end, extending that cell to this end weakly improves it.
        bool prefix=false,suffix=false;
        for(auto&a:p.actions[2])if(!(a.need&~((1<<i)|(1<<j)))&&a.valid[j]!=p.all[j]){
            if(fits(a.valid[j],order.front()))prefix=true;
            if(fits(a.valid[j],order.back()))suffix=true;
        }
        // For a proposed lock reveal every first symbol. At each singleton
        // the best remaining reader is an upper bound on any four-cell code.
        // No refinement of the first partition can beat the weighted sum.
        vector<Utility> rest(s.n);
        for(int k=0;k<s.n;++k){
            int h=s.ids[s.ix(k,k+1)];
            if(fixed<0)for(int l=0;l<S;++l)if(l!=i&&l!=j)
                if(better(current[l][h].value,rest[k]))rest[k]=current[l][h].value;
        }
        using Test=std::pair<Utility,vector<Values::Limits>>;
        vector<Test> trials;
        for(auto&g:options){
            if(!(prefix&&suffix)&&!fits(g[0],order.front()))continue;
            vector<Values::Limits> lim;
            for(auto x:g)lim.push_back(val.bounds(x));
            Utility upper{0,0,0};
            for(int k=0;k<s.n;++k){
                int h=s.ids[s.ix(k,k+1)];
                auto a=val.bound(h,lim);
                if(better(rest[k],a))a=rest[k];
                upper=upper+a*(double(s.cum[k+1]-s.cum[k])/s.cum[s.n]);
            }
            if(better(upper,optimum.mean))trials.emplace_back(upper,std::move(lim));
        }
        stable_sort(trials.begin(),trials.end(),[](const Test&a,const Test&b){
            if(a.first.p!=b.first.p)return a.first.p>b.first.p;
            return a.first.t<b.first.t;
        });
        for(auto&trial:trials){
            if(!better(trial.first,optimum.mean))continue;
            for(size_t h=0;h<s.rows.size();++h)current[j][h]=val.value(int(h),trial.second);
            branch(optimum,fixed,restricted|(1<<j));
        }
        current[j]=freebin[j];
    }
};

Design flip(const Setup&p,const Design&d){
    if(d.rows.empty())throw runtime_error("fixed empty");
    int j=d.rows.front().second.j;
    Design out{j,{},d.mean};
    for(auto&r:d.rows)if(r.second.j!=j)throw runtime_error("not fixed");
    for(auto&leaf:d.rows.front().second.list){
        Cont u{d.i,{}, {0,2,0}};
        for(auto&r:d.rows){
            bool found=false;
            for(auto&a:r.second.list)if(a.valid==leaf.valid){
                u.list.push_back({a.ms,a.y,r.first});
                u.value.p+=double(p.sum(d.i,r.first))/p.total[d.i]*p.score(a.ms)/(2*p.jitter+1);
                u.value.t+=double(p.sum(d.i,r.first))/p.total[d.i]*a.ms;found=true;
            }
            if(!found)throw runtime_error("unequal fixed codebooks");
        }
        out.rows.emplace_back(leaf.valid,std::move(u));
    }
    audit(p,out,true,1,2);
    return out;
}

void inspect(const Setup&p,const Design&d,int a){
    audit(p,d,true,a,3-a);
    array<Groups,S> active;
    for(auto&r:d.rows){
        int j=r.second.j;
        Groups g;
        for(auto&v:r.second.list)g.push_back(v.valid);
        sort(g.begin(),g.end());
        if(active[j].empty())active[j]=g;
        if(active[j]!=g)throw runtime_error("hidden feedback");
    }
}

struct Answers {
    Design first,last,common,reverse;
    int solves=0,locks=0;
    Answers(const Setup&p,const Task&t){
        for(int i=0;i<S;++i){
            Cache c(i,p,t);Root root(c,t);
            root.distinct(last);
            for(int j=0;j<S;++j)if(j!=i)root.branch(common,j);
            if(better(common.mean,first.mean))first=common;
            root.branch(first);
            solves+=root.solves;locks+=root.locks;
        }
        reverse=flip(p,common);
        if(better(reverse.mean,last.mean))last=reverse;
        inspect(p,first,2);inspect(p,last,1);inspect(p,common,2);inspect(p,reverse,1);
    }
};
} // namespace separate
#ifndef TEST_SEPARATE
int main(int argc,char **argv)try{
    if(argc<2||argc>3)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int kinds=argc>2?stoi(argv[2]):15;
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind,nodes,locks";
    for(string name:{"first","last","fixed"})for(auto z:{"p","win","i","j","y"})cout<<','<<name<<'_'<<z;
    cout<<'\n';
    while(h.read(cin,t))for(int k=0;k<4;++k)if(kinds>>k&1){
        auto p=generate(t,shifts.at(t.block),k);
        separate::Answers x(p,t);
        cout<<t.block<<','<<t.id<<','<<k<<','<<x.solves<<','<<x.locks;
        for(auto d:{&x.first,&x.last,&x.common}){
            auto r=replay(p,*d,h,d==&x.last?1:2,d==&x.last?2:1);
            cout<<','<<d->mean.p<<','<<r.win<<','<<r.i<<','<<r.j<<','<<r.y;
        }
        auto v=replay(p,x.common,h,2,1),z=replay(p,x.reverse,h,1,2);
        if(z.win!=v.win||z.y!=v.y||z.ms!=v.ms)throw runtime_error("reversal");
        cout<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
#endif
