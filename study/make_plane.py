"""Rebuild the planar fixture with MuJoCo 3.3.7. No external meshes or GPU."""
from itertools import product
import argparse
import numpy as np
import mujoco as mj
from fixtures import DATA, plane_model

CAMS = list(product([-120,-80,-40,0], [-90,0,90], [300,440]))
APP = [-24, 0, 24]
# A single ray grid on a calibrated horizontal plane. Two transverse samples
# per longitudinal location, eight locations per tile. All distances in mm.
def points(phase):
    return np.array([(x, y + phase + .25, 50.)
                     for y in range(-96, 96, 8) for x in (56.25,76.25)])

XML = """<mujoco>
  <option gravity="0 0 0" />
  <worldbody>
    <geom type="plane" size=".45 .35 .01" group="2" />
    <body name="tool" mocap="true">
      <geom type="box" size=".019 .021 .052" pos="0 0 .127" group="0"/>
      <geom type="cylinder" size=".019 .024" pos="0 0 .027" group="0"/>
    </body>
    <body name="target" mocap="true">
      <geom type="cylinder" size=".022 .025" pos="0 0 .025" group="1"/>
    </body>
  </worldbody>
</mujoco>"""


def sample(m, d, eye, aim, groups):
    point = np.asarray(eye)*.001
    delta = aim*.001-point
    length = np.linalg.norm(delta, axis=1)
    direction = np.ascontiguousarray(delta/length[:,None])
    ids = np.empty(len(aim),np.int32)
    dist = np.empty(len(aim))
    mj.mj_multiRay(m,d,point,direction.ravel(),np.array(groups,dtype=np.uint8),
                   True,-1,ids,dist,len(ids),2.)
    return ids, dist - length


def build():
    model = mj.MjModel.from_xml_string(XML)
    d = mj.MjData(model)
    xy = plane_model()[0][0]
    ids, visibility = [], []
    # Cache the return model independent of the moving self-occluder.
    predicted = np.zeros((4,3,len(xy),3,16),bool)
    all_aim = np.vstack([points(p) for p in (0,2,4,6)])
    for j, error in enumerate((-2,0,2)):
        for k, center in enumerate(xy):
            d.mocap_pos[1] = np.r_[center - (0,error),0]*.001
            mj.mj_forward(model,d)
            _, diff = sample(model,d,CAMS[0],all_aim,[0,1,1,0,0,0])
            hit = abs(diff) < 1e-8
            target = np.linalg.norm(all_aim[:,:2]+(0,error)-center,axis=1) <= 22
            if not np.array_equal(hit,target):
                raise ValueError("Top face and geometric prediction differ")
            predicted[:,j,k] = hit.reshape(4,3,16)
    checked = 0
    for cam, a in product(range(len(CAMS)), APP):
        masks = []
        for t in range(4):
            # Wrist approaches a rest pose at (0,0), then remains stationary.
            d.mocap_pos[0] = np.array([-24,a,0]) * ((3-t)/3)**2 * .001
            k = (73*cam + 17*t + a) % len(xy)
            d.mocap_pos[1] = np.r_[xy[k],0]*.001
            mj.mj_forward(model,d)
            link, diff = sample(model,d,CAMS[cam],all_aim,[1,0,0,0,0,0])
            visible = (link < 0) | (diff > 1e-8)
            masks.append(visible.reshape(4,3,16))
            _, diff = sample(model,d,CAMS[cam],all_aim,[1,1,1,0,0,0])
            if not np.array_equal((abs(diff)<1e-8)[visible],predicted[:,1,k].ravel()[visible]):
                raise ValueError("Visible measurement mismatch")
            checked += int(visible.sum())
        for phase in range(4):
            ids.append((cam,a,phase))
            visibility.append(np.stack(masks)[:,phase])
    print(len(ids),'configurations;',checked,'unmasked rays checked with all bodies')
    return dict(ids=np.array(ids),visibility=np.array(visibility),predicted=predicted)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    result = build()
    dest = DATA/'plane.npz'
    if args.write:
        DATA.mkdir(exist_ok=True)
        np.savez_compressed(dest,**result)
    with np.load(dest,allow_pickle=False) as given:
        for key, data in result.items():
            np.testing.assert_array_equal(given[key],data)
    states,graph,cut,sessions = plane_model()
    print(len(sessions),'walks;',len(states[0]),'states;',np.unique(cut,axis=0).shape[0],'profiles')
