// Bellman values on a public training law (mode 0) or on known future
// previews within each test batch (mode 1). Only expected rewards and
// the probabilities of an extra read appear in this file.
#include <iostream>
#include <iomanip>
#include <vector>
#include <array>
#include <cmath>
#include <algorithm>
#include <stdexcept>
using namespace std;
struct Serial {double p,extra;};
struct Preview {array<double,6> v; int offset=0,n=0;};
int main()try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    int mode,n,H,B;
    if(!(cin>>mode>>n>>H>>B)||n<1||H<=0||B<5||(mode!=0&&mode!=1))return 1;
    vector<Preview> cases;
    vector<Serial> a;
    double base=0.;
    for(int i=0;i<n;++i){
        Preview q;
        for(double &v:q.v)if(!(cin>>v)||v<0||v>1+1.e-9)throw runtime_error("reward");
        q.offset=int(a.size());
        if(!(cin>>q.n)||q.n<0)throw runtime_error("count");
        double hi=*max_element(q.v.begin(),q.v.end());
        for(int j=0;j<q.n;j++){
            Serial s;
            if(!(cin>>s.p>>s.extra)||s.extra<0||s.extra>1||s.p<0||s.p>1+1.e-9)
                throw runtime_error("serial alternative");
            a.push_back(s);hi=max(hi,s.p);
        }
        if(mode==1||hi>q.v[0]+1.e-13)cases.push_back(q);
        else base+=q.v[0];
    }
    auto best=[&](const Preview&q,int end,const array<double,6>&f){
        double z=q.v[0]+f[0];
        for(int k=1;k<=end;k++)z=max(z,q.v[k]+f[k]);
        if(end>=2){
            double delta=f[2]-f[1];
            for(int j=q.offset;j<q.offset+q.n;j++)z=max(z,a[j].p+f[1]+delta*a[j].extra);
        }
        return z;
    };
    cout<<setprecision(16);
    int batches=mode?n/H:1;
    if(mode&&n%H)throw runtime_error("batch size");
    for(int m=0;m<batches;++m){
        vector<double> last(B+1),current(B+1);
        for(int h=1;h<=H;++h){
            int limit=min(5*h,B);
            for(int b=0;b<=limit;b++){
                int maxk=min(b,5);
                array<double,6> f{};
                for(int k=0;k<=maxk;k++)f[k]=last[b-k]-last[b];
                double gain=base;
                if(!mode){
                    for(auto &q:cases)gain+=best(q,maxk,f);
                    gain/=n;
                }else gain=best(cases[m*H+H-h],maxk,f);
                current[b]=last[b]+gain;
                if(b&&current[b]<current[b-1]-1.e-9)throw runtime_error("value decreases");
            }
            for(int j=limit+1;j<=B;++j)current[j]=current[limit];
            for(int j=0;j<=B;++j)cout<<current[j]<<(j==B?'\n':' ');
            last.swap(current);
        }
    }
    return 0;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
