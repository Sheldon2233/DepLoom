"""Prepare paired tables. The resampling unit is a fixture layout."""
import argparse
from pathlib import Path
import numpy as np
from fixtures import N, RATES, FRESH, confirm
from aggregate import weights, save, B, SEED
from query import KINDS

PANELS=('original','fresh')
TOL=1e-9
# Name, treatment and comparator. Entries marked * also have released
# layout totals. Comparisons are descriptive and share the same bootstrap draws.
DIFF=[
    ('allocation*','force21','force12'),('address*','force21','fixforce'),
    ('fixed_allocation*','fixforce','fixforce12'),('late_address*','force12','fixforce12'),
    ('flexible_fixed*','force21','bestFixedM'),('flexible_order','bestM','force21'),
    ('one_more_early','force21','m11'),('one_more_late','force12','m11'),
    ('early_vs_more_late','force21','m1r'),('raw_cost','mrr','force21'),
    ('stop*','free21','free12'),('stop_address*','free21','fix21'),
    ('stop_fixed*','free21','bestFixed'),('stop_flexible','best','free21'),
    ('stop_late_address','free12','fix12'),('stop_fixed_order','fix21','fix12'),
    ('vs_equal_rank*','free21','equal'),('vs_balanced*','free21','balanced'),
    ('vs_quantiles','free21','other'),('stop_raw*','brr','free21'),
    ('one_more_early_stop','free21','free11'),('one_more_late_stop','free12','free11'),
    ('stop_vs_more_late*','free21','b1r'),('stop_extra_late','free22','free21'),
    ('three_first','free21','free3'),('early_cut','free21','b21'),('two_cut','free3','three'),
    ('forced_cut','force21','m21'),('full_vs_one_bit_last','brr','br1'),
    ('gating','free21','force21'),('raw_gating','brr','mrr')]
PAIRS=['force21','force12','fixforce','fixforce12','mrr','m11','m1r','free21','free12',
       'fix21','fix12','brr','b1r','free11','free3','br1','free22','equal','balanced','other',
       'bestFixedM','bestFixed','bestM','best']
COLUMNS=('p','er','bits','win','t','i','j')


def load(src,cohort,fee=12,include_open=True):
    d={}
    for name in ('bits','open') if include_open else ('bits',):
        for rate in RATES:
            with np.load(src/f'{name}-{cohort}-{rate}-{fee}.npz') as a:
                for k in a.files:
                    if k.split('_')[-1] not in COLUMNS:continue
                    d.setdefault(k,[]).append(a[k])
    d={k:np.stack(v,axis=1) for k,v in d.items()}
    if include_open:
        # Preview-only upper envelope. Ties favor 2+1, then fewer purchases.
        # Never inspect realized success or hidden motion to pick a code.
        for tag,x,y in [('bestM','force21','force12'),('bestFixedM','fixforce','fixforce12'),
                        ('best','free21','free12'),('bestFixed','fix21','fix12')]:
            diff=d[x+'_p']-d[y+'_p']
            take=(diff>1e-11)|((np.abs(diff)<=1e-11)&(d[x+'_er']<=d[y+'_er']+1e-11))
            for k in COLUMNS:
                d[tag+'_'+k]=np.where(take,d[x+'_'+k],d[y+'_'+k])
    for k,v in d.items():
        assert v.shape==(1200,3,21,4),(k,v.shape)
    return d


def ci(samples,strata):
    n=len(strata)
    z=weights(tuple(strata))
    m=np.column_stack(samples).astype(float)
    y=np.empty((B,m.shape[1]))
    for i in range(0,B,500):
        y[i:i+500]=(z[i:i+500].astype(float)@m)/n
    return np.percentile(y,[2.5,97.5],axis=0).T


def crunch(src,out,cohort,save_blocks=True):
    out.mkdir(exist_ok=True,parents=True)
    d=load(src,cohort)
    grid=np.asarray(confirm.LAYOUT if cohort=='original' else FRESH)
    strata=grid[:,1]
    allrows=[];pairs=[];inputs=[];checks=[]
    methods=sorted(k[:-2] for k in d if k.endswith('_p'))
    for m,kind in enumerate(KINDS):
        for r in (-1,0,1,2):
            speed=0 if r<0 else RATES[r]*10
            def select(x,k):
                v=d[x+'_'+k][:,:,:,m]
                return v if r<0 else v[:,r:r+1]
            for tag in methods:
                p,reads,bits,w,time,i,j=(select(tag,k) for k in COLUMNS)
                before=(i<0)
                single=(i>=0)&(j<0)
                more=(j>=0)
                allrows.append([cohort,kind,speed,tag,p.size,p.mean(),int(w.sum()),w.mean(),
                                 reads.mean(),bits.mean(),time.mean(),before.mean(),single.mean(),more.mean()])
            if speed:continue
            block={'grid':grid.astype(np.int16)}
            for tag in PAIRS:
                for x in ('p','win','er','bits'):
                    a=select(tag,x).sum((1,2),dtype=np.float64)
                    block[tag+'_'+x]=a if x in ('p','er') else a.astype(np.int16)
            for h,x,y in DIFF:
                dp=select(x,'p')-select(y,'p')
                dw=select(x,'win').astype(int)-select(y,'win')
                de=select(x,'er')-select(y,'er')
                db=select(x,'bits')-select(y,'bits')
                positive=dp>TOL
                negative=dp < -TOL
                tag=h.removesuffix('*')
                if h.endswith('*'):
                    for name,a in zip(('better','worse','wins','losses'),(positive,negative,dw>0,dw<0)):
                        block[tag+'_'+name]=a.sum((1,2)).astype(np.uint8)
                pairs.append([cohort,kind,tag,x,y,dp.size,
                              100*dp.mean(),100*dw.mean(),de.mean(),db.mean(),
                              positive.sum(),negative.sum(),(dw>0).sum(),(dw<0).sum(),
                              dp.max()*100,dp.min()*100])
                inputs.extend((100*dp.mean((1,2)),100*dw.mean((1,2))))
            if save_blocks:np.savez_compressed(out/f'blocks-{cohort}-{kind}.npz',**block)
            for x,y in [('free21','b21'),('free3','three'),('force21','m21')]:
                delta=select(x,'p')-select(y,'p')
                assert delta.min()>=-TOL
                for b,r0,h in np.argwhere(delta>TOL):
                    checks.append((cohort,kind,x,y,b,RATES[r0]*10,h,delta[b,r0,h]*100))
    limits=ci(inputs,strata).reshape(-1,4)
    for row,c in zip(pairs,limits,strict=True):row.extend(c)
    save(out/f'scores-{cohort}.csv','panel menu speed_mm_s method n expected win_count observed '
         'expected_reads observed_bits mean_finish_ms zero_reads one_read two_reads',allrows)
    save(out/f'paired-{cohort}.csv','panel menu contrast x y n expected_pp observed_pp d_reads d_bits '
         'better worse wins losses peak_pp trough_pp low high observed_low observed_high',pairs)
    save(out/f'cuts-{cohort}.csv','panel menu exact contiguous block speed_mm_s id expected_pp',checks)
    # Interaction separates response placement from address adaptation.
    # I=(A21-F21)-(A12-F12)=(A21-A12)-(F21-F12).
    rows=[];values=[]
    for flag,axs in [('mandatory',('force21','force12','fixforce','fixforce12')),
                     ('optional',('free21','free12','fix21','fix12'))]:
        for k,kind in enumerate(KINDS):
            a,b,c,e=[d[t+'_p'][:,:,:,k] for t in axs]
            delta=100*(a-b-c+e)
            rows.append([cohort,flag,kind,100*(a-b).mean(),100*(c-e).mean(),
                         100*(a-c).mean(),100*(b-e).mean(),delta.mean()])
            values.append(delta.mean((1,2)))
    for row,z in zip(rows,ci(values,strata),strict=True):row.extend(z)
    save(out/f'interactions-{cohort}.csv','panel purchase menu adaptive_order_pp fixed_order_pp '
         'address21_pp address12_pp interaction_pp low high',rows)
    print(cohort,len(pairs),'paired comparisons',len(checks),'cuts',flush=True)


def sensitivity(src,out):
    rows=[];inputs=[]
    for fee in (1,12,30):
        d=load(src,'fresh',fee,False)
        for k,kind in enumerate(KINDS):
            for x,y in [('m21','m12'),('b21','b12'),('b21','f21'),('brr','b21')]:
                a,b=[d[s+'_p'][:,:,:,k] for s in (x,y)]
                r,u=[d[s+'_er'][:,:,:,k] for s in (x,y)]
                rows.append([fee,kind,x,y,a.mean(),b.mean(),100*(a-b).mean(),r.mean(),u.mean()])
                inputs.append(100*(a-b).mean((1,2)))
    for row,z in zip(rows,ci(inputs,np.array(FRESH)[:,1]),strict=True):row.extend(z)
    save(out/'latency.csv','fee_ms menu x y x_prob y_prob expected_pp x_reads y_reads low high',rows)


def auxiliary(src,out):
    rows=[]
    for label in ('original','fresh','fresh-lift'):
        with np.load(src/(label+'-traces.npz')) as data:
            names=list(data['fields'])
            for k,menu in enumerate(data['menus']):
                vals=data['values'][:,k]
                for j in (-1,0,1,2):
                    x=vals if j<0 else vals[:,j:j+1]
                    rows.append([label,menu,0 if j<0 else RATES[j]*10,int(np.prod(x.shape[:-1])),
                                 *x.mean(axis=(0,1,2))])
    save(out/'fields.csv','panel menu speed_mm_s count '+' '.join(names),rows)
    rows=[]
    for label in PANELS:
        with np.load(src/('policy-'+label+'.npz')) as data:
            vals=data['values'];names=list(data['fields'])
            for j in (-1,0,1,2):
                x=vals if j<0 else vals[:,j:j+1]
                rows.append([label,0 if j<0 else RATES[j]*10,int(np.prod(x.shape[:-1])),
                             int(x[:,:,:,names.index('fragile')].sum()),*x.mean(axis=(0,1,2))])
    save(out/'subset.csv','panel speed_mm_s n fragile_count '+' '.join(names),rows)


def binary(src,out):
    rows=[]
    for c in PANELS:
        s={}
        for rate in RATES:
            with np.load(src/f'questions-{c}-{rate}.npz') as data:
                for k in data.files:
                    if k.endswith(('_p','_er')):s.setdefault(k,[]).append(data[k])
        for q in sorted(k[:-2] for k in s if k.endswith('_p')):
            for j,name in enumerate(KINDS):
                p,er=[np.stack(s[q+'_'+z],axis=1)[:,:,:,j] for z in ('p','er')]
                rows.append([c,name,q,p.size,p.mean(),er.mean()])
    save(out/'binary.csv','panel menu method n expected expected_reads',rows)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('nominal',type=Path)
    a.add_argument('guarded',type=Path)
    a.add_argument('fields',type=Path)
    a.add_argument('out',type=Path)
    a.add_argument('--no-latency',action='store_true')
    x=a.parse_args()
    for c in PANELS:
        crunch(x.guarded,x.out/'guarded',c)
        crunch(x.nominal,x.out/'nominal',c,False)
    auxiliary(x.fields,x.out)
    binary(x.nominal,x.out)
    if not x.no_latency:sensitivity(x.guarded,x.out)
