"""A posteriori common dynamics calibration, using only motion primitives."""
from servo import *
import subprocess


@lru_cache(None)
def bound(freq,a):
    x,add,_=simulate(freq,a,False)
    assert add<=PAD
    # Conservative interval bound on chord depth, transverse tracking error
    # and motion of the exogenous obstacle for the linear interpolation of
    # two adjacent simulated positions. Round outwards to .01 mm.
    left,right=x[:-1],x[1:]
    nearest=np.where(left[:,0]*right[:,0]<=0,0,np.minimum(abs(left[:,0]),abs(right[:,0])))
    dev=np.maximum(abs(left[:,1]-a),abs(right[:,1]-a))
    live=np.flatnonzero(nearest<=R)
    gap=np.sqrt(R*R-nearest[live]**2)+dev[live]+V*(live+1)
    return add,ceil(float(gap.max())*100)


def make(root,name,freq):
    base=root/f'{name}.in'
    shift=np.loadtxt(root/f'{name}.layout',delimiter=',',skiprows=1,usecols=(4,)).astype(int)
    lift,high,_=simulate(freq,0,True)
    assert high<=PAD and (lift[np.abs(lift[:,0])<=32,2]>26).all()
    table={}
    with base.open(encoding='ascii') as f,(root/f'{name}-{freq}.in').open('w',encoding='ascii',newline='\n') as g:
        for line in f:
            fields=line.strip().split(' ',12)
            if len(fields)!=13 or fields[4]!='4':raise ValueError(line[:120])
            block=int(fields[0])
            p=int(fields[2])
            if block not in table:
                coef=[high]
                for j in range(4):
                    a=int((j-1.5)*p-shift[block])
                    assert stroke(a)==int(fields[8+j])
                    coef.extend(bound(freq,a))
                table[block]=' '.join(map(str,coef))
            g.write(' '.join(fields[:12]+[table[block],fields[12]])+'\n')


def run(root,exe,name):
    for freq in FREQ:
        make(root,name,freq)
        with (root/f'{name}-{freq}.in').open('rb') as f,(root/f'{name}-{freq}.out').open('wb') as out:
            subprocess.run([exe,'sensitivity','.025','calibrated'],stdin=f,stdout=out,check=True)
        print(name,freq,flush=True)
    vals,c=check(root,name,True)
    emit(root/(name+'-calibrated.csv'),
         'panel omega block hood method tasks done wins losses extra_ms unsettled contact reserve peak_mm',vals)
    emit(root/(name+'-calibrated-check.csv'),'panel omega type reads case side_mm max_difference_mm',c)


if __name__=='__main__':
    for name in ('primary','shifted'):
        run(Path(sys.argv[1]),Path(sys.argv[2]).resolve(),name)
