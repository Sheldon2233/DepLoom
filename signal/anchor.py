"""Five charged bits for an ordered primary window and one extra choice.

The recovery branch is used only if the pivot rejects every primary
position. Candidate fitting uses early clips. Playback uses only the
selected pivot and at most one other tile. Every policy sends two replies.
"""
from pathlib import Path
from itertools import product
import argparse
import numpy as np
from tracks import read, LEVELS, RADII, counts, score, select, execute
from recorded import observations
from aggregate import weights,save

COLUMNS=('available','fixed','four','nested','redirect','choose','middle','oracle',
         'choose_w','choose_l','miss','turn','offered','changed','side_gain',
         'more_gain','regret','more_regret','four_w','four_l','redirect_w','redirect_l')
CONTRASTS=(('choose','fixed'),('choose','four'),('choose','nested'),('choose','redirect'),
           ('redirect','fixed'),('redirect','nested'),('redirect','four'),('redirect','middle'),
           ('four','fixed'),('nested','fixed'),('choose','oracle'))


def fit(early,sample,rad):
    # first-pass primary = previous fixed three-position model
    options={}
    best=strong=None
    for j,(lo,hi) in enumerate(sample):
        x=max(int(lo),-rad);y=min(int(hi),rad)
        n=y-x+1
        if n<=0:continue
        h=early[:,j,0]-x
        l=early[:,j,1]-x
        t=counts(h,l,0,n-1)*(n+1)**2+4*np.triu(np.ones((n,n),dtype=np.int64))
        options[j]=(t,n,x)
        for k in [3,4]:
            points=select(t,k)
            v=score(t,points)/(n+1)**2
            item=(v,j,tuple(p+x for p in points))
            if k==3 and (best is None or best[0]<v-1.e-10):best=item
            if k==4 and (strong is None or strong[0]<v-1.e-10):strong=item
    if best is None:return None
    b,j,points=best
    t,n,x=options[j]
    # Strong nested baseline. A fourth point can be placed anywhere.
    nested_gain=0.
    nested=points
    for extra in range(x,x+n):
        a=tuple(sorted(set(points)|{extra}))
        v=score(t,tuple(h-x for h in a))/(n+1)**2-b
        if v>nested_gain+1.e-10:nested,nested_gain=a,v
    assert strong[0]>=nested_gain+b-1.e-10
    # Move the extra test to the left or right only after a local null.
    alt=None
    for k in (j-1,j+1):
        if k not in options:continue
        _,m,y=options[k]
        if k<j:
            fails=early[:,j,0]>max(points)
            prior=(n-(max(points)-x))/(n+1)
        else:
            fails=early[:,j,1]<min(points)
            prior=(1+min(points)-x)/(n+1)
        events=early[fails,k]
        cuts=np.arange(m)
        values=((events[:,0,None]<=cuts+y)&(events[:,1,None]>=cuts+y)).sum(0)
        weighted=values+4*prior*(cuts+1)*(m-cuts)/(m+1)**2
        i=max(range(m),key=lambda a:(weighted[a],-abs(2*a-m+1),a))
        if alt is None or weighted[i]>alt[0]+1.e-10:
            alt=(weighted[i],k,i+y,y+(m-1)//2)
    take=alt is not None and alt[0]>nested_gain+1.e-10
    return (j,points),strong[1:],nested,alt,take


def primary_trial(main,opposite,positions,right):
    # For a right pivot use its upper bound. Otherwise use its lower bound.
    assert 1<=len(positions)<=3
    indices=range(len(positions))
    if right:
        i=max((k for k in indices if positions[k]<=main),default=-1)
        j=min((k for k in indices if opposite<=positions[k]),default=len(positions))
        return int(i>=j),i<0
    i=min((k for k in indices if positions[k]>=main),default=len(positions))
    j=max((k for k in indices if positions[k]<=opposite),default=-1)
    return int(i<=j),i==len(positions)


def confirm(test,anchor,alt):
    """Logical transcript, with a deterministic fallback on every null.

    A productive first word (00,01 or 10) selects the primary neighbor.
    On a pivot null use 110 or 111, one control bit and one final bit.
    The value of the opposite primary patch is irrelevant on the null.
    """
    j,positions=anchor
    x,y=test[j]
    if alt is None:return execute(x,y,positions),False,False
    _,k,v,_=alt
    right=k>j
    if right:
        if y>=min(positions):return primary_trial(y,x,positions,True)[0],False,False
        pivot_pass=test[k,0]<=v
        return int(pivot_pass and v<=test[k,1]),True,bool(pivot_pass)
    if x<=max(positions):return primary_trial(x,y,positions,False)[0],False,False
    pivot_pass=v<=test[k,1]
    return int(pivot_pass and test[k,0]<=v),True,bool(pivot_pass)


def four_pass(x,y,positions):
    # The first three positions share command 0 (two bits back).
    # The fourth gets command 1 (one bit back), as does the null.
    for i,z in enumerate(positions):
        if x>z:continue
        if i==3:return int(y>=z)
        return int(i<=max((h for h,t in enumerate(positions[:3]) if y>=t),default=-1))
    return 0


def play(plans,test,rad):
    available=int(any(max(-rad,x)<=min(rad,y) for x,y in test))
    if plans is None:
        assert not available
        return np.zeros(len(COLUMNS),int)
    anchor,strong,nested,alt,take=plans
    j,points=anchor
    fixed=execute(*test[j],points)
    four=four_pass(*test[strong[0]],strong[1])
    more=four_pass(*test[j],nested)
    assert four==execute(*test[strong[0]],strong[1])
    assert more==execute(*test[j],nested)
    extra,blocked,passing=confirm(test,anchor,alt)
    chosen=extra if take else more
    mid=confirm(test,anchor,(*alt[:2],alt[3],alt[3]) if alt else None)[0]
    raw=int(max(-rad,test[j,0])<=min(rad,test[j,1]))
    assert min(extra,more,mid,chosen)>=fixed and max(extra,more,mid,chosen,raw,four)<=available
    assert not (extra>fixed and not passing)
    return np.array([available,fixed,four,more,extra,chosen,mid,raw,chosen>four,chosen<four,
        blocked,passing,alt is not None,take,extra>fixed,more>fixed,extra>chosen,more>chosen,
        four>fixed,four<fixed,extra>four,extra<four],dtype=np.int64)


def run(archive,dest,repeat=False):
    if not __debug__:raise ValueError('assertions required')
    dest.mkdir(exist_ok=True,parents=True)
    meta,all_pairs=read(archive,repeat)
    frames=list(observations(archive,repeat))
    assert np.array_equal(np.array([x[:4] for x,_,_ in frames]).reshape(576,10,4)[:,0],meta)
    sparse=np.array([v for _,_,v in frames],dtype=np.int32).reshape(576,10,10)
    scene,light,split,_=meta.T
    everything=[]
    for protocol,omit in (('temporal',(0,)),('object',(1,2,3))):
        z=np.zeros((len(RADII),24,4,len(COLUMNS)),dtype=np.int64)
        for obj in omit:
            train=np.flatnonzero((split==1)&(scene!=obj))
            test=np.flatnonzero((split>1)&((scene==obj)|(obj==0)))
            for row in range(10):
                by_seen={}
                for t in test:
                    g=8*(scene[t]-1)+light[t]-1
                    dist=np.abs(sparse[train,row]-sparse[t,row]).sum(axis=1)
                    near=train[np.argsort(dist,kind='stable')[:16]]
                    for d,rad in product(range(4),RADII):
                        preview=all_pairs[t,row,d,:,1]
                        key=(d,rad,tuple(near),preview.tobytes())
                        if key not in by_seen:
                            by_seen[key]=fit(all_pairs[near,row,d,:,0],preview,rad)
                        outcome=play(by_seen[key],all_pairs[t,row,d,:,0],rad)
                        z[RADII.index(rad),g,d]+=outcome
                print(protocol,obj,row,flush=True)
        everything.append((protocol,z))
    entries=[];summary=[]
    samples=weights(tuple(np.repeat([1,2,3],8))).astype(float)
    for mode,z in everything:
        for k,rad in enumerate(RADII):
            for g,level in product(range(24),range(4)):
                entries.append((mode,rad,g//8+1,g%8+1,LEVELS[level],160,*z[k,g,level]))
            for level in [0,*LEVELS]:
                q=z[k].sum(axis=1) if level==0 else z[k,:,LEVELS.index(level)]
                n=3840 if level else 15360
                assert np.max(q)<=(160 if level else 640)
                v=q.sum(axis=0)
                if not level:print(mode,rad,v,flush=True)
                for x,y in CONTRASTS:
                    i,j=COLUMNS.index(x),COLUMNS.index(y)
                    d=q[:,i]-q[:,j]
                    lo,hi=np.percentile(100*(samples@d)/n,[2.5,97.5])
                    summary.append((mode,rad,level,n,x,y,v[i],v[j],100*d.sum()/n,lo,hi))
    save(dest/'anchor-blocks.csv','split radius object light distance_mm n '+' '.join(COLUMNS),entries)
    save(dest/'anchor.csv','split radius distance_mm n x y confirmed_x confirmed_y delta_pp low high',summary)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('--repeat',action='store_true')
    a=p.parse_args()
    run(a.archive,a.dest,a.repeat)
