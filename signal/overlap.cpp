// Matched three-bit fixed readers can overlap their reads. A routing
// decision must wait for its input. Reoptimize every pair at the new clock.
#define TEST_SEPARATE
#include "independent.cpp"
using namespace separate;

int main(int argc,char **argv)try{
    if(argc!=3)return 1;
    Task t{};t.rate=stoi(argv[1]);t.calibrated=true;
    int kinds=stoi(argv[2]);
    int n;cin>>n;vector<int> shifts(n);
    for(auto&x:shifts)cin>>x;
    for(auto&v:table)cin>>v[0]>>v[1];
    Hidden h;
    cout<<setprecision(15)<<"block,id,kind";
    for(string name:{"half","concurrent"})for(auto z:{"p","win","i","j","y","ms"})cout<<','<<name<<'_'<<z;
    cout<<'\n';
    while(h.read(cin,t))for(int k=0;k<4;++k)if(kinds>>k&1){
        cout<<t.block<<','<<t.id<<','<<k;
        if(t.base!=40||t.fee!=12)throw runtime_error("unexpected nominal clock");
        double previous=0;
        for(int release:{58,52}){
            Task setting=t;
            // Only the compulsory terminal slice matters. Rescale its two
            // artificial clock steps so the release occurs at 58 or 52 ms.
            setting.fee=(release-setting.base)/2;
            auto p=generate(setting,shifts.at(t.block),k);
            Design fixed;
            for(int i=0;i<S;++i){
                Cache c(i,p,setting);
                Root root(c,setting);
                for(int j=0;j<S;++j)if(i!=j)root.branch(fixed,j);
            }
            inspect(p,fixed,2);
            auto v=replay(p,fixed,h,2,1);
            auto w=replay(p,flip(p,fixed),h,1,2);
            if(v.y!=w.y||v.win!=w.win||v.ms!=w.ms||v.ms!=release+table[400+v.y][0]||
               fixed.mean.p<previous-1e-9)throw runtime_error("fixed pair or time");
            cout<<','<<fixed.mean.p<<','<<v.win<<','<<v.i<<','<<v.j<<','<<v.y<<','<<v.ms;
            previous=fixed.mean.p;
        }
        cout<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
