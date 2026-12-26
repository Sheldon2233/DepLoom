"""Repeat the kinematic comparison with a uniform minimum stroke duration.

A nonzero stroke takes at least 160 ms. Only the trajectory clock and its
clearance bound change. The unmodified comparison is retained separately.
"""
from pathlib import Path
import argparse
import arm
import confirm,lateral,compact,budget,identity,rawcheck
import os,shutil
from aggregate import read,save

FILES=['confirm','confirm-check','confirm-fk','confirm-groups','confirm-paths','lateral','lateral-check',
       'budget','budget-check','meter-1','meter-1-check','identity','compact','compact-strata','links','rawcheck']
NPZ=['confirm-blocks','compact-blocks','budget-blocks','meter-1-blocks','identity-blocks','lateral-blocks',
     'job-planar-1','job-planar-2','job-planar-4']
def move_tables(root,out):
    folder=root/'retimed'
    dest=out/'retimed'
    dest.mkdir(parents=True,exist_ok=True)
    if (folder/'mean.csv').exists():
        for s in ('mean.csv','mean-blocks.npz','mean-values.npz'):shutil.copyfile(folder/s,dest/s)
    for names,ext in [(FILES,'.csv'),(NPZ,'.npz')]:
        for name in names:
            item=name+ext
            if not (folder/item).is_file() and name in ('links','confirm-fk'):continue
            shutil.copyfile(folder/item,dest/item)

def main(root,model,assets,steps):
    folder=root/'retimed'
    folder.mkdir(exist_ok=True)
    def exe(name):return root/(name+'.exe' if os.name=='nt' else name)
    arm.MINIMUM_MS=160
    for fn in steps:
        print('Retimed',fn,flush=True)
        if fn=='confirm':confirm.run(folder,exe('confirm'),model)
        if fn=='links' and model:
            meshes=assets or model.parent/'assets'
            if all((meshes/f'link{i}.stl').exists() for i in range(8)):
                import links
                links.main(folder,model,meshes,None)
        if fn=='compact':compact.main(folder,exe('compact'))
        if fn=='budget':budget.main(folder,exe('budget'))
        if fn=='meter':budget.main(folder,exe('budget'),1)
        if fn=='identity':identity.main(folder,exe('identity'))
        if fn=='lateral':lateral.main(folder,exe('lateral'))
        if fn=='raw':rawcheck.check(folder)
        if fn=='tables':move_tables(root,root/'tables')
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('root',type=Path)
    a.add_argument('--fr3',type=Path)
    a.add_argument('--assets',type=Path)
    ops=['confirm','links','compact','lateral','budget','meter','identity','raw','tables']
    a.add_argument('--steps',nargs='+',choices=ops,default=ops)
    args=a.parse_args()
    main(args.root.resolve(),args.fr3,args.assets,args.steps)
