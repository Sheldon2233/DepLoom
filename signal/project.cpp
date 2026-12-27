// Evaluate a frozen online policy on known sequences. The recursion
// marginalizes every stopping decision. Later previews affect the values
// of the chosen action, never the action itself.
#include <array>
#include <algorithm>
#include <vector>
#include <iostream>
#include <iomanip>
#include <cmath>
#include <stdexcept>
using namespace std;
struct Point {double value,extra,held;};
struct State {double value=0,held=0,reads=0,serial=0,stops=0;};
int main()try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    int n,H,B;
    if(!(cin>>n>>H>>B)||n<=0||H<=0||B<5)return 1;
    vector<vector<double>> u(H,vector<double>(B+1));
    for(auto&x:u)for(auto&y:x)if(!(cin>>y))throw runtime_error("price");
    cout<<setprecision(16);
    for(int i=0;i<n;++i){
        vector<State> last(B+1),now(B+1);
        for(int h=0;h<H;++h){
            array<double,6> x;
            for(double &q:x)if(!(cin>>q))throw runtime_error("preview");
            int m;
            if(!(cin>>m)||m<0)throw runtime_error("serial size");
            vector<Point> z(m);
            for(auto&a:z)if(!(cin>>a.value>>a.extra>>a.held))throw runtime_error("tree");
            for(int b=0;b<=B;b++){
                int chosen=0;
                for(int k=1;k<=min(b,5);++k)
                    if(x[k]+u[h][b-k]-k*1.e-12>x[chosen]+u[h][b-chosen]-chosen*1.e-12)
                        chosen=k;
                int j=-1;
                if(b>=2){
                    double maxv=-1.e30;
                    for(int a=0;a<m;++a){
                        double t=z[a].value+u[h][b-1]+z[a].extra*(u[h][b-2]-u[h][b-1]);
                        if(t>maxv){maxv=t;j=a;}
                    }
                    if(maxv<=x[chosen]+u[h][b-chosen]+1.e-11)j=-1;
                }
                if(j<0){
                    now[b]=last[b-chosen];
                    now[b].value+=x[chosen];now[b].held+=x[chosen];now[b].reads+=chosen;
                }else{
                    auto &a=last[b-1];auto &c=last[b-2];double p=z[j].extra;
                    auto mix=[&](double s,double t){return s+p*(t-s);};
                    now[b]={z[j].value+mix(a.value,c.value),z[j].held+mix(a.held,c.held),
                            1+p+mix(a.reads,c.reads),1+mix(a.serial,c.serial),
                            1-p+mix(a.stops,c.stops)};
                }
                if(now[b].reads>b+1.e-8||now[b].held>h+1+1.e-8)
                    throw runtime_error("conditional mean");
            }
            last.swap(now);
        }
        for(auto&t:last)
            cout<<t.value<<' '<<t.held<<' '<<t.reads<<' '<<t.serial<<' '<<t.stops<<'\n';
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
