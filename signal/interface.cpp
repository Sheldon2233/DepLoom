// Exact value and realized dispatch when a complete history is accessible.
// No local record is looked up until the buy/skip comparison is complete.
#define DEPLOOM_TEST_ORACLE
#include "extensions.cpp"
int main(int argc,char**argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc<3)return 1;
    Task t{};t.calibrated=true;t.rate=stoi(argv[1]);
    int n;cin>>n;vector<int> offsets(n);
    for(auto&x:offsets)cin>>x;
    for(auto&a:table)cin>>a[0]>>a[1];
    vector<int>fees;
    for(int k=2;k<argc;++k)fees.push_back(stoi(argv[k]));
    Hidden h;
    int count=0;
    cout<<setprecision(15)<<"block,id,kind,fee,bulk_p,buy,win,ms,y\n";
    while(h.read(cin,t)){
        ++count;
        for(int k=0;k<=3;++k){
            for(int fee:fees){
                t.fee=fee;
                auto p=generate(t,offsets.at(t.block),k);
                auto u=now(p).mean;
                auto v=bank(p);
                bool buy=better(v,u);
                if(buy)u=v;
                for(auto&a:p.actions[int(buy)]){
                    bool admissible=true;
                    for(int i=0;i<S;++i){
                        if(buy){
                            if(!fits(a.valid[i],h.z[i]))admissible=false;
                        }else if(a.valid[i]!=p.all[i])admissible=false;
                    }
                    if(admissible){
                        cout<<t.block<<','<<t.id<<','<<k<<','<<fee<<','<<u.p<<','<<buy<<','
                            <<(a.ms+h.noise<=p.due)<<','<<a.ms<<','<<a.y<<'\n';
                        break;
                    }
                }
            }
        }
    }
    return count!=21*n;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
