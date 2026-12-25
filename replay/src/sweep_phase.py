"""Check sensitivity to shifting the ray lattice while leaving cameras and tasks fixed."""
import crossing as ex
import numpy as np


def scan(path,pitches):
    path.mkdir(exist_ok=True,parents=True)
    for pitch in pitches:
        tables=[];cases=[];summaries=[]
        for phase in range(pitch):
            ex.PHASE=phase
            totals=np.zeros((len(ex.METHODS),len(ex.TIMES)),dtype=int)
            for c,cam in enumerate(ex.CAMERAS):
                raw=ex.record_tops(pitch)
                for approach in ex.APPROACH:
                    tag=dict(pitch=pitch,phase=phase,camera=c,approach=approach)
                    vis=ex.exposure(cam,approach,pitch)
                    batch=[ex.evaluate_side(v,side,pitch,rd)for v,side,rd in zip(vis,ex.NAMES,raw)]
                    ex.pair_sides(batch)
                    rows,counts=ex.camera_results(batch,tag)
                    cases.extend(rows)
                    totals+=counts
            for key,x in zip(ex.METHODS,totals):
                tables.append(dict(pitch=pitch,phase=phase,method=key,
                    requests=len(ex.CAMERAS)*len(ex.APPROACH)*ex.N*2*len(ex.TIMES),
                    eligible=int((totals[-1]-totals[0]).sum()),restored=int((x-totals[0]).sum()),
                    allowed=int(x.sum())))
            summary=ex.summarize([z for z in cases if z['phase']==phase])
            summaries.extend(dict(phase=phase,**z)for z in summary)
            print(pitch,phase,[(z['method'],z['recovery'])for z in summary if z['method'] in ('coverage','direct','ray','ray60','direct60')],flush=True)
        ex.write(path/f'phase_{pitch}.csv',summaries)
        ex.write(path/f'phase_window_{pitch}.csv',tables)
        ex.write(path/f'phase_camera_{pitch}.csv',cases)
    ex.PHASE=None
if __name__ == '__main__':
    scan(ex.OUT, [8])
