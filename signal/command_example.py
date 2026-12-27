"""Selected example at batch 20, transfer 55, with a common budget and clock."""
from pathlib import Path
from argparse import ArgumentParser
from tempfile import TemporaryDirectory
import io
import subprocess
import numpy as np
from query import prepare,N
import final_panel
from aggregate import save

def run(dest,exe,prices):
    with np.load(dest/'forward.npz') as tape:obs=tape['decisions'][20,55]
    h,b=map(int,obs[1:3])
    grid=final_panel.layouts()
    row,r,i=final_panel.indices()[20,55]
    buf,_=final_panel.histories(grid)
    with TemporaryDirectory() as tmp:
        f=Path(tmp)/'a'
        prepare(f,buf,grid,1<<r,30.5)
        lines=f.read_text('ascii').splitlines()
    env=' '.join(x.split()[1] for x in lines[1:802])
    with np.load(prices) as tab:
        t=io.StringIO()
        np.savetxt(t,tab['route'][0,h],fmt='%.17g')
    head=[f'{h} {b}',t.getvalue(),*lines[1:802],env,env,env,
          f'{grid[row][4]} {r} '+lines[802+row*N+i]]
    raw=subprocess.run([str(exe.resolve())],input=('\n'.join(head)+'\n').encode(),
                       stdout=subprocess.PIPE,check=True).stdout.decode().splitlines()
    rows=[]
    for name,out in zip(('prefix','four'),raw,strict=True):
        x=out.split()
        action=list(map(int,x[13:]))
        pivot,rank,mask=map(int,x[3:6])
        assert mask==action[rank]+(1<<pivot)
        if name=='four':
            assert list(dict.fromkeys(action))==list(obs[14:18])
            assert [int(i) for i in x[3:9]]==list(obs[[11,12,13,9,10,3]])
        for k,a in enumerate(action):
            rows.append((name,*x[:13],k,a))
        print(name,*x,flush=True)
    save(dest/'example.csv','rule remaining_after budget score pivot rank mask y dispatch win len1 len2 len3 len4 x action',rows)

if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    for k in ('dest','exe','prices'):p.add_argument(k,type=Path)
    a=p.parse_args()
    run(a.dest,a.exe,a.prices)
