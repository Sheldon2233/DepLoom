"""Fresh layouts and time series for a second queue test (sample D).

Keep all continuation values fitted on A. Change the grid, mask draws, speed
assignment and the batch permutation. Test all four path libraries. Primary
comparison: +/-8 mm, 126 reads, route vs stop. All other caps are sensitivities.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import subprocess
import shutil
import numpy as np
from fixtures import FRESH,confirm,N,RATES
from scene import cases,encode,track
from width import layouts as width_layouts
from query import prepare,KINDS
from aggregate import numeric, save
from independent import batches
from clearance import distances
from stream import H
import wallet
import project

SEED=410783109
ORDER=410783111


def layouts():
    used=set(confirm.LAYOUT)|set(FRESH)|set(width_layouts())
    rng=np.random.default_rng(SEED)
    out=[]
    for i in range(1200):
        while True:
            layout=(int(rng.integers(2)), i%6, 2*int(rng.integers(33,52)),
                    int(rng.integers(14,59)),int(rng.integers(-72,73)))
            if layout not in used:
                break
        used.add(layout)
        out.append(layout)
    return out


def histories(grid):
    buf=[]; tape=[]
    for b,(scatter,w,p,s,u) in enumerate(grid):
        rng=np.random.default_rng([SEED,b,9])
        erase=rng.choice(5,w,replace=False) if scatter else np.arange(w)+rng.integers(6-w)
        for row,tr,_ in cases([SEED,b],1,N,(p,),(s,),shift=u,disabled=erase):
            buf.append(encode((b,*row[1:])).split(' ',12))
            tape.append(track(p)[tr])
    h=np.stack(tape)
    rng=np.random.default_rng([SEED,96])
    p,s=np.array(grid)[:,[2,4]].repeat(N,axis=0).T
    bound=p[:,None]//2-16
    later=[h[:,:,k] for k in range(h.shape[-1])]
    while len(later)<65:
        lo=np.maximum(later[-1]-2,-bound)
        hi=np.minimum(later[-1]+2,bound)
        later.append(lo+2*rng.integers(0,(hi-lo)//2+1))
    return buf,np.stack(later,axis=-1)+((np.arange(-2,3)*p[:,None]-s[:,None])[:,:,None])


def indices():
    rng=np.random.default_rng(ORDER)
    out=np.empty((200,H,3),int)
    slots=np.arange(1200).reshape(200,6)
    for j in range(6):rng.shuffle(slots[:,j])
    for i,a in enumerate(slots):
        out[i,:,0]=np.repeat(a,N)
        out[i,:,1]=rng.integers(3,size=H)
        out[i,:,2]=np.tile(np.arange(N),len(a))
        rng.shuffle(out[i])
    assert np.unique(out[:,:,0]*N+out[:,:,2]).size==25200
    return out


def compute(binary, serial, directory, workers):
    grid=layouts()
    buf,_=histories(grid)
    directory.mkdir(parents=True,exist_ok=True)
    def run(r):
        with TemporaryDirectory() as tmp:
            source=Path(tmp)/'input'
            dst=Path(tmp)/'decisions'
            prepare(source,buf,grid,r,30.5)
            batches(binary,directory,'holdout',r,15,source,dst,workers)
            data=numeric(dst)
            idx=np.arange(len(buf)*4)
            assert np.array_equal(data['kind'],idx%4)
            assert np.array_equal(data['id'],idx//4%N)
            assert np.array_equal(data['block'],idx//(4*N))
            data={k:v.reshape(len(grid),N,4) for k,v in data.items()}
            np.savez_compressed(directory/f'bytes-fresh-{r}.npz',**data)
            with source.open('rb') as f,dst.open('wb') as g:
                subprocess.run([str(serial.resolve()),str(r),'15'],stdin=f,stdout=g,check=True)
            lines=numeric(dst)
            ids=tuple(lines[k].astype(int) for k in ('block','id','kind'))
            assert (lines['p']<=data['raw5_p'][ids]+1.e-9).all()
            assert (lines['p']>=lines['matched']-1.e-9).all()
            assert (lines['p']<=lines['opened']+1.e-9).all()
            np.savez_compressed(directory/f'recycle-fresh-{r}.npz',**lines)
            print('test D',r,len(lines['p']),flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(run,RATES))


def evaluate(src,exe,integrator,dest,name):
    # Reuse exactly the fitted table. Both modules take their data from
    # the explicit holdout directory and the same public trial mapping.
    scratch=src/'holdout'
    dest.mkdir(parents=True,exist_ok=True)
    for label in wallet.TYPES:
        path=src/f'wallet-{name}-{label}.npy'
        shutil.copyfile(path,scratch/path.name)
    wallet.run(scratch,exe,dest,KINDS.index(name),False,order=indices())
    project.run(scratch,integrator,dest,name,order=indices())


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    for k in ('src','dest','binary','serial','wallet','project'):
        p.add_argument(k,type=Path)
    p.add_argument('--workers',type=int,default=2,help='parallel byte jobs per speed')
    p.add_argument('--compute-only',action='store_true')
    p.add_argument('--report',action='store_true')
    p.add_argument('--menu',choices=KINDS)
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    if not a.report:compute(a.binary,a.serial,a.src/'holdout',a.workers)
    if not a.compute_only:
        for name in KINDS:
            if a.menu is None or a.menu==name:evaluate(a.src,a.wallet,a.project,a.dest,name)
        np.savez_compressed(a.dest/'design.npz',index=indices(),layouts=np.asarray(layouts()))
