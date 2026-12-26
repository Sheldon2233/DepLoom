"""Check every emitted branch of the exact lazy index, then benchmark it."""
from pathlib import Path
import csv,subprocess,sys
import numpy as np
from aggregate import save
from confirm import batch,encode_cases
import arm

def main(root,exe):
    arm.MINIMUM_MS=160
    sub=root/'retimed'
    events=[]
    timings=[]
    def run(label,src,r=0,w=0):
        print('Lazy',label,flush=True)
        with src.open('rb') as inp:
            a=subprocess.run([exe,str(r),str(w)],stdin=inp,capture_output=True,text=True)
        if a.returncode:raise ValueError((label,a.stderr))
        if not w:events.append([label,*a.stderr.strip().split(',')])
        for t in a.stdout.strip().splitlines():timings.append([label,*t.strip().split(',')])
    for name in ('primary','shifted','sixlane','drop30'):
        run(name,root/(name+'.in'))
    records,*_=batch(sub)
    for rate in (1,2,4):
        encode_cases(sub,records,'planar',rate)
        run('planar-'+str(rate*10),sub/'trial.in',rate)
    for w in (16,32,64):run('synthetic-'+str(w),root/'primary.in',0,w)
    save(root/'lazy-check.csv','panel cases certain new_rank_cases total_rankings remote_branches changed_baseline unresolved_branches neighbor_losses short_losses neighbor_mean_regret',events)
    save(root/'lazy-timing.csv','panel rep method n median_ns p95_ns p99_ns',timings)
    summary=[]
    for j in sorted({(t[0],t[2]) for t in timings}):
        seen=[a[3:] for a in timings if (a[0],a[2])==j]
        assert len(seen)==8
        summary.append([*j,*np.median(np.asarray(seen,float),axis=0)])
    save(root/'lazy-summary.csv','panel method n median_ns p95_ns p99_ns',summary)

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]).resolve())
