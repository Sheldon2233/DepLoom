"""MuJoCo forward dynamics for the retimed FR3. No hardware interface.

Drive the original position servos. Compensate the nominal rigid-body
dynamics through position targets using a feedforward term. The feedback
state comes from the simulator. Position commands are saturated at the
original limits. No state resets or kinematic overrides within a run.
"""
from pathlib import Path
import numpy as np
import mujoco as mj
import argparse
from time import perf_counter
from fixtures import arm
from links import model, LIMIT


def target(m,ref):
    q = np.pad(ref,((1,1),(0,0)),mode="edge")
    v = (q[2:]-q[:-2])*500
    a = np.diff(q,2,axis=0)*1.e6
    d = mj.MjData(m)
    kp = m.actuator_gainprm[:,0]
    kd = -m.actuator_biasprm[:,2]
    ctrl = np.empty_like(ref)
    ff = np.empty(m.nv)
    for k in range(len(ref)):
        d.qpos[:] = ref[k]
        d.qvel[:] = v[k]
        mj.mj_fwdPosition(m,d)
        mj.mj_fwdVelocity(m,d)
        mj.mj_mulM(m,d,ff,a[k])
        ctrl[k] = ref[k]+(ff+d.qfrc_bias-d.qfrc_passive+kd*v[k])/kp
    return ctrl


def run(m,y,delta_g=0,tail=500):
    origin=arm.ORIGIN
    path,q,met=arm.path(0,y)
    duration=len(path)-1
    q=np.pad(q,((0,tail),(0,0)),mode="edge")
    path=np.pad(path,((0,tail),(0,0)),mode="edge")
    ctrl=target(m,q)
    lo,hi=m.actuator_ctrlrange.T
    if not np.all(m.actuator_ctrllimited):
        raise ValueError('expected position control limits')
    clips=int(np.count_nonzero((ctrl<lo)|(ctrl>hi)))
    ctrl=np.clip(ctrl,lo,hi)
    body=m.body('extension').id
    # The rigid extension includes the nominal 250 g payload.
    weight=m.body_mass[body]
    # Unmodeled vertical tool force at the payload center (equivalent
    # static weight). This deliberately keeps the nominal inertia tensor.
    d=mj.MjData(m)
    d.qpos[:]=q[0]
    d.qvel[:]=0
    pos=np.empty((len(q),3))
    joint_error=force=0.
    table_margin=1.
    tool=m.geom('tool6').id
    contacts=sat=0
    bound=0
    for k in range(len(q)):
        d.ctrl[:]=ctrl[k]
        if delta_g:
            mj.mj_fwdPosition(m,d)
            d.qfrc_applied[:]=0
            mj.mj_applyFT(m,d,np.array([0.,0.,-9.81*delta_g/1000]),np.zeros(3),
                          d.geom_xpos[tool],body,d.qfrc_applied)
        mj.mj_step(m,d)
        # geom_xpos is evaluated at the beginning of the integration step.
        pos[k]=1000*d.geom_xpos[tool]-origin
        contacts+=int(d.ncon>0)
        ratio=float(np.max(abs(d.actuator_force)/LIMIT))
        force=max(force,ratio)
        sat+=int(ratio>=1-1.e-6)
        joint_error=max(joint_error,float(np.max(abs(d.qpos-q[min(k+1,len(q)-1)]))))
        bound+=int(np.any((d.qpos<arm.LO)|(d.qpos>arm.HI)))
        table_margin=min(table_margin,d.geom_xpos[tool][2]-.012-.367)
    error=np.linalg.norm(pos-path,axis=1)
    speed=np.r_[0,np.linalg.norm(np.diff(pos,axis=0),axis=1)*1000]
    bad=(np.linalg.norm(pos-path[-1],axis=1)>1)|(speed>10)
    indices=np.flatnonzero(bad)
    settle=max(duration,int(indices[-1]+1 if len(indices) else 0))
    if settle>=len(pos):settle=-1
    cross=(abs(pos[:,0])<32)
    assert abs(m.opt.timestep-.001)<1e-12 and len(q)==len(ctrl)
    assert abs(weight-.45)<1.e-6
    return dict(y=y,duration=duration,settled=settle,clip=clips,contacts=contacts,
                max_effort=force,saturations=sat,joint_limit=bound,tracking_mm=error.max(),
                cross_mm=error[cross].max(),final_mm=error[-1],top_mm=1000*table_margin,
                joint_error_rad=joint_error),pos


def collect(xml,assets,dest,cache,lo=-343,hi=343,delta_g=0):
    from aggregate import save
    start=perf_counter()
    m=model(xml,assets)
    m.opt.timestep=.001
    if delta_g:
        cache=cache/str(delta_g)
    cache.mkdir(parents=True,exist_ok=True)
    dest.mkdir(parents=True,exist_ok=True)
    rows=[]
    for y in range(lo,hi+1):
        row,x=run(m,y,delta_g)
        np.save(cache/f'plant_{y}.npy',x)
        rows.append(row)
        if (y-lo)%50==0:print(y,round(perf_counter()-start,2),row,flush=True)
    prefix=f"force_{delta_g}" if delta_g else "paths"
    save(dest/f"{prefix}_{lo}_{hi}.csv"," ".join(rows[0]),[list(r.values()) for r in rows])


if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('xml',type=Path)
    arg.add_argument('mesh',type=Path)
    arg.add_argument('dest',type=Path)
    arg.add_argument('cache',type=Path)
    arg.add_argument('--lo',type=int,default=-343)
    arg.add_argument('--hi',type=int,default=343)
    arg.add_argument('--delta-g',type=int,default=0,help='equivalent static payload weight offset in grams')
    a=arg.parse_args()
    collect(a.xml,a.mesh,a.dest,a.cache,a.lo,a.hi,a.delta_g)
