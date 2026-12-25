"""Post-hoc diagnostic for the bowl replay. Reads source files and saved results only.

The same path/time-maximising tiles are sorted by three alternative tie rules.
Every frozen ranking is checked against grouped recoveries from the project.
From replay run python src/ties.py --code . --output results.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np


def run(code, output=None):
    sys.path.insert(0,str((code/'src').resolve()))
    import geometry as g
    import horizon as hz

    def read(name):
        with (code/'results'/name).open(encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))

    original={(int(z['mask']),int(z['view']),z['tile']):z for z in read('candidate_by_view.csv')
              if z['batch']=='C'}
    data=read('position_by_view.csv')

    def frame(j):
        cells=np.random.default_rng(272828+j).random((3,20))>=.6
        visible=tuple(tuple(s for s in g.PIXELS if row[(s+160)//16])for row in cells)
        all_tiles=g.jobs(visible,g.THIN)
        current=[z for z in all_tiles if z[0]==2]
        codes=[g.render(current,(0,0,y)) for y in g.Y]
        groups={v:i for i,v in enumerate(dict.fromkeys(codes))}
        signatures=np.array([groups[t]for t in codes])
        headers={f'{name}@{g.S[k]}':rays for k,name,rays in all_tiles if k!=2}
        return signatures,headers

    prepared={j:frame(j)for j in range(64,192)}

    def rank(j,v,mode):
        signatures,headers=prepared[j]
        y=g.Y[signatures==v]
        t=hz.CUT[signatures==v]
        common=t.min(axis=0)
        m=min(map(len,headers.values()))
        options={}
        for address,rays in headers.items():
            age=-int(address.split('@')[1])
            if mode=='equal_rays':
                rays=[rays[((2*i+1)*len(rays))//(2*m)]for i in range(m)]
            shift=age*g.SPEED
            feasible=abs(y[:,None]-g.Y[None,:])<=shift
            x,s=np.array(rays).T
            hits=(g.Y[:,None]-s)**2+x*x<=g.RADIUS**2
            possible=np.column_stack((feasible@hits,feasible@(~hits)))
            # Each candidate answer certifies every compatible centre until
            # the earliest failure among those centres. Union via maximum.
            expires=np.where(possible[:,:,None],t[:,None,:],81).min(axis=0)
            best=np.where(possible[:,:,None],expires[None,:,:],common).max(axis=1)
            pos=int((best-common).sum())
            paths=int((best.max(axis=0)-common).sum())
            if mode=='original':
                assert pos==int(original[j,v,address]['coverage'])
            options[address]=dict(age=age,n=len(rays),pos=pos,paths=paths)

        def order(x):
            return (options[x]['age'],options[x]['n'],x)
        top=max(z['paths']for z in options.values())
        ties=sorted([x for x in options if options[x]['paths']==top],key=order)
        chosen=dict(path=ties[0],
                    path_most_rays=min(ties,key=lambda x:(-options[x]['n'],*order(x))),
                    path_position_tie=min(ties,key=lambda x:(-options[x]['pos'],*order(x))),
                    position=min(options,key=lambda x:(-options[x]['pos'],*order(x))))
        return chosen,ties,options

    rows=[]
    for z in data:
        mode,j,v=z['sampling'],int(z['mask']),int(z['view'])
        chosen,ties,options=rank(j,v,mode)
        assert ties==z['path_top_tiles'].split('|'),(j,v,ties,z['path_top_tiles'])
        assert chosen['position']==z['position_tile']
        assert chosen['path']==z['path_tile']
        # The method decisions above use no outcome labels.
        observed=dict(zip(ties,map(int,z['top_recoveries'].split('|'))))
        observed[chosen['position']]=int(z['position_recovered'])
        row=dict(sampling=mode,mask=j,view=v,eligible=int(z['eligible']),ties=len(ties))
        for key,x in chosen.items():
            row[key+'_tile']=x
            row[key+'_recovered']=observed[x]
            row[key+'_rays']=options[x]['n']*int(z['trajectories'])
        rows.append(row)

    output_summary=[]
    for mode in ('original','equal_rays'):
        sub=[z for z in rows if z['sampling']==mode]
        den=sum(z['eligible']for z in sub)
        for key in ('path','path_most_rays','path_position_tie','position'):
            n=sum(z[key+'_recovered']for z in sub)
            delta=np.array([sum(z['position_recovered']-z[key+'_recovered']
                                for z in sub if z['mask']==j)for j in range(64,192)])
            cases=np.array([sum(z['eligible']for z in sub if z['mask']==j)for j in range(64,192)])
            draws=np.random.default_rng(20261222).integers(0,128,(20000,128))
            pp=100*delta[draws].sum(axis=1)/cases[draws].sum(axis=1)
            ci_025,ci_975=np.percentile(pp,[2.5,97.5])
            item=dict(sampling=mode,method=key,groups=len(sub),eligible=den,
                      recovered=n,percent=n*100/den,rays=sum(z[key+'_rays']for z in sub),
                      changed_vs_position=sum(z[key+'_tile']!=z['position_tile'] for z in sub),
                      position_better=sum(z[key+'_recovered']<z['position_recovered'] for z in sub),
                      position_worse=sum(z[key+'_recovered']>z['position_recovered'] for z in sub),
                      position_minus_rule_pp=100*delta.sum()/den,lo_pp=ci_025,hi_pp=ci_975)
            output_summary.append(item)
            print(json.dumps(item))
    if output:
        output.mkdir(exist_ok=True,parents=True)
        for fn,table in [('ties_details',rows),('ties_summary',output_summary)]:
            with (output/f'{fn}.csv').open('w',encoding='utf8',newline='')as f:
                writer=csv.DictWriter(f,fieldnames=list(table[0]),lineterminator='\n')
                writer.writeheader()
                writer.writerows(table)
    return output_summary


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--code',type=Path,required=True)
    cli.add_argument('--output',type=Path)
    opts=cli.parse_args()
    run(opts.code,opts.output)
