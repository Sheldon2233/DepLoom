"""Compare full position scoring and coverage on ties on two mask batches."""
import numpy as np
from physics import OUT, write
import position_ablation as pa


def paired_views(first):
    for mask in range(first, first+128):
        frozen = pa.schedule(mask, 'original')
        # The path winners are already ordered by recency, ray count and name.
        # Freeze the tie choice from header scores before reading any history.
        choices = {}
        for view, (_, _, _, tops, _, scores) in frozen[-1].items():
            choices[view] = max(tops, key=scores.get)
        for row in pa.replay(frozen):
            tile = choices[row['view']]
            recovered = dict(zip(row['path_top_tiles'].split('|'),
                                 map(int, row['top_recoveries'].split('|'))))
            yield dict(mask=mask, view=row['view'], eligible=row['eligible'],
                       full_tile=row['position_tile'], tie_tile=tile,
                       full=row['position_recovered'], tie=recovered[tile],
                       delta=row['position_recovered']-recovered[tile])


def summarize(first, rows):
    totals = np.zeros((128, 3), dtype=np.int64)
    for row in rows:
        totals[row['mask']-first] += [row['eligible'], row['full'], row['tie']]
    eligible, full, tie = totals.sum(axis=0)
    # Resample whole masks in pairs, including those with no triggered view.
    idx = np.random.default_rng(20261222).integers(0, 128, size=(20000,128))
    den, a, b = totals[idx].sum(axis=1).T
    assert np.all(den > 0)
    lo, hi = np.quantile(100*(a-b)/den, [.025, .975])
    return dict(first=first, last=first+127, views=len(rows),
                changed=sum(r['full_tile'] != r['tie_tile'] for r in rows),
                wins=sum(r['delta'] > 0 for r in rows),
                losses=sum(r['delta'] < 0 for r in rows),
                eligible=eligible, full=full, tie=tie,
                full_pct=100*full/eligible, tie_pct=100*tie/eligible,
                delta_pp=100*(full-tie)/eligible, lo_pp=lo, hi_pp=hi)


if __name__ == '__main__':
    views, summary = [], []
    for first in [64, 192]:
        batch = list(paired_views(first))
        summary.append(summarize(first, batch))
        views.extend(batch)
        print(summary[-1])
    write(OUT/'tie_extension_by_view.csv', views)
    write(OUT/'tie_extension.csv', summary)
