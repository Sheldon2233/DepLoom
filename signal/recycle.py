"""Enumerate serial policies under full records and optional return of a read."""
from argparse import ArgumentParser
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import numpy as np
from query import generate, prepare, N, RATES, FRESH, confirm
from aggregate import numeric


def run(panel, exe, src):
    grid = FRESH if panel == 'fresh' else confirm.LAYOUT
    buf = generate(panel, len(grid))
    with TemporaryDirectory() as folder:
        f = Path(folder)/'inputs'
        g = Path(folder)/'outputs'
        for r in RATES:
            prepare(f, buf, grid, r, 30.5)
            with f.open('rb') as fin, g.open('wb') as fout:
                subprocess.run([str(exe.resolve()), str(r), '15'], stdin=fin, stdout=fout, check=True)
            d = numeric(g)
            ids = tuple(d[k].astype(int) for k in ('block', 'id', 'kind'))
            assert (d['extra'] > 0).all() and (d['extra'] <= 1).all()
            assert (d['p'] >= d['matched']-1.e-10).all()
            assert np.all((d['reads'] == 2) | (d['reads'] == 1))
            fixed = d['adaptive'] == 0
            assert not d['changed'][fixed].sum()
            assert not d['swapped'][~fixed].sum()
            assert np.all(d['opened']>=d['p']-1.e-10)
            assert np.all(d['open_win'][~fixed] == d['win'][~fixed])
            assert (d['win'][fixed] == d['held_win'][fixed]).all()
            assert not ((d['destinations'] == 1) & (d['p'] > d['matched']+1.e-10)).any()
            with np.load(src/f'bytes-{panel}-{r}.npz') as x, np.load(src/f'bits-{panel}-{r}-12.npz') as z:
                lo = x['raw1_p'][ids]
                hi = x['raw2_p'][ids]
                assert np.min(d['p']-lo-(hi-lo)*d['extra']) > -1.e-10
                assert np.max(d['p'][fixed]-hi[fixed], initial=0.) < 1.e-9
                common = np.maximum(x['raw2_p'], x['raw0_p'])
                check = common.copy()
                np.maximum.at(check, ids, d['p'])
                assert np.max(abs(check-np.maximum(common,z['brr_p']))) < 1.e-9
                assert np.max(d['p']-x['raw5_p'][ids]) < 1.e-9
                assert np.min(x['raw2_p']-x['raw1_p']) >= -1.e-9
                assert common.shape == (len(grid), N, 4)
            np.savez_compressed(src/f'recycle-{panel}-{r}.npz', **d)
            print(panel, r, len(d['p']), 'lines above parallel interpolation', flush=True)


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('panel', choices=['original','fresh'])
    for k in ('exe', 'src'):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    if not __debug__:
        raise ValueError('enable assertions')
    run(a.panel, a.exe, a.src)
