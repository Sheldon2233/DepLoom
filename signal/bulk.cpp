// Full-bank query on the same public previews. Each fee changes the
// release time, geometric supports, and the read versus skip comparison.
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
    vector<array<double,2>>value(n*4*fees.size());
    Hidden h;
    int count=0;
    while(h.read(cin,t)){
        ++count;
        for(int k=0;k<=3;++k){
            for(size_t l=0;l<fees.size();++l){
                t.fee=fees[l];
                auto p=generate(t,offsets.at(t.block),k);
                auto u=now(p).mean;
                auto v=bank(p);
                if(better(v,u))u=v;
                auto &a=value[(t.block*4+k)*fees.size()+l];
                a[0]+=u.p;a[1]+=u.r;
            }
        }
    }
    if(count!=21*n)throw runtime_error("fixture length");
    cout<<setprecision(15)<<"block,kind,fee,sum_p,reads\n";
    for(int b=0;b<n;++b)for(int k=0;k<=3;++k)for(size_t l=0;l<fees.size();++l){
        auto &x=value[(b*4+k)*fees.size()+l];
        cout<<b<<','<<k<<','<<fees[l]<<','<<x[0]<<','<<x[1]<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
