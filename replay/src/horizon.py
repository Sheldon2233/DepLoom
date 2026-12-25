"""First failed 1 ms check on the rail. 81 denotes beyond the 40-80 ms window."""
import numpy as np
import geometry as g

LO=40
HI=80
SENTINEL=HI+1
def expiry(curve,speed=g.SPEED,buffer=g.BUFFER):
    # Rail distance to the closed inflated contact interval at each sweep sample.
    rad=g.DISTANCE+buffer
    dx=np.abs(g.OFFSET-curve[:,0])
    valid=dx<=rad
    if not valid.any():return np.full(g.N,np.inf)
    half=np.sqrt(rad**2-dx[valid]**2)
    sep=np.maximum(0,np.abs(g.Y[:,None]-curve[None,valid,1])-half[None,:])
    return (sep/speed-g.TICKS[valid][None,:]).min(axis=1)

def deadline_table(sweeps=g.LIFT,hold=g.HOLD,speed=g.SPEED,buffer=g.BUFFER):
    raw=np.stack([np.minimum(expiry(s,speed,buffer),expiry(hold,speed,buffer)) for s in sweeps],axis=1)
    # First integer millisecond at which a strict clearance margin no longer holds.
    return np.ceil(np.clip(raw,LO,SENTINEL)).astype(np.int16)

CUT=deadline_table()
