// Replay E once per transfer, without looking ahead. Measure all four-command
// preparations (also computing smaller and larger capacities in the same call).
#define TEST_ARBITRARY
#include "menus.cpp"
using namespace forkchoice;
using Timer=std::chrono::steady_clock;
int main()try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    int count,H,B;
    if(!(cin>>count>>H>>B)||H!=126||B!=252)return 1;
    vector<vector<double>> price(H,vector<double>(B+1));
    for(auto&r:price)for(auto&u:r)cin>>u;
    for(auto&v:table)cin>>v[0]>>v[1];
    int env[3][801];
    for(auto &row:env)for(int &v:row)cin>>v;
    cout<<setprecision(15);
    for(int g=0;g<count;g++){
        int id;cin>>id;
        int b=126;
        for(int h=H-1;h>=0;h--){
            int shift,idx;cin>>shift>>idx;
            if(!cin||idx<0||idx>2)throw runtime_error("read");
            for(int x=0;x<801;x++)table[x][1]=env[idx][x];
            Job j{};j.t.calibrated=true;j.t.rate=1<<idx;
            if(!j.truth.read(cin,j.t))throw runtime_error("task");
            Policy chosen;
            array<bytes::Decision,6> par{};
            double us[3];
            for(int k=0;k<3;k++){
                auto start=Timer::now();
                j.p=ordered(generate(j.t,shift,1),j.t);
                Menu m(j.p);
                par=bytes::menu(j.p);
                auto s=std::make_unique<Search>(m);
                arbitrary::Free model(*s);
                auto all=model.solve(price[h],b);
                chosen=all[2];
                us[k]=std::chrono::duration<double,std::micro>(Timer::now()-start).count();
                if(chosen.score+1.e-9<all[7].score)throw runtime_error("local");
            }
            for(int l=0;l<S;++l){
                auto v=order_by_position(j.t.cell[l]);
                j.truth.z[l]=int(find(v.begin(),v.end(),j.truth.z[l])-v.begin());
                if(j.truth.z[l]>=int(v.size()))throw runtime_error("hidden rank");
            }
            auto a=j.act(chosen,par);
            int i=chosen.pivot,rank=i<0?-1:j.truth.z[i];
            int mask=i<0?par[chosen.parallel].mask:chosen.m[rank];
            int words[4]={-1,-1,-1,-1},length=0;
            if(i>=0)for(int x=0;x<chosen.size;x++){
                int w=chosen.m[x]^(1<<i);
                if(find(words,words+length,w)==words+length){
                    if(length==4)throw runtime_error("code");
                    words[length++]=w;
                }
            }
            cout<<id<<' '<<h<<' '<<b<<' '<<a.win<<' '<<a.reads<<' '<<a.first
                <<' '<<a.need<<' '<<a.more<<' '<<a.many<<' '<<a.y<<' '<<a.delay
                <<' '<<i<<' '<<rank<<' '<<mask;
            for(int v:words)cout<<' '<<v;
            for(double v:us)cout<<' '<<v;
            cout<<'\n';
            b-=a.reads;
            if(b<0)throw runtime_error("budget");
        }
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
