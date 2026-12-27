// A finite-horizon value table for i.i.d. draws from a development grid.
// Pay in whole requests. Once built, the table is fixed for evaluation.
#include <iostream>
#include <iomanip>
#include <vector>
#include <array>
#include <algorithm>
#include <stdexcept>
using namespace std;
int main()try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    int n,h,b;
    if(!(cin>>n>>h>>b)||n<1||h<1||b<1)return 1;
    vector<array<double,5>> v(n);
    for(auto&a:v)for(double&x:a)if(!(cin>>x)||x<0||x>1.000001)throw runtime_error("bad input");
    cout<<setprecision(16);
    for(int k=0;k<4;++k){
        // Compress out dominated previews where no purchase can help.
        vector<double> a,c,d;
        double base=0.;
        int price_limit=k<2?2:3;
        for(auto &x:v){
            base+=x[0];
            double p=x[1]-x[0],q=(k%2?max(x[2],x[4]):x[2])-x[0],r=k<2?-1.:x[3]-x[0];
            if(max({p,q,r})<=1.e-12)continue;
            a.push_back(p);c.push_back(q);d.push_back(r);
        }
        vector<double> u(b+1,0.),w(b+1,0.);
        for(int t=1;t<=h;++t){
            int top=min(b,price_limit*t);
            for(int j=0;j<=top;++j){
                double x=j>0?u[j-1]-u[j]:-2.,y=j>1?u[j-2]-u[j]:-2.,z=j>2?u[j-3]-u[j]:-2.;
                double gain=0;
                if(price_limit==2){
                    for(size_t i=0;i<a.size();++i)gain+=max(0.,max(x+a[i],y+c[i]));
                }else{
                    for(size_t i=0;i<a.size();++i)gain+=max(max(0.,x+a[i]),max(y+c[i],z+d[i]));
                }
                w[j]=u[j]+(base+gain)/n;
                if(j>0&&w[j]<w[j-1]-1.e-9)throw runtime_error("value decreases");
            }
            for(int j=top+1;j<=b;++j)w[j]=w[top];
            for(int j=0;j<=b;++j)cout<<w[j]<<(j<b?' ':'\n');
            u.swap(w);
        }
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
