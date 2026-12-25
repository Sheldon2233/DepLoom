"""Paired, single-step visual replay. See ../README.md. No device commands.
The planner sees timestamps, calibrated visibility, current depth and a side.
Only the requested archived tile is revealed during the one-tile evaluation.
"""
from itertools import product
import csv, math
import numpy as np
from functools import lru_cache
import station as st
from choose_tile import Header,select
from silhouette import choose
import geometry as geo

Y=np.arange(90,151)
TIMES=np.arange(40,81)
T0=60
LAGS=(-80,-40,0)
CAMERAS=list(product([210,270,330,390],[-180,-90,0,90,180],[920,1080]))
APPROACH=(-12,0,12)
RES=(8,)
BINS=np.arange(82,159)
WALKS=np.array([(c+a+b,c+a,c) for c in Y for a in range(-4,5) for b in range(-4,5)])
N=len(WALKS)
PAIR=np.random.default_rng(41217).permutation(N)
IDS=tuple(np.arange(N) if k==0 else PAIR for k in range(2))
TIMESTEP=np.arange(st.DURATION+1)
NAMES=('L','R')
METHODS=('now','recent','coverage','direct','ray','joint','direct60','expected','ray60','exp_window','both','full')
OUT=geo.ROOT/'results/crossing'

def write(path,rows):
    with open(path,'w',encoding='utf-8',newline='') as file:
        w=csv.DictWriter(file,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

PHASE=None

def points(pitch):
    assert 96%pitch==0
    origin=pitch*.5 if PHASE is None else PHASE
    return np.arange(16+origin,208,pitch)+.25

def pos(offset,ms):
    return st.CENTER+np.array([-16,offset,0])*(ms/80)**2

def deadlines():
    xyz=np.array([st.xyz_at(1,t)for t in TIMESTEP])
    dx=np.maximum(st.RAIL-xyz[:,0]-st.BOX[0],0.)
    rad=st.LOAD_R+st.EPS
    inside=dx<=rad
    threshold=xyz[inside,1]+st.BOX[1]+np.sqrt(rad**2-dx[inside]**2)+st.SPEED*TIMESTEP[inside]
    # Both sides use mirrored distances from the center line.
    assert threshold.argmax()==len(threshold)-1
    return np.ceil(np.clip((Y-threshold.max())/st.SPEED,40,81)).astype(np.int16)[:,None]

CUT=deadlines()
TRUTH=CUT[WALKS[:,2]-Y.min(),0]
def indices(bits):
    return np.unique(np.packbits(bits,axis=1),axis=0,return_inverse=True)[1].ravel()

def group_min(key,arr):
    res=np.full(int(key.max())+1,81,dtype=np.int16)
    np.minimum.at(res,key,arr)
    return res[key]

def paircode(a,b):
    return a.astype(np.int64)*(1+int(b.max()))+b

def rank_address(key):
    return (-key.time_ms,len(key.rays),key.tile)

def address(k):
    return k.tile+'@'+str(k.time_ms) if k else 'skip'

def build_headers(visible,side,pitch):
    grid=points(pitch)
    for i,lag in enumerate(LAGS):
        for j,tag in enumerate(('in','out')):
            valid=visible[i] & (np.arange(len(grid))//(len(grid)//2)==j)
            if valid.any():
                yield Header(lag,side+'-'+tag,tuple((0.,float(x))for x in grid[valid]))

def support(h):
    s=np.array(h.rays)[:,1]
    feasible=abs(Y[:,None]-BINS[None,:])<=(-h.time_ms)*st.SPEED
    hits=abs(BINS[:,None]-s[None,:])<=st.BOX[1]
    possible=np.stack([feasible@(~hits),feasible@hits],axis=2)
    codes=indices(hits)
    patterns=np.zeros((len(Y),codes.max()+1),dtype=bool)
    for j,group in enumerate(codes):
        patterns[:,group]|=feasible[:,j]
    # A lookup table for hypothetical histories, not a read of the archive.
    hypothetical=codes[WALKS[:,LAGS.index(h.time_ms)]-BINS[0]]
    return possible,(h,hits[np.unique(codes,return_index=True)[1]].astype(int),patterns),hypothetical

def rim_scores(ys,models):
    scores={}
    for h,(s,_,_)in models.items():
        view=s[ys]
        scores[h]=int(np.any(view.any(axis=0)&~view.all(axis=0),axis=-1).sum())
    return scores

def direct_scores(idx,models):
    # Equal weight on the compatible discrete histories. A decision class
    # encodes the complete profile for the requested side after all reads.
    pred={h:m[2][idx]for h,m in models.items()}
    keys=np.stack(list(pred.values()),axis=1)
    group=np.unique(keys,axis=0,return_inverse=True)[1].ravel()
    profiles=group_min(group,TRUTH[idx]).astype(np.int64)-40
    bins=int(profiles.max())+1
    scores={}
    single_time={}
    expected_window={}
    utility={}
    for h,x in pred.items():
        tab=np.bincount(x*bins+profiles,minlength=(1+x.max())*bins).reshape(-1,bins)
        size=tab.sum(axis=1)
        scores[h]=-int(np.sum(size*(size**2-np.sum(tab**2,axis=1))))
        alt=np.bincount(x*2+(profiles>(T0-40)),minlength=(1+x.max())*2).reshape(-1,2)
        single_time[h]=-int(np.sum(size*(size**2-np.sum(alt**2,axis=1))))
        profile=group_min(x,TRUTH[idx])
        utility[h]=int(np.sum(profile>T0))
        expected_window[h]=int(np.sum(profile))
    return scores,single_time,utility,expected_window

def choose_one(scores):
    return min(scores,key=lambda h:(-scores[h],*rank_address(h)))if scores else None

def plan(ys,models,win=(40,80)):
    # The geometry rules and DIRECT receive a common direction and tile set.
    lower=CUT[ys].min()
    if not models or lower>=win[1]+1 or CUT[ys].max()<=win[0] or lower==CUT[ys].max():
        return dict.fromkeys(METHODS[1:10]),{},{}
    single=tuple((h,z[0])for h,z in models.items())
    ray,ranking=select(ys,CUT,single,win)
    rs={z.header:z.coverage for z in ranking}
    joint,ranking2=choose(ys,CUT,tuple(z[1]for z in models.values()),win,mode='coverage')
    js={z.header:z.coverage for z in ranking2}
    coverage=rim_scores(ys,models)
    last=max(h.time_ms for h in models)
    fresh={h:v for h,v in coverage.items()if h.time_ms==last}
    idx=np.flatnonzero(np.isin(WALKS[:,2],Y[ys]))
    ds,focused,utility,expected_window=direct_scores(idx,models)
    point,_=select(ys,CUT,single,(T0,T0))
    picks={'recent':choose_one(fresh),'coverage':choose_one(coverage),'direct':choose_one(ds),
           'ray':ray.header if ray is not None else None,
           'joint':joint.header if joint is not None else None,
           'direct60':choose_one(focused),'expected':choose_one(utility),'ray60':point.header if point is not None else None,
           'exp_window':choose_one(expected_window)}
    return picks,rs,dict(coverage=coverage,direct=ds,ray=rs,joint=js,direct60=focused,expected=utility)

@lru_cache(None)
def masks():
    """Calibrated visibility only. No carton positions or depths are loaded."""
    result = {}
    with (geo.ROOT/'inputs/carton_visibility.csv').open(encoding='utf8') as stream:
        for phase, camera, approach, side, ms, bits in list(csv.reader(stream))[1:]:
            key = int(phase), int(camera), int(approach), side, int(ms)
            assert key not in result and len(bits) == 24 and set(bits) <= set('01')
            result[key] = [bit == '1' for bit in bits]
    assert len(result) == 8*40*3*2*3
    return result


def exposure(cam, approach, pitch):
    assert pitch == 8 and PHASE in range(8)
    return np.array([[masks()[PHASE,CAMERAS.index(cam),approach,side,lag]
                      for lag in LAGS] for side in NAMES], dtype=bool)


def record_tops(pitch):
    # Top-face intersection for each possible carton centre. Occlusion is
    # handled in exposure(). All sides use distance from the centre line.
    hit = np.abs(BINS[:,None]-points(pitch)[None,:]) <= st.BOX[1]
    return np.stack((hit, hit))


def evaluate_side(visible,side,pitch,readings):
    headers=list(build_headers(visible,side,pitch))
    archive=[h for h in headers if h.time_ms<0]
    models={h:support(h) for h in archive}
    now=indices(readings[Y-82][:,visible[2]]) if visible[2].any() else np.zeros(len(Y),int)
    current=now[WALKS[:,2]-Y[0]]
    before=group_min(current,TRUTH)
    picks={k:np.full(N,-1,dtype='i2')for k in METHODS[1:10]}
    options=[];records=[]
    for code in np.unique(now):
        ys=np.where(now==code)[0]
        selected,rs,all_scores=plan(ys,models)
        mask=current==code
        for k,h in selected.items():
            if h is not None:
                picks[k][mask]=archive.index(h)
        best=selected['ray']
        score=rs.get(best,0)
        options.append((mask,score,rank_address(best) if best else (100,100,'z')))
        for h in archive:
            if rs:
                records.append(dict(side=side,centres=f'{Y[ys[0]]}:{Y[ys[-1]]}',positions=len(ys),
                                    histories=int(mask.sum()),tile=address(h),visible=len(h.rays),
                                    coverage=all_scores['coverage'][h],ray=rs[h],joint=all_scores['joint'][h],
                                    uncut=-all_scores['direct'][h],proposal=address(best),
                                    direct=address(selected['direct']),direct60=address(selected['direct60']),
                                    expected=address(selected['expected'])))
    # Decisions are frozen before we unpack the historical returns.
    post=[]
    joint=current.copy()
    for h in archive:
        row=LAGS.index(h.time_ms)
        pp=np.searchsorted(points(pitch),np.array(h.rays)[:,1])
        raw=readings[WALKS[:,row]-82][:,pp]
        code=indices(raw)
        post.append(group_min(paircode(current,code),TRUTH))
        joint=np.unique(paircode(joint,code),return_inverse=True)[1].ravel()
    outcome=np.array(post+[before])
    after={k:outcome[idx,np.arange(N)] for k,idx in picks.items()}
    after['now']=before
    after['full']=group_min(joint,TRUTH)
    for k,v in after.items():
        assert ((v>=before)&(v<=after['full'])&(v<=TRUTH)).all(),(k,side)
    score=np.zeros(N,int)
    rank=np.full(N,100000,int)
    for ix,sc,(time,num,label)in options:
        score[ix]=sc
        rank[ix]=time*10000+num*10+(1 if label.startswith('R')else 0)
    return dict(after=after,picks=picks,score=score,rank=rank,info=records,tiles=archive,
                view=current,valid=visible)

def pair_sides(batch):
    # Without an action request, select one shared address before being told
    # which step is needed. The two sets of tiles refer to different objects.
    left,right=batch
    wins=(left['score']>right['score'][PAIR])|((left['score']==right['score'][PAIR])&
                                      (left['rank']<=right['rank'][PAIR]))
    wins &= (left['score']>0)
    available=(left['score']>0)|(right['score'][PAIR]>0)
    for k,(o,ix) in enumerate(zip(batch,IDS)):
        use=np.zeros(N,bool)
        use[ix]=available & (wins==(k==0))
        o['after']['both']=np.where(use,o['after']['ray'],o['after']['now'])
        # A common query also costs a read for the side that cannot use it.
        queries=np.zeros(N,bool)
        queries[ix]=available
        o['picks']['both']=np.where(queries,0,-1)
    return int(np.sum((left['score']>0)&(right['score'][PAIR]>0)))

def camera_results(batch,tag):
    results=[];details=[]
    for side,o in zip(NAMES,batch):
        cur=o['after']['now']
        full=o['after']['full']
        for method in METHODS:
            value=o['after'][method]
            hist=lambda x:np.bincount(x-40,minlength=42)[::-1].cumsum()[::-1][1:]
            n=hist(value)
            if method=='full':reads=N*8
            elif method=='now':reads=0
            else:reads=int((o['picks'][method]>=0).sum())
            item=dict(**tag,side=side,method=method,requests=N,reads=reads,valid=int((TRUTH>T0).sum()),
                allowed=int(n[T0-40]),current=int((cur>T0).sum()),complete=int((full>T0).sum()),
                restored=int(n[T0-40]-(cur>T0).sum()),eligible=int(((cur<=T0)&(full>T0)).sum()),
                false_release=int(((value>T0)&(TRUTH<=T0)).sum()),
                missed=int(((value<=T0)&(TRUTH>T0)).sum()),wrong_any_time=int((value>TRUTH).sum()))
            results.append(item)
            details.append(n)
    return results,np.array(details).reshape(2,len(METHODS),-1).sum(axis=0)

def summarize(rows):
    summary=[]
    for pitch in RES:
        for method in METHODS:
            chosen=[x for x in rows if x['pitch']==pitch and x['method']==method]
            if not chosen:continue
            a={k:sum(int(r[k]) for r in chosen)for k in ('requests','reads','valid','allowed','current','complete','restored','eligible','false_release','missed','wrong_any_time')}
            summary.append(dict(pitch=pitch,method=method,**a,
                recovery=round(100*a['restored']/max(a['eligible'],1),5),
                release=round(100*a['allowed']/a['requests'],5)))
    return summary
