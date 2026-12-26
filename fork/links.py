"""Offline whole-arm geometry and inverse-dynamics audit.

Original FR3 link collision hulls. The outer bank envelope covers
all tracks and top faces. The payload/slider clearance remains a separate
check. Use the exact base, worktop and tool dimensions in visual.py.
"""
from pathlib import Path
import numpy as np
import mujoco as mj
import hashlib
import xml.etree.ElementTree as ET
import argparse
from arm import path,ORIGIN
from aggregate import save,read

BLOB=["def070c7077c0ddb33bbe16cd6c75f19dd318734","426bcf2d7a04e067e01ab198d0ccfef63c6846e8","b369f1599a3c1356611716621f998bd8b5a8863b","25162eeedf286d1e27fdd4ba38950ae90678bb0f","76c8c33c3e1e6c184f8c3693b390892c25b179e3","3006a0b9a695f020e1887128d805d15aaa7fd342","2e9594a873f97e572ec68a4e0ab6d65f41f5007e","0532d057507637533d25f4b3ed451f213685a61d"]
LIMIT=np.array([87,87,87,87,12,12,12])

def blob(raw):return hashlib.sha1(b'blob %d\x00'%len(raw)+raw).hexdigest()

def model(xml,assets):
    if blob(xml.read_bytes())!='b43d80a4550127e1cb022f45fb87ebce6ecb7b95':raise ValueError('FR3 revision')
    root=ET.parse(xml).getroot()
    root.find('compiler').set('meshdir','')
    stl={}
    for j,v in enumerate(BLOB):
        key=f'link{j}.stl'
        stl[key]=(assets/key).read_bytes()
        if blob(stl[key])!=v:raise ValueError(key)
    for parent in list(root.iter()):
        for ch in list(parent):
            if (ch.tag=='mesh' and ch.get('file','').endswith('.obj')) or ch.get('class')=='visual':
                parent.remove(ch)
    # The worktop sits 1 mm below the load. The blue-slider envelope
    # includes a 14 mm radius and the complete +/-72 mm initial offset.
    world=root.find('worldbody')
    def box(name,pos,size,bit=1):
        ET.SubElement(world,'geom',type='box',name=name,pos=pos,size=size,contype=str(bit),conaffinity='1' if bit==1 else '0')
    box('worktop','.49 0 .339','.146 .305 .028')
    for i,a in enumerate([.367,.613]):
        for j,b in enumerate([-.266,.266]):
            box('leg'+str(i)+str(j),f'{a} {b} .170','.017 .019 .170')
    # Set group 4 on the obstacle envelope for explicit distance checks
    # against the arm. It is not a rigid object in the dynamics.
    box('bank','.49 0 .38','.014 .34 .012',0)
    # Rigid example tool. Its distal part has radius <= the payload.
    link=world.find('.//body[@name="fr3_link7"]')
    tool=ET.SubElement(link,'body',name='extension')
    for j,(z,r,half,mass) in enumerate([(112,31,5,60),(123,21,7,45),(144,12,16,45),
                          (174,6.5,17,20),(194,9,4,15),(204,11,6,15),(222,14,12,250)]):
        ET.SubElement(tool,'geom',type='cylinder',name='tool'+str(j),size=f'{r/1000} {half/1000}',
                      pos=f'0 0 {z/1000}',mass=str(mass/1000))
    # Geometric check at every recorded configuration.
    # Keep Menagerie exclusions and MuJoCo parent/weld filters.
    return mj.MjModel.from_xml_string(ET.tostring(root,encoding='unicode'),assets=stl)

def inspect(m,z,y):
    xyz,q,_=path(z,y)
    pad=np.pad(q,((1,1),(0,0)),mode='edge')
    dq=(pad[2:]-pad[:-2])*500
    ddq=np.diff(pad,n=2,axis=0)*1e6
    d=mj.MjData(m)
    tau=np.zeros_like(q)
    links=[m.geom(f'fr3_link{j}_collision').id for j in range(8)]
    watch=links+[m.geom('tool'+str(j)).id for j in range(5)]
    bank=m.geom('bank').id
    work=m.geom('worktop').id
    dist=1.
    space=1.
    hits=0
    pairs=set()
    centers,axes=m.geom_aabb[:,:3],m.geom_aabb[:,3:]
    def separation(a,b,center,extent):
        gap=abs(center[a]-center[b])-extent[a]-extent[b]
        return np.sqrt(np.sum(np.maximum(gap,0)**2,axis=1)).min()
    for i in range(len(q)):
        d.qpos[:]=q[i];d.qvel[:]=dq[i]
        mj.mj_fwdPosition(m,d)
        if d.ncon:
            hits+=1
            for a,b in d.contact.geom:
                pairs.add(m.geom(a).name+'+'+m.geom(b).name)
        mj.mj_fwdVelocity(m,d)
        d.qacc[:]=ddq[i]
        # Include rotor inertia and viscous damping. Dry friction and
        # external wrenches are outside this inverse-dynamics diagnostic.
        mj.mj_mulM(m,d,tau[i],ddq[i])
        tau[i]+=d.qfrc_bias-d.qfrc_passive
        rot=d.geom_xmat.reshape(-1,3,3)
        center=d.geom_xpos+np.einsum('ijk,ik->ij',rot,centers)
        extent=np.einsum('ijk,ik->ij',abs(rot),axes)
        dist=min(dist,separation(watch,bank,center,extent))
        space=min(space,separation(links,work,center,extent))
    if hits:print('Contacts',z,y,hits,sorted(pairs),flush=True)
    return (z,y,len(q),hits,dist*1e3,space*1e3,np.max(abs(tau)/LIMIT),
            abs(np.diff(tau,axis=0)).max()*1000,*np.max(abs(tau),axis=0))

def main(root,xml,assets,limit):
    m=model(xml,assets)
    assert m.nv==7
    lib=read(root/'confirm-paths.csv')
    if limit:lib=lib[:limit]
    rows=[]
    for i,p in enumerate(lib):
        z,y=int(p['lift']),int(p['side'])
        result=inspect(m,z,y)
        if i%10==0:print(i,*np.round(result[:8],5),flush=True)
        rows.append(result)
    z=np.asarray(rows)
    print('summary',z[:,2:4].sum(0),z[:,4:6].min(0),z[:,6:].max(0))
    save(root/('link-sample.csv' if limit else 'links.csv'),
         'lift side samples contact_samples link_tool_bank_mm link_top_mm torque_fraction max_rate_Nm_s t1 t2 t3 t4 t5 t6 t7',rows)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('output',type=Path)
    a.add_argument('xml',type=Path)
    a.add_argument('--assets',type=Path)
    a.add_argument('--limit',type=int)
    x=a.parse_args()
    main(x.output,x.xml,x.assets or x.xml.parent/'assets',x.limit)
