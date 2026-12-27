// Full-rank reads. One request and one reply field per site.
// Each serial alternative has an ex ante expected reward and a probability
// of spending a second read. The hidden realization enters only in replay().
#pragma once
#include "library.hpp"
namespace recycle {
constexpr double tol=1.e-11;
struct Value {
    double p=0;
    int y=0,ms=0;
};
struct Word {
    int x, weight;
    Value stop;
    array<Value,S> ask{};
    int top;
};
struct Line {
    double extra=0, p=0;
    int i=-1,j=-1;
    Mask more=0;
    int held=-1;
    double matched=0;
    int destinations=0;
    // Reverse transplant for a fixed continuation. Preserve all purchases.
    double opened=0;
};

inline vector<Word> words(const Setup&p,int i){
    vector<Word> v;
    for(int x=0;x<int(p.mass[i].size());++x){
        Word w{};w.x=x;w.weight=p.mass[i][x];w.top=-1;
        for(auto &a:p.actions[1])if(!(a.need&~(1<<i))&&fits(a.valid[i],x)){
            w.stop={val(p,a,1).p,a.y,a.ms};break;
        }
        if(!w.stop.ms)throw runtime_error("serial stop");
        for(int j=0;j<S;++j)if(j!=i){
            Mask pending=p.all[j];
            double u=0.;
            for(auto&a:p.actions[2])if(!(a.need&~((1<<i)|(1<<j)))&&fits(a.valid[i],x)){
                Mask yes=pending&a.valid[j];
                if(yes)u+=p.sum(j,yes)*val(p,a,2).p;
                pending^=yes;
                if(!pending)break;
            }
            if(pending)throw runtime_error("serial words");
            w.ask[j].p=u/p.total[j];
            if(w.top<0||w.ask[j].p>w.ask[w.top].p+tol)w.top=j;
        }
        v.push_back(w);
    }
    return v;
}

// j=-1 permits a changing address. Otherwise j is fixed before observing x.
// Only the thresholds of strictly positive gains are needed: credits never
// have a negative marginal value. A tie prefers stopping.
inline void lines(const Setup&p,int i,int j,const vector<Word>&w,vector<Line>&out){
    auto target=[&](const Word &t){return j==-1?t.top:j;};
    vector<std::pair<double,int>> order;
    double base=0;
    for(auto&t:w){
        base+=t.weight*t.stop.p;
        double g=t.ask[target(t)].p-t.stop.p;
        if(g>tol)order.emplace_back(g,t.x);
    }
    sort(order.rbegin(),order.rend());
    const double total=p.total[i];
    double value=base,expanded=base;
    double count=0.;
    array<double,S> matched{};
    int used=0;
    Mask mask=0;
    for(int k=0;k<int(order.size());++k){
        auto &t=w[order[k].second];
        count+=t.weight;
        value+=order[k].first*t.weight;
        expanded+=t.weight*(t.ask[t.top].p-t.stop.p);
        for(int l=0;l<S;++l)if(l!=i)matched[l]+=t.weight*(t.ask[l].p-t.stop.p);
        used|=1<<target(t);
        mask|=unit(t.x);
        if(k+1<int(order.size())&&abs(order[k+1].first-order[k].first)<tol)continue;
        int hold=-1;
        for(int l=0;l<S;++l)if(l!=i&&(hold<0||matched[l]>matched[hold]+tol))hold=l;
        Line d{count/total,value/total,i,j,mask,hold,(base+matched[hold])/total,pop(used)};
        if(j>=0){d.held=j;d.matched=d.p;}
        d.opened=expanded/total;
        if(d.opened+tol<d.p)throw runtime_error("expanded address");
        if(d.matched>d.p+tol||d.extra>1.+tol)throw runtime_error("matched address");
        out.push_back(d);
    }
}

inline vector<Line> frontier(vector<Line> v,double first,double second){
    // The parallel endpoints serve as lower bounds at the same read count.
    // Remove only serial lines dominated for all nonnegative second prices.
    sort(v.begin(),v.end(),[](auto&a,auto&b){
        return tie(a.extra,a.i,a.j,a.more)<tie(b.extra,b.i,b.j,b.more);
    });
    vector<Line> h;
    h.push_back({0.,first});
    for(auto &d:v){
        if(d.p<=first+(second-first)*d.extra+tol)continue;
        if(d.extra==h.back().extra){
            if(d.p<=h.back().p+tol)continue;
            h.pop_back();
        }
        if(d.p<=h.back().p+tol)continue;
        while(h.size()>1){
            auto &b=h.back();auto &a=h[h.size()-2];
            if((b.p-a.p)*(d.extra-b.extra)>(d.p-b.p)*(b.extra-a.extra)+1.e-15)break;
            h.pop_back();
        }
        h.push_back(d);
    }
    h.erase(h.begin());
    return h;
}

inline const Motion &decode(const Setup&p,const Hidden&h,int i,int j){
    int subset=(1<<i)|(j<0?0:1<<j);
    for(auto &a:p.actions[j<0?1:2])if(!(a.need&~subset)&&fits(a.valid[i],h.z[i])&&
                                      (j<0||fits(a.valid[j],h.z[j])))return a;
    throw runtime_error("serial decoder");
}

struct Outcome{int reads,win,hold_win,changed,y,held_y,open_win,swapped,open_y;};
inline Outcome replay(const Setup&p,const Hidden&h,const Line&d,const vector<Word>&w){
    int x=h.z[d.i];
    bool more=fits(d.more,x);
    int j=more?(d.j<0?w[x].top:d.j):-1;
    int a=more?d.held:-1;
    auto &m=decode(p,h,d.i,j);auto &b=decode(p,h,d.i,a);
    int u=more?w[x].top:-1;
    const auto &r=decode(p,h,d.i,u);
    return {1+int(more),int(m.ms+h.noise<=p.due),int(b.ms+h.noise<=p.due),int(a!=j),m.y,b.y,
            int(r.ms+h.noise<=p.due),int(u!=j),r.y};
}
} // namespace recycle
