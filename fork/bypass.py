"""A fixed-height carrier can always cross outside a three-slider bank."""
from panels import *
from geometry import load,emit
import sys
import subprocess

BYPASS={'planar':(141621071,'primary'),'planar2':(141621081,'shifted')}


def outside(p,shift):
    return stroke(3*p//2+16-abs(shift))


def tape(name):
    seed,src=BYPASS[name]
    _,pitches,steps,shifts,times,runs=SETS[src]
    for b,(r,w,p,h,u) in enumerate(product(range(times),range(4),pitches,steps,shifts)):
        pos=int(np.random.default_rng([seed,b,1]).integers(4-w))
        for row,path,ph in cases([seed,b],1,runs,(p,),(h,),lanes=2,hood=w,shift=u,position=pos):
            row=(b,*row[1:])
            yield row,path,ph,(r,w,pos,u)


def create(root,name):
    # Use the per-action extension fields of the generic executable.
    # The fallback now represents the nearer outside lane.
    with (root/(name+'.in')).open('w',encoding='ascii',newline='\n') as f,\
         (root/(name+'.layout')).open('w',encoding='ascii',newline='\n') as g:
        print("block,rep,hood,pos,shift,pitch,step,phases",file=g)
        for row,path,ph,ctx in tape(name):
            r,w,pos,u=ctx
            p=row[2]
            if row[1]==0:
                print(row[0],r,w,pos,u,p,row[3],' '.join(map(str,ph)),sep=',',file=g)
            a,b=row[8]
            fields=encode(row).split()
            fields[10:10]=map(str,[2*outside(p,u)-280,0,3404+4*a,0,3404+4*b])
            print(' '.join(fields),file=f)


def verify(root,name):
    d=load(root,name)
    keys=[z[:-2] for z in d if z.endswith('_r')]
    n=len(d['id'])
    paths0=np.empty((n,3,STEPS+1),int)
    lo=np.empty((n,2,3),int)
    hi=np.empty_like(lo)
    shocks=np.empty(n,int)
    times=np.empty((n,3),int)
    for i,(row,path,ph,ctx) in enumerate(tape(name)):
        p=row[2]
        paths0[i]=track(p)[path]
        assert (d['block'][i],d['id'][i])==row[:2]
        times[i]=[outside(p,ctx[-1]),*row[8]]
        shocks[i]=row[10]
        for j,((l,h,z),k) in enumerate(zip(row[9],row[11])):
            a,b,_=z[k]
            assert l<=a<=paths0[i,j,1]<=b<=h
            lo[i,:,j]=l,a
            hi[i,:,j]=h,b
    idx=np.arange(n)[:,None]
    g,r,first,second,t,w=[np.stack([d[m+'_'+a].astype(int) for m in keys],axis=1)
                           for a in ('g','r','i','j','t','win')]
    assert (np.array_equal(r,(first>=0).astype(int)+(second>=0)) and not
            ((first>=0)&(first==second)).any() and r.max()==2)
    assert abs(np.diff(paths0,axis=2)).max()<=2
    best=np.full_like(g,-1)
    clock=LEAD+12*r
    for a in (0,1):
        h=hi[idx,((first==a)|(second==a)).astype(int),a]
        l=lo[idx,((first==a+1)|(second==a+1)).astype(int),a+1]
        ok=50*d['pitch'][:,None]-100*np.maximum(h,-l)>3404+4*(clock+times[:,a+1,None])
        better=times[idx,best+1]>times[:,a+1,None]
        best=np.where(ok&better,a,best)
    assert np.array_equal(g,best) and np.array_equal(t,clock+T+2*times[idx,g+1])
    assert np.array_equal(t+shocks[:,None]<=520+d['off'][:,None],w)
    # Static exterior proof checked for both sides, including stroke onset.
    edge=1.5*d['pitch']+16
    assert np.allclose(edge-d['pitch']-(.5*d['pitch']-16),32)
    assert X>R
    trip=np.unique(np.column_stack([np.repeat(np.arange(n),len(keys)),g.ravel(),r.ravel()]),axis=0)
    x=X*np.cos(np.pi*np.arange(T+1)/T)
    minimum=np.inf
    for q in range(0,len(trip),512):
        a,b,c=trip[q:q+512].T
        clock=(LEAD+c*12+times[a,b+1])[:,None]+np.arange(T+1)
        level=np.where(b<0,np.where(d['shift'][a]<0,-edge[a],edge[a]),(b-.5)*d['pitch'][a])
        k=1+clock//AGE
        assert k.max()+1<=STEPS
        for j in range(3):
            z=paths0[a,j]
            y0=np.take_along_axis(z,k,axis=1)
            y1=np.take_along_axis(z,k+1,axis=1)
            y=y0+(y1-y0)*(clock%AGE)/AGE+((j-1)*d['pitch'][a]-level)[:,None]
            minimum=min(minimum,float(np.sqrt(y*y+x*x).min()))
    if minimum<=R:raise ValueError(minimum)
    emit(root/(name+'.bypass'),'panel cases methods exterior interior distinct positions min_center_mm violations',
         [(name,n,len(keys),int((g<0).sum()),int((g>=0).sum()),len(trip),
           3*len(trip)*(T+1),round(minimum,6),0)])


def run(root,exe):
    checks=[]
    for name in BYPASS:
        create(root,name)
        for mode in ('evaluate','audit'):
            print(name,mode,flush=True)
            with (root/(name+'.in')).open('rb') as f:
                cmd=[exe,mode,'.025','calibrated']
                if mode=='evaluate':
                    with (root/(name+'.out')).open('wb') as g:
                        subprocess.run(cmd,stdin=f,stdout=g,check=True)
                else:
                    counts=subprocess.check_output(cmd,stdin=f).decode().strip().split(',')
                    checks.append((name,*counts))
        verify(root,name)
    emit(root/'bypass-check.csv','panel cases covered mismatches',checks)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]).resolve())
