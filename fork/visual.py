"""Illustrative renders of paired jobs. Use the pinned Menagerie FR3 XML.

Motion and hidden tracks come from the actual kinematic trials. The support
table, grooves, visual tool and colors only depict the task. They never
enter planning, camera response generation or collision checking.
"""
import argparse
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
import mujoco as mj
from PIL import Image
import arm
from arm import path,ORIGIN
from confirm import LAYOUT,TRIALS,generate,scene
from scene import DATA

B=542
RATE=2
TRACES=(17,3,10)
def trajectories(folder=DATA/'retimed'):
    # These three cases also have the same trajectories under the original clock.
    arm.MINIMUM_MS=160
    job=np.load(folder/f'job-planar-{RATE}.npz')
    records={}
    for row,tr,ph in generate():
        b,i=row[:2]
        if b>B:break
        if b!=B or i not in TRACES:continue
        idx=TRIALS*b+i
        f,low,clock=scene(b,'planar')
        lane=int(job['adaptive_g'][idx])
        y=f[1] if lane<0 else low[lane]
        x,q,_=path(0,y)
        dispatch=40+12*int(job['adaptive_r'][idx])
        assert len(q)-1+dispatch==job['adaptive_t'][idx]
        # Replay the identical continuation tape as confirm.batch().
        records[i]=dict(job=i,path=x,q=q,dispatch=dispatch,y=y,track=tr,service=row[10]+120,
                    due=clock+40+120+60*(i%7)-240,slider=int(job['adaptive_i'][idx]),
                    follow=int(job['adaptive_j'][idx]),fixed=int(job['fixed_t'][idx]))
    # One of the three misses finishes after the base 18 steps. Extend
    # the panel with the same seed and retain the three chosen tracks.
    from confirm import SEED
    A=np.stack([tr[:,-1] for _,tr,_ in generate()])
    top=np.repeat([row[2]//2-16 for row in LAYOUT],TRIALS)[:,None]
    rng=np.random.default_rng([SEED,96])
    for j in range(19,23):
        lo=np.maximum(A-2,-top)
        hi=np.minimum(A+2,top)
        A=lo+2*rng.integers(0,(hi-lo)//2+1)
        for i,p in records.items():p['track']=np.column_stack([p['track'],A[TRIALS*B+i]])
    return records

def intervals(p,t):
    pitch=LAYOUT[B][2]
    j=np.clip(t*RATE/200+1,0,p['track'].shape[1]-1.00001)
    a=int(j)
    return (np.arange(5)-2)*pitch+(1-(j-a))*p['track'][:,a]+(j-a)*p['track'][:,a+1]

def model(xml,w,h):
    doc=ET.parse(xml).getroot()
    doc.find('compiler').set('meshdir','')
    buffers={m.name:m.read_bytes() for m in (xml.parent/'assets').glob('*.obj')}
    for parent in doc.iter():
        for n in list(parent):
            if ((n.tag=='mesh' and n.get('file','').endswith('.stl')) or
                (n.tag=='geom' and n.get('class')=='collision') or n.tag=='contact'):
                parent.remove(n)
    def append(parent,src):parent.append(ET.fromstring(src))
    append(doc,f"""<visual>
    <global offwidth="{w}" offheight="{h}"/>
    <quality shadowsize="2048" offsamples="4" numslices="64" numstacks="20"/>
    <headlight ambient=".36 .36 .368" diffuse=".31 .31 .3" specular=".09 .09 .09"/>
    <map znear=".003" zfar="100" shadowscale=".7"/>
    <rgba haze="1 1 1 1"/>
    </visual>""")
    world=doc.find('worldbody')
    append(doc.find('asset'),'<texture type="skybox" builtin="flat" rgb1=".98 .985 .99" rgb2=".98 .985 .99" width="50" height="50"/>')
    def arr(v):return ' '.join(f'{a:.8f}' for a in v)
    def shape(parent,typ,pos,size,rgba,name=''):
        append(parent,f'<geom type="{typ}" pos="{arr(np.array(pos)*.001)}" size="{arr(np.array(size)*.001)}" rgba="{rgba} 1" name="{name}" contype="0" conaffinity="0"/>')
    for pos,d,bright,sh in [('0 -.5 1.9','.15 .28 -1','.39 .39 .39','true'),('1.1 .9 1.5','-.5 -.42 -1','.2 .2 .2','false')]:
        append(world,f'<light pos="{pos}" dir="{d}" diffuse="{bright}" directional="true" specular=".1 .1 .1" castshadow="{sh}"/>')
    white='.78 .82 .86'
    blue='.105 .30 .48'
    dark='.16 .21 .25'
    pale='.70 .75 .79'
    teal='.01 .53 .46'
    copper='.94 .45 .08'
    shape(world,'box',[265,0,-16],[405,357,16],'.83 .863 .89')
    shape(world,'cylinder',[0,0,-1],[106,3],dark)
    for y in (-266,266):
        for x in (367,613):shape(world,'box',[x,y,170],[17,19,170],pale)
    shape(world,'box',[490,0,339],[146,305,22],dark)
    shape(world,'box',[490,0,364],[146,305,3],white)
    for y in (-283,283):
        for x in (358,622):
            shape(world,'cylinder',[x,y,367.3],[4,1],dark)
    for x in (430,550):
        shape(world,'cylinder',[x,0,367.1],[19,.4],teal if x>490 else dark)
        shape(world,'cylinder',[x,0,367.3],[16,.4],white)
        shape(world,'cylinder',[x,0,367.7],[3,.2],teal if x>490 else dark)
    for j in range(5):
        y=(j-2)*86
        shape(world,'box',[490,y,367.15],[6,29,.22],dark)
        shape(world,'box',[490,y,367.5],[1.5,28,.16],pale)
        b=ET.SubElement(world,'body',name='slider'+str(j),mocap='true')
        shape(b,'cylinder',[0,0,0],[14,12],blue)
        shape(b,'cylinder',[0,0,12.05],[11.7,.12],'.18 .43 .65')
        shape(b,'cylinder',[0,0,12.25],[3,.12],white)
    tool=world.find('.//body[@name="fr3_link7"]')
    for z,r,half,c in [(112,31,5,dark),(123,21,7,pale),(144,12,16,blue),
                       (174,6.5,17,pale),(194,9,4,dark),(204,11,6,teal),(222,14,12,copper)]:
        shape(tool,'cylinder',[0,0,z],[r,half],c)
    def camera(name,pos,target,angle,up=(0,0,1)):
        z=np.array(pos)-target
        z=z/np.linalg.norm(z)
        x=np.cross(up,z)
        x=x/np.linalg.norm(x)
        y=np.cross(z,x)
        append(world,f'<camera name="{name}" pos="{arr(np.array(pos)*.001)}" xyaxes="{arr(np.r_[x,y])}" fovy="{angle}"/>')
    camera('full',[1340,-1390,1250],np.array([270,0,354]),32)
    camera('bank',[1030,-150,830],np.array([490,0,418]),32)
    camera('close',[920,-50,661],np.array([490,0,408]),26)
    camera('plan',[1280,0,805],np.array([490,0,404]),27)
    return mj.MjModel.from_xml_string(ET.tostring(doc,encoding='unicode'),assets=buffers)

def place(m,d,p,t):
    d.qpos[:]=p['q'][np.clip(t-p['dispatch'],0,len(p['q'])-1)]
    for j,y in enumerate(intervals(p,t)):d.mocap_pos[j]=[.49,y*.001,.38]
    mj.mj_forward(m,d)

def render(xml,folder,inputs,w,h):
    folder.mkdir(parents=True,exist_ok=True)
    records=trajectories(inputs)
    m=model(xml,w,h)
    d=mj.MjData(m)
    with mj.Renderer(m,height=h,width=w) as renderer:
        for i,p in records.items():
            t=p['dispatch']+(len(p['q'])-1)//2
            print(i,p['y'],p['service'],p['due'],p['fixed'],p['slider'],p['follow'],t,flush=True)
            for cam in ('full','bank','close','plan'):
                for tag,at in [('start',0),('pass',t)]:
                    if tag=='start' and i!=3:continue
                    place(m,d,p,at)
                    renderer.update_scene(d,camera=cam)
                    Image.fromarray(renderer.render()).save(folder/f'{cam}-{i}-{tag}.png')
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('xml',type=Path)
    a.add_argument('output',type=Path)
    a.add_argument('--data',type=Path,default=DATA/'retimed')
    a.add_argument('--width',type=int,default=1344)
    a.add_argument('--height',type=int,default=1008)
    opt=a.parse_args()
    render(opt.xml,opt.output,opt.data,opt.width,opt.height)
