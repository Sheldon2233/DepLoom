"""Recover the two crossing tests from the actual public Grid B fixture."""
from pathlib import Path
import argparse
import subprocess
from tempfile import TemporaryDirectory
from query import generate,prepare,FRESH
from aggregate import read,save
from itertools import islice
from fixtures import samples,table


def run(exe,out):
    with TemporaryDirectory() as folder:
        t=Path(folder)/'data'
        prepare(t,generate('fresh',199),FRESH[:199],1,30.5)
        with t.open('rb') as a:
            s=subprocess.run([str(exe.resolve())],stdin=a,capture_output=True,check=True)
        raw=Path(folder)/'raw'
        raw.write_bytes(s.stdout)
        q=read(raw)
    out.mkdir(exist_ok=True,parents=True)
    assert q and all(float(x['three'])>float(x['serial']) for x in q)
    _,tr,phase,layout=next(islice(samples('fresh'),198*21,None))
    _,_,pitch,step,_=layout
    m=pitch//2-16
    for row in q:
        for col in ('left','right'):
            mask=int(row.pop(col+'_mask'));i=int(row[col])
            tab=table(pitch,step,phase[i])
            # Only the public sparse pattern selects which support is relevant.
            key=tab.current[(int(tr[i,1])+m)//2]
            assert len(tab.old)==len(set(tab.old))
            a=[tab.old.index(z)*2-m for z,b in tab.pairs if b==key]
            assert len(a)==len(tab.by_now[key])
            ok=sorted(k for j,k in enumerate(a) if mask>>j&1)
            # A threshold on the permitted support may span impossible values.
            assert set(ok)==set(x for x in a if min(ok)<=x<=max(ok))
            row[col+'_min']=min(ok);row[col+'_max']=max(ok)
    save(out/'bridge-trace.csv',' '.join(q[0]),[list(x.values()) for x in q])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('exe',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    run(a.exe,a.out)
