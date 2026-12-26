"""Generate the conditioning law and actual paired trials of three transfers."""
from panels import *
import sys

SEEDS={'primary':21070511,'shifted':23110031}
TRIALS=128
TYPES=8
OFF=tuple(range(-600,121,120))


def line(name,k):
    seed=SEEDS[name]
    _,pitches,steps,shifts,*_=SETS[name]
    rng=np.random.default_rng(np.random.SeedSequence([seed,k]))
    hood=k%6
    p=int(rng.choice(pitches))
    step=int(rng.choice(steps))
    shift=int(rng.choice(shifts))
    context=[]
    for u in range(3*TYPES):
        pos=int(rng.integers(6-hood))
        row,path,ph=next(cases([seed,k,u,2],1,1,(p,),(step,),hood=hood,shift=shift,position=pos))
        context.append(row)
    # Each draw below corresponds to one order. The outer code dynamically
    # updates only the known time and number of remaining credits. Each
    # type is sampled before its historical return, which remains hidden.
    draws=rng.integers(TYPES,size=(len(OFF),TRIALS,3))
    tapes=rng.random(size=(len(OFF),TRIALS,3,5))
    noise=rng.integers(-120,121,size=(len(OFF),TRIALS))
    x=np.zeros((len(OFF),TRIALS,3,6),dtype=int)
    x[:,:,:,0]=draws
    for stage in range(3):
        for z in range(TYPES):
            m=draws[:,:,stage]==z
            row=context[stage*TYPES+z]
            for a,(_,_,law) in enumerate(row[9]):
                cdf=np.cumsum([w for l,h,w in law])
                x[:,:,stage,a+1][m]=np.searchsorted(cdf,tapes[:,:,stage,a][m]*cdf[-1],side='right')
    return (k,hood,p,step,shift),context,np.concatenate([noise[:,:,None],x.reshape(len(OFF),TRIALS,-1)],axis=-1)


def make(root,name):
    root.mkdir(parents=True,exist_ok=True)
    with (root/(name+'.line')).open('w',encoding='ascii',newline='\n') as f:
        for k in range(120):
            tag,context,tapes=line(name,k)
            print(*tag,TRIALS,file=f)
            for row in context:print(encode(row),file=f)
            np.savetxt(f,tapes.reshape(-1,tapes.shape[-1]),fmt='%d')


if __name__=='__main__':
    for name in SEEDS:
        make(Path(sys.argv[1]),name)
