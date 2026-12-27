"""Counterfactual one-byte results. Every subset can answer at 52 ms."""
from pathlib import Path
import argparse
from tempfile import TemporaryDirectory
import numpy as np
from query import generate, prepare, confirm, FRESH, RATES, N
from independent import batches
from aggregate import numeric
from control import grid_truth


def run(panel, exe, src, workers):
    buf = generate(panel, 1200)
    grid = confirm.LAYOUT if panel == 'original' else FRESH
    truth = grid_truth(buf, grid)
    with TemporaryDirectory() as directory:
        f = Path(directory)/'in'
        g = Path(directory)/'out'
        for r in RATES:
            clock, charge = prepare(f, buf, grid, r, 30.5)
            batches(exe, src, panel, r, 15, f, g, workers)
            raw = numeric(g)
            ids = np.arange(1200*N*4)
            for k, spec in [('kind', ids%4), ('id', ids//4%N), ('block', ids//(4*N))]:
                assert np.array_equal(raw[k], spec)
            d = {k:v.reshape(1200, N, 4) for k, v in raw.items()}
            for k in range(6):
                t = 52 if k else 40
                y = d[f'raw{k}_y'].astype(int)
                mask = d[f'raw{k}_mask'].astype(int)
                assert np.all(np.bitwise_count(mask) == k)
                assert np.all(d[f'raw{k}_win'] == (clock[343+y]+t+truth[:,:,None,1] <= truth[:,:,None,0]))
                for j in range(5):
                    known = (mask >> j) & 1
                    lo = np.where(known, truth[:,:,None,6+4*j], truth[:,:,None,4+4*j])
                    hi = np.where(known, truth[:,:,None,7+4*j], truth[:,:,None,5+4*j])
                    off = y-((j-2)*truth[:,:,None,2]-truth[:,:,None,3])
                    assert np.all((100*np.where(off>=0, off-hi, -off+lo) > charge[343+y]+r*t) |
                                  (np.abs(off) > truth[:,:,None,2]//2-16+30.5))
            with np.load(src/f'prefix-{panel}-{r}.npz') as z, np.load(src/f'control-{panel}-{r}.npz') as c:
                assert np.max(abs(d['raw0_p']-z['now_p'])) < 1.e-9
                assert np.max(abs(d['raw2_p']-c['parallel_p'])) < 1.e-9
                assert np.max(abs(np.maximum(d['raw0_p'],d['raw5_p'])-z['bulk_p'])) < 1.e-9
                assert np.min(np.maximum(d['raw0_p'],d['raw1_p'])-z['one_p']) >= -1.e-9
                assert np.min(d['raw3_p']-c['route_p']) >= -1.e-9
            np.savez_compressed(src/f'bytes-{panel}-{r}.npz', **d)
            print(panel, r, 'checked', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('panel', choices=['original', 'fresh'])
    for k in ('exe', 'src'):
        p.add_argument(k, type=Path)
    p.add_argument('--workers', type=int, default=4)
    a = p.parse_args()
    if not __debug__:
        raise ValueError('enable assertions')
    run(a.panel, a.exe, a.src, a.workers)
