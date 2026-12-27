// Cross-check ordered codes against unrestricted four-symbol assignments.
#include "noncrossing.hpp"
#include "audit.hpp"
using namespace nc;
const vector<string> keys={"free21","free3","free11","free22","free12","force21","force12",
                           "fix21","fixforce","fix12","fixforce12"};
int main(int argc,char **argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc<2||argc>4)return 1;
    Task t{};t.calibrated=true;t.rate=stoi(argv[1]);
    int kinds=argc>2?stoi(argv[2]):15;
    int fee=argc>3?stoi(argv[3]):-1;
    int n;cin>>n;vector<int> shifts(n);
    for(auto &s:shifts)cin>>s;
    for(auto &a:table)cin>>a[0]>>a[1];
    Hidden h;
    cout<<setprecision(14)<<"block,id,kind,maxsize,schedules";
    for(auto &key:keys)for(auto col:{"p","er","i","j","t","y","win","bits","first","second"})
        cout<<','<<key<<'_'<<col;
    cout<<'\n';
    int count=0;
    while(h.read(cin,t)){
        if(fee>=0)t.fee=fee;
        ++count;
        for(int k=0;k<=3;++k){
            if(!(kinds&(1<<k)))continue;
            auto p=generate(t,shifts.at(t.block),k);
            vector<Design> best(keys.size(),now(p));
            auto mandatory=[](int j){return j==5||j==6||j==8||j==10;};
            for(size_t j=0;j<keys.size();++j)if(mandatory(j))best[j]=Design{};
            auto update=[&](int which,Design d){
                if(better(d.mean,best[which].mean))best[which]=std::move(d);
            };
            int largest=0,schedules=0;
            for(int i=0;i<S;++i){
                Cache c(i,p,t);
                nc::Solver s(c);largest=max(largest,s.n);
                s.run(0,false);
                update(0,s.answer(4,0,false));
                update(1,s.answer(3,0,false));
                update(2,s.answer(2,0,false));
                s.run(1,false);
                update(3,s.answer(4,1,false));update(4,s.answer(2,1,false));
                s.run(0,true);
                update(5,s.answer(4,0,true));
                s.count=2;
                s.run(1,true);update(6,s.answer(2,1,true));
                for(int j=0;j<S;++j)if(i!=j){
                    for(int must=0;must<=1;++must){
                        s.count=4;
                        s.run(0,must,j);
                        update(7+must,s.answer(4,0,must,j));
                        // Reuse the same support tables with two-bit
                        // terminal messages at a fixed second address.
                        for(auto &row:s.rows){
                            Mask key=p.all[i];
                            for(auto&a:p.actions[2])
                                if(!(a.need&~((1<<i)|(1<<j)))&&cover(a.valid[i],row.support))key&=a.valid[i];
                            auto &ks=c.terminal_keys[j];
                            auto h=find(ks.begin(),ks.end(),key)-ks.begin();
                            row.fixed[j]=c.alternatives[j].at(h).two;
                        }
                        s.count=2;
                        s.run(1,must,j);
                        update(9+must,s.answer(2,1,must,j));
                        for(auto&row:s.rows){
                            Mask key=p.all[i];
                            for(auto&a:p.actions[2])
                                if(!(a.need&~((1<<i)|(1<<j)))&&cover(a.valid[i],row.support))key&=a.valid[i];
                            auto &ks=c.terminal_keys[j];
                            auto h=find(ks.begin(),ks.end(),key)-ks.begin();
                            row.fixed[j]=c.alternatives[j].at(h).bit;
                        }
                    }
                }
                schedules+=s.terms;
            }
            cout<<t.block<<','<<t.id<<','<<k<<','<<largest<<','<<schedules;
            for(size_t z=0;z<keys.size();++z){
                auto &m=best[z];
                int a=z==2||z==4||z==6||z==9||z==10?1:2;
                int b=z==3||z==4||z==6||z==9||z==10?2:1;
                audit(p,m,mandatory(z),a,b);
                auto r=replay(p,m,h,a,b);
                cout<<','<<m.mean.p<<','<<m.mean.r<<','<<r.i<<','<<r.j<<','<<r.ms
                    <<','<<r.y<<','<<r.win<<','<<r.bits<<','<<r.first<<','<<r.second;
            }
            cout<<'\n';
        }
    }
    return !count;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
