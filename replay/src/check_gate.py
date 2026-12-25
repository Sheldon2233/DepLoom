"""Sensitivity to skipping uninformative lookups in the carton replay.

The simulator enumerates compatible histories and predicts joint returns. A one-step
EC² policy may stop when all profiles agree across the 40-80 ms window.
If the dispatch time is known, it can stop when all 60 ms labels agree.
Check these gates against per-ray scoring at the same horizons on the
frozen poses from the carton replay. Store the 60 ms audit separately.
"""
from pathlib import Path
from collections import Counter
import argparse, csv
import numpy as np
import crossing as ex

ROOT=Path(ex.__file__).resolve().parents[1]
def check(results,dest):
    assert ex.T0 == 60
    stats=[]
    known_times=[]
    for phase in range(8):
        ex.PHASE=phase
        count=Counter()
        known=Counter()
        for cam in ex.CAMERAS:
            raw=ex.record_tops(8)
            for app in ex.APPROACH:
                vis=ex.exposure(cam,app,8)
                for visible,side,depth in zip(vis,ex.NAMES,raw):
                    # Build the stopping mask strictly before consulting history.
                    headers=[h for h in ex.build_headers(visible,side,8) if h.time_ms<0]
                    idx=ex.WALKS[:,2]-ex.Y[0]
                    now=ex.indices(depth[ex.Y-82][:,visible[2]]) if visible[2].any() else np.zeros(len(ex.Y),int)
                    current=now[idx]
                    codes=current.copy()
                    for h in headers:
                        outcome=ex.support(h)[2]
                        codes=np.unique(ex.paircode(codes,outcome),return_inverse=True)[1].ravel()
                    labels=ex.group_min(codes,ex.TRUTH)
                    earliest=ex.group_min(current,labels)
                    latest=-ex.group_min(current,-labels)
                    homogeneous=earliest==latest
                    # At one known dispatch time only the Boolean label matters.
                    # A deadline equal to T0 already means wait.
                    need60=(earliest<=ex.T0)&(latest>ex.T0)
                    replay=ex.evaluate_side(visible,side,8,depth)
                    after=replay['after']
                    assert np.array_equal(after['full'],labels)
                    assert np.array_equal(after['now'],ex.group_min(current,ex.TRUTH))
                    stop=(replay['picks']['direct']>=0)&~homogeneous
                    after_stop=np.where(stop,after['direct'],after['now'])
                    assert np.array_equal(after_stop,after['direct'])
                    ray=replay['picks']['ray']>=0
                    # Verify address availability and the equivalence of read
                    # masks before tallying the two fixed-time recoveries.
                    raw60=replay['picks']['direct60']>=0
                    ray60=replay['picks']['ray60']>=0
                    assert np.all(~need60|raw60)
                    assert np.array_equal(need60,ray60)
                    assert np.all(~need60|stop)
                    post60=np.where(need60,after['direct60'],after['now'])
                    same=(post60>ex.T0)==(after['direct60']>ex.T0)
                    assert np.all(same)
                    waiting=after['now']<=ex.T0
                    known.update(requests=len(current),raw_ec2_reads=int(raw60.sum()),
                                 ec2_reads=int(need60.sum()),ray_reads=int(ray60.sum()),
                                 read_mismatch=int((ray60!=need60).sum()),
                                 ec2_decision_changes=int((~same).sum()),
                                 eligible60=int((waiting&(after['full']>ex.T0)).sum()),
                                 ec2_recovered60=int((waiting&(post60>ex.T0)).sum()),
                                 ray_recovered60=int((waiting&(after['ray60']>ex.T0)).sum()))
                    count.update(requests=len(current),direct=int((replay['picks']['direct']>=0).sum()),
                       stop=int(stop.sum()),ray=int(ray.sum()),diff=int((ray!=stop).sum()),
                       eligible60=int(((after['full']>60)&(after['now']<=60)).sum()),
                       stop60=int(((after_stop>60)&(after['now']<=60)).sum()),
                       ray60=int(((after['ray']>60)&(after['now']<=60)).sum()),
                       eligible=int((after['full']-after['now']).sum()),
                       stop_recovered=int((after_stop-after['now']).sum()),
                       ray_recovered=int((after['ray']-after['now']).sum()))
        stats.append(dict(phase=phase,**count))
        known_times.append(dict(phase=phase,**known))
    ex.PHASE=None
    total={key:sum(r[key]for r in stats) for key in count}
    with (results/'pooled.csv').open(encoding='utf-8-sig') as f:
        old={r['method']:r for r in csv.DictReader(f)if r['pitch']=='8'}
    for meth,field in [('ray','ray'),('direct','stop')]:
        assert int(old[meth]['reads'])==total[meth]
        assert int(old[meth]['restored'])==total[field+'60']
        assert int(old[meth]['eligible'])==total['eligible60']
    totals60={key:sum(r[key]for r in known_times) for key in known}
    for method,read_col,num_col in (('direct60','raw_ec2_reads','ec2_recovered60'),
                                    ('ray60','ray_reads','ray_recovered60')):
        assert int(old[method]['reads'])==totals60[read_col]
        assert int(old[method]['restored'])==totals60[num_col]
        assert int(old[method]['eligible'])==totals60['eligible60']
    assert totals60['read_mismatch']==totals60['ec2_decision_changes']==0
    assert totals60['requests']==total['requests']
    assert totals60['eligible60']==total['eligible60']
    print('40-80 ms', total)
    print('60 ms only', totals60)
    dest.mkdir(parents=True,exist_ok=True)
    ex.write(dest/'gate_check_60.csv',known_times+[dict(phase='all',**totals60)])
    ex.write(dest/'gate_check.csv',stats+[dict(phase='all',**total)])
if __name__ == '__main__':
    check(ex.OUT, ex.OUT)
