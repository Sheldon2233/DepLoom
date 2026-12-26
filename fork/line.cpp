// Exact recourse under a known distribution of future free previews.
#include "controls.hpp"
#include <map>
#include <numeric>
using namespace forkbank;
constexpr int JOBS=3,TYPES=8,SLOTS=5;
enum Family { FREE, ONE, PAIR, FLEX, ADJ, FF, FA, COUNT };
const string names[]={"free","one","fixed","adaptive","neighbor","always_fixed","always_adapt"};
struct Law {
    array<double,SLOTS> mass{}; // g = -1,0,1,2,3
    void add(int g,double prob){mass.at(g+1)+=prob;}
};
struct Branch {
    double w;int lane;
    array<Law,SLOTS> after{};
};
struct First {
    vector<int> id;
    vector<Branch> replies;
};
struct Station {
    Task p{};
    int free_lane;
    array<First,SLOTS> table;
    void build(){
        Solver s(p);
        free_lane=winner(p,s.x,0);
        for(int i=0;i<SLOTS;++i){
            table[i].id=s.h[i].gid;
            for(auto &r:s.h[i].groups){
                s.x[i]=r.x;
                Branch row{double(r.w)/s.h[i].total,winner(p,s.x,1),{}};
                for(int j=0;j<SLOTS;++j)if(i!=j){
                    for(auto &z:s.h[j].groups){
                        s.x[j]=z.x;
                        row.after[j].add(winner(p,s.x,2),double(z.w)/s.h[j].total);
                    }
                    s.x[j]=p.cell[j].prior;
                    auto &v=row.after[j].mass;
                    if(abs(accumulate(v.begin(),v.end(),0.)-1)>EPS)throw runtime_error("reply mass");
                }
                table[i].replies.push_back(row);
            }
            s.x[i]=p.cell[i].prior;
        }
    }
};
using Order=array<array<Station,TYPES>,JOBS>;
struct Policy {Val v;array<Plan,TYPES> action;};
struct Run {int ok,reads,time;};
struct Tape {int noise,which[JOBS];Hidden replies[JOBS];};
struct Program {
    const Order &line;
    Family method;
    bool force;
    int cap;
    array<int,3> slots{2,2,2};
    map<array<int,3>,Policy> saved;
    Program(const Order&l,Family f):line(l),method(f),force(f==FF||f==FA),cap(force?6:4){}
    Plan choose(const Station &s,const Val (&pay)[3][SLOTS],int b,int assigned){
        bool commit=method==PAIR||method==FF;
        Plan opt{pay[0][s.free_lane+1],{}};
        if(!b||method==FREE||!assigned)return opt;
        if(force)opt.v.p=-1;
        for(int i=0;i<SLOTS;++i){
            const auto &first=s.table[i];
            for(int fixed=0;fixed<(commit&&assigned==2?SLOTS:1);++fixed){
                if(commit&&assigned==2&&fixed==i)continue;
                Val sum{0,0,0,i};
                vector<int> q;
                for(auto &r:first.replies){
                    Val best=pay[1][r.lane+1];
                    if(force&&assigned==2)best.p=-1;
                    if(b>1&&method!=ONE&&assigned==2){
                        for(int j=0;j<SLOTS;++j)if(i!=j){
                            if(commit&&fixed!=j)continue;
                            if(method==ADJ&&abs(i-j)>1)continue;
                            Val z{0,0,0,j};
                            for(int g=0;g<SLOTS;++g)
                                z.add(pay[2][g],r.after[j].mass[g]);
                            if(better(z,best))best=z;
                        }
                    }
                    sum.add(best,r.w);
                    q.push_back(best.q);
                }
                if(better(sum,opt.v))opt={sum,q};
            }
        }
        return opt;
    }
    const Policy& solve(int n,int b,int rem){
        array<int,3> key{n,b,rem};
        auto at=saved.find(key);
        if(at!=saved.end())return at->second;
        Policy result{};
        // The geometric stroke times are shared by the eight preview types.
        auto &p=line[n][0].p;
        Val pay[3][SLOTS]{};
        for(int k=0;k<=min(b,2);++k){
            if(force&&k!=slots[n])continue;
            for(int g=0;g<SLOTS;++g){
                int t=p.fastest(k,g-1);
                Val v;
                if(n==JOBS-1){
                    v={clamp((rem-t+121)/241.,0.,1.),0,0,-1};
                }else v=solve(n+1,b-k,rem-t).v;
                v.q=-1;
                v.t+=t;
                v.r+=k;
                pay[k][g]=v;
            }
        }
        for(int a=0;a<TYPES;++a){
            auto &s=line[n][a];
            result.action[a]=choose(s,pay,b,force?slots[n]:2);
            result.v.add(result.action[a].v,1./TYPES);
        }
        return saved.emplace(key,std::move(result)).first->second;
    }
    Run execute(const Tape&input,int deadline)const{
        int b=cap,t=0;
        for(int n=0;n<JOBS;++n){
            auto &s=line[n][input.which[n]];
            auto &h=input.replies[n];
            auto &v=saved.at({n,b,deadline-t}).action[input.which[n]];
            auto x=initial(s.p);
            int i=v.v.q,k=0;
            if(i>=0){
                x[i]=s.p.cell[i].law.at(h.z[i]).x;
                ++k;
                int j=v.next.at(s.table[i].id.at(h.z[i]));
                if(j==i)throw runtime_error("duplicate read");
                if(j>=0){
                    x[j]=s.p.cell[j].law.at(h.z[j]).x;
                    ++k;
                }
            }
            if((force&&k!=slots[n])||b<k)throw runtime_error("budget");
            int lane=winner(s.p,x,k);
            t+=s.p.fastest(k,lane);
            b-=k;
        }
        return {int(t+input.noise<=deadline),cap-b,t};
    }
};
#ifndef ALLOCATION_CHECK
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    int block,width,pitch,step,shift,num;
    cout<<"block,width,pitch,step,shift,offset,method,prob,reads,ms,runs,done,bought,time,ref_wins,ref_losses\n";
    cout<<setprecision(14);
    while(cin>>block>>width>>pitch>>step>>shift>>num){
        Order line;
        for(auto &bank:line)for(auto &s:bank){
            Hidden unused;
            if(!unused.read(cin,s.p))throw runtime_error("short preview stream");
            s.build();
            for(int g=0;g<4;++g)if(s.p.d[g]!=line[0][0].p.d[g])throw runtime_error("clock drift");
        }
        vector<Program> rules;
        for(int u=0;u<COUNT;++u)rules.emplace_back(line,Family(u));
        for(int off=-600;off<=120;off+=120){
            int deadline=3*520+off;
            Val v[COUNT];
            for(int u=0;u<COUNT;++u)v[u]=rules[u].solve(0,rules[u].cap,deadline).v;
            for(int u=0;u<FF;++u)if(v[u].p>v[FLEX].p+EPS)throw runtime_error("nonadaptive upper");
            if(v[FF].p>v[FA].p+EPS)throw runtime_error("forced upper");
            int done[COUNT]{},reads[COUNT]{},ms[COUNT]{},w[COUNT]{},l[COUNT]{};
            for(int t=0;t<num;++t){
                Tape h;
                cin>>h.noise;
                for(int n=0;n<JOBS;++n){
                    cin>>h.which[n];
                    if(!cin||h.which[n]<0||h.which[n]>=TYPES)throw runtime_error("bad tape");
                    for(int j=0;j<SLOTS;++j)cin>>h.replies[n].z[j];
                }
                if(!cin)throw runtime_error("short tape");
                Run r[COUNT];
                for(int u=0;u<COUNT;++u)r[u]=rules[u].execute(h,deadline);
                for(int u=0;u<COUNT;++u){
                    done[u]+=r[u].ok;reads[u]+=r[u].reads;ms[u]+=r[u].time;
                    int a=u<FF?FLEX:FA;
                    w[u]+=r[a].ok>r[u].ok;
                    l[u]+=r[a].ok<r[u].ok;
                }
            }
            for(int u=0;u<COUNT;++u)
                cout<<block<<','<<width<<','<<pitch<<','<<step<<','<<shift<<','<<off<<','<<names[u]
                    <<','<<v[u].p<<','<<v[u].r<<','<<v[u].t<<','<<num<<','<<done[u]<<','<<reads[u]
                    <<','<<ms[u]<<','<<w[u]<<','<<l[u]<<'\n';
        }
    }
}
#endif
