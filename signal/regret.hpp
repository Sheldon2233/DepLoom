// Exact contamination check for a particular serial tree. Compare it to
// every preselected pair read in parallel with lossless local messages,
// including the option of skipping both. The service distribution is fixed.
#pragma once
#ifndef TEST_PAID
#define TEST_PAID
#include "control.cpp"
#endif
namespace sensitivity {
using namespace nc;
constexpr double TOL=1e-11;
struct Row {
    int i,j;
    double avg, worst;
    double value(double contamination)const{
        return (1.-contamination)*avg+contamination*worst;
    }
    double radius()const{
        if(avg<=TOL)return 0.;
        if(worst>=-TOL)return 1.;
        return avg/(avg-worst);
    }
};
// Each row is a comparator. For a state shared by a serial leaf and
// an eligible parallel motion, the reward difference is constant. Test
// overlap only at the two serial sites. All other sites are unrestricted.
inline double extremum(const Setup&p,const Design&d,
                       const vector<const Motion*>&motions){
    double z=2.;
    for(auto&branch:d.rows){
        auto&cont=branch.second;
        for(auto&leaf:cont.list){
            bool found=false;
            for(auto a:motions){
                if(!(a->valid[d.i]&branch.first)||!(a->valid[cont.j]&leaf.valid))continue;
                z=min(z,double(p.score(leaf.ms)-p.score(a->ms))/(2*p.jitter+1));
                found=true;break;
            }
            if(!found)throw runtime_error("fixed support");
        }
    }
    if(z>1)throw runtime_error("empty policy");
    return z;
}
struct Evidence {
    vector<Row> rows;
    double radius=1.,nominal=1.;
    void add(int i,int j,double avg,double worst){
        if(worst>avg+1e-9||avg<-1.-1e-9||avg>1.+1e-9)
            throw runtime_error("gap ordering");
        Row a{i,j,avg,worst};
        rows.push_back(a);
        radius=min(a.radius(),radius);
        nominal=min(a.avg,nominal);
    }
    double lower(double e)const{
        double v=1.;
        for(auto&a:rows)v=min(v,a.value(e));
        return v;
    }
};
inline Evidence compare(const Setup&p,const Design&d){
    Evidence s;
    auto&skip=p.actions[0].back();
    s.add(-1,-1,d.mean.p-val(p,skip,0).p,extremum(p,d,{&skip}));
    for(int i=0;i<S;++i)for(int j=i+1;j<S;++j){
        vector<const Motion*> acts;
        for(auto&a:p.actions[1])if(!(a.need&~((1<<i)|(1<<j))))acts.push_back(&a);
        // Evaluate only the Cartesian product of the two queried supports.
        double prob=0;
        for(size_t x=0;x<p.mass[i].size();++x){
            Mask remaining=p.all[j];
            for(auto a:acts){
                if(!fits(a->valid[i],int(x)))continue;
                Mask current=remaining&a->valid[j];
                if(!current)continue;
                double w=double(p.mass[i][x])*p.sum(j,current)/p.total[i]/p.total[j];
                prob+=w*val(p,*a,1).p;
                remaining^=current;
                if(!remaining)break;
            }
            if(remaining)throw runtime_error("incomplete prompt");
        }
        s.add(i,j,d.mean.p-prob,extremum(p,d,acts));
    }
    return s;
}
}
