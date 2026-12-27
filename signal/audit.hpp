#pragma once
#include "allocate.hpp"
using namespace alloc;
// Every path carried by a message must pass on that whole information
// set, including unqueried strips. Re-evaluate values from the chosen tree.
inline void audit(const Setup &p,const Design&plan,bool mandatory,int a,int b){
    if(plan.i<0){
        if(mandatory)throw runtime_error("missing compulsory first query");
        return;
    }
    int i=plan.i;
    Mask seen=0;
    Utility total{0,0,0};
    int branches=0;
    for(auto &row:plan.rows){
        Mask first=row.first;
        if(!first)continue;
        ++branches;
        if(seen&first)throw runtime_error("overlap");
        seen|=first;
        int j=row.second.j;
        if((j<0&&mandatory)||j==i)throw runtime_error("second location");
        Mask cover=0;
        Utility mean{0,0,0};
        if(b&&j>=0&&row.second.list.size()>size_t(1<<b))throw runtime_error("second alphabet");
        for(auto &leaf:row.second.list){
            if(cover&leaf.valid)throw runtime_error("duplicate second message");
            cover|=leaf.valid;
            int k=1+(j>=0);
            bool found=false;
            for(auto &e:p.actions[k]){
                if(leaf.y!=e.y||e.ms!=leaf.ms)continue;
                if((e.need&~((1<<i)|(j<0?0:1<<j)))||!contains(e.valid[i],first)||
                   (j>=0&&!contains(e.valid[j],leaf.valid)))continue;
                found=true;
                auto mass=j<0?1.:double(p.sum(j,leaf.valid))/p.total[j];
                mean=mean+val(p,e,k)*mass;
                break;
            }
            if(!found)throw runtime_error("unsupported path");
        }
        if(j>=0&&cover!=p.all[j])throw runtime_error("second coverage");
        total=total+mean*(double(p.sum(i,first))/p.total[i]);
    }
    if((a&&branches>(1<<a))||seen!=p.all[i]||strict(total,plan.mean)||strict(plan.mean,total))
        throw runtime_error("first coverage or score");
}

