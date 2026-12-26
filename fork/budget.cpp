#include "budget.hpp"
int main(int argc,char**argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=2&&argc!=3)return 1;
    Task p{};p.calibrated=true;p.rate=stoi(argv[1]);Hidden h;
    cout<<setprecision(14)<<"block,id,cap,bulk_p,bulk_win,bulk_r";
    for(string m:{"prefix","sub","adaptive","static"})
        for(string tag:{"p","er","r","bits","g","t","win"})cout<<','<<m<<'_'<<tag;
    cout<<'\n';
    Study experiment;int n=0;
    while(h.read(cin,p)){
        if(argc==3)p.fee=stoi(argv[2]);
        experiment.setup(p,h);experiment.run(h);++n;
    }
    return !n;
}
