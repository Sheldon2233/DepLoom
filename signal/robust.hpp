// Optimize the certified gain over every faster fixed pair. The min over
// alternative deployments is inside the prior perturbation guarantee.
// All functions take only the public setup until the final replay.
#pragma once
#include "regret.hpp"
namespace robust {
using namespace sensitivity;
constexpr int E=5;
constexpr double eps[E]={0.,.01,.05,.10,.20};
using Array=array<double,E>;
struct Rival{
    vector<const Motion*> paths;
    double mean=0.;
};
inline vector<Rival> competitors(const Setup&p){
    auto&skip=p.actions[0].back();
    vector<Rival> out={{{&skip},val(p,skip,0).p}};
    for(int i=0;i<S;++i)for(int j=i+1;j<S;++j){
        Rival f;
        for(auto&a:p.actions[1])if(!(a.need&~((1<<i)|(1<<j))))f.paths.push_back(&a);
        for(size_t x=0;x<p.mass[i].size();++x){
            Mask remaining=p.all[j];
            for(auto a:f.paths){
                if(!fits(a->valid[i],int(x)))continue;
                Mask current=remaining&a->valid[j];
                if(!current)continue;
                double w=double(p.mass[i][x])*p.sum(j,current)/p.total[i]/p.total[j];
                f.mean+=w*val(p,*a,1).p;
                remaining^=current;
                if(!remaining)break;
            }
            if(remaining)throw runtime_error("support");
        }
        out.push_back(std::move(f));
    }
    sort(out.begin(),out.end(),[](const Rival&a,const Rival&b){return a.mean>b.mean;});
    return out;
}
// A continuation at a particular peer. Precomputing both outcomes'
// worst overlaps for each first symbol avoids any enumeration of the
// unobserved sites. penalty[h][x] already includes the rival's mean.
struct Option2{
    Mask valid=0,pass=0;
    int j=-1;
    const Motion *yes=nullptr,*no=nullptr;
    double value=0.;
    bool ready=false;
    array<array<double,64>,E> penalty;
    void prepare(const Setup&p,int i,const vector<Rival>&fs){
        if(ready)return;
        ready=true;
        for(int h=0;h<E;++h)penalty[h].fill(3.);
        auto scan=[&](Mask states,const Motion*act){
            if(!states)return;
            double self=val(p,*act,2).p;
            for(auto&f:fs){
                Mask more=valid;
                for(auto rival:f.paths){
                    if(!(rival->valid[j]&states))continue;
                    Mask overlap=more&rival->valid[i];
                    if(!overlap)continue;
                    double difference=self-val(p,*rival,1).p;
                    Array scores;
                    for(int h=0;h<E;++h)scores[h]=eps[h]*difference-(1.-eps[h])*f.mean;
                    for(Mask k=overlap;k;k&=k-1){
                        int x=low(k);
                        for(int h=0;h<E;++h)
                            penalty[h][x]=min(penalty[h][x],scores[h]);
                    }
                    more^=overlap;
                    if(!more)break;
                }
                if(more)throw runtime_error("no matching competitor");
            }
        };
        scan(pass,yes);scan(p.all[j]^pass,no);
    }
    Cont copy(const Setup&p)const{
        Cont c{j,{}, {value,2,0}};
        auto append=[&](Mask states,const Motion*leaf){
            if(!states)return;
            c.list.push_back({leaf->ms,leaf->y,states});
            c.value.t+=double(p.sum(j,states))*leaf->ms/p.total[j];
        };
        append(pass,yes);append(p.all[j]^pass,no);
        return c;
    }
};
inline vector<Option2> options(const Setup&p,int i){
    vector<Option2> out;
    for(int j=0;j<S;++j)if(i!=j){
        vector<const Motion*> act;
        for(auto&a:p.actions[2])if(!(a.need&~((1<<i)|(1<<j))))act.push_back(&a);
        for(int l=0;l<int(act.size());++l){
            auto a=act[l];
            Mask m=a->valid[j];
            double z=val(p,*a,2).p;
            if(m==p.all[j]){
                out.push_back({a->valid[i],m,j,a,a,z,false,{}});
                continue;
            }
            double w=double(p.sum(j,m))/p.total[j];
            for(int r=l+1;r<int(act.size());++r){
                auto b=act[r];
                if((m|b->valid[j])!=p.all[j])continue;
                Mask u=a->valid[i]&b->valid[i];
                if(!u)continue;
                double v=w*z+(1.-w)*val(p,*b,2).p;
                out.push_back({u,m,j,a,b,v,false,{}});
            }
        }
    }
    stable_sort(out.begin(),out.end(),[](const Option2&a,const Option2&b){return a.value>b.value;});
    return out;
}
struct Best{
    double score=0.,mean=0.;
    Design d;
    void try_plan(double q,double v,Mask mask,int site,const Setup&p,const Option2&a,const Option2&b){
        if(q<=1.e-11||q<score-1.e-11||(abs(q-score)<=1.e-11&&v<=mean+1.e-11))return;
        if(!mask||mask==p.all[site])throw runtime_error("constant first reply");
        score=q;mean=v;
        auto x=a.copy(p),y=b.copy(p);
        double mass=double(p.sum(site,mask))/p.total[site];
        d={site,{{mask,x},{p.all[site]^mask,y}},{v,2,x.value.t*mass+y.value.t*(1.-mass)}};
    }
};
struct Output{
    array<Best,E> policy;
    int branches=0,live=0;
    double ref=0;
};
// For ordered branch values a >= b, give a the entire set on which
// its worst-leaf penalty meets a candidate floor. Such sets are nested.
// The smaller pointwise maximum is the largest feasible floor. Lowering
// it past a penalty of b alone never changes the allocation.
inline void optimize(const Setup&p,int i,Option2&a,Option2&b,Output&out,int h){
    double ceiling=3.;
    for(Mask m=p.all[i];m;m&=m-1){
        int x=low(m);
        double u=fits(a.valid,x)?a.penalty[h][x]:-3.;
        double v=fits(b.valid,x)?b.penalty[h][x]:-3.;
        ceiling=min(ceiling,max(u,v));
    }
    Mask assigned=0;
    std::pair<double,int> rest[64];
    int n=0,w=0;
    for(Mask m=a.valid;m;m&=m-1){
        int x=low(m);
        double penalty=a.penalty[h][x];
        if(penalty>=ceiling){
            assigned|=unit(x);
            w+=p.mass[i][x];
        }else rest[n++]={penalty,x};
    }
    auto update=[&](double floor_value){
        double z=b.value+(a.value-b.value)*double(w)/p.total[i];
        out.policy[h].try_plan(floor_value+(1.-eps[h])*z,z,assigned,i,p,a,b);
    };
    update(ceiling);
    if(!n||a.value==b.value)return;
    sort(rest,rest+n,greater<std::pair<double,int>>());
    for(int k=0;k<n;++k){
        int x=rest[k].second;
        w+=p.mass[i][x];
        assigned|=unit(x);
        if(k+1==n||rest[k+1].first!=rest[k].first)update(rest[k].first);
    }
}
inline Output solve(const Setup&p){
    Output out;
    auto fs=competitors(p);
    out.ref=fs.front().mean;
    for(int i=0;i<S;++i){
        auto branches=options(p,i);
        out.branches+=int(branches.size());
        for(size_t k=0;k<branches.size();++k){
            auto&a=branches[k];
            if(a.value<=out.ref+1e-11)break;
            double w=double(p.sum(i,a.valid))/p.total[i];
            for(size_t l=k+1;l<branches.size();++l){
                auto&b=branches[l];
                double top=w*a.value+(1.-w)*b.value-out.ref;
                if(top<out.policy.back().score-1e-11||top<=1e-11)break;
                if(a.j==b.j||(a.valid|b.valid)!=p.all[i])continue;
                a.prepare(p,i,fs);b.prepare(p,i,fs);
                ++out.live;
                for(int h=0;h<E;++h)if(top>=out.policy[h].score-1e-11)
                    optimize(p,i,a,b,out,h);
            }
        }
    }
    return out;
}
}
