"""Continuous-position check of the two carton histories and the distinct 38 mm example.

From replay run python -B src/carton_intervals.py --input inputs --out results.
The recorded tile addresses are fixed. We recompute the compatible positions
and gaps independently, without importing the planner or its deadline table.
"""
import argparse
import csv
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def interval(rays,lo,hi):
    """One interval for these examples. A hit includes both edges, a miss excludes both."""
    closed_lo=closed_hi=True
    for s,bit in sorted(rays,key=lambda p:-p[1]):
        a,b=s-33,s+33
        if bit:
            if a>lo: lo,closed_lo=a,True
            if b<hi: hi,closed_hi=b,True
        elif b<lo or a>hi:
            continue
        elif a<=lo:
            lo,closed_lo=b,False
        elif b>=hi:
            hi,closed_hi=a,False
        else:
            raise ValueError('Disconnected feasible set outside the illustrated examples')
        assert lo<hi
    return lo,hi,closed_lo,closed_hi


def intersect(current,old,lag):
    a,b,l,r=current
    c,d,p,q=old
    c,d=c-.1*lag,d+.1*lag
    return max(a,c),min(b,d),(l or a<c) and (p or c<a),(r or d<b) and (q or d>b)


def as_text(i):
    a,b,l,r=i
    return ('[' if l else '(')+f'{a:g},{b:g}'+(']' if r else ')')


def gap(y,w,h):
    # Loaded cup at rest starts at x=390. The carton near face is at 482-28.
    # Both nonnegative distances decrease over the 200 ms half-cosine step,
    # so the minimum is at the endpoint, where the horizontal distance is 24.
    return math.hypot(24,max(0,y-.1*(h+200)-w-33))-35


def run(folder,output):
    def table(name):
        with (folder/(name+'.csv')).open(encoding='utf-8-sig')as f:
            return list(csv.DictReader(f))
    samples=table('illustrated_samples')
    queries={z['side']:z for z in table('illustrated_queries')if z['method']=='ray'}
    steps={z['address']:z for z in table('example_width')if z['span_mm']=='38'}
    archived=table('example_width_rays')
    # Centres at -80, -40, and 0 ms, in the two saved examples.
    histories={'L':(119,118,114),'R':(106,105,105),'width':(134,130,126)}
    for z in samples:
        if z['visible']=='1':
            y=histories[z['side']][int(z['ms'])//40+2]
            assert (abs(abs(float(z['y_mm']))-y)<=33)==(z['depth_label']=='top')
    for z in archived:
        y=histories['width'][int(z['ms'])//40+2]
        assert int(abs(float(z['s_mm'])-y)<=33)==int(z['label'])
    rows=[]
    for tag,tile,lag,w in [('L','L-in',40,26),('R','R-out',80,26),
                           ('width','R-in',80,38),('width','R-out',80,38)]:
        def rays(ms,name=None):
            return [(abs(float(z['y_mm'])),int(z['depth_label']=='top'))for z in samples
                    if z['visible']=='1' and z['side']==tile[0] and int(z['ms'])==ms
                    and (name is None or z['tile']==name)]
        now=rays(0)
        old=(rays(-lag,tile) if tag!='width' else
             [(float(z['s_mm']),int(z['label'])) for z in archived if z['tile']==tile and int(z['ms'])==-lag])
        prior=interval(now,90.,150.)
        if tag=='width': assert as_text(prior)=='[90,150]'
        past=interval(old,90-.1*lag,150+.1*lag)
        after=intersect(prior,past,lag)
        def grid(box):
            a,b,l,r=box
            return [y for y in range(90,151)if (a<y or l and a==y)and(y<b or r and y==b)]
        before,kept=grid(prior),grid(after)
        address=f'{tile}@-{lag}'
        discrete=gap(kept[0],w,60)
        expiry=lambda y:next((h for h in range(40,81)if gap(y,w,h)<=2),81)
        if tag=='width':
            rec=steps[address]
            assert [kept[0],kept[-1]]==[int(rec['centre_min']),int(rec['centre_max'])]
            assert abs(discrete-float(rec['worst_gap_mm']))<1e-5
            selected=int(rec['selected'])
        else:
            rec=queries[tag]
            assert address==rec['tile'] and expiry(kept[0])==int(rec['first_failure_clipped'])
            assert rec['centres_before']==f'{before[0]}..{before[-1]}'
            assert rec['centres_after']==f'{kept[0]}..{kept[-1]}'
            selected=1
        y=after[0]
        rows.append(dict(case='cartons' if tag!='width' else 'width',step_mm=w,address=address,
            selected=selected,bits=''.join(str(k)for s,k in old),current_mm=as_text(prior),
            old_mm=as_text(past),after_mm=as_text(after),grid_after_mm=f'{kept[0]}..{kept[-1]}',
            grid_gap60_mm=round(discrete,7),continuous_gap60_mm=round(gap(y,w,60),7),
            continuous_gap61_mm=round(gap(y,w,61),7),grid_first_failed_ms=expiry(kept[0]),
            continuous_first_failed_ms=expiry(y),allowed60=int(gap(y,w,60)>2),
            realized_gap60_mm=round(gap(histories[tag][-1],w,60),7)))
    assert [z['allowed60']for z in rows]==[1,0,1,0]
    assert [z['continuous_first_failed_ms']for z in rows]==[61,40,61,41]
    summary=dict(fixed_address=True,dispatch_ms=60,duration_ms=200,required_gap_mm=2,
        first_failed_window_ms=[40,80],first_failed_sentinel_ms=81,
        speed_bound_mm_ms=.1,histories_mm=histories,verified_visible_readings=sum(int(z['visible'])for z in samples),
        verified_other_history_readings=len(archived),left_gap_mm=rows[0]['continuous_gap60_mm'],
        right_gap_mm=rows[1]['continuous_gap60_mm'],width_inner_gap_mm=rows[2]['continuous_gap60_mm'],
        width_outer_gap_mm=rows[3]['continuous_gap60_mm'])
    output.mkdir(parents=True,exist_ok=True)
    with (output/'carton_intervals.csv').open('w',encoding='utf8',newline='')as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    (output/'carton_intervals.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    print(json.dumps(summary))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--input',type=Path,default=ROOT/'inputs')
    cli.add_argument('--out',type=Path,default=ROOT/'results')
    opts=cli.parse_args()
    run(opts.input,opts.out)
