"""Regenerate the decisions shown in the figures from the public fixture seed."""
from tempfile import TemporaryDirectory
from pathlib import Path
import csv
import argparse
import subprocess
from query import generate, prepare, confirm, KINDS, N
from fixtures import samples, arm
from aggregate import save


def run(exe,dest):
    grid=confirm.LAYOUT
    buf=generate('original',len(grid))
    cases=[(542,3,2,0),(542,17,2,0),(370,7,1,1),(399,7,2,1),(984,14,2,1)]
    keep={(b,i) for b,i,_,_ in cases}
    raw={(r[0],r[1]):(r,tr) for r,tr,_,_ in samples('original') if (r[0],r[1]) in keep}
    W=[];seen=[]
    with TemporaryDirectory() as tmp:
        for rate in (1,2):
            src=Path(tmp)/'input'
            prepare(src,buf,grid,rate,30.5)
            for b,i,r,k in cases:
                if r!=rate:continue
                with src.open('rb') as f:
                    code=subprocess.check_output([str(exe.resolve()),str(rate),str(b),str(i),str(k)],stdin=f)
                data=list(csv.reader(code.decode('ascii').splitlines()))
                header=data[0]
                row,tr=raw[b,i]
                obs=120+row[10]
                for line in data[1:]:
                    W.append((b,i,10*r,KINDS[k],*line))
                for line in data[1:]:
                    z=dict(zip(header,line,strict=True))
                    if int(z['observed']):
                        clock=int(z['finish'])
                        limit=int(buf[b*N+i][6])+arm.clock(0,arm.outer(row[2],4,grid[b][-1]))-360
                        seen.append([b,i,10*r,KINDS[k],z['method'],z['site'],z['partner'],*tr[:,0],
                                     *row[11],clock,obs,clock+obs,limit,z['y']])
    save(dest/'codebooks.csv','block id speed_mm_s menu '+' '.join(header),W)
    save(dest/'examples.csv','block id speed_mm_s menu method i j x0 x1 x2 x3 x4 z0 z1 z2 z3 z4 '
         'arm_end service total due crossing_mm',seen)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('exe',type=Path)
    p.add_argument('dest',type=Path)
    a=p.parse_args()
    run(a.exe,a.dest)
