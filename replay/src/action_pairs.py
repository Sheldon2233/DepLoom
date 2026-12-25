"""Action known vs one shared address. Same depth history and read cap per request."""
from pathlib import Path
import argparse
import numpy as np
import crossing as ex
def action_pairs(folder):
    scenes=[];by_ms=[]
    for phase in range(8):
        ex.PHASE=phase
        totals=np.zeros((len(ex.METHODS),len(ex.TIMES)),dtype=int)
        for c,cam in enumerate(ex.CAMERAS):
            raw=ex.record_tops(8)
            for a in ex.APPROACH:
                vis=ex.exposure(cam,a,8)
                batch=[ex.evaluate_side(v,side,8,rd)for v,side,rd in zip(vis,ex.NAMES,raw)]
                distinct=ex.pair_sides(batch)
                rows,hist=ex.camera_results(batch,{})
                totals+=hist
                outcomes=[{key:x[ix]>ex.T0 for key,x in z['after'].items()} for z,ix in zip(batch,ex.IDS)]
                eligible=[(~z['now']) & z['full'] for z in outcomes]
                both=eligible[0]&eligible[1]
                changed=np.ones(ex.N,bool)
                for z,ix in zip(batch,ex.IDS):
                    changed&=z['picks']['ray'][ix]>=0
                assert int(changed.sum())==distinct
                info=dict(phase=phase,camera=c,approach=a,pairs=ex.N,distinct=distinct,
                    eligible=int(eligible[0].sum()+eligible[1].sum()),eligible_both=int(both.sum()))
                for key in ex.METHODS:
                    info['restore_'+key]=sum(int((z[key]&ok).sum())for z,ok in zip(outcomes,eligible))
                    info['paired_'+key]=sum(int((z[key]&both).sum())for z in outcomes)
                for key in ('both','direct','direct60','coverage','recent','joint','ray60','expected'):
                    info['gain_'+key]=sum(int((z['ray']&~z[key]).sum())for z in outcomes)
                    info['loss_'+key]=sum(int((z[key]&~z['ray']).sum())for z in outcomes)
                info['read_on_both']=2*distinct
                info['eligible_distinct']=sum(int((ok&changed).sum())for ok in eligible)
                for key in ('ray','both'):
                    info['restored_distinct_'+key]=sum(int((z[key]&ok&changed).sum())for z,ok in zip(outcomes,eligible))
                assert info['loss_both']==0 and info['paired_both']<=both.sum()
                assert info['gain_both']==info['restored_distinct_ray']-info['restored_distinct_both']
                scenes.append(info)
        for k,method in enumerate(ex.METHODS):
            for j,ms in enumerate(ex.TIMES):
                by_ms.append(dict(phase=phase,method=method,ms=ms,allowed=totals[k,j],
                    eligible=totals[-1,j]-totals[0,j],restored=totals[k,j]-totals[0,j]))
    ex.PHASE=None
    ex.write(folder/'action_pairs.csv',scenes)
    ex.write(folder/'action_times.csv',by_ms)
    overall={k:sum(z[k]for z in scenes)for k in list(scenes[0])[3:]}
    ex.write(folder/'action_result.csv',[overall])
    print(overall)
if __name__ == '__main__':
    action_pairs(ex.OUT)
