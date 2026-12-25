"""Test a frozen mismatch threshold on disjoint time windows of TUD-L."""
import argparse
from collections import Counter,defaultdict
from fractions import Fraction
from pathlib import Path
from zipfile import ZipFile
from compare import check_csv
from fixtures import DATA,records
from observations import RULES,rows

NAMES=(*RULES,'fraction')
FIXED=(Fraction(17,35),Fraction(17,35),Fraction(8,17))


def mismatch(r):
    n=int(r['hits'])-int(r['missing_hits'])
    return Fraction(int(r['outside']),n) if n else Fraction(0)


def calibration():
    reference=list(records(DATA/'sensor.csv'))
    other=tuple(max(mismatch(r) for r in reference if int(r['obj'])!=i
              and int(r['dx'])==int(r['dz'])==0 and int(r['tolerance'])==10)
              for i in (1,2,3))
    assert other==FIXED
    frames={(int(r['obj']),k) for r in reference for k in range(int(r['first']),int(r['first'])+4)}
    assert len(frames)==192
    return frames


def analysis(samples):
    seen=calibration()
    groups=defaultdict(list)
    for r in samples:
        assert int(r['tolerance'])==10
        key=tuple(int(r[k]) for k in ('obj','light','first'))
        groups[key].append(r)
    assert len(groups)==96
    info=defaultdict(Counter)
    for (obj,light,first),tracks in groups.items():
        assert len(tracks)==9 and len({(int(r['dx']),int(r['dz'])) for r in tracks})==9
        for f in range(first,first+4):
            assert (obj,f) not in seen
            seen.add((obj,f))
        for rule in NAMES:
            row=info[obj,rule]
            row['clips']+=1
            accepted=Counter()
            for r in tracks:
                d=abs(int(r['dx']))+abs(int(r['dz']))
                ok=int(mismatch(r)<=FIXED[obj-1]) if rule=='fraction' else int(r[rule])
                accepted[d]+=ok
                row['no_hits']+=int(int(r['hits'])==int(r['missing_hits']))
            row['reference']+=accepted[0]
            row['at20']+=accepted[20]
            row['at40']+=accepted[40]
            row['reference_only']+=int(accepted[0]==1 and sum(accepted.values())==1)
            row['shift_only']+=int(accepted[0]==0 and sum(accepted.values())==1)
            row['empty_set']+=int(sum(accepted.values())==0)
    assert len(seen)==576
    output=[]
    for rule in NAMES:
        total=Counter()
        for obj in (1,2,3):
            c=info[obj,rule]
            assert c['clips']==32
            output.append(dict(obj=obj,rule=rule,**c))
            total.update(c)
        print(rule,dict(total))
    return output


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('test',nargs='?',type=Path)
    p.add_argument('models',nargs='?',type=Path)
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    target=DATA/'temporal.csv'
    if args.test and args.models:
        with ZipFile(args.test) as test, ZipFile(args.models) as models:
            table=list(rows(test,models,(1,3),(10,)))
        check_csv(target,table,args.write)
    elif args.test or args.models or args.write:
        p.error('Supply both TUD-L archives.')
    else:
        table=list(records(target))
    check_csv(DATA/'track_counts.csv',analysis(table),args.write)
