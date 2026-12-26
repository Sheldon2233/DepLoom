"""Resident TUD-L strip service. The archive is external to this release."""
from io import BytesIO
from pathlib import Path
from time import perf_counter_ns as now
from zipfile import ZipFile
from statistics import median
import argparse,math,random,zlib
import numpy as np
from PIL import Image
from aggregate import save
from geometry import emit
from scene import DATA

METHODS=('png','zlib','plain','packed')
Q=(1,2,3,5)
COLUMNS=np.rint(np.linspace(0,127,43)).astype(int)

def decode(raw):
    with Image.open(BytesIO(raw)) as im:
        a=np.asarray(im)
        assert a.shape==(480,640) and a.dtype==np.uint16
        return a

def measure(raw,rng):
    frame=decode(raw)
    mid=np.median(frame)
    strips=[frame[:,128*i:128*i+128].tobytes() for i in range(5)]
    parts=[zlib.compress(e,level=6) for e in strips]
    def pack(strip):return np.packbits(strip[240,COLUMNS]>mid).tobytes()
    def read(raw):return pack(np.frombuffer(raw,'<u2').reshape(480,128))
    ready=[read(buf) for buf in strips]
    perm=rng.sample(range(5),5)
    order={(m,k):perm[:k] for m in METHODS for k in Q}
    def service(m,addresses):
        if m=='packed':return b''.join(ready[j] for j in addresses)
        if m=='plain':return b''.join(read(strips[j]) for j in addresses)
        if m=='zlib':return b''.join(read(zlib.decompress(parts[j])) for j in addresses)
        a=decode(raw)
        return b''.join(pack(a[:,j*128:j*128+128]) for j in addresses)
    logs={x:[] for x in order}
    tasks=list(order)
    for rep in range(6):
        rng.shuffle(tasks)
        for key in tasks:
            m,k=key
            addr=order[key]
            t=now()
            result=service(m,addr)
            elapsed=now()-t
            assert result==b''.join(ready[j] for j in addr)
            if rep:logs[key].append(elapsed)
    for key,addr in order.items():
        m,k=key
        n=len(raw) if m=='png' else sum(len({'zlib':parts,'plain':strips,'packed':ready}[m][i]) for i in addr)
        yield m,k,n,*logs[key]

def summarize(root):
    from aggregate import read
    rows=read(root/'storage.csv')
    assert len(rows)==len(Q)*len(METHODS)*576
    out=[]
    for m in METHODS:
        for k in Q:
            sub=[e for e in rows if e['format']==m and int(e['addresses'])==k]
            p=np.array([median(int(e['ns'+str(j)]) for j in range(5)) for e in sub])*.001
            assert len(p)==576 and p.min()>0
            size=np.median([int(e['bytes']) for e in sub])
            out.append((m,k,int(len(p)),size,np.median(p),np.quantile(p,.95),p.max()))
    save(root/'storage-summary.csv','format addresses n median_source_bytes median_us p95_us max_us',out)
    for m,k,n,_,u,q,h in out:
        print(m,k,round(u,3),round(q,3))
        if m=='zlib' and k==1:print('Rounded serial service in ms',math.ceil(u/1000))

def run(root,archive):
    rng=random.Random(2034133)
    def rows():
        with ZipFile(archive) as z:
            names=sorted(e for e in z.namelist() if e.endswith('.png') and '/depth/' in e)
            assert len(names)==576
            for j,name in enumerate(names):
                if j%96==0:print(j,flush=True)
                task=int(name.split('/')[-3])
                frame=int(Path(name).stem)
                raw=z.read(name)
                for case in measure(raw,rng):yield (task,frame,*case)
    emit(root/'storage.csv','object frame format addresses bytes ns0 ns1 ns2 ns3 ns4',rows())
    summarize(root)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('output',type=Path)
    a.add_argument('archive',type=Path)
    opts=a.parse_args()
    opts.output.mkdir(parents=True,exist_ok=True)
    run(opts.output,opts.archive)
