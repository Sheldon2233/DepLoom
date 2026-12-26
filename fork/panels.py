"""Balanced panels. Do not pass the scenario suffix to a planner."""
from scene import *
from itertools import product

OFFSET=(-240,-180,-120,-60,0,60,120)
SETS={
    'development':(5831041,(64,72,80,88,96),(16,32,48),(-80,-40,0,40,80),1,14),
    'primary':(11759191,(64,72,80,88,96),(16,32,48),(-80,-40,0,40,80),2,42),
    'shifted':(13249777,(68,76,84,92,100),(20,36,52),(-90,-45,0,45,90),2,42),
}
FOLLOW={
    'fast':dict(fee=2),'six':dict(fee=6),'slow':dict(fee=24),'late':dict(fee=40),
    'fixedtime':dict(jitter=0),'coarse':dict(old=12),
    'drop10':dict(blackout=10),'drop30':dict(blackout=30),'drop50':dict(blackout=50),
    'scattered':dict(scattered=True),'biased':dict(law=1),'three':dict(lanes=3),'sixlane':dict(lanes=6)
}
def panel(name):
    params=dict(FOLLOW.get(name,{}))
    scattered=params.pop('scattered',False)
    loss=params.pop('blackout',0)
    seed,pitches,steps,offsets,times,runs=SETS.get(name,SETS['primary'])
    L=params.get('lanes',4)
    b=0
    for rep,hood,p,step,shift in product(range(times),range(L+2),pitches,steps,offsets):
        rng=np.random.default_rng(np.random.SeedSequence([seed,b,1]))
        pos=int(rng.integers(L+2-hood))
        erase=np.random.default_rng(np.random.SeedSequence([seed,b,9]))
        ids=None
        if scattered:
            ids=sorted(rng.choice(L+1,hood,replace=False).tolist())
            pos=sum(1<<j for j in ids)
        for row,path,phases in cases([seed,b],1,runs,(p,),(step,),hood=0 if scattered else hood,
                                     disabled=ids,
                                     shift=shift,position=pos,**params):
            if loss:
                masks=erase.integers(100,size=L+1)<loss
                results=[]
                returns=[]
                for j,((lo,hi,obs),z) in enumerate(zip(row[9],row[11])):
                    w=sum(m for _,_,m in obs)
                    more=tuple((a,c,m*(100-loss)) for a,c,m in obs)+((lo,hi,loss*w),)
                    results.append((lo,hi,more))
                    returns.append(len(obs) if masks[j] else z)
                row=(*row[:9],results,row[10],returns)
            row=(b,)+row[1:]
            yield row,path,phases,(rep,hood,pos,shift)
        b+=1


def write(root,name):
    path=Path(root)
    path.mkdir(parents=True,exist_ok=True)
    with (path/(name+'.in')).open('w',encoding='ascii',newline='\n') as f,\
         (path/(name+'.layout')).open('w',encoding='ascii',newline='\n') as g:
        print("block,rep,hood,pos,shift,pitch,step,phases",file=g)
        for row,path,phases,ctx in panel(name):
            if row[1]==0:
                print(row[0],*ctx,row[2],row[3],' '.join(map(str,phases)),sep=',',file=g)
            print(encode(row),file=f)


if __name__=='__main__':
    import sys
    for name in sys.argv[2:]:
        if name not in SETS and name not in FOLLOW:
            raise ValueError(name)
        write(sys.argv[1],name)
