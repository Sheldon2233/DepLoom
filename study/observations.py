"""TUD-L recorded-depth support test. Only per-clip counts are distributed.

Usage: python study/observations.py PATH/tudl_test_all.zip PATH/tudl_models.zip
PNG decoding uses Pillow. A minimal ZIP with the same BOP member names works.
The test does not require any RGB images, rendered masks or network access.
"""
import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

import numpy as np

from compare import check_csv
from fixtures import DATA,records


OFFSETS=((0,0),)+tuple((x,0) for x in (-40,-20,20,40))+tuple((0,z) for z in (-40,-20,20,40))
TOL=(1,2,5,10,20)
RULES=('strict','missing','front')


def read_mesh(archive,obj):
    buf=archive.read(f'models_eval/obj_{obj:06d}.ply')
    header,points=buf.split(b'end_header\n',1)
    n=int(re.search(rb'element vertex (\d+)',header)[1])
    m=int(re.search(rb'element face (\d+)',header)[1])
    assert b'binary_little_endian' in header and len(points)==12*n+13*m
    v=np.frombuffer(points,dtype='<f4',count=3*n).reshape(-1,3).astype(float)
    tri=np.frombuffer(points,dtype=[('count','u1'),('id','<i4',(3,))],offset=n*12)
    assert (tri['count']==3).all() and tri['id'].min()>=0 and tri['id'].max()<n
    return v,tri['id'].copy()


def grid(box):
    left,top,width,height=map(int,box)
    x,y=[base+np.floor((np.arange(4)+.5)*side/4).astype(int)
         for base,side in ((left,width),(top,height))]
    return np.stack(np.meshgrid(x,y),axis=2).reshape(-1,2)


def render(xyz,tri,K,xy):
    """Nearest z by perspective-correct interpolation over projected triangles."""
    assert xyz[:,2].min()>0
    screen=xyz@K.T
    uv=screen[:,:2]/screen[:,2,None]
    u,v=uv.T
    a,b,c=tri.T
    xmin=np.minimum(np.minimum(u[a],u[b]),u[c])
    xmax=np.maximum(np.maximum(u[a],u[b]),u[c])
    ymin=np.minimum(np.minimum(v[a],v[b]),v[c])
    ymax=np.maximum(np.maximum(v[a],v[b]),v[c])
    out=np.full(len(xy),np.nan)
    for k,(x,y) in enumerate(xy):
        keep=(xmin<=x)&(x<=xmax)&(ymin<=y)&(y<=ymax)
        if not keep.any():
            continue
        ids=tri[keep]
        i,j,h=ids.T
        def area(i,j):
            return (u[i]-x)*(v[j]-y)-(u[j]-x)*(v[i]-y)
        weights=np.column_stack((area(j,h),area(h,i),area(i,j)))
        den=weights.sum(axis=1)
        valid=(np.abs(den)>1e-12)&((weights*den[:,None])>=0).all(axis=1)
        if valid.any():
            depth=den[valid]/(weights[valid]/xyz[ids[valid],2]).sum(axis=1)
            out[k]=np.min(depth)
    return out


def direct_ray(xyz,tri,K,pixel):
    """Independent 3D ray/triangle plane intersections for validation."""
    a,b,c=xyz[tri].transpose(1,0,2)
    direction=np.linalg.solve(K,np.r_[pixel,1.])
    u,v=b-a,c-a
    ray=np.cross(direction,v)
    det=(u*ray).sum(axis=1)
    dot=lambda x,y: (x*y).sum(axis=1)
    cross=np.cross(-a,u)
    with np.errstate(divide='ignore',invalid='ignore'):
        s=dot(-a,ray)/det
        t=dot(direction,cross)/det
        z=dot(v,cross)/det
    mask=(abs(det)>1.e-12)&(s>=0)&(t>=0)&(s+t<=1)&(z>0)
    return z[mask].min() if mask.any() else np.nan


def rows(test,models,slots=(2,),tolerances=TOL):
    from PIL import Image
    for obj in (1,2,3):
        v,tri=read_mesh(models,obj)
        root=f'test/{obj:06d}/'
        camera,pose,info=[json.loads(test.read(root+'scene_'+key+'.json')) for key in ('camera','gt','gt_info')]
        for light in range(1,9):
            frame_ids=sorted(int(k) for k,r in camera.items() if int(r['light'])==light)
            for start in [len(frame_ids)*slot//4+d for slot in slots for d in (-4,0)]:
                seq=frame_ids[start:start+4]
                assert np.all(np.diff(seq)==1)
                xy=grid(info[str(seq[0])][0]['bbox_obj'])
                estimates=[]
                depths=[]
                for j in seq:
                    cam=camera[str(j)]
                    K=np.array(cam['cam_K']).reshape(3,3)
                    name=root+f'depth/{j:06d}.png'
                    with Image.open(BytesIO(test.read(name))) as im:
                        depth=np.asarray(im).astype(float)*cam['depth_scale']
                    assert (xy>=0).all() and (xy<depth.shape[::-1]).all()
                    depths.append(depth[xy[:,1],xy[:,0]])
                    p,=pose[str(j)]
                    assert p['obj_id']==obj
                    xyz=v@np.array(p['cam_R_m2c']).reshape(3,3).T+np.asarray(p['cam_t_m2c'])
                    estimate=[render(xyz+[x,0,z],tri,K,xy) for x,z in OFFSETS]
                    if j==seq[0]:
                        for i in [1,5,10,14]:
                            np.testing.assert_allclose(estimate[0][i],direct_ray(xyz,tri,K,xy[i]),
                                                       atol=.000001,rtol=0,equal_nan=True)
                    estimates.append(estimate)
                z=np.asarray(estimates).transpose(1,0,2)
                reading=np.asarray(depths)
                visible=np.isfinite(z)
                valid=(reading>0)&visible
                missing=(reading==0)&visible
                difference=reading-z
                for j,(dx,dz) in enumerate(OFFSETS):
                    hit=visible[j]
                    for tol in tolerances:
                        outside=valid[j]&(np.abs(difference[j])>tol)
                        behind=valid[j]&(difference[j]>tol)
                        r=dict(obj=obj,light=light,first=seq[0],dx=dx,dz=dz,tolerance=tol,
                               hits=int(hit.sum()),missing_hits=int(missing[j].sum()),
                               outside=int(outside.sum()),too_far=int(behind.sum()))
                        for name,m in zip(RULES,(outside|missing[j],outside,behind)):
                            r[name]=int(not m.any())
                            r[name+'_frames']=int((~m.any(axis=1)).sum())
                        yield r
            print('Checked object',obj,'light',light,flush=True)


def report(table):
    assert len(table)==48*9*5
    for tol in TOL:
        for condition in ('reference','20 mm','40 mm'):
            offset={'reference':0,'20 mm':20,'40 mm':40}[condition]
            group=[r for r in table if int(r['tolerance'])==tol and
                   abs(int(r['dx']))+abs(int(r['dz']))==offset]
            assert len(group)==(192 if offset else 48)
            c=Counter()
            for r in group:
                assert int(r['strict'])<=int(r['missing'])<=int(r['front'])
                c.update({k:int(v) for k,v in r.items()})
                c['empty']+=int(int(r['hits'])==0)
            print(tol,condition,'tracks',len(group),'hits',c['hits'],'missing',c['missing_hits'],
                  'empty',c['empty'],'accepted',*(c[k] for k in RULES),'frames',*(c[k+'_frames'] for k in RULES))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('test',nargs='?',type=Path)
    p.add_argument('models',nargs='?',type=Path)
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    target=DATA/'sensor.csv'
    if args.test and args.models:
        with ZipFile(args.test) as test, ZipFile(args.models) as m:
            table=list(rows(test,m))
        check_csv(target,table,args.write)
    elif args.test or args.models or args.write:
        p.error('Supply both TUD-L archives.')
    else:
        table=list(records(target))
    report(table)
