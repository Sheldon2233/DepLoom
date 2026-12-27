// Two binary answers with speed-dependent, geometrically verified routes.
// C++17. See README.md for input and reproduction.
#include "library.hpp"
// Test both the address and the full Boolean split fixed in advance.
// A branch may stop early. Two different terminal paths are permitted
// for each response on each active branch. Membership restrictions on the
// second symbol have to agree across both first replies.
inline bool compatible(const Setup&p,const Branch&a,const Branch&b){
    if(a.j<0||b.j<0)return true;
    if(a.j!=b.j)return false;
    int j=a.j;
    auto check=[&](const Motion&u,const Motion&v){
        Mask forcedA=(p.all[j]^a.no.valid[j])|(p.all[j]^v.valid[j]);
        return contains(a.yes.valid[j]&u.valid[j],forcedA);
    };
    return check(b.yes,b.no)||check(b.no,b.yes);
}

// Joint fixed questions require optimizing shared answers in overlaps.
// For each first cut, the best second bit is chosen from all attainable
// event intersections. A useful question may support the same path
// even in branches where stopping ties.
Plan2 static_tests(const Setup&p,int i,int j,const vector<Branch>&opts){
    Plan2 best=initial(p);
    auto check=[&](Branch a,Branch b,bool flip){
        Mask qa=p.all[j],qb=qa;
        Mask force=0;
        if(a.j>=0){qa &= a.yes.valid[j];force|=p.all[j]^a.no.valid[j];}
        if(b.j>=0){
            if(flip)swap(b.yes,b.no);
            qb &= b.yes.valid[j];force|=p.all[j]^b.no.valid[j];
        }
        if(!contains(qa&qb,force))return;
        for(Mask t:{qa&qb,force}){
            auto eval=[&](Branch&c){
                if(c.j<0)return;
                double w=double(p.sum(j,t))/p.total[j];
                c.question=t;
                c.mean=val(p,c.yes,2)*w+val(p,c.no,2)*(1-w);
            };
            eval(a);eval(b);
            Mask q=better(b.mean,a.mean)?(p.all[i]^b.support):a.support;
            improve(best,constant_pair(p,i,a,b,q));
        }
    };
    for(size_t x=0;x<opts.size();++x)for(size_t y=x;y<opts.size();++y){
        auto &a=opts[x];auto&b=opts[y];
        if((a.support|b.support)!=p.all[i]||!compatible(p,a,b))continue;
        check(a,b,false);
        if(a.j>=0&&b.j>=0)check(a,b,true);
    }
    return best;
}

// Optimal first cut among monotone thresholds. Compute suffix/prefix
// maxima of eligible continuations. Supports need not be ordered.
Plan2 threshold(const Setup&p,int i,const vector<int>&order,
                const vector<Branch>&opts,bool median){
    auto best=initial(p);
    Mask m=0;
    int imbalance=numeric_limits<int>::max();
    for(size_t h=0;h+1<order.size();++h){
        m|=unit(order[h]);
        int v=abs(2*p.sum(i,m)-p.total[i]);
        if(median&&v>imbalance)continue;
        Branch a{},b{};
        for(auto&z:opts){
            if(contains(z.support,m)&&better(z.mean,a.mean))a=z;
            if(contains(z.support,p.all[i]^m)&&better(z.mean,b.mean))b=z;
        }
        if(a.mean.p<0||b.mean.p<0)throw runtime_error("detour");
        if(median&&v<imbalance){best=initial(p);imbalance=v;}
        improve(best,constant_pair(p,i,a,b,m));
    }
    return best;
}

// Does any raw first reply allow a faster motion at the one-query clock?
bool silent(const Setup&p){
    int time=p.actions[1].back().ms;
    for(auto &a:p.actions[1])if(a.ms<time&&pop(a.need)<=1)return false;
    return true;
}

struct Out {
    Plan2 fixed,planned,repeated,thresholded,median,queued;
    Reference ref;
    bool quiet=false,covered=false;
    int continuations=0;
};

Out solve(const Setup&p,const Task&task){
    Plan2 base=initial(p);
    Out out{base,base,base,base,base,base,reference(p),silent(p)};
    for(int i=0;i<S;++i){
        auto opts=branches(p,i);
        out.continuations+=int(opts.size());
        auto best=binary::pair(p,i,opts);
        improve(out.planned,best);
        improve(out.repeated,repeat(p,i,opts,best));
        auto order=order_by_position(task.cell[i]);
        improve(out.thresholded,threshold(p,i,order,opts,false));
        improve(out.median,threshold(p,i,order,opts,true));
        for(int j=0;j<S;++j)if(i!=j){
            auto choice=branches(p,i,j);
            improve(out.fixed,binary::pair(p,i,choice));
            auto raw=branches(p,i,j,true);
            improve(out.queued,static_tests(p,i,j,raw));
        }
        for(auto &a:opts)for(auto &b:opts)
            if(a.j>=0&&b.j>=0&&a.j!=b.j&&(a.support|b.support)==p.all[i]&&
               min(a.mean.p,b.mean.p)>p.score(p.actions[1].back().ms)/double(2*p.jitter+1)+1e-11)
                out.covered=true;
    }
    double fixed=out.fixed.mean.p, joint=out.planned.mean.p, top=out.ref.adaptive.p;
    auto le=[](double a,double b){if(a>b+1.e-9)throw runtime_error("policy ordering");};
    le(fixed,joint);le(joint,out.repeated.mean.p);le(out.repeated.mean.p,top);
    le(out.queued.mean.p,fixed);le(out.median.mean.p,out.thresholded.mean.p);
    le(out.thresholded.mean.p,joint);le(joint,out.ref.binary_first.p);
    le(joint,out.ref.binary_last.p);le(out.ref.binary_last.p,top);
    le(out.ref.binary_first.p,top);le(fixed,out.ref.fixed.p);le(out.ref.fixed.p,top);
    if(out.quiet&&!out.covered)le(joint,fixed);
    return out;
}

int main(int argc,char **argv)try{
    ios::sync_with_stdio(false);cin.tie(nullptr);
    if(argc!=2)return 1;
    Task p{};p.calibrated=true;p.rate=stoi(argv[1]);
    int n;cin>>n;vector<int> offsets(n);
    for(auto&x:offsets)cin>>x;
    for(auto &q:table)cin>>q[0]>>q[1];
    Hidden h;
    cout<<setprecision(14)<<"block,id,kind,quiet,covered,continuations,actions";
    for(auto key:{"queued","fixed","median","threshold","joint","repeat"})
        for(auto col:{"p","er","i","j","t","y","win","q1","q2"})cout<<','<<key<<'_'<<col;
    for(auto key:{"rawfix","raw","firstbit","lastbit"})cout<<','<<key<<"_p,"<<key<<"_er";
    cout<<'\n';
    int count=0;
    while(h.read(cin,p)){
        ++count;
        double start=-1;
        for(int k=0;k<=3;++k){
            Setup q=generate(p,offsets.at(p.block),k);
            Out v=solve(q,p);
            if(v.planned.mean.p+1.e-9<start)throw runtime_error("smaller family won");
            start=v.planned.mean.p;
            if(v.quiet&&k==0){
                if(abs(v.ref.fixed.p-v.fixed.mean.p)>1e-9||
                   abs(v.ref.adaptive.p-v.ref.binary_last.p)>1e-9||
                   abs(v.ref.binary_first.p-v.planned.mean.p)>1e-9)
                    throw runtime_error("silent center identity");
            }
            cout<<p.block<<','<<p.id<<','<<k<<','<<v.quiet<<','<<v.covered<<','<<v.continuations<<','<<q.actions[2].size();
            for(auto plan:{v.queued,v.fixed,v.median,v.thresholded,v.planned,v.repeated}){
                Play z=act(q,plan,h);
                cout<<','<<plan.mean.p<<','<<plan.mean.r<<','<<z.i<<','<<z.j<<','<<z.ms<<','<<z.y<<','<<z.win<<','<<z.q1<<','<<z.q2;
            }
            for(auto u:{v.ref.fixed,v.ref.adaptive,v.ref.binary_first,v.ref.binary_last})
                cout<<','<<u.p<<','<<u.r;
            cout<<'\n';
        }
    }
    return !count;
}catch(const exception&e){cerr<<e.what()<<'\n';return 2;}
