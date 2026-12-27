"""Forward-only replay of the public E sequence at 126 credits, including times."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
import io
import subprocess
import numpy as np
from query import prepare,N
import final_panel
from aggregate import save
from stream import H

def check(a,ref):
    assert a.shape==(200,H,21)
    assert (a[:,:,0]==np.arange(200)[:,None]).all()
    assert (a[:,:,1]==np.arange(H)[::-1]).all()
    assert np.array_equal(a[:,:,3:11],ref)
    assert (a[:,:,2]==H-np.cumsum(ref[:,:,1],axis=1)+ref[:,:,1]).all()
    serial=a[:,:,5].astype(bool)
    assert np.array_equal(serial,a[:,:,11]>=0)
    assert np.all(a[:,:,18:]>0)
    book=a[:,:,14:18].astype(int)
    piv=a[:,:,11].astype(int)
    mask=a[:,:,13].astype(int)
    assert np.array_equal(np.bitwise_count(mask),ref[:,:,1])
    assert np.all((book[serial]>=0).any(-1)) and np.all(book[~serial]<0)
    bit=1<<piv[serial]
    assert np.all((mask[serial]&bit)==bit)
    assert np.all((book[serial]==(mask[serial]^bit)[:,None]).any(-1))
    for w in book[serial].T:
        assert np.all((w<0)|((w&bit)==0))
    dur=np.median(a[:,:,18:],axis=2)/1000
    rows=[]
    for k,v in [('all',dur),('serial',dur[serial]),('parallel_or_skip',dur[~serial])]:
        rows.append((k,v.size,*np.percentile(v,[50,95,99]),v.max(),(v>40).sum()))
    return rows

def run(dest,exe,prices):
    grid=final_panel.layouts()
    ids=final_panel.indices()
    buf,_=final_panel.histories(grid)
    with TemporaryDirectory() as tmp:
        f=Path(tmp)/'input'
        env=[]
        for rate in (1,2,4):
            prepare(f,buf,grid,rate,30.5)
            lines=f.read_text('ascii').splitlines()
            env.append(' '.join(a.split()[1] for a in lines[1:802]))
        t=io.StringIO()
        with np.load(prices) as file:np.savetxt(t,file['route'][0,:-1],fmt='%.17g')
        text=['200 126 252',t.getvalue(),*lines[1:802],*env]
        for j,group in enumerate(ids):
            text.append(str(j))
            for b,r,i in group:
                text.append(f'{grid[b][4]} {r} '+lines[802+b*N+i])
        raw=subprocess.run([str(exe.resolve())],input=('\n'.join(text)+'\n').encode('ascii'),
                           stdout=subprocess.PIPE,check=True)
        a=np.fromstring(raw.stdout,sep=' ').reshape(200,H,21)
    with np.load(dest/'menus-route.npz') as ref:
        rows=check(a,ref['tapes'][:,2,1])
    np.savez_compressed(dest/'forward.npz',decisions=a[:,:,:18].astype(np.int16),us=a[:,:,18:])
    save(dest/'forward.csv','method n p50_ms p95_ms p99_ms max_ms over40',rows)
    print(rows,flush=True)

if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    for a in ('dest','exe','prices'):p.add_argument(a,type=Path)
    a=p.parse_args()
    run(a.dest,a.exe,a.prices)
