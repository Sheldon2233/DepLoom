// Matched four-read schedules. The six allocations exhaust all ordered
// triples with four units and cap two per station. No optional stopping.
#define ALLOCATION_CHECK
#include "line.cpp"
int main(){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    int block,width,pitch,step,shift,num;
    cout<<"block,width,offset,schedule,p_fixed,p_adapt,runs,done_fixed,done_adapt,wins,losses\n";
    cout<<setprecision(14);
    while(cin>>block>>width>>pitch>>step>>shift>>num){
        Order line;
        for(auto &bank:line)for(auto &s:bank){
            Hidden unused;
            if(!unused.read(cin,s.p))throw runtime_error("short preview stream");
            s.build();
        }
        vector<Program> pairs;
        for(int i=0;i<=2;++i)for(int j=0;j<=2;++j)if(i+j>=2)
            for(Family f:{FF,FA}){
                pairs.emplace_back(line,f);
                pairs.back().cap=4;
                pairs.back().slots={i,j,4-i-j};
            }
        if(pairs.size()!=12)throw runtime_error("allocation count");
        for(int off=-600;off<=120;off+=120){
            int deadline=3*520+off;
            vector<Tape> tape(num);
            for(auto &h:tape){
                cin>>h.noise;
                for(int n=0;n<JOBS;++n){
                    cin>>h.which[n];
                    if(!cin||h.which[n]<0||h.which[n]>=TYPES)throw runtime_error("bad tape");
                    for(int j=0;j<SLOTS;++j)cin>>h.replies[n].z[j];
                }
                if(!cin)throw runtime_error("short tape");
            }
            for(int k=0;k<int(pairs.size());k+=2){
                auto &f=pairs[k],&a=pairs[k+1];
                Val x=f.solve(0,4,deadline).v,y=a.solve(0,4,deadline).v;
                if(x.p>y.p+EPS||abs(x.r-4)>EPS||abs(y.r-4)>EPS)throw runtime_error("allocation");
                int fx=0,ay=0,w=0,l=0;
                for(auto &h:tape){
                    auto r=f.execute(h,deadline),s=a.execute(h,deadline);
                    if(r.reads!=4||s.reads!=4)throw runtime_error("read mismatch");
                    fx+=r.ok;ay+=s.ok;w+=s.ok>r.ok;l+=s.ok<r.ok;
                }
                cout<<block<<','<<width<<','<<off<<','<<f.slots[0]<<f.slots[1]<<f.slots[2]
                    <<','<<x.p<<','<<y.p<<','<<num<<','<<fx<<','<<ay<<','<<w<<','<<l<<'\n';
            }
        }
    }
}
