"""Frozen TUD-L rules on the BOP HOPE RealSense test split.

Read all depth images and camera scale metadata. The model never uses
object labels or poses. No source frames or depths are redistributed.
"""
from pathlib import Path
from itertools import product
from hashlib import sha256
from zipfile import ZipFile
from io import BytesIO
import argparse
import json
import numpy as np
from PIL import Image
import tracks
import anchor
from recorded import patches,observations,ORIGINS,ROWS,LEVELS
from aggregate import save,weights

DIGEST='20374bf498850ee0b48fc3e9466e985ffb8fa047c1f6034d53e5aba00ce5ca63'
NAMES=('available','primary','refit','nested','adjacent','choice','wins','losses',
       'over_kept','under_kept','all_fixed','single','three','ends','midpoint',
       'position_w','position_l','side_w','side_l','choose_adjacent')
CONTRASTS=(('choice','refit'),('choice','nested'),('choice','primary'),
           ('adjacent','nested'),('three','single'),('ends','midpoint'),('three','ends'))


def frames(path,aspect=False):
    with path.open('rb') as f:
        h=sha256()
        while x:=f.read(4*1024**2):h.update(x)
        if h.hexdigest()!=DIGEST:raise ValueError('Check the pinned HOPE test archive')
    with ZipFile(path) as z:
        cams=sorted(k for k in z.namelist() if k.endswith('/scene_camera.json'))
        assert len(cams)==40
        for src in cams:
            g=int(src.split('/')[-2]);root=src.rsplit('/',1)[0]
            camera=json.loads(z.read(src))
            for t in sorted(map(int,camera)):
                with Image.open(BytesIO(z.read(f'{root}/depth/{t:06d}.png'))) as im:
                    assert im.size==(1920,1080)
                    im=im.resize((640,360 if aspect else 480),Image.Resampling.NEAREST)
                    d=np.asarray(im,dtype=np.float64)
                    if aspect:
                        assert min(ROWS)-10>=60 and max(ROWS)+10<=420
                        d=np.pad(d,((60,60),(0,0)))
                yield g,d*float(camera[str(t)]['depth_scale'])


def evaluate(train,archive,aspect=False):
    meta,all_pairs=tracks.read(train)
    dev=all_pairs[meta[:,2]==1]
    assert len(dev)==192
    sparse=np.asarray([v for tag,_,v in observations(train) if tag[2]==1],dtype=np.float64)
    sparse=sparse.reshape(192,10,10)
    loc=list(product(ORIGINS,ROWS))
    plans={(row,level,g,r):tracks.plan(*dev[:,row,level,g,0].T,r)
           for row,level,g,r in product(range(10),range(4),range(4),tracks.RADII)}
    total=np.zeros((2,4,40,4,len(NAMES)),dtype=np.int64)
    count=np.zeros(40,int)
    for group,depth in frames(archive,aspect):
        assert 1<=group<=40
        count[group-1]+=1
        if count[group-1]==1:print('scene',group,flush=True)
        for unit,scale in enumerate((1,2)):
            current=depth*scale
            for row,(x,y) in enumerate(loc):
                q=patches(current,x,y)
                v=q[:,:,2::5,1::4].min(axis=(2,3)).ravel()
                near=np.argsort(np.abs(sparse[:,row]-v).sum(1),kind='stable')[:16]
                raw=tracks.endpoints(current[y-10:y+10,x:x+240])
                for j,r in enumerate(tracks.RADII):
                    for k in range(4):
                        view=raw[k,:,1]
                        settings=anchor.fit(dev[near,row,k,:,0],view,r)
                        test=raw[k,:,0]
                        d=dict(zip(anchor.COLUMNS,anchor.play(settings,test,r),strict=True))
                        z=[d[h] for h in ('available','fixed','four','nested','redirect','choose',
                                           'choose_w','choose_l')]
                        z.extend([d['choose']>d['nested'],d['choose']<d['nested']])
                        p=np.zeros(7,int)
                        for g in range(4):
                            lo,hi=view[g]
                            a,b=test[g]
                            lo=max(int(lo),-r);hi=min(int(hi),r)
                            mid,ends,one,tri,_,_=plans[row,k,g,r](lo,hi)
                            s,t,u,m=(tracks.execute(a,b,menu) for menu in (one,tri,ends,mid))
                            ok=max(a,-r)<=min(b,r)
                            assert max(s,t,u,m)<=ok
                            p+=[ok,s,t,u,m,t>s,t<s]
                        z.extend(p)
                        z.extend([d['redirect']>d['nested'],d['redirect']<d['nested'],d['changed']])
                        total[unit,j,group-1,k]+=np.asarray(z,dtype=int)
    assert count.sum()==188 and min(count)>0
    return count,total


def summaries(count,total):
    w=weights((0,)*len(count)).astype(float)
    records=[]
    for unit,scale in enumerate((1,2)):
        for q,r in enumerate(tracks.RADII):
            for col,level in enumerate((0,*LEVELS)):
                part=total[unit,q].sum(axis=1) if not col else total[unit,q,:,col-1]
                for left,right in CONTRASTS:
                    a=part[:,NAMES.index(left)];b=part[:,NAMES.index(right)]
                    n=count*10*(4 if not col else 1)*(4 if left in ('three','ends') else 1)
                    assert (a<=n).all() and (b<=n).all()
                    d=a-b
                    low,high=np.percentile(100*(w@d)/(w@n),[2.5,97.5])
                    records.append((scale,r,level//scale,left,right,n.sum(),a.sum(),b.sum(),
                                    100*d.sum()/n.sum(),low,high))
    return records


def run(train,archive,dest,aspect=False):
    dest.mkdir(exist_ok=True,parents=True)
    count,total=evaluate(train,archive,aspect)
    stem="hope-aspect" if aspect else "hope"
    data=[]
    for u,j,s,k in product(range(2),range(4),range(40),range(4)):
        data.append((u+1,tracks.RADII[j],s+1,count[s],LEVELS[k]//(u+1),*total[u,j,s,k]))
    save(dest/(stem+'-blocks.csv'),'scale radius scene frames distance_mm '+' '.join(NAMES),data)
    save(dest/(stem+'.csv'),'scale radius distance_mm x y n confirmed_x confirmed_y delta_pp low high',
         summaries(count,total))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('train','archive','dest'):p.add_argument(k,type=Path)
    p.add_argument("--aspect",action="store_true")
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    run(a.train,a.archive,a.dest,a.aspect)
