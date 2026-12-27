"""Fetch two disjoint evaluation clips per object and light from BOP TUD-L.

Use the verified 576-frame ZIP as the source of the 192 fitting frames
and metadata. Only new depth ranges are downloaded. No images are saved
inside this repository. The evaluation script accepts the full BOP ZIP too.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile,ZIP_DEFLATED
import argparse
import json
import sys
import zlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'study'))
import tudl_sample as src


def clip(seq,k):
    mid=len(seq)*k//8
    return seq[mid-4:mid+4]


def fetch_more(archive,dest,directory=None,workers=2):
    dest.mkdir(parents=True,exist_ok=True)
    path=dest/'tudl_repeat.zip'
    if path.exists():raise FileExistsError(path)
    d=src.directory(Path(directory).read_bytes() if directory else
                    src.fetch(src.TEST,src.DIRECTORY,src.LENGTH-1))
    seen=set();tasks=[]
    with ZipFile(archive) as a:
        cameras={}
        for s in (1,2,3):
            root=f'test/{s:06d}/'
            name=root+'scene_camera.json'
            have=cameras[name]=a.read(name)
            if zlib.crc32(have)!=d[name][3]:raise ValueError('camera list differs')
            meta=json.loads(have)
            for light in range(1,9):
                ids=sorted(int(k) for k,v in meta.items() if v['light']==light)
                old=set(t for k in (2,4,6) for t in clip(ids,k))
                for n in (3,7):
                    seq=clip(ids,n)
                    if len(seq)!=8 or set(seq)&old:raise ValueError('clip overlap')
                    names=[root+f'depth/{t:06d}.png' for t in seq]
                    tasks.append((f'{s}_{light}_{n}',names))
                    seen.update(names)
        if len(seen)!=384:raise ValueError('expected 384 new frames')
        cache=dest/'ranges'
        cache.mkdir(exist_ok=True)
        def task(t):
            key,items=t
            raw=cache/(key+'.bin')
            def access(url,l,r):
                if raw.exists():
                    b=raw.read_bytes()
                    if len(b)!=r-l+1:raise ValueError('incomplete cached range')
                    return b
                b=src.fetch(url,l,r)
                with raw.open('xb') as out:out.write(b)
                return b
            answer=list(src.batch(d,items,access))
            print(key,'verified',flush=True)
            return answer
        with ThreadPoolExecutor(max_workers=workers) as e:
            data=list(e.map(task,tasks))
        with ZipFile(path,'x',compression=ZIP_DEFLATED) as target:
            for k,v in cameras.items():
                target.writestr(k,v)
                root=k.split('scene_camera')[0]
                meta=json.loads(v)
                for light in range(1,9):
                    ids=sorted(int(k) for k,u in meta.items() if u['light']==light)
                    for i in clip(ids,2):
                        f=root+f'depth/{i:06d}.png'
                        b=a.read(f)
                        if zlib.crc32(b)!=d[f][3]:raise ValueError('training frame differs')
                        target.writestr(f,b)
            for group in data:
                for k,v in group:target.writestr(k,v)
    print('Read the BOP TUD-L attribution in NOTICE.md. Local archive:',path)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('--directory',type=Path,help='optional verified original ZIP directory')
    p.add_argument('--workers',type=int,default=2)
    args=p.parse_args()
    fetch_more(args.archive,args.dest,args.directory,args.workers)
