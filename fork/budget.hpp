#pragma once
// All caps on a five-address bank. A fixed prefix can stop, a subsequence
// can also skip any remaining prefix for free, adaptive can revisit any
// unpurchased address. Each may choose its own first action for each preview.
#include "controls.hpp"
#include <numeric>
using namespace forkbank;
constexpr int D=5,MAXGROUP=17;
struct Branch {Span span;unsigned word;double mass;};
struct Entry {
    Val flex,ordered,sub;
};
struct Row {
    Entry cap[D+1];
};
struct Node {
    int j=-1,tail=0,m=0,seen=0;
    int skip[D]{},pow[D]{},last[D]{};
    vector<Row> memo;
    vector<int> marked;
};
struct Study {
    vector<Node> nodes;
    int lex;
    vector<int> permutations;
    const Task *p=nullptr;
    int passid=0;
    Branch raw[D][MAXGROUP];
    int latent[D]{},idx[D]{},len[D]{};
    State x{};
    vector<Row> adaptive;
    vector<int> cached;
    int stride[D]{};
    int add(int tail,int j,int avail){
        Node a;
        a.j=j;a.tail=tail;a.m=nodes[tail].m+1;
        for(int i=0;i<D;++i)if((avail>>i)&1)a.skip[a.seen++]=i;
        int r=int(nodes.size());
        nodes.push_back(a);
        for(int i=0;i<D;++i)if((avail>>i)&1)add(r,i,avail^(1<<i));
        return r;
    }
    Study(){
        nodes.emplace_back();
        for(int i=0;i<D;++i)add(0,i,31^(1<<i));
        for(int a=1;a<int(nodes.size());++a)if(nodes[a].m==5){
            permutations.push_back(a);
            int r=a;bool ascending=true;
            for(int t=0;t<D;++t){if(nodes[r].j!=t)ascending=false;r=nodes[r].tail;}
            if(ascending)lex=a;
        }
        sort(permutations.begin(),permutations.end(),[&](int x,int y){
            while(x&&y&&nodes[x].j==nodes[y].j){x=nodes[x].tail;y=nodes[y].tail;}
            return nodes[x].j<nodes[y].j;
        });
    }
    template<class V> void alloc(V&rows,vector<int>&m,int n){
        if(int(m.size())<n){m.resize(n);rows.resize(n);}
    }
    void setup(const Task&q,const Hidden&h){
        if(q.L!=4)throw runtime_error("five addresses only");
        p=&q;x=initial(q);++passid;
        int size=1;
        for(int j=0;j<D;++j){
            idx[j]=0;len[j]=1;stride[j]=size;
            const Local&c=q.cell[j];
            for(int k=0;k<int(c.law.size());++k){
                const Atom&r=c.law[k];
                unsigned word=0;
                for(int a=1;a<=D;++a)word=(word<<2)|flags(q,j,r.x,a);
                int z=1;
                while(z<len[j]&&raw[j][z].word!=word)++z;
                if(z==len[j]){
                    if(z>=MAXGROUP)throw runtime_error("outcome overflow");
                    ++len[j];
                    raw[j][z]={r.x,word,0};
                }
                raw[j][z].mass+=double(r.w)/c.count;
                if(h.z[j]==k)latent[j]=z;
            }
            size*=len[j];
        }
        alloc(adaptive,cached,size);
        for(auto &a:nodes)if(a.m){
            int prod=1;
            for(int t=0;t<a.seen;++t){
                int j=a.skip[t];a.pow[t]=prod;prod*=len[j];
            }
            alloc(a.memo,a.marked,prod);
        }
    }
    int key(const Node&u){
        int k=0;
        for(int t=0;t<u.seen;++t)k+=u.pow[t]*idx[u.skip[t]];
        return k;
    }
    void set(int j,int r){
        idx[j]=r;x[j]=r?raw[j][r].span:p->cell[j].prior;
    }
    // Return all remaining caps at once. Only positive probability states
    // are constructed. Each observed address has its actual paid clock.
    Row &flex(int code,int used){
        auto &out=adaptive[code];
        if(cached[code]==passid)return out;
        cached[code]=passid;
        Val b=stop(*p,used,winner(*p,x,used));
        for(int k=0;k<=D-used;++k)out.cap[k].flex=b;
        if(b.p>=1-EPS)return out;
        for(int j=0;j<D;++j)if(!idx[j]){
            Val cur[D+1]{};
            for(int r=1;r<len[j];++r){
                set(j,r);
                auto &u=flex(code+r*stride[j],used+1);
                for(int k=1;k<=D-used;++k)cur[k].add(u.cap[k-1].flex,raw[j][r].mass);
            }
            set(j,0);
            for(int k=1;k<=D-used;++k){
                cur[k].q=j;
                auto &o=out.cap[k].flex;
                if(better(cur[k],o))o=cur[k];
            }
        }
        return out;
    }
    Row& eval(int id,int code,int used){
        Node &u=nodes[id];
        int z=key(u);
        auto &out=u.memo[z];
        if(u.marked[z]==passid)return out;
        u.marked[z]=passid;
        Val b=flex(code,used).cap[0].flex;
        for(int k=0;k<=u.m;++k)out.cap[k].ordered=out.cap[k].sub=b;
        if(b.p>=1-EPS)return out;
        if(u.tail){
            auto &skip=eval(u.tail,code,used);
            for(int k=1;k<=u.m;++k)out.cap[k].sub=skip.cap[min(k,u.m-1)].sub;
        }
        int j=u.j;
        Entry buys[D+1]{};
        for(int r=1;r<len[j];++r){
            set(j,r);
            int cc=code+r*stride[j];
            auto w=raw[j][r].mass;
            if(u.tail){
                auto &v=eval(u.tail,cc,used+1);
                for(int k=1;k<=u.m;++k){
                    buys[k].ordered.add(v.cap[k-1].ordered,w);
                    buys[k].sub.add(v.cap[k-1].sub,w);
                }
            }else{
                auto v=flex(cc,used+1).cap[0].flex;
                buys[1].ordered.add(v,w);buys[1].sub.add(v,w);
            }
        }
        set(j,0);
        for(int k=1;k<=u.m;++k){
            auto &v=buys[k];auto &o=out.cap[k];
            v.ordered.q=v.sub.q=j;
            if(better(v.ordered,o.ordered))o.ordered=v.ordered;
            if(better(v.sub,o.sub))o.sub=v.sub;
        }
        return out;
    }
    void run(const Hidden&h){
        auto &a=flex(0,0);
        Val f[D+1],s[D+1],naive[D+1];
        int fi[D+1]{},si[D+1]{};
        for(int k=1;k<=D;++k)f[k]=s[k]=naive[k]=a.cap[0].flex;
        if(a.cap[0].flex.p<1-EPS){
            for(int id:permutations){
                auto&v=eval(id,0,0);
                for(int k=1;k<=D;++k){
                    auto &u=v.cap[k];
                    if(better(u.ordered,f[k])){f[k]=u.ordered;fi[k]=id;}
                    if(better(u.sub,s[k])){s[k]=u.sub;si[k]=id;}
                    if(lex==id)naive[k]=u.sub;
                }
            }
        }
        Task m=*p;m.base+=p->fee;m.fee=0;
        double scan=stream(m),stop0=a.cap[0].flex.p;
        bool take=scan>stop0+EPS;
        double bulk_p=max(scan,stop0);
        int bulk_win=take?act(m,h,{},true).success:act(*p,h,{a.cap[0].flex,{}}).success;
        int bulk_r=take?5:0;
        for(int k=1;k<=D;++k){
            Val t=a.cap[k].flex;
            if(f[k].p>s[k].p+EPS||s[k].p>t.p+EPS||naive[k].p>s[k].p+EPS||
                (k==2&&abs(s[k].p-t.p)>EPS)||
                (k>1&&(s[k].p+EPS<s[k-1].p||f[k].p+EPS<f[k-1].p||t.p+EPS<a.cap[k-1].flex.p)))
                throw runtime_error("access relation");
            if(k==2){
                Solver z(*p);
                auto pair=z.optimize();
                same({f[k],{}},{pair.fixed.v,{}},"fixed two",false);
                same({t,{}},{pair.adaptive.v,{}},"flex two",false);
            }
            cout<<p->block<<','<<p->id<<','<<k<<','<<bulk_p<<','<<bulk_win<<','<<bulk_r;
            for(int mode=0;mode<4;++mode){
                Val value=mode==0?f[k]:mode==1?s[k]:mode==2?t:naive[k];
                int id=mode==0?fi[k]:mode==1?si[k]:lex;
                int code=0,r=0,bits=0;
                while(r<k){
                    int j=-1;
                    if(mode==2)j=flex(code,r).cap[k-r].flex.q;
                    else if(id){
                        auto z=eval(id,code,r).cap[min(k-r,nodes[id].m)];
                        j=mode==0?z.ordered.q:z.sub.q;
                    }
                    if(j<0)break;
                    if(idx[j])throw runtime_error("duplicate purchase");
                    if(mode!=2){
                        while(id&&nodes[id].j!=j){
                            if(!mode)throw runtime_error("illegal skip");
                            id=nodes[id].tail;
                        }
                        if(!id)throw runtime_error("bad subsequence");
                        id=nodes[id].tail;
                    }
                    set(j,latent[j]);code+=latent[j]*stride[j];++r;
                    bits|=1<<j;
                }
                int g=winner(*p,x,r);
                int t=p->fastest(r,g);
                cout<<','<<value.p<<','<<value.r<<','<<r<<','<<bits<<','<<g<<','<<t<<','<<(t+h.noise<=p->due);
                for(int i=0;i<D;++i)set(i,0);
            }
            cout<<'\n';
        }
    }
};
