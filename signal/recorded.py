"""Two-question image test on measured TUD-L depth, without poses.

No frame is interpreted as a robot transfer. A positive response means
that all pixels in the selected patch exceed a range threshold in that
record. Invalid depth is zero. No depth values or images are exported.
"""
import argparse
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
import json
from itertools import product
from time import perf_counter_ns
import numpy as np
from PIL import Image
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"fork"))
from aggregate import save

LEVELS=(1000,1500,2000,3000)
ORIGINS=(80,320)
ROWS=(160,200,240,280,320)
HALF=12
POLICIES=('dense','preview','margin','fixed','pooled','pivot','joint','early','knn_fixed','knn_pivot','mask_fixed','mask_pivot')


def patches(frame,x,y):
    # For site i, left and right tests cover its first and last 12
    # columns. A passage uses two abutting 12 x 20 patches.
    crop=frame[y-10:y+10,x:x+240].reshape(20,5,48)
    return np.stack([crop[:,:,:HALF],crop[:,:,-HALF:]],axis=2).transpose(1,2,0,3)


def observations(archive,repeat=False):
    seen=set()
    with ZipFile(archive) as z:
        for scene in (1,2,3):
            root=f'test/{scene:06d}/'
            camera=json.loads(z.read(root+'scene_camera.json'))
            for light in range(1,9):
                ids=sorted(int(k) for k,h in camera.items() if h["light"]==light)
                for split in (1,2,3):
                    mid=len(ids)*((2,3,7) if repeat else (2,4,6))[split-1]//8
                    for t in ids[mid-4:mid+4]:
                        assert (scene,t) not in seen
                        seen.add((scene,t))
                        assert camera[str(t)]['depth_scale']==1.
                        raw=z.read(root+f'depth/{t:06d}.png')
                        with Image.open(BytesIO(raw)) as image:
                            f=np.asarray(image)
                        assert f.shape==(480,640) and f.dtype==np.uint16
                        for bank,x in enumerate(ORIGINS):
                            for row,y in enumerate(ROWS):
                                q=patches(f,x,y)
                                lo=q.min((2,3))
                                sub=q[:,:,2::5,1::4].min((2,3))
                                assert np.all(sub>=lo)
                                yield (scene,light,split,t,bank,row),lo,sub
    assert len(seen)==576


def flags(lo):
    return np.minimum(lo[:-1,1],lo[1:,0])


def masks(sub,z):
    m=0
    for j,v in enumerate(flags(sub)>z):
        m|=int(v)<<j
    return m


def learn(frames,size=192):
    # Use only development windows. The location index and test threshold are
    # public. Scores pool across objects, lighting and frames.
    # A small uniform contamination keeps all logical flag patterns possible.
    panels={}
    for bank,row,z in product(range(2),range(5),LEVELS):
        a=[(lo>z) for (_,_,s,_,b,y),lo,_ in frames if s==1 and b==bank and y==row]
        assert len(a)==size
        ok=np.stack(a)
        measurements=ok[:,:-1,1]&ok[:,1:,0]
        direct=(measurements.sum(axis=0)+1)/(len(a)+4)
        left=(ok[:,:,0].sum(axis=0)+2)/(len(a)+4)
        right=(ok[:,:,1].sum(axis=0)+2)/(len(a)+4)
        single=right[:-1]*left[1:]
        def estimate(i,prio,correlated):
            if correlated:
                # For the two orders, measure the two disjoint branches.
                a=measurements[:,i-1];b=measurements[:,i]
                extra=(b&~ok[:,i,0]) if not prio else (a&~ok[:,i,1])
                return direct[i-1+prio]+(extra.sum()+.5)/(len(ok)+4)
            both=((ok[:,i,0]&ok[:,i,1]).sum()+1)/(len(ok)+4)
            return (single[i]+(left[i]-both)*right[i-1] if prio
                    else single[i-1]+(right[i]-both)*left[i+1])
        for visible in range(16):
            def choice(correlated):
                rank=direct if correlated else single
                eligible=[k for k in range(4) if visible>>k&1]
                if not eligible:return (-1,(-1,0))
                best=max(eligible,key=lambda g:rank[g])
                # Marker 2 retains the chosen fixed pair exactly.
                options=[(rank[best],best,2)]
                for i in range(1,4):
                    if i in eligible and i-1 in eligible:
                        for direction in (0,1):
                            options.append((estimate(i,direction,correlated),i,direction))
                _,i,a=max(options,key=lambda t:t[0])
                return best,(i,a)
            panels[bank,row,z,visible]=(choice(False),choice(True))
    models={}
    for bank,row in product(range(2),range(5)):
        images=[(lo,sub) for (_,_,s,_,b,y),lo,sub in frames if s==1 and b==bank and y==row]
        models[bank,row]=(np.stack([u for u,v in images]),np.stack([v for u,v in images]))
    return panels,models


def conditioned(data,z,sub,visible):
    """Predict addresses using all ten sparse patch minima, or the entire pass mask."""
    dense,sparse=data
    eligible=[k for k in range(4) if visible>>k&1]
    if not eligible:
        return [(-1,(-1,0))]*2
    ok=dense>z
    pair=ok[:,:-1,1]&ok[:,1:,0]
    # Only ten public minima are used for matching. Stable ties follow
    # scene, lighting and frame order. The independent method uses none.
    cost=np.abs(sparse.astype(np.int32)-sub.astype(np.int32)).sum((1,2))
    nearest=np.argsort(cost,kind='stable')[:16]
    equal=np.all((sparse>z)==(sub>z),axis=(1,2))
    w=equal.astype(float)+8./len(sparse)
    votes=np.zeros_like(w);votes[nearest]=1.
    result=[]
    for weights in (votes,w):
        den=weights.sum()+4.
        fixed=(weights@pair+1.)/den
        best=max(eligible,key=lambda g:fixed[g])
        options=[(fixed[best],best,2)]
        for i in (1,2,3):
            if i-1 not in eligible or i not in eligible:continue
            for side in (0,1):
                g=i+side-1
                alt=i-side
                extra=pair[:,alt]&~ok[:,i,side]
                score=fixed[g]+(weights@extra+.5)/den
                options.append((score,i,side))
        result.append((best,max(options,key=lambda a:a[0])[1:]))
    return result


def execute(trained,bank,row,z,lo,sub):
    visible=masks(sub,z)
    (fa,pa),(fb,pb)=trained[0][bank,row,z,visible]
    (fc,pc),(fd,pd)=conditioned(trained[1][bank,row],z,sub,visible)
    top=flags(sub)
    support=flags(lo)>z
    def run(policy):
        i,prefer=policy
        if i<0:return -1
        if prefer==2:return i if lo[i,1]>z else -1
        # i and the preference are computed before either dense response.
        for k in (prefer,1-prefer):
            g=i+k-1
            if 0<=g<4 and visible>>g&1 and lo[i,k]>z:
                return g
        return -1
    def win(g):
        return int(g>=0 and support[g])
    g=run(pa);h=run(pb)
    # Margin selects by sparse minimum. It still checks both endpoints.
    first=next((x for x in range(4) if visible>>x&1),-1)
    m=int(np.argmax(top)) if visible else -1
    return [int(support.any()),int(visible!=0),win(m),win(fa),win(fb),win(g),win(h),win(first),
            win(fc),win(run(pc)),win(fd),win(run(pd))],g,h


def main(archive,dest,repeat=False):
    dest.mkdir(exist_ok=True,parents=True)
    start=perf_counter_ns()
    frames=list(observations(archive,repeat))
    train=learn(frames)
    holdout={s:learn([entry for entry in frames if entry[0][0]!=s],128) for s in (1,2,3)}
    print(len(frames),'patch rows incl. development',round((perf_counter_ns()-start)/1e9,2),'s')
    rows=[];extra=[]
    for meta,lo,sub in frames:
        scene,light,s,t,bank,row=meta
        if s==1:
            continue
        for z in LEVELS:
            result,g,h=execute(train,bank,row,z,lo,sub)
            assert max(result[2:])<=result[0]<=result[1]
            rows.append((*meta,z,*result))
            r,_,_=execute(holdout[scene],bank,row,z,lo,sub)
            assert max(r[2:])<=r[0]<=r[1] and r[:3]==result[:3]
            extra.append((*meta,z,*r))
    assert len(rows)==384*10*4
    save(dest/'image-queries.csv','object light split frame bank row distance_mm '+' '.join(POLICIES),rows)
    save(dest/'image-held-object.csv','object light split frame bank row distance_mm '+' '.join(POLICIES),extra)
    # Preserve each object's eight light settings and all repeated measures
    # of each object/light condition. This interval is conditional on the
    # three scenes. It cannot estimate variation across arbitrary objects.
    from aggregate import weights
    br=[]
    for tag,arr in [('temporal',np.array(rows)),('object',np.array(extra))]:
        for x,y in ((9,8),(11,10),(6,4),(5,3)):
            a,b=arr[:,x+7],arr[:,y+7]
            block=8*(arr[:,0]-1)+arr[:,1]-1
            g=np.bincount(block,weights=a-b)
            assert len(g)==24 and np.all(np.bincount(block)==640)
            lo,hi=np.percentile((weights(tuple(np.repeat([1,2,3],8)))@g)*(100/len(a)),[2.5,97.5])
            for obj in (0,1,2,3):
                keep=(arr[:,0]==obj)|(obj==0)
                u,v=a[keep],b[keep]
                br.append([tag,obj,POLICIES[x],POLICIES[y],len(u),u.sum(),v.sum(),
                           (u>v).sum(),(u<v).sum(),(u-v).mean()*100,
                           lo if not obj else None,hi if not obj else None])
    save(dest/'image-paired.csv','split object x y n confirmed_x confirmed_y wins losses observed_delta_pp low high',br)
    d=np.array(rows)
    totals=[]
    for split in (0,2,3):
        for z in (0,*LEVELS):
            use=((d[:,6]==z)|(z==0)) & ((d[:,2]==split)|(split==0))
            a=d[use,7:]
            pairs=[]
            for x,y in ((5,3),(6,4),(5,2),(6,2),(5,6),(9,8),(11,10)):
                pairs.extend([int((a[:,x]>a[:,y]).sum()),int((a[:,x]<a[:,y]).sum())])
            totals.append([split,z,len(a),*map(int,a.sum(axis=0)),*pairs])
    print('all',totals[0])
    save(dest/'image-summary.csv','split distance_mm n '+' '.join(POLICIES)+
         ' pivot_w pivot_l joint_w joint_l pivot_margin_w pivot_margin_l joint_margin_w joint_margin_l pivot_joint_w pivot_joint_l knn_w knn_l mask_w mask_l',totals)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('--repeat',action='store_true')
    x=p.parse_args()
    main(x.archive,x.dest,x.repeat)
