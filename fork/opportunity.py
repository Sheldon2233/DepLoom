"""Cross the observed alternatives with the value of a first request.

Descriptive analysis of previously inspected arm histories. Every split
uses only the preview, the clock and the law of the latent measurements.
"""
import numpy as np
from pathlib import Path
import sys
import arm
from compact import compute
from confirm import compile_cases,batch,LAYOUT,RATES
from aggregate import save,Contrast,CI


def main(root,full,compact):
    arm.MINIMUM_MS=160
    sub=root/'retimed'
    records,*_=batch(sub)
    chunks=[]
    for rate in RATES:
        x,_=compile_cases(sub,records,'planar',rate,full)
        part=compute(sub,compact,'trial.in',rate)
        for v in ('fixed','adaptive','neighbor','free'):
            assert np.max(abs(part[v]-x[v+'_p']))<1e-10
        for v in ('local','local_er','mask','mask_win'):
            x['local_p' if v=='local' else 'mask_p' if v=='mask' else v]=part[v]
        chunks.append(x)
    def arr(name):
        return np.concatenate([x[name] for x in chunks])
    unit=arr('block').astype(int)
    ci=Contrast(np.array([z[1] for z in LAYOUT]))
    initial=arr('free_p')
    short=arr('free_g')>=0
    no=arr('openers')==0
    at_risk=(initial>1e-9)&(initial<1-1e-9)
    groups={'all':np.ones_like(no),'at_risk':at_risk,'late':initial<=1e-9,'certain':initial>=1-1e-9,
            'positive':initial>1e-9,'interior':short,'outside':~short,'no_opener':no,
            'risk_no_opener':at_risk&no,'risk_has_opener':at_risk&~no,
            'risk_outside_no_opener':at_risk&~short&no,'risk_interior':at_risk&short}
    # Partition each clock stratum by the already available route and
    # whether a single purchase could unlock a faster pass. Retain empties.
    cells=[]
    for label in ('late','at_risk','certain'):
        for path in ('interior','outside'):
            for info,predicate in [('none',no),('some',~no)]:
                tag=label+'-'+path+'-'+info
                g=groups[label]&groups[path]&predicate
                cells.append((tag,int(g.sum())))
                if g.any():groups[tag]=g
    assert sum(v for _,v in cells)==len(no)
    assert np.allclose(arr('neighbor_p')[no],arr('adaptive_p')[no],rtol=0,atol=1e-10)
    assert np.all(arr('gate_i')[no]<0) and np.all(arr('opening_i')[no]<0)
    assert np.allclose(arr('adaptive_p')[groups['certain']],1)
    total=(arr('adaptive_p')-arr('fixed_p')).sum()
    rows=[];pairs=[]
    for label,g in groups.items():
        def avg(s):return arr(s)[g].mean()
        effect=arr('adaptive_p')-arr('fixed_p')
        rows.append((label,int(g.sum()),len(set(unit[g])),*[avg(tag+'_p') for tag in
                    ('free','gate','opening','fixed','local','fixedroot','mask','sides','neighbor','parallel','adaptive','always_fixed','always_adapt')],
                    *[avg(tag+'_er') for tag in ('fixed','local','adaptive')],
                    int((arr('adaptive_i')[g]>=0).sum()),int(arr('silent')[g].sum()),effect[g].sum()/total))
        for a,b in [('adaptive','fixed'),('local','fixed'),('always_adapt','always_fixed'),
                    ('adaptive','neighbor'),('adaptive','gate'),('adaptive','opening'),('mask','fixed'),
                    ('adaptive','sides'),('adaptive','parallel'),('adaptive','free')]:
            k=label+'.'+a+'.'+b
            d=arr(a+'_p')-arr(b+'_p')
            r=(arr(a+'_win')-arr(b+'_win')) if a!='local' else np.zeros(len(g))
            ci.add(k,unit,g,d*g,r*g)
            w=[None,None] if a=='local' else [int((r[g]>0).sum()),int((r[g]<0).sum())]
            pairs.append((k,label,a,b,int(g.sum()),*w))
    dist=ci.reduce(root,'opportunity',True)
    contrasts=[]
    for k,label,a,b,n,w,l in pairs:
        vals=dist[k]
        if a=='local':vals=(*vals[:3],None,None,None,*vals[6:])
        contrasts.append((label,a,b,n,w,l,*vals))
    save(root/'opportunity.csv','group n layouts free gate opening fixed local fixedroot mask sides neighbor parallel adaptive always_fixed always_adapt fixed_er local_er adaptive_er starts silent share',rows)
    save(root/'opportunity-gaps.csv','group policy reference n wins losses '+CI,contrasts)
    save(root/'opportunity-cells.csv','cell n',cells)
    print('Disjoint cells:',cells,flush=True)


if __name__=='__main__':
    main(*(Path(s).resolve() for s in sys.argv[1:]))
