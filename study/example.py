"""Reproduce the first-page choice. NumPy only. No renderer or network."""
import numpy as np

from fixtures import bowl
from envelope import plan
from stability import challenges,radius
from compare import possible_sets,support_score


def main():
    scene=next(s for s in bowl() if s.config=='68')
    current=scene.now==0  # the all-background signature
    p=plan(scene.graph,scene.tiles,current,scene.cut)
    ids=np.flatnonzero(current)
    delta=challenges(scene.graph,current,p)
    r,challenger=radius(p,delta)
    print('Mask 68, all-background group. Current centers:',len(ids))
    print('Compatible histories:',p.mass,'current first failures (ms):',p.base)
    print('No measured history is available to the selector.')
    print('Tile     rays    T     Q    total gain    worst loss')
    supports=possible_sets(scene,p.tiles)
    def name(j):
        q=p.tiles[j]
        return q.name+'@'+str((q.frame-2)*40)
    for j,q in enumerate(p.tiles):
        Q,T=support_score(ids,scene.cut[ids],supports[j][0])
        print(f'{name(j):7} {q.bits.shape[1]:5} {T:4} {Q:5} {p.totals[j]:11} {p.loss[j]:12}')
    a=p.choice['mean']
    print('Mean winner',name(a),'minimax winner',name(p.choice['minimax']))
    print('First challenger',name(challenger),'stability threshold',r,f'= {100*float(r):.4f}%')
    assert name(a)=='A@-80' and name(challenger)=='A@-40'
    assert p.totals[a]==157563 and p.totals[challenger]==153486
    assert str(r)=='1359/117409'
    # A legal witness with a counterfactual return for each address.
    trace=np.array([-74,-70,-73])
    index=trace+112
    assert current[index[-1]] and np.all(abs(np.diff(trace))<=4)
    print('Replay only: positions',trace,'mm')
    for j in [a,challenger]:
        q=p.tiles[j]
        reading=q.bits[index[q.frame]].astype(int)
        post=p.verify(j,reading)
        print(name(j),'bits',''.join(map(str,reading)), 'first failures',post,
              'requests gained',int((post-p.base).sum()))
    print('Each alternative is a separate one-tile replay.')


if __name__=='__main__':
    main()
