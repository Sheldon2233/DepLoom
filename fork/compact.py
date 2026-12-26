"""Audit the linear selector, the loss bounds, and paired interventions."""
from pathlib import Path
import subprocess,sys
import numpy as np
from confirm import batch,encode_cases,LAYOUT,TRIALS,RATES,ENV
from aggregate import save,numeric,Contrast,CI

def compute(root,exe,file,mode):
    with (root/file).open('rb') as inp,(root/'compact.tmp').open('wb') as out:
        subprocess.run([exe,str(mode)],stdin=inp,stdout=out,check=True)
    return numeric(root/'compact.tmp')

def analyze(name,d,strata,storage,summaries,bands):
    k=d['block'].astype(int)
    n=len(k)
    cases=np.ones(n)
    gap=d['adaptive']-d['fixed']
    cost=d['adaptive']-d['short']
    den=1-d['b']
    div=np.maximum(den,1e-8)
    assert np.all(gap<=den/2+1e-9) and np.all(cost<=d['bound']+1e-9)
    assert np.all(d['fixed']<=d['mask']+1e-9) and np.all(d['locked']<=d['fixed']+1e-9)
    assert np.all(d['bound']<=den/4+1e-9)
    assert np.all(gap>=-1e-9)
    ci=Contrast(strata)
    for pol,ref in [('adaptive','fixed'),('adaptive','short'),('adaptive','neighbor'),('mask','fixed'),('adaptive','locked')]:
        ci.add(pol+'-'+ref,k,cases,d[pol]-d[ref],d[pol+'_win']-d[ref+'_win'])
    ci.add('local-fixed',k,cases,d['local']-d['fixed'],np.zeros(n))
    ci.add('root-fixed',k,cases,d['root']-d['fixed'],np.zeros(n))
    cuts=ci.reduce(None,'')
    for lab,row in cuts.items():
        if lab in ('local-fixed','root-fixed'):row=(*row[:3],None,None,None,*row[6:])
        bands.append((name,lab,*row))
    storage[name+'_strata']=np.asarray(strata)
    storage[name+'_keys']=np.asarray(ci.names)
    storage[name+'_sums']=np.asarray(ci.rows)
    summaries.append((name,n,int(sum(d['full'])),int(sum(d['branch'])),int(sum(gap>1e-9)),
          int(sum(d['changed'])),int(sum(d['exact'])),int(sum(cost>1e-9)),
          d['bound'].max(),d['bound'].mean(),cost.max(),(gap/div).max(),(d['forced']/div).max(),
          (d['bound']/div).max(),(cost/div).max(),*[d[k].mean() for k in
          ('b','free','single','fixed','root','mask','locked','local','neighbor','short','adaptive','er','local_er')],
          *[int(sum(d[k])) for k in ('fixed_win','mask_win','locked_win','short_win','adaptive_win','short_reads')]))
    print(name,'exact certificate',int(sum(d['exact'])),n,'regret',float(cost.max()),flush=True)

def main(root,exe):
    storage={}
    rows=[]
    bands=[]
    def analyze_set(name,d,st):
        analyze(name,d,st,storage,rows,bands)
    for name in ('primary','shifted','three','sixlane','drop30','fast','late'):
        if root.name=='retimed':continue
        d=compute(root,exe,name+'.in',0)
        b=int(d['block'].max()+1)
        analyze_set(name,d,np.arange(b)//75%(b//150))
    records,*_=batch(root)
    strata=np.array([x[1] for x in LAYOUT])
    for kind in ENV:
        data=[]
        for rate in RATES:
            encode_cases(root,records,kind,rate)
            d=compute(root,exe,'trial.in',rate)
            assert np.array_equal(d['block'],np.arange(len(LAYOUT)*TRIALS)//TRIALS)
            with np.load(root/f'job-{kind}-{rate}.npz') as full:
                for key in ('fixed_win','adaptive_win','neighbor_win'):assert np.array_equal(d[key],full[key])
            analyze_set(f'{kind}-{rate*10}',d,strata)
            data.append(d)
        analyze_set(kind,{key:np.concatenate([d[key] for d in data]) for key in data[0]},strata)
    np.savez_compressed(root/'compact-blocks.npz',**storage)
    save(root/'compact.csv','panel n covered branches strict changed certified errors max_bound mean_bound max_loss '
         'max_normalized_gap max_normalized_forced max_normalized_bound max_normalized_loss '
         'b free single fixed root mask locked local neighbor short adaptive er local_er '
         'fixed_win mask_win locked_win short_win adaptive_win short_reads',rows)
    save(root/'compact-strata.csv','panel contrast '+CI,bands)

if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]).resolve())
