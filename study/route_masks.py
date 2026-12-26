"""MuJoCo geometry check for every pose and viewpoint in the route study."""
import argparse
import numpy as np
import mujoco as mj
from make_plane import XML,points,sample
from route import XY,CAMS,PHASES,geometry,DATA


def generate(cameras=CAMS):
    m=mj.MjModel.from_xml_string(XML)
    d=mj.MjData(m)
    poses=geometry()[0]
    masks=np.zeros((len(cameras),2,len(poses),3,16),bool)
    images=np.zeros((2,len(XY),3,16),bool)
    aim=np.vstack([points(p) for p in PHASES])
    for i,xy in enumerate(XY):
        d.mocap_pos[1,:2]=xy*.001
        mj.mj_forward(m,d)
        _,gap=sample(m,d,cameras[0],aim,[0,1,1,0,0,0])
        valid=abs(gap)<1e-8
        np.testing.assert_array_equal(valid,np.linalg.norm(aim[:,:2]-xy,axis=1)<=22)
        images[:,i]=valid.reshape(2,3,16)
    for j,eye in enumerate(cameras):
        for k,xy in enumerate(poses):
            d.mocap_pos[0,:2]=xy*.001
            i=(73*j+17*k)%len(XY)
            d.mocap_pos[1,:2]=XY[i]*.001
            mj.mj_forward(m,d)
            idx,gap=sample(m,d,eye,aim,[1,0,0,0,0,0])
            keep=(idx<0)|(gap>1.e-8)
            masks[j,:,k]=keep.reshape(2,3,16)
            _,diff=sample(m,d,eye,aim,[1,1,1,0,0,0])
            np.testing.assert_array_equal((abs(diff)<1.e-8)[keep],images[:,i].ravel()[keep])
    print(len(poses),'tool poses at',len(cameras),'cameras,',masks.sum(),'visible rays checked')
    return dict(masks=masks,images=images)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    out=generate()
    file=DATA/'route.npz'
    if args.write:
        np.savez_compressed(file,**out)
    with np.load(file,allow_pickle=False) as f:
        for k,v in out.items():
            np.testing.assert_array_equal(v,f[k])
