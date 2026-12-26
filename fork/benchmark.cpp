// End-to-end selection for public, resident local priors, including grouping.
// Read I/O and inference of the unobserved local laws are separate.
#include "shortlist.hpp"
#include "envelope.hpp"
#include <random>
#include <numeric>
using namespace forkbank;
volatile double receipt=0;
Plan solve(const Task&p,int mode){
    if(mode==0)return brute(p);
    Solver s(p);
    if(mode==1)return s.optimize(true).adaptive;
    if(mode==2)return indexed(s);
    if(mode==3)return shortlist(s,true).rule;
    if(mode==5)return shortlist(s).rule;
    if(mode==6)return envelope(s);
    if(mode==4)return covered(s);
    throw runtime_error("bad timing mode");
}
int main(int argc,char**argv){
    ios::sync_with_stdio(false);cin.tie(nullptr);
    Task p{};Hidden h;
    vector<Task> bank;
    int stock=argc>1?stoi(argv[1]):0;
    int lanes=argc>2?stoi(argv[2]):0;
    mt19937 sample(778901);
    int j=0, capacity=lanes?256:768;
    while(h.read(cin,p)){
        if(stock==1){
            bool empty=true;
            for(int a=0;a<=p.L;++a)empty&=flags(p,a,p.cell[a].prior,0)==0;
            if(!empty)continue;
        }
        int dest=j<capacity?j:uniform_int_distribution<int>(0,j)(sample);
        ++j;
        if(dest>=capacity)continue;
        if(dest>=int(bank.size()))bank.emplace_back();
        if(lanes){
            // Synthetic selector scaling. Replicate the observation models,
            // keeping four stroke durations. Not a reachable-workspace test.
            auto q=p;
            q.L=lanes;
            if(lanes>=N||lanes<1)throw runtime_error("bad count");
            for(int a=0;a<=lanes;++a){
                q.cell[a]=p.cell[a%(p.L+1)];
                q.d[a]=p.d[a%p.L];
            }
            bank[dest]=q;
        }else bank[dest]=p;
    }
    if(bank.empty())return 1;
    string name[]={"raw","grouped","index","neighbor","formula","shortlist","envelope"};
    vector<int> modes={0,1,2,3,5,6};
    if(stock==1)modes.push_back(4);
    if(lanes)modes.erase(modes.begin());
    vector<int> order(bank.size());
    iota(order.begin(),order.end(),0);
    mt19937 r(91703);
    cout<<"lanes,covered,round,method,n,median_ns,p95_ns,p99_ns,max_ns\n";
    for(int a:order){
        auto expected=solve(bank[a],1);
        same(expected,solve(bank[a],2),"benchmark");
        same(expected,solve(bank[a],6),"prefix/suffix");
        Solver z(bank[a]);
        same(neighbor(z),solve(bank[a],3),"linear neighbors");
        guarantee(z,z.optimize(),shortlist(z));
        if(!lanes)same(expected,solve(bank[a],0),"benchmark raw");
        if(stock==1)same(expected,solve(bank[a],4),"benchmark formula");
    }
    for(int t=0;t<7;++t){
        shuffle(order.begin(),order.end(),r);
        rotate(modes.begin(),modes.begin()+1,modes.end());
        for(int k:modes){
            vector<long long> ns;
            for(int a:order){
                auto start=chrono::steady_clock::now();
                auto v=solve(bank[a],k);
                auto end=chrono::steady_clock::now();
                receipt+=v.v.p+v.v.q+v.next.size();
                ns.push_back(chrono::duration_cast<chrono::nanoseconds>(end-start).count());
            }
            sort(ns.begin(),ns.end());
            auto q=[&](int p){return ns[(ns.size()*p+99)/100-1];};
            cout<<bank.front().L<<','<<stock<<','<<t<<','<<name[k]<<','<<ns.size()
                <<','<<q(50)<<','<<q(95)<<','<<q(99)<<','<<ns.back()<<'\n';
        }
    }
}
