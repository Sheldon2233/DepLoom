"""Off-grid verification of the bowl replay using analytic top-disk hits."""
from __future__ import annotations

import argparse
import csv

import json
from pathlib import Path
import sys


import numpy as np


def run(source: Path, output: Path | None = None):
    sys.path.insert(0, str(source.resolve()))
    import geometry as g

    assert g.S == (-80, -40, 0)
    assert g.RADIUS == 46 and g.THIN == (45.25,)
    assert g.SPEED == .1 and g.BUFFER == 1
    assert g.DISTANCE == 81 and g.OFFSET == 90 and g.DURATION == 100
    # These are the same index entries as pilot.tile_list(2, geometry.THIN).
    mask = np.random.default_rng(272828 + 2).random((3, 20)) >= .6
    visible = [tuple(s for s in g.PIXELS if row[(s+160)//16]) for row in mask]
    jobs = g.jobs(visible, g.THIN)
    assert len(jobs) == 9
    assert [s for k, n, col in jobs if k == 1 and n == 'B' for _, s in col] == [2,6,10,14,18,22]
    histories = {'grid_a':(24.,23.,20.),'off_grid_a':(24.,22.28,18.28),'grid_b':(18.,18.,18.)}
    rho = float(np.sqrt(g.RADIUS**2 - g.THIN[0]**2))
    # Bounds for current-only C and for C after B=000011. The calculation
    # follows from all ray inequalities, not rounding a continuous radius.
    current = (26.-rho, 30.-rho)           # [lo,hi)
    previous_B = (14.+rho,18.+rho)        # (lo,hi]
    after_B = (10.+rho,current[1])        # (lo,hi)
    assert after_B[0] > current[0]
    def measurements(centres):
        assert max(abs(a-b) for a,b in zip(centres,centres[1:])) <= 4.+1e-10
        return {f'{tile}@{g.S[k]}': ''.join(map(str,bits))
                for (k,tile,_),bits in zip(jobs,g.render(jobs,centres))}

    obs = {nm:measurements(st)for nm,st in histories.items()}
    assert obs['grid_a'] == obs['off_grid_a']
    assert obs['grid_a']['B@-40']=='000011'
    assert obs['grid_b']['B@-40']=='001111'
    assert obs['grid_a']['C@0']==obs['grid_b']['C@0']=='10'
    # For every y in (10+rho,30-rho), the history (24,y+4,y)
    # reproduces every indexed bit of a. A dense sweep checks this analytic
    # witness. In b, (18,18,y) works for each y in [26-rho,30-rho).
    for key, interval in [('grid_a',after_B),('grid_b',current)]:
        grid_lo=interval[0]+(1.e-8 if key=='grid_a' else 0.)
        for y in np.linspace(grid_lo,interval[1]-1.e-8,2001):
            witness=(24.,y+4.,y) if key=='grid_a' else (18.,18.,y)
            assert max(abs(a-b)for a,b in zip(witness,witness[1:])) <= 4.+1.e-10
            assert g.render(jobs,witness)==g.render(jobs,histories[key])

    # For the left step and all y in C, y-v(h+u) > Y_cup(u).
    # Inward motion at -v attains the nearest rail position at
    # every integer sample.
    u = np.asarray(g.TICKS, dtype=float)
    assert (g.LIFT[0][:,1] <= 1.e-7).all()
    # At a long dispatch delay the interval may straddle zero, but the
    # cup center remains to the left of the reachable interval.
    assert (current[0]-g.SPEED*(80.+u)-g.LIFT[0][:,1] > 0).all()

    def gap(y,h):
        gaps = []
        for pose in (g.HOLD,g.LIFT[0]):
            x,cy = pose.T
            nearest = np.clip(cy,y-g.SPEED*(h+u),y+g.SPEED*(h+u))
            gaps.append(np.hypot(g.OFFSET-x,nearest-cy)-g.DISTANCE)
        values=np.minimum(*gaps)
        return float(np.min(values)),int(np.argmin(values))

    def critical_y(h):
        # Largest position that still blocks the step, over both sweeps.
        thresholds=[]
        for pose in (g.HOLD,g.LIFT[0]):
            x,cy = pose.T
            dx = abs(g.OFFSET-x)
            valid = dx <= g.DISTANCE+g.BUFFER
            if valid.any():
                t = cy[valid]+np.sqrt((g.DISTANCE+g.BUFFER)**2-dx[valid]**2)+g.SPEED*(h+u[valid])
                thresholds.append(float(t.max()))
        return max(thresholds)

    logs=[]
    for hm in range(40,81):
        row=dict(h_ms=hm,blocked_through_mm=critical_y(hm))
        for tag,y in [('now_continuous',current[0]),('after_a_continuous',after_B[0]),
                      ('now_grid',18.),('after_a_grid',19.)]:
            val,t=gap(y,hm)
            row[tag+'_inf_mm']=val
            row[tag+'_pass']=int(val>1.)
            assert (val>1.)==(y>critical_y(hm))
            assert t==100
        logs.append(row)
    expiry={k:next(z['h_ms']for z in logs if not z[k+'_pass'])
            for k in ['now_continuous','after_a_continuous','now_grid','after_a_grid']}
    assert list(expiry.values())==[55,60,57,67],expiry
    results=[]
    for label,hist in histories.items():
        for h in [59,60]:
            raw_min,t=gap(hist[-1],h)
            guard=gap(after_B[0] if label!='grid_b' else current[0],h)[0]
            results.append(dict(case=label,y80_mm=hist[0],y40_mm=hist[1],y0_mm=hist[2],
                                h_ms=h,stop_u_ms=t,realized_min_mm=raw_min,
                                continuous_inf_mm=guard,continuous_pass=int(guard>1),
                                margin_met=int(raw_min>1)))
    assert results[3]['margin_met']==0 and results[2]['margin_met']==1
    meta=dict(half_width_mm=rho,current_left_closed_right_open_mm=current,
              previous_B_left_open_right_closed_mm=previous_B,
              after_B_both_ends_open_mm=after_B,critical_60_mm=critical_y(60),
              expires_at_ms=expiry,all_nine_tiles=obs)
    print(json.dumps(meta,indent=2))
    for row in results: print(row)
    if output:
        output.mkdir(exist_ok=True,parents=True)
        (output/'grid_observations.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
        for name, rows in [('grid_exposures',results),('grid_sweep',logs)]:
            with (output/f'{name}.csv').open('w',newline='',encoding='utf8') as dest:
                writer=csv.DictWriter(dest,fieldnames=list(rows[0]),lineterminator='\n')
                writer.writeheader()
                writer.writerows(rows)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--src',type=Path,default=Path(__file__).resolve().parent)
    cli.add_argument('--output','--out',type=Path)
    opts=cli.parse_args()
    run(opts.src,opts.output)
