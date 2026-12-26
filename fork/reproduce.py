"""Reproduce the transfer experiments from seeds. Never write into data/."""
from pathlib import Path
import argparse
import csv
import os
import subprocess
import sys
from panels import SETS, FOLLOW
from geometry import emit

HERE=Path(__file__).resolve().parent
SCRIPTS={'bank':'experiment','bench':'benchmark','access':'access','line':'line',
         'allocation':'allocation','lift':'lift','confirm':'confirm','paired':'paired','compact':'compact','lateral':'lateral','budget':'budget','identity':'identity','mean':'mean','lazy':'lazy','curve':'curve','pilot':'../crossing/pilot'}
PANELS=('primary','shifted')


def py(name,*args):
    subprocess.run([sys.executable,'-B',HERE/(name+'.py'),*map(str,args)],check=True)


def executable(root,stem):
    return root/(stem+'.exe' if os.name=='nt' else stem)


def build(root,cc):
    root.mkdir(parents=True,exist_ok=True)
    for key,source in SCRIPTS.items():
        print('Compiling',key,flush=True)
        subprocess.run([*cc,'-std=c++17','-O3','-DNDEBUG',str(HERE/(source+'.cpp')),
                        '-o',str(executable(root,key))],check=True)


def run(root,program,src,dst,*args):
    print('Running',program,src,dst or 'audit',flush=True)
    with (root/src).open('rb') as inp:
        cmd=[str(executable(root,program)),*map(str,args)]
        if not dst:
            return subprocess.check_output(cmd,stdin=inp).decode().strip()
        with (root/dst).open('wb') as out:
            subprocess.run(cmd,stdin=inp,stdout=out,check=True)


def pilot(root):
    py('../crossing/scene',root/'pilot.in','--blocks',24,'--runs',72)
    run(root,'pilot','pilot.in','pilot.csv')


def evaluate(root):
    py('theorem')
    py('panels',root,'development')
    run(root,'bank','development.in','tune.csv','tune')
    with (root/'tune.csv').open() as f:
        rows=list(csv.DictReader(f))
    key=max(rows,key=lambda r:float(r['p']))['threshold']
    print('Development threshold',key,flush=True)
    if float(key)!=.025:raise RuntimeError('threshold changed')
    records=[]
    for name in (*SETS,*FOLLOW):
        if name!='development':py('panels',root,name)
        if name in SETS:
            run(root,'bank',name+'.in',name+'.out','evaluate',key,root/(name+'.front'))
        else:
            run(root,'bank',name+'.in',name+'.out','sensitivity',key)
        n,cov,bad=map(int,run(root,'bank',name+'.in',None,'audit').split(','))
        records.append((name,n,cov,bad))
        if name in PANELS:run(root,'access',name+'.in',name+'.access')
    emit(root/'audit.csv','panel cases covered mismatches',records)


def motion(root):
    py('geometry',root,'sensor',*SETS,*FOLLOW)
    py('servo',root)
    py('calibrate',root,executable(root,'bank'))


def orders(root):
    py('line',root)
    for k in PANELS:
        for program in ('line','allocation'):
            run(root,program,k+'.line',k+'-'+program+'.csv')
    py('line_check',root)


def time_planners(root):
    with (root/'timing.csv').open('w',newline='\n',encoding='ascii') as f:
        for a,b in [(0,0),(1,0),(0,8),(0,16),(0,32),(0,64)]:
            lines=run(root,'bench','primary.in',None,a,b).splitlines()
            f.write('\n'.join(lines[1:] if a or b else lines)+'\n')


def main():
    ops=['build','pilot','bank','motion','bypass','paired','lift','arm','confirm','compact','lateral','budget','meter','identity','raw','links','retime','mean','lazy','curve','opportunity','storage','orders','bridge','timing','tables','validate']
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('output',type=Path,help='scratch directory, outside published data')
    a.add_argument('--steps',nargs='+',choices=ops,default=ops)
    a.add_argument('--cc',nargs='+',default=['c++'],help='e.g. g++ or zig c++')
    a.add_argument('--jobs',type=int,default=2,help='v1.3 trajectory workers')
    a.add_argument('--assets',type=Path,help='optional alternate folder containing the eight FR3 collision meshes')
    a.add_argument('--tudl',type=Path,help='optional TUD-L archive containing the 576 depth frames')
    a.add_argument('--fr3',type=Path,help='optional path to original franka_fr3/fr3.xml for FK validation')
    args=a.parse_args()
    root=args.output.resolve()
    if root==HERE.parent or HERE in root.parents or root==HERE or HERE.parent/'data' in (root,*root.parents):
        a.error('Choose a separate scratch directory.')
    root.mkdir(parents=True,exist_ok=True)
    for phase in args.steps:
        print('Stage',phase,flush=True)
        if phase=='build':build(root,args.cc)
        if phase=='pilot':pilot(root)
        if phase=='bank':evaluate(root)
        if phase=='motion':motion(root)
        if phase=='bypass':py('bypass',root,executable(root,'bank'))
        if phase=='paired':
            for name in (*PANELS,'planar','planar2'):
                run(root,'paired',name+'.in',name+'.paired','planar' if name.startswith('planar') else 'normal')
        if phase=='lift':
            for name in PANELS:run(root,'lift',name+'.in',name+'-lift.csv')
        if phase=='arm':py('arm',root,executable(root,'bank'),*(['--fr3',args.fr3] if args.fr3 else []))
        if phase=='confirm':py('confirm',root,executable(root,'confirm'),*(['--fr3',args.fr3] if args.fr3 else []))
        if phase=='compact':py('compact',root,executable(root,'compact'))
        if phase=='lateral':py('lateral',root,executable(root,'lateral'))
        if phase=='budget':py('budget',root,executable(root,'budget'))
        if phase=='meter':py('budget',root,executable(root,'budget'),1)
        if phase=='identity':py('identity',root,executable(root,'identity'))
        if phase=='raw':py('rawcheck',root)
        if phase=='links' and args.fr3:
            meshes=args.assets or args.fr3.parent/'assets'
            if all((meshes/f'link{j}.stl').is_file() for j in range(8)):
                py('links',root,args.fr3,'--assets',meshes)
            else:print('FR3 collision meshes absent. Run links after obtaining the eight STL files.')
        if phase=='retime':py('retime',root,*(['--fr3',args.fr3] if args.fr3 else []),
                             *(['--assets',args.assets] if args.assets else []))
        if phase=='mean':py('mean',root/'retimed',executable(root,'mean'))
        if phase=='lazy':py('lazy',root,executable(root,'lazy'))
        if phase=='curve':
            py('bound')
            py('curve',root,executable(root,'curve'))
        if phase=='opportunity':py('opportunity',root,executable(root,'confirm'),executable(root,'compact'))
        if phase=='storage' and args.tudl:py('storage',root,args.tudl)
        if phase=='orders':orders(root)
        if phase=='bridge':
            for name in ('dev','newpaths','newviews'):
                py('bridge',root/('bridge-'+name+'.csv'),args.jobs,name)
        if phase=='timing':time_planners(root)
        if phase=='tables':py('aggregate',root,root/'tables')
        if phase=='validate':py('check',root/'tables')


if __name__=='__main__':
    main()
