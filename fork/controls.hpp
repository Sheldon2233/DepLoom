#pragma once
#include "index.hpp"
namespace forkbank {
using Front=Solver::Front;
inline Plan prefer(const Plan &a,const Plan &b){return better(b.v,a.v)?b:a;}
inline Plan partial(Solver &s,const Front &f,int first){
    Plan v{s.base(),{}};
    return first<0?v:prefer(v,f.start[first]);
}
inline Plan screen(Solver &s,const Front &f,bool immediate){
    Plan v{s.base(),{}};
    for(int i=0;i<=s.p.L;++i)if(!immediate||f.early[i].open>EPS)v=prefer(v,f.start[i]);
    return v;
}
inline int pick(const vector<Result>&list,int rule,int skip=-1){
    int i=-1;
    for(int j=0;j<int(list.size());++j)if(j!=skip){
        auto score=[&](const Result &a){return rule==0?a.open:a.save;};
        if(i<0||score(list[j])>score(list[i])+EPS||
           (abs(score(list[j])-score(list[i]))<=EPS&&better(list[j].value,list[i].value)))i=j;
    }
    return i;
}
// Probability of improving the fastest available pass at the same paid
// dispatch or decrease in expected transfer time. Both retry once.
inline Plan myopic(Solver &s,const Front &f,double theta,int rule=0){
    const auto &p=s.p;
    int i=pick(f.early,rule);
    Plan v{s.base(),{}};
    auto gate=[&](const Result &r,const Val &b){
        if(b.p>=1-EPS)return false;
        return rule==0?(r.open>EPS&&r.open>=theta-EPS):r.value.t<b.t-EPS;
    };
    if(!gate(f.early[i],v.v))return v;
    v.v={0,0,0,i};
    vector<int> next;
    for(auto &r:s.h[i].groups){
        s.x[i]=r.x;
        int g=winner(p,s.x,2);
        vector<Result> opts(p.L+1);
        for(int j=0;j<=p.L;++j)if(j!=i)opts[j]=s.last(j,g);
        int a=pick(opts,rule,i);
        auto stop1=stop(p,1,winner(p,s.x,1));
        auto use=gate(opts[a],stop1)?opts[a].value:stop1;
        next.push_back(use.q);
        v.v.add(use,double(r.w)/s.h[i].total);
    }
    s.x[i]=p.cell[i].prior;
    for(int z:s.h[i].gid)v.next.push_back(next[z]);
    return v;
}
// The first greedy decision may only use immediate task success. After
// the first read its optimal continuation has just one remaining read.
inline Plan one_step(Solver &s,const Front &f){
    return partial(s,f,f.single.v.q);
}
// Choose the slider with largest pair-clearance probability summed over
// adjacent low passes. Score using a two-read clock. A baseline may use
// the best adaptive continuation and may skip the chosen first read.
inline int adjacent_root(Solver &s,bool weighted,bool both){
    const auto &p=s.p;
    double best=-1;
    int first=-1;
    for(int i=0;i<=p.L;++i){
        double a[2]{};
        for(int dir=0;dir<=1;++dir){
            int g=i-1+dir;
            if(g<0||g>=p.L||p.rest(g)>=p.rest(-1))continue;
            const auto &left=s.h[g],&right=s.h[g+1];
            double prob=double(left.w[2]+left.w[3])/left.total*
                        double(right.w[1]+right.w[3])/right.total;
            double gain=weighted?(p.value(p.fastest(2,g))-p.value(p.fastest(2,-1))):1.;
            if(pass(p,g,s.x,2))gain=0.;
            a[dir]=gain*prob;
        }
        double x=both?a[0]+a[1]:max(a[0],a[1]);
        if(x>best+EPS){best=x;first=i;}
    }
    return first;
}
// A two-level local policy: the second crop, if any, must be next to
// the first. This includes any single crop followed by a possible stop.
inline Plan neighbor(Solver &s){
    const auto &p=s.p;
    Plan out{s.base(),{}};
    for(int i=0;i<=p.L;++i){
        vector<int> q;Val a{0,0,0,i};
        for(auto &r:s.h[i].groups){
            s.x[i]=r.x;
            Val v=stop(p,1,winner(p,s.x,1));
            int g=winner(p,s.x,2);
            for(int j:{i-1,i+1})if(j>=0&&j<=p.L){
                Val z=s.last(j,g).value;
                if(better(z,v))v=z;
            }
            q.push_back(v.q);
            a.add(v,double(r.w)/s.h[i].total);
        }
        s.x[i]=p.cell[i].prior;
        if(better(a,out.v)){
            out={a,{}};
            for(int j:s.h[i].gid)out.next.push_back(q[j]);
        }
    }
    return out;
}
// An unmetered stream observes all old crops for free. Compute its
// expected outcome from the independent local flags by a chain pass.
inline double stream(const Task &p){
    vector<int> costs{p.fastest(0,-1)};
    for(int g=0;g<p.L;++g)if(p.fastest(0,g)<p.fastest(0,-1))costs.push_back(p.fastest(0,g));
    sort(costs.begin(),costs.end());
    costs.erase(unique(costs.begin(),costs.end()),costs.end());
    double value=p.value(costs.back());
    for(int a=0;a+1<int(costs.size());++a){
        double no[2]={1,0};
        for(int i=0;i<=p.L;++i){
            double next[2]{};
            for(const auto &z:p.cell[i].law){
                int f=flags(p,i,z.x,0);
                bool left=i>0&&(f&1)&&p.fastest(0,i-1)<=costs[a];
                next[f>>1]+=(no[0]+(left?0:no[1]))*z.w/p.cell[i].count;
            }
            no[0]=next[0];no[1]=next[1];
        }
        value+=(1-no[0]-no[1])*(p.value(costs[a])-p.value(costs[a+1]));
    }
    return value;
}

// EC² on the fastest certified lane (ties to lower index) under a complete
// historical scan at the two-read clock. The first-test residual for bin z
// is p(z)^3 * (1 - sum_c p(c|z)^2), up to a common positive factor.
// Recursion enumerates only four flags per other crop, never raw worlds.
inline int ecroot(Solver &s){
    const Task &p=s.p;
    if(p.L>8)throw runtime_error("EC control is for small banks");
    int first=-1;
    long double best=2.;
    for(int i=0;i<=p.L;++i){
        long double sum=0;
        for(int z=0;z<4;++z)if(s.h[i].w[z]){
            long double weights[N+1]{};
            auto walk=[&](auto &&self,int j,int right,int win,long double prob)->void{
                if(j>p.L){weights[win+1]+=prob;return;}
                for(int a=0;a<4;++a)if(s.h[j].w[a]&&(i!=j||a==z)){
                    int g=win;
                    if(j&&right&&(a&1)&&p.fastest(2,j-1)<p.fastest(2,g))g=j-1;
                    self(self,j+1,a>>1,g,i==j?prob:prob*s.h[j].w[a]/s.h[j].total);
                }
            };
            walk(walk,0,0,-1,1.);
            long double residual=1.;
            for(auto x:weights)residual-=x*x;
            for(auto &r:p.cell[i].law)if(flags(p,i,r.x,2)==z){
                long double w=(long double)r.w/p.cell[i].count;
                sum+=w*w*w*residual;
            }
        }
        if(sum<best-1.e-16){first=i;best=sum;}
    }
    return first;
}
struct Outcome {
    int i,j,reads,lane,finish,success;
};
inline Outcome act(const Task&p,const Hidden&h,const Plan&v,bool all=false){
    auto x=initial(p);
    int i=v.v.q,j=-1,k=0;
    auto read=[&](int a){x[a]=p.cell[a].law.at(h.z[a]).x;};
    if(all){
        for(int t=0;t<=p.L;++t)read(t);
    }else if(i>=0){
        read(i);k++;
        j=v.second(h.z[i]);
        if(j==i)throw runtime_error("duplicate address");
        if(j>=0){read(j);k++;}
    }
    int lane=winner(p,x,k);
    int t=p.fastest(k,lane);
    return {i,j,all?p.L+1:k,lane,t,int(t+h.noise<=p.due)};
}
}
