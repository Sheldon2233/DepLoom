// Build: c++ -std=c++17 -O3 experiment.cpp -o bank
#include "controls.hpp"
#include <fstream>
#include <numeric>
using namespace forkbank;

#include "frontier.hpp"

void audit(Task &p,Solver &s,const Front &f,bool raw,bool cov){
    Solver other(p);
    same(f.adaptive,indexed(other),"indexed");
    if(raw)same(f.adaptive,other.optimize(true).adaptive,"grouped only");
    if(raw){
        same(f.adaptive,brute(p),"uncompressed");
        same(f.fixed,brute(p,true),"fixed");
        same(f.force_adapt,brute(p,false,true),"two conditional");
        same(f.force_fixed,brute(p,true,true),"two fixed");
    }
    if(cov)same(f.adaptive,covered(s),"closed form");
    double least=f.adaptive.v.p-s.base().p;
    for(int i=0;i<=p.L;++i){
        if(f.sw[i]<-EPS)throw runtime_error("fixed > adaptive");
        least=min(least,f.adaptive.v.p-f.start[i].v.p+f.sw[i]);
    }
    if(abs(least-(f.adaptive.v.p-f.fixed.v.p))>EPS)throw runtime_error("gap identity");
    if(f.force_adapt.v.p+EPS<f.force_fixed.v.p)throw runtime_error("forced order");
}

int main(int argc,char**argv){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    cout<<setprecision(13);
    string mode=argc>1?argv[1]:"evaluate";
    if(mode!="tune"&&mode!="evaluate"&&mode!="audit"&&mode!="sensitivity")
        throw runtime_error("use tune, evaluate, sensitivity or audit");
    Task p{};Hidden h;
    p.calibrated=argc>3&&string(argv[3])=="calibrated";
    if(p.calibrated&&argc>4&&string(argv[4])=="quarter")p.rate=1;
    double gate=argc>2?stod(argv[2]):.055;
    vector<double> levels;
    for(int j=0;j<=200;++j)levels.push_back(.005*j);
    vector<Val> tally(levels.size());
    bool full=mode=="evaluate";
    bool audit_all=mode=="audit";
    ofstream hull;
    if(full&&argc>3&&!p.calibrated){
        hull.open(argv[3]);if(!hull)throw runtime_error("frontier file");
        hull<<setprecision(14)<<"case,dr,dp\n";
    }
    vector<pair<string,Plan>> plans;
    int n=0,cov=0;
    while(h.read(cin,p)){
        ++n;
        Solver s(p);
        auto f=s.optimize();
        if(mode=="tune"){
            for(int j=0;j<int(levels.size());++j)tally[j].add(myopic(s,f,levels[j]).v,1.);
            continue;
        }
        auto v0=s.base();
        int covered_case=1,openers=0,distinct=0;
        for(int i=0;i<=p.L;++i){
            covered_case=covered_case&&!flags(p,i,s.x[i],0);
            openers+=f.early[i].open>EPS;
            distinct+=int(s.h[i].groups.size());
        }
        cov+=covered_case;
        if(audit_all){
            audit(p,s,f,true,covered_case);
            continue;
        }
        audit(p,s,f,false,covered_case);
        plans.clear();
        plans.push_back({"free",{v0,{}}});
        plans.push_back({"single",f.single});
        plans.push_back({"fixed",f.fixed});
        plans.push_back({"adaptive",f.adaptive});
        plans.push_back({"always_fixed",f.force_fixed});
        plans.push_back({"always_adapt",f.force_adapt});
        plans.push_back({"gate",myopic(s,f,gate)});
        plans.push_back({"opening",screen(s,f,true)});
        plans.push_back({"neighbor",neighbor(s)});
        plans.push_back({"center",partial(s,f,p.L/2)});
        plans.push_back({"sides",partial(s,f,adjacent_root(s,true,true))});
        if(full){
            plans.push_back({"batch",f.pair});
            plans.push_back({"legacy",myopic(s,f,.055)});
            plans.push_back({"time",myopic(s,f,0,1)});
            plans.push_back({"gain",one_step(s,f)});
            plans.push_back({"ec",partial(s,f,ecroot(s))});
            plans.push_back({"fixedroot",partial(s,f,f.fixed.v.q)});
            plans.push_back({"unweighted",partial(s,f,adjacent_root(s,false,true))});
            plans.push_back({"onegap",partial(s,f,adjacent_root(s,true,false))});
            plans.push_back({"probroot",partial(s,f,pick(f.early,0))});
            if(hull.is_open()){
                auto pts=frontier(s);
                if(abs(pts.back().p-f.adaptive.v.p)>EPS||abs(pts.back().r-f.adaptive.v.r)>EPS)
                    throw runtime_error("hull endpoint");
                for(int j=1;j<int(pts.size());++j)
                    hull<<n-1<<','<<pts[j].r-pts[j-1].r<<','<<pts[j].p-pts[j-1].p<<'\n';
            }
        }
        double maxstream=stream(p);
        if(maxstream+EPS<f.adaptive.v.p)throw runtime_error("invalid free stream");
        if(n==1){
            cout<<"block,id,pitch,step,off,cover,openers,distinct,silent,change,rootgap,rootloss,stream_p,stream_win";
            for(auto &v:plans)for(auto name:{"p","er","et","i","j","r","g","t","win"})cout<<','<<v.first<<'_'<<name;
            cout<<'\n';
        }
        int a=f.adaptive.v.q;
        double gap=a<0?0:f.sw[a];
        double loss=a<0?0:f.fixed.v.p-f.line[a].p;
        if(abs(gap-loss-(f.adaptive.v.p-f.fixed.v.p))>EPS)throw runtime_error("pivot identity");
        int j=-1,changed=0;
        for(int k:f.adaptive.next)if(k>=0){
            changed=changed||(j>=0&&j!=k);
            j=k;
        }
        if(f.adaptive.v.p>f.fixed.v.p+EPS&&!changed)throw runtime_error("missing address switch");
        cout<<p.block<<','<<p.id<<','<<p.pitch<<','<<p.step<<','<<p.due-520<<','<<covered_case
            <<','<<openers<<','<<distinct<<','<<int(a>=0&&f.early[a].open<=EPS)<<','<<changed
            <<','<<gap<<','<<loss<<','<<maxstream<<','<<act(p,h,{},true).success;
        for(auto &pr:plans){
            const auto &plan=pr.second;
            if(plan.v.p>f.adaptive.v.p+EPS)throw runtime_error("control wins in expectation");
            auto z=act(p,h,plan);
            cout<<','<<plan.v.p<<','<<plan.v.r<<','<<plan.v.t<<','<<z.i<<','<<z.j<<','<<z.reads
                <<','<<z.lane<<','<<z.finish<<','<<z.success;
        }
        cout<<'\n';
    }
    if(n==0)throw runtime_error("empty panel");
    if(mode=="tune"){
        cout<<"threshold,runs,p,reads,time\n";
        for(int j=0;j<int(levels.size());++j)
            cout<<levels[j]<<','<<n<<','<<tally[j].p/n<<','<<tally[j].r/n<<','<<tally[j].t/n<<'\n';
    }
    if(audit_all)cout<<n<<','<<cov<<",0\n";
}
