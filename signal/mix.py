"""Separate the two-read advantage from randomization and first-cut design."""
import argparse
from pathlib import Path
import numpy as np
from query import confirm, FRESH, KINDS, RATES
from stream import (load, indices, restrict, replay, online, prices, LIMITS, H)
from aggregate import save
from summarize import ci


def envelope(x):
    """Best parallel mixture spending at most two reads on this preview."""
    z, a, f, t, r = np.moveaxis(x, -1, 0)
    v = np.maximum.reduce((z, a, f, (t+a)/2, (2*t+z)/3))
    # A strict supporting-price interval is equivalent to breaking the hull.
    low = np.maximum(t-r, 0.)
    high = np.minimum(r-a, (r-z)/2)
    assert np.all((r-v <= 1.e-9) | ((r > f) & (high > low)))
    assert np.all((r-v >= -1.e-9) | ((r < f) | (high < low)))
    return v, np.maximum(0., r-v)


def conditional(panel, data, dest):
    grid = confirm.LAYOUT if panel == 'original' else FRESH
    records = []
    for m, menu in enumerate(KINDS):
        x = data[..., m, :]
        v, gain = envelope(x)
        y = v+gain
        keep = gain > 1.e-9
        d = gain.mean((1, 2))*100
        interval = ci([d], np.asarray(grid)[:, 1])[0]
        by_layout = np.stack((v.sum((1, 2)), y.sum((1, 2)), keep.sum((1, 2))), axis=1)
        np.savez_compressed(dest/f'mix-{panel}-{menu}.npz', totals=by_layout)
        records.append((panel, menu, v.size, v.mean(), y.mean(), keep.sum(),
                        d.mean(), *interval, gain.max()*100))
    return records


def replace(src, panel, x, suffix):
    for k, rate in enumerate(RATES):
        with np.load(src/f'control-{panel}-{rate}.npz') as srcfile:
            x[:, k, ..., 4] = srcfile['median_'+suffix]


def compared(src, dest, exe, train, v, w):
    """Fit the balanced split's own continuation prices, at identical caps."""
    keys = tuple(indices().transpose(2, 0, 1))
    changed_train, changed_v, changed_w = [t.copy() for t in (train, v, w)]
    for panel, x, suffix in [('original', changed_train, 'p'), ('fresh', changed_v, 'p'),
                             ('fresh', changed_w, 'win')]:
        replace(src, panel, x, suffix)
    assert np.min(train[..., 4] - changed_train[..., 4]) >= -1.e-9
    assert np.min(v[..., 4] - changed_v[..., 4]) >= -1.e-9
    rows = []
    for m, menu in enumerate(KINDS):
        exact = np.load(src/f'continuation-{menu}.npy')
        simple = prices(exe, changed_train[..., m, :].reshape(-1, 5), H, max(LIMITS))
        assert np.max(abs(exact[::2]-simple[::2])) < 1.e-9
        assert np.min(exact[1::2]-simple[1::2]) >= -1.e-9
        x, y, q, u = [t[keys][..., m, :] for t in (v, w, changed_v, changed_w)]
        batches = {}
        samples = []
        details = []
        with np.load(dest/f'stream-{menu}.npz') as original:
            for k, sites in [(1, 2), (3, 3)]:
                for cap in LIMITS:
                    records = {}
                    for label, value, outcome, priceset, kind in [
                        ('fixed', x, y, exact, k-1), ('balanced', q, u, simple, k),
                        ('choice', x, y, exact, k)]:
                        decisions = online(restrict(value, kind), priceset[kind], cap)
                        p, observed, n, uses = replay(value, outcome, kind, decisions)
                        assert np.all(n <= cap)
                        records[label] = p, observed.astype(int)
                        name = f'{label}{sites}_{cap}'
                        mat = np.column_stack((p.sum(1), observed.sum(1), n, uses))
                        if label == 'balanced':
                            batches[name] = mat
                        else:
                            assert np.max(abs(mat-original[name])) < 1.e-9
                    for first, second in [('choice', 'balanced'), ('balanced', 'fixed')]:
                        p, t = records[first]
                        q0, t0 = records[second]
                        d = (p-q0)*100
                        e = (t-t0)*100
                        samples.extend([d.mean(1), e.mean(1)])
                        details.append((menu, sites, cap, first, second, d.size, p.mean(), q0.mean(),
                                        t.sum(), t0.sum(), d.mean(), e.mean(),
                                        (e > 0).sum(), (e < 0).sum()))
        intervals = ci(samples, np.zeros(len(x), int)).reshape(-1, 4)
        rows.extend([(*r, *z) for r, z in zip(details, intervals, strict=True)])
        np.savez_compressed(dest/f'balanced-{menu}.npz', **batches)
        print('balanced', menu, flush=True)
    save(dest/'balanced.csv', 'menu sites cap x y n px py tx ty expected_pp observed_pp wins losses '
         'low high observed_low observed_high', rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('exe', 'src', 'dest'):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    if not __debug__:
        raise ValueError('enable assertions')
    training = load(a.src, 'original')
    test, hits = load(a.src, 'fresh')
    result = conditional('original', training, a.dest)+conditional('fresh', test, a.dest)
    save(a.dest/'mix.csv', 'panel menu n parallel choice breaks gain_pp low high max_pp', result)
    compared(a.src, a.dest, a.exe, training, test, hits)
