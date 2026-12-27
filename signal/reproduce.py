"""Rebuild the v1.5 experiments in a user-selected directory outside the repository."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import sys
import subprocess
import shutil
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PUBLIC = ROOT / 'data' / 'signal'
PANELS = ('original', 'fresh')
ORACLES = {'enumerate':'oracle','check_independent':'independent-oracle',
           'check_regret':'sensitivity-oracle','check_robust':'robust-oracle',
           'check_triple':'triple-oracle','check_bridge':'bridge-oracle',
           'check_recycle':'wallet-oracle','check_lists':'lists-oracle'}
STAGES = ('build', 'oracles', 'base', 'methods', 'pools', 'records', 'orders',
          'dynamics', 'depth', 'profile', 'verify')


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--stage', choices=(*STAGES, 'e', 'all'), default='e')
    p.add_argument('--cxx', default=os.environ.get('CXX', 'c++'),
                   help='Path to a C++17 compiler or the zig executable')
    p.add_argument('--workers', type=int, default=4)
    p.add_argument('--xml', type=Path, help='Menagerie FR3 XML')
    p.add_argument('--mesh', type=Path, help='Folder with link0.stl through link7.stl')
    p.add_argument('--tudl', type=Path)
    p.add_argument('--repeat', type=Path)
    p.add_argument('--hope', type=Path)
    args = p.parse_args()
    if not __debug__:p.error('Python assertions must be enabled')
    work = args.work.resolve()
    if work == ROOT or ROOT in work.parents:p.error('Use an external working directory')
    if args.work.is_file() or args.work.resolve().parent == work:p.error('Choose a working directory')
    if args.workers < 1:p.error('Set --workers to at least 1')
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1',
               PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1', TMPDIR=str(work/'tmp'),
               TMP=str(work/'tmp'), TEMP=str(work/'tmp'))
    src, nom, fields, bin_, result, plant = (work / k for k in
                        ('guarded','nominal','fields','bin','result','plant'))
    g, d, e = (result / k for k in ('guarded','holdout','deadlines'))
    for path in (src, nom, fields, bin_, result, plant, g, d, e, work/'tmp',
                 result/'nominal', result/'repeat'):
        path.mkdir(parents=True, exist_ok=True)
    workers = ['--workers', args.workers]

    def exe(name):
        return bin_/(name+('.exe' if os.name == 'nt' else ''))

    def run(*cmd, capture=False):
        print('>', ' '.join(map(str, cmd)), flush=True)
        return subprocess.run(list(map(str,cmd)), env=env, cwd=work, check=True,
                              stdout=subprocess.PIPE if capture else None).stdout

    def task(stem, *pars):
        run(sys.executable, '-B', HERE/(stem+'.py'), *pars)

    def compile_one(stem):
        cxx=shutil.which(args.cxx)
        if not cxx:raise FileNotFoundError(args.cxx)
        base=[cxx]
        if Path(args.cxx).stem == 'zig':base.append('c++')
        run(*base, '-O3', '-std=c++17', HERE/(stem+'.cpp'), '-o', exe(stem))

    def build(names):
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(compile_one, names))

    def orders(panel, destination):
        if panel == 'E':task('final_panel', destination)
        task('lists', panel, exe('list'), destination, *workers)
        for binary,extra in [('orders',[]),('menus',['--free'])]:
            for kind in ('route','stop'):
                task('orders', panel, src, exe(binary), destination,
                     *workers, *extra, '--training', kind)

    def stage(name):
        print('Running', name, flush=True)
        if name == 'e':
            build(['list','orders','menus','check_lists'])
            check=run(exe('check_lists'),capture=True).replace(b'\r\n',b'\n')
            assert check==(PUBLIC/'lists-oracle.csv').read_bytes().replace(b'\r\n',b'\n')
            with np.load(PUBLIC/'training.npz') as p0:
                for k in ('route','stop'):
                    a=p0[k];assert a.shape==(1,127,253)
                    np.save(src/f'wallet-offset8-{k}.npy',a)
            orders('E',e)
            for f in sorted(e.glob('*.npz')):
                with np.load(f) as a,np.load(PUBLIC/'deadlines'/f.name) as b:
                    assert set(a.files)==set(b.files)
                    for key in a.files:
                        x,y=a[key],b[key]
                        if x.dtype.kind in 'biu':np.testing.assert_array_equal(x,y)
                        else:np.testing.assert_allclose(x,y,atol=1.e-7,rtol=1.e-9)
            print('Independent sample E replay matches the released arrays.')
        elif name == 'build':
            build(sorted(f.stem for f in HERE.glob('*.cpp')))
        elif name == 'oracles':
            for app,stem in ORACLES.items():
                raw=run(exe(app), capture=True).replace(b'\r\n',b'\n')
                (result/(stem+'.csv')).write_bytes(raw)
                assert raw==(PUBLIC/(stem+'.csv')).read_bytes().replace(b'\r\n',b'\n')
            task('test_stream',exe('continuation'))
            task('test_wallet',exe('wallet'),exe('project'))
        elif name == 'base':
            for panel in PANELS:
                task('query',panel,nom,exe('ask'))
                task('allocation',panel,nom,exe('allocate'),'--compare',nom)
                task('unrestricted',panel,nom,exe('open'),'--compare',nom)
                task('allocation',panel,src,exe('allocate'),'--radius','30.5')
                task('unrestricted',panel,src,exe('open'),'--radius','30.5','--compare',src)
                task('extensions',panel,src,exe('extensions'))
                task('panel',panel,fields)
                task('policy',fields,'--panel',panel)
            task('panel','fresh',fields,'--lift')
            for fee in (1,30):
                task('allocation','fresh',src,exe('allocate'),'--radius','30.5','--fee',fee)
            task('summarize',nom,src,fields,result)
            task('extensions','report',src,g)
        elif name == 'methods':
            for panel in PANELS:
                for s in ('bulk','interface','relay','independent','control','switch',
                          'overlap','regret','robust','triple','bridge','unfold'):
                    extra=workers if s in ('independent','overlap','regret','robust',
                                           'triple','bridge','unfold') else []
                    task(s,panel,exe(s),src,g,*extra)
            task('bridge_trace',exe('bridge_trace'),g)
            task('sensor',src,exe('allocate'),result)
            task('mismatch',src,result)
            task('trace',src,g,exe('trace'))
            task('examples',exe('examples'),g)
            for s in ('witness','kraft','example_cuts'):task(s,result)
            for s in ('width','rail'):task(s,exe('width'),src,result,*workers)
        elif name == 'pools':
            task('single',exe('single'),src,*workers)
            for s in ('stream','mix'):task(s,exe('continuation'),src,g)
        elif name == 'records':
            for panel in PANELS:
                task('byte_menu',panel,exe('bytes'),src,*workers)
                task('recycle',panel,exe('recycle'),src)
            task('wallet',exe('wallet'),src,g)
            task('project',exe('project'),src,g)
            task('replicate',src,d,exe('bytes'),exe('recycle'),exe('wallet'),exe('project'),*workers)
            task('equal_law',exe('project'),src,g)
            task('equal_law',exe('project'),src,d,'--replica')
            np.savez_compressed(result/'training.npz',**{
                k: np.load(src/f'wallet-offset8-{k}.npy') for k in ('stop','route')})
        elif name == 'orders':
            for panel,dest in [('B',g),('D',d),('E',e)]:orders(panel,dest)
        elif name == 'dynamics':
            if not (args.xml and args.mesh):p.error('Supply --xml and --mesh')
            for force in (0,200):
                task('plant',args.xml.resolve(),args.mesh.resolve(),result,plant,'--delta-g',force)
            for panel in PANELS:
                task('clearance',panel,nom,result/'nominal',plant,'--plant',result)
                task('clearance',panel,src,g,plant,'--plant',result)
                task('clearance',panel,src,g,plant,'--plant',result,'--all-plans')
                task('portclear',panel,src,g,plant)
            for panel in ('B','D'):task('queue_clear',panel,src,exe('recycle'),plant,result)
            for panel,dest in [('B',g),('D',d),('E',e)]:
                for name,extra in [('orders',[]),('menus',['--free'])]:
                    task('orders',panel,src,exe(name),dest,'--audit',plant,*extra)
        elif name == 'depth':
            if not (args.tudl and args.repeat and args.hope):p.error('Supply --tudl, --repeat and --hope')
            for s in ('recorded','tracks','seams','anchor','capacity'):
                task(s,args.tudl.resolve(),result)
                task(s,args.repeat.resolve(),result/'repeat','--repeat')
            for extra in ([],['--aspect']):
                task('hope',args.tudl.resolve(),args.hope.resolve(),result,*extra)
        elif name == 'profile':
            task('timing',src,result,exe('bench'))
            task('cost',exe('clock'),src,result)
            task('timeout',src,result)
            task('profile_stream',exe('profile'),src,result)
            task('forward',e,exe('forward'),result/'training.npz')
            task('command_example',e,exe('command_example'),result/'training.npz')
        elif name == 'verify':
            task('verify','--data',result)
    for s in STAGES if args.stage=='all' else [args.stage]:stage(s)


if __name__ == '__main__':
    main()
