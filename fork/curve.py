"""Check the sharp success envelope on every transfer. No realized outcomes used."""
from pathlib import Path
import subprocess,sys
import numpy as np
from confirm import batch,encode_cases
from aggregate import save
from panels import SETS,FOLLOW
from bypass import BYPASS
import arm


def main(root,exe):
    arm.MINIMUM_MS=160
    out=[]
    empirical={}
    def run(name,src,rate=0):
        with src.open('rb') as inp:
            p=subprocess.run([exe,str(rate)],stdin=inp,stdout=subprocess.PIPE,check=True)
        mat=np.fromstring(p.stdout,sep=' ').reshape(-1,7)
        assert len(mat)>0 and np.isfinite(mat).all()
        b=mat[:,0]
        for off,mode in [(1,'stop'),(4,'forced')]:
            f,a,t=mat[:,off:off+3].T
            c=np.divide(f-b,1-b,where=b<1-1e-10,out=np.zeros_like(f))
            bound=np.minimum(1,f+2*c*(1-f))
            assert np.all(a>=f-2e-9) and np.all(a<=t+2e-9) and np.all(t<=bound+2e-9)
            ids=b<1-1e-10
            ef=c[ids]
            ea=(a[ids]-b[ids])/(1-b[ids])
            out.append((name,mode,len(a),len(ea),int(np.count_nonzero(a-f>1e-9)),b.mean(),f.mean(),a.mean(),t.mean(),
                        bound.mean(),float((ea-ef).max(initial=0)),(ea-ef).mean() if len(ea) else 0.0))
        if name.startswith('arm-'):empirical[name]=mat
    for name in (*SETS,*FOLLOW):run(name,root/(name+'.in'))
    for name in BYPASS:run('bypass-'+name,root/(name+'.in'),4)
    records,*_=batch(root/'retimed')
    for rate in (1,2,4):
        encode_cases(root/'retimed',records,'planar',rate)
        run('arm-'+str(rate*10),root/'retimed'/'trial.in',rate)
    np.savez_compressed(root/'curve.npz',**empirical)
    save(root/'curve.csv','panel mode n nondegenerate strict b f a local_bound curve_bound max_scaled_gap mean_scaled_gap',out)


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]).resolve())
