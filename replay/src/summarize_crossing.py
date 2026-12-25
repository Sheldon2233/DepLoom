"""Aggregate over lattice phases, preserving the count denominators."""
import crossing as ex
import csv
from pathlib import Path
import numpy as np
import argparse
def records(path):
    with path.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
def stats(folder):
    summary=[];pairs=[]
    for pitch in (8,):
        def load(which):
            return records(folder/f'phase{which}_{pitch}.csv')
        turns=load('')
        clocks=load('_window')
        cases=load('_camera')
        for method in ex.METHODS:
            selected=[x for x in turns if x['method']==method]
            vals=[x for x in clocks if x['method']==method]
            assert len(selected)==len(vals)==pitch
            totals={k:sum(int(z[k])for z in selected)for k in ('requests','reads','valid','allowed','current','complete','eligible','restored','false_release','missed')}
            wt={k:sum(int(z[k])for z in vals)for k in ('eligible','restored')}
            assert all(int(z['wrong_any_time'])==0 for z in selected)
            summary.append(dict(pitch=pitch,method=method,**totals,
                recovery_pct=100*totals['restored']/totals['eligible'],
                release_pct=100*totals['allowed']/totals['requests'],
                min_phase=min(float(s['recovery'])for s in selected),
                max_phase=max(float(s['recovery'])for s in selected),
                eligible_window=wt['eligible'],restored_window=wt['restored'],
                window_pct=100*wt['restored']/wt['eligible']))
        for control in ['direct','coverage','both','joint','direct60','exp_window','expected','ray60']:
            diffs=[]
            def counts(name,c,k):
                return sum(int(z[k])for z in cases if z['method']==name and z['camera']==str(c))
            # Cameras are layout factors; retain the full paired distribution.
            for cc in range(len(ex.CAMERAS)):
                left=counts('ray',cc,'restored');right=counts(control,cc,'restored')
                den=counts(control,cc,'eligible')
                diffs.append(left-right)
                pairs.append(dict(pitch=pitch,comparison=control,camera=cc,ours=left,control=right,
                        eligible=den,net=left-right))
            assert sum(diffs)==next(z['restored']for z in summary if z['pitch']==pitch and z['method']=='ray')-next(z['restored']for z in summary if z['pitch']==pitch and z['method']==control)
    ex.write(folder/'pooled.csv',summary)
    ex.write(folder/'paired.csv',pairs)
    return summary
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=ex.OUT)
    a=ap.parse_args()
    for r in stats(a.out):
        if r['method'] in ['now','coverage','direct','ray','direct60','expected','exp_window','joint','ray60']:
            print(r['pitch'],r['method'],r['reads'],r['restored'],r['eligible'],round(r['recovery_pct'],2),round(r['window_pct'],2))
