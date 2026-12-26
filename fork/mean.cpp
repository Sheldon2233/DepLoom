// Expected-read constraints at each preview. See Section 6 of the preprint.
// A hull contains conditional (additional reads, probability of success).
#include "budget.hpp"
#include "frontier.hpp"
#include <utility>
#include <tuple>
struct Point {double n,p;};
using Hull=vector<Point>;
constexpr double tol=2e-12;
inline void push(Hull &h,Point c){
    if(!h.empty()){
        if(c.p<=h.back().p+tol)return;
        if(c.n<h.back().n-tol)throw runtime_error("cost order");
        if(c.n<=h.back().n+tol)h.pop_back();
    }
    while(h.size()>1){
        Point a=h[h.size()-2],b=h.back();
        if((b.p-a.p)*(c.n-b.n)>(c.p-b.p)*(b.n-a.n))break;
        h.pop_back();
    }
    h.push_back(c);
}
// Choose between policies before seeing any further reply.
inline void unite(Hull& h,const Hull&other,Hull&tmp){
    if(other.back().p<=h.front().p+tol)return;
    tmp.clear();
    size_t a=0,b=0;
    while(a<h.size()||b<other.size()){
        if(b==other.size()||(a<h.size()&&h[a].n<other[b].n))push(tmp,h[a++]);
        else push(tmp,other[b++]);
    }
    tmp.swap(h);
}
// Given a fixed next test, following policies can differ by observed
// branch. Add weighted segment vectors in descending marginal value.
struct Mix {
    struct Delta {double n,p;};
    Point start{1,0};
    vector<Delta> steps;
    void add(double w,const Hull &h){
        start.n+=w*h.front().n;
        start.p+=w*h.front().p;
        for(size_t i=1;i<h.size();++i)
            steps.push_back({w*(h[i].n-h[i-1].n),w*(h[i].p-h[i-1].p)});
    }
    void finish(Hull&out){
        out.clear();
        out.push_back(start);
        sort(steps.begin(),steps.end(),[](auto a,auto b){return a.p*b.n>b.p*a.n;});
        for(auto a:steps){
            start.n+=a.n;start.p+=a.p;
            push(out,start);
        }
    }
};
Point at(const Hull &h,double r){
    if(h.empty()||r<h.front().n-tol)throw runtime_error("infeasible");
    for(size_t i=1;i<h.size();++i)if(h[i].n>r){
        Point a=h[i-1],b=h[i];
        return {r,a.p+(b.p-a.p)*(r-a.n)/(b.n-a.n)};
    }
    return h.back();
}
struct Values{
    int round=0;
    Hull prefix,skip;
};
struct All{
    int round=0;
    double base=0;
    Hull flex;
};
struct Experiment:Study{
    vector<All> decisions;
    vector<vector<Values>> lists;
    void begin(const Task& q,const Hidden& h){
        setup(q,h);
        if(decisions.size()<adaptive.size())decisions.resize(adaptive.size());
        if(lists.empty())lists.resize(nodes.size());
        for(size_t id=1;id<nodes.size();++id){
            if(lists[id].size()<nodes[id].memo.size())lists[id].resize(nodes[id].memo.size());
        }
    }
    All& solve(int code,int used){
        auto &a=decisions[code];
        if(a.round==passid)return a;
        a.round=passid;
        a.base=stop(*p,used,winner(*p,x,used)).p;
        a.flex.assign(1,{0,a.base});
        if(used==D||a.base>=1-tol)return a;
        Hull q,temp;
        for(int j=0;j<D;++j)if(!idx[j]){
            Mix take;
            for(int z=1;z<len[j];++z){
                set(j,z);
                auto &b=solve(code+z*stride[j],used+1);
                take.add(raw[j][z].mass,b.flex);
            }
            set(j,0);
            take.finish(q);unite(a.flex,q,temp);
        }
        return a;
    }
    Values& ordered(int id,int code,int used){
        const Node &u=nodes[id];
        auto&v=lists[id][key(u)];
        if(v.round==passid)return v;
        v.round=passid;
        double value=solve(code,used).base;
        v.prefix.assign(1,{0,value});
        v.skip.assign(1,{0,value});
        if(value>=1-tol)return v;
        if(u.tail)v.skip=ordered(u.tail,code,used).skip;
        Mix take,withskips;
        Hull tmp,q;
        int j=u.j;
        for(int z=1;z<len[j];++z){
            set(j,z);
            int cc=code+z*stride[j];
            double w=raw[j][z].mass;
            if(u.tail){
                auto&b=ordered(u.tail,cc,used+1);
                take.add(w,b.prefix);withskips.add(w,b.skip);
            }else take.start.p+=w*solve(cc,used+1).base;
        }
        set(j,0);
        take.finish(q);unite(v.prefix,q,tmp);
        if(u.tail)withskips.finish(q);
        unite(v.skip,q,tmp);
        return v;
    }
    // Marginalize the full traffic on a chosen subset using independence.
    // Exactly one atom at its prior span for every unpurchased tile.
    void batches(Hull &serial,Hull &parallel){
        Task t=*p;
        double b=solve(0,0).base;
        double v[2][D+1]{};v[0][0]=v[1][0]=b;
        if(b<1-tol)for(int mask=1;mask<32;++mask){
            int n=0;
            for(int j=0;j<D;++j){
                t.cell[j]=p->cell[j];
                if(mask>>j&1)++n;
                else {
                    t.cell[j].count=1;
                    t.cell[j].law.assign(1,{t.cell[j].prior,1});
                }
            }
            for(int k=0;k<2;++k){
                t.base=p->base+(k?1:n)*p->fee;
                v[k][n]=max(v[k][n],stream(t));
            }
        }
        for(int n=0;n<=D;++n){
            push(serial,{double(n),v[0][n]});push(parallel,{double(n),v[1][n]});
        }
    }
    void run_mean(){
        const Hull&f=solve(0,0).flex;
        Hull a{{0,f[0].p}},s=a,tmp,parallel,serial;
        if(f[0].p<1-tol)for(int id:permutations){
            auto &v=ordered(id,0,0);
            unite(a,v.prefix,tmp);unite(s,v.skip,tmp);
        }
        batches(serial,parallel);
        Solver local(*p);
        auto two=local.optimize();
        Hull pair;
        for(auto v:frontier(local))push(pair,{v.r,v.p});
        double old=two.fixed.v.r;
        Point ctrl=at(pair,old);
        if(ctrl.p+1e-9<two.fixed.v.p)throw runtime_error("pair regression");
        int k=0;
        for(double r:{.5,1.,2.,old,5.}){
            cout<<p->block<<','<<p->id<<','<<k++<<','<<r<<','<<two.fixed.v.p<<','<<ctrl.p;
            Point h=at(f,r),o=at(a,r),u=at(s,r),c=at(serial,r),b=at(parallel,r);
            if(c.p>o.p+1e-9||o.p>u.p+1e-9||u.p>h.p+1e-9||c.p>b.p+1e-9||
               u.p+1e-9<at(pair,r).p||(r==old&&o.p+1e-9<two.fixed.v.p))
                throw runtime_error("containment");
            for(auto p0:{c,o,u,h,b}){
                if(p0.n>r+1e-9||p0.p>1+1e-9)throw runtime_error("budget");
                cout<<','<<p0.n<<','<<p0.p;
            }
            cout<<'\n';
        }
    }
};
int main(int argc,char**argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=3)return 1;
    Task p{};p.calibrated=true;p.rate=stoi(argv[1]);Hidden h;
    cout<<setprecision(14)<<"block,id,quota,allowance,fixed_pair,local_pair";
    for(string m:{"serial","prefix","sub","adaptive","parallel"})cout<<','<<m<<"_er,"<<m<<"_p";
    cout<<'\n';
    Experiment v;int n=0;
    while(h.read(cin,p)){
        p.fee=stoi(argv[2]);v.begin(p,h);v.run_mean();++n;
    }
    return !n;
}
