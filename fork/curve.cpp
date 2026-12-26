// Check the success-conditioned bound per preview, in both access modes.
// Verify the intermediate, root-specific inequalities for every possible root.
#include "bank.hpp"
using namespace forkbank;
int main(int argc,char**argv){
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if(argc!=2)return 1;
    int rate=stoi(argv[1]);
    Task p{}; Hidden z;
    if(rate){p.calibrated=true;p.rate=rate;}
    cout<<setprecision(17);
    while(z.read(cin,p)){
        Solver s(p); auto v=s.optimize();
        int g0=winner(p,s.x,2);
        double b=stop(p,2,g0).p;
        cout<<b;
        double single[N];
        for(int i=0;i<=p.L;++i)single[i]=s.last(i,g0).value.p;
        for(int forced=0;forced<=1;++forced){
            double a=forced?v.force_adapt.v.p:v.adaptive.v.p;
            double f=forced?v.force_fixed.v.p:v.fixed.v.p;
            double hi=forced?b:s.base().p;
            auto verify=[&](double lhs,double rhs){
                if(lhs>rhs+2e-9)throw runtime_error("invalid inequality");
            };
            verify(b,f);verify(f,a);verify(a,1);
            verify((a-f)*(1-b),2*(f-b)*(1-f));
            for(int i=0;i<=p.L;++i){
                double m=b,h=0,w=0,ai=0;
                for(int j=0;j<=p.L;++j)if(abs(i-j)>1)m=max(m,single[j]);
                verify(m,f);
                for(auto &r:s.h[i].groups){
                    s.x[i]=r.x;
                    double weight=double(r.w)/s.h[i].total;
                    int g=winner(p,s.x,2);
                    double u=forced?stop(p,2,g).p:stop(p,1,winner(p,s.x,1)).p;
                    double near=u, any=u;
                    for(int j=0;j<=p.L;++j)if(i!=j){
                        double t=s.last(j,g).value.p;
                        if(abs(i-j)==1)near=max(near,t);
                        else verify((t-u)*(1-b),(1-u)*(single[j]-b));
                        any=max(any,t);
                    }
                    h+=weight*u; w+=weight*near; ai+=weight*any;
                }
                s.x[i]=p.cell[i].prior;
                verify(h,f);verify(w+h,2*f);
                if(!forced){
                    verify(ai,v.start[i].v.p);
                    verify(v.start[i].v.p,ai);
                }
                verify((ai-w)*(1-b),(1-w)*(m-b));
                double bound=b>=1?1:w+(1-w)*(m-b)/(1-b);
                hi=max(hi,bound);
            }
            verify(a,hi);
            cout<<" "<<f<<" "<<a<<" "<<hi;
        }
        cout<<"\n";
    }
}
