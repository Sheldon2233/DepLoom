"""Check the packaged v1.2 results without overwriting any files."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter

ROOT=Path(__file__).resolve().parents[1]


def run(name,extra=()):
    start=perf_counter()
    args=['study/'+name+'.py'] if name!='tests' else ['-m','unittest','discover','-s','study','-p','test_*.py']
    print('START',name,flush=True)
    env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1')
    cmd=[sys.executable,'-B',*args,*extra]
    result=subprocess.run(cmd,cwd=ROOT,capture_output=True,encoding='utf-8',errors='replace',env=env)
    if result.returncode:
        print(result.stdout,result.stderr,file=sys.stderr,flush=True)
        result.check_returncode()
    line=(result.stdout+result.stderr).strip().splitlines()
    print('PASS',name,f'({perf_counter()-start:.1f} s)',line[-1] if line else '',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--quick',action='store_true',help='Audit tables and figures, test code and print the example only')
    p.add_argument('--geometry',action='store_true',help='Also regenerate the two ray archives in memory with MuJoCo')
    p.add_argument('--jobs',type=int,default=1,choices=[1,2,3,4],help='Maximum simultaneous child processes')
    p.add_argument('--tudl',nargs=2,type=Path,metavar=('DEPTH_ZIP','MESH_ZIP'),help='Recompute recorded-depth results from local BOP files')
    opt=p.parse_args()
    if not __debug__:
        raise RuntimeError('Run with Python assertions enabled')
    t=perf_counter()
    run('tests')
    if opt.geometry:
        run('make_plane')
        run('route_masks')
    if opt.tudl:
        for stage in ('observations','temporal'):
            run(stage,[str(f.resolve(strict=True)) for f in opt.tudl])
    if not opt.quick:
        with ThreadPoolExecutor(max_workers=opt.jobs) as pool:
            tasks=['rollout','interval','bit_errors','route','compare','two','direct','stability','budget','error']
            list(pool.map(run,tasks))
    for a in ('example','summary','audit','observations','temporal','check','figures'):
        run(a)
    print(f'Passed in {perf_counter()-t:.1f} s. Timings were checked against the saved batches only.')


if __name__=='__main__':
    main()
