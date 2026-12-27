"""Equal three-bit comparisons with two addresses and zero relayed bits."""
from pathlib import Path
import argparse
from time import perf_counter
from tempfile import TemporaryDirectory
import subprocess
import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
from query import generate, KINDS, FRESH, confirm, RATES, prepare, N
from aggregate import save, numeric
from summarize import ci

POLICIES=('first','last','fixed')
DIFF=(('first','last'),('first','fixed'),('last','fixed'),('force21','first'),
      ('force12','last'),('fixforce','fixed'),('fixforce12','fixed'),
      ('first','force21_one'),('last','force12_two'),('force21','best3'),
      ('best3','first'),('best3','last'),('first','force12'))


def batches(exe,src,panel,r,mask,input_file,output_file,workers):
    """Restartable, byte-identified layout blocks. Concatenate in original order."""
    exe=exe.resolve()
    h=hashlib.sha256(exe.read_bytes())
    text=input_file.read_bytes()
    h.update(text)
    h.update(f'{r},{mask}'.encode('ascii'))
    directory=src/'partial'/f'{panel}-{r}-{mask}-{h.hexdigest()[:24]}'
    directory.mkdir(parents=True,exist_ok=True)
    lines=text.splitlines(keepends=True)
    header=b''.join(lines[:802])
    size=10*N
    body=lines[802:]
    chunks=range(0,len(body),size)
    def compute(start):
        target=directory/f'{start//N:04d}.csv'
        if target.exists():return start
        scratch=target.with_suffix('.tmp')
        with scratch.open('wb') as g:
            subprocess.run([str(exe),str(r),str(mask)],check=True,stdout=g,
                           input=header+b''.join(body[start:start+size]))
        if len(scratch.read_bytes().splitlines())!=1+mask.bit_count()*len(body[start:start+size]):
            raise ValueError('incomplete result')
        scratch.replace(target)
        return start
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs=[pool.submit(compute,k) for k in chunks]
        for n,f in enumerate(as_completed(jobs),1):
            f.result()
            if n%10==0:print(panel,r,n,'/',len(chunks),'blocks',flush=True)
    with output_file.open('wb') as g:
        for start in chunks:
            with (directory/f'{start//N:04d}.csv').open('rb') as f:
                top=f.readline()
                if not start:g.write(top)
                g.write(f.read())


def run(panel,exe,src,rate,menus,limit,workers):
    buf=generate(panel,limit)
    grid=(confirm.LAYOUT if panel=='original' else FRESH)[:limit]
    start=perf_counter()
    with TemporaryDirectory() as directory:
        folder=Path(directory)
        for r in ([rate] if rate else RATES):
            f=folder/'preview'
            out=folder/'same'
            prepare(f,buf,grid,r,30.5)
            print(panel,r,round(perf_counter()-start,1),'start',flush=True)
            batches(exe,src,panel,r,sum(1<<k for k in menus),f,out,workers)
            data=numeric(out)
            ids=np.arange(limit*N*len(menus))
            k=ids//len(menus)
            assert np.array_equal(data['id'],k%N) and np.array_equal(data['block'],k//N)
            assert np.array_equal(data['kind'],np.asarray(menus)[ids%len(menus)])
            d={key:val.reshape(limit,N,len(menus)) for key,val in data.items()}
            with np.load(src/f'open-{panel}-{r}-12.npz') as a,np.load(src/f'relay-{panel}-{r}.npz') as e:
                for x,y in zip(POLICIES,('force21','force12','fixforce')):
                    v=d[x+'_p']
                    def higher(q,h):
                        if np.min(q-h)<-1e-8:
                            idx=np.unravel_index(np.argmin(q-h),q.shape)
                            raise ValueError((x,y,idx,q[idx],h[idx]))
                    higher(a[y+'_p'][:limit,:,menus],v)
                    higher(v,d['fixed_p'])
                    if x=='fixed':
                        higher(a['fixforce12_p'][:limit,:,menus],v)
                        higher(v,e['fixforce12_two'][:limit,:,menus])
                    higher(v,e[y+('_two' if x=='last' else '_one')][:limit,:,menus])
            print(panel,r,round(perf_counter()-start,1),'done',d['nodes'].max(),
                  [d[x+'_p'].mean(axis=(0,1)) for x in POLICIES],flush=True)
            if limit==1200 and len(menus)==4:
                np.savez_compressed(src/f'separate-{panel}-{r}.npz',**d)


def report(panel,src,out):
    grid=confirm.LAYOUT if panel=='original' else FRESH
    values={}
    for r in RATES:
        with np.load(src/f'open-{panel}-{r}-12.npz') as a,np.load(src/f'relay-{panel}-{r}.npz') as b,\
             np.load(src/f'separate-{panel}-{r}.npz') as c:
            for k in ('force21','force12','fixforce','fixforce12'):
                values.setdefault(k,[]).append((a[k+'_p'],a[k+'_win']))
            for u,k in (('force21','one'),('force12','two')):
                values.setdefault(u+'_'+k,[]).append((b[u+'_'+k],b[u+('_w1' if k=='one' else '_w2')]))
            for k in POLICIES:
                values.setdefault(k,[]).append((c[k+'_p'],c[k+'_win']))
    vals={k:np.stack(q,axis=2) for k,q in values.items()}
    # Shape 2 x 1200 x 3 x 21 x 4. The first axis holds conditional
    # probabilities and realized binary outcomes, in that order.
    mask=vals['first'][0]+1e-11>=vals['last'][0]
    vals['best3']=np.where(mask[None],vals['first'],vals['last'])
    records=[];inputs=[];summary=[]
    out.mkdir(parents=True,exist_ok=True)
    for m,menu in enumerate(KINDS):
        blocks={}
        for k,z in vals.items():
            t=z[...,m]
            summary.append((panel,menu,k,t[0].size,t[0].mean(),int(t[1].sum()),t[1].mean()))
            if k in (*POLICIES,'best3'):
                blocks[k+'_p']=t[0].sum((1,2))
                blocks[k+'_win']=t[1].sum((1,2)).astype(np.uint8)
        for x,y in DIFF:
            dp,dw=vals[x][...,m]-vals[y][...,m]
            inputs.extend([100*dp.mean((1,2)),100*dw.mean((1,2))])
            records.append((panel,menu,x,y,dp.size,100*dp.mean(),100*dw.mean(),
                            int((dp>1e-9).sum()),int((dp< -1e-9).sum()),int((dw>0).sum()),int((dw<0).sum())))
        np.savez_compressed(out/f'separate-{panel}-{menu}.npz',**blocks)
    q=ci(inputs,np.array(grid)[:,1]).reshape(-1,4)
    save(out/f'separate-paired-{panel}.csv','panel menu x y n expected_pp observed_pp better worse wins losses '
         'low high observed_low observed_high',[(*x,*r) for x,r in zip(records,q,strict=True)])
    save(out/f'separate-{panel}.csv','panel menu policy n expected wins observed',summary)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('panel',choices=['original','fresh'])
    p.add_argument('exe',type=Path)
    p.add_argument('src',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--rate',type=int,choices=RATES)
    p.add_argument('--limit',type=int,default=1200)
    p.add_argument('--menu',type=int,nargs='+',choices=range(4),default=list(range(4)))
    p.add_argument('--workers',type=int,default=1)
    p.add_argument('--report',action='store_true')
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    if not a.report:run(a.panel,a.exe,a.src,a.rate,sorted(set(a.menu)),a.limit,a.workers)
    if a.report or not a.rate and a.limit==1200 and len(set(a.menu))==4:report(a.panel,a.src,a.out)
