"""Optional retrieval of only the TUD-L records used in DepLoom.

Run with a new output directory outside the repository. No network requests
are made by reproduce.py. This helper accesses public BOP files only. It
checks the central directory, ZIP member names, data sizes and CRCs before
placing the selected depth PNGs and JSON files in a small local ZIP.
"""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
import time
from urllib.request import Request,urlopen
from zipfile import ZipFile,ZIP_DEFLATED
import zlib

BASE='https://huggingface.co/datasets/bop-benchmark/tudl/resolve/6527f7d4b25d3e2e8dec84529284d9797b15f7b5/'
TEST=BASE+'tudl_test_all.zip'
MODELS=BASE+'tudl_models.zip'
LENGTH=14901781951
DIRECTORY=14893337012
DIR_HASH='c881b7f34312b1d925a3b63af0014925ee45e5a22505b136db45a2d4ebb63c73'
MESH_HASH='e649682d78d8e1ea463633cd09421b49b43600b32d84587eec3bcbe4a63e6a0f'


def fetch(url,first=None,last=None):
    headers={'Accept-Encoding':'identity'}
    if first is None:
        size=2484229
    else:
        size=last-first+1
        headers['Range']=f'bytes={first}-{last}'
    for attempt in range(3):
        try:
            with urlopen(Request(url,headers=headers),timeout=90) as r:
                if first is not None:
                    expected=f'bytes {first}-{last}/{LENGTH}'
                    if r.status!=206 or r.headers.get('Content-Range','').lower()!=expected:
                        raise ValueError('Server did not honor the requested range. Use the original BOP archives.')
                b=r.read(size+1)
                if len(b)!=size:
                    raise OSError('Incomplete response')
                return b
        except OSError:
            if attempt==2:
                raise
            time.sleep(2**attempt)


def directory(data):
    if sha256(data).hexdigest()!=DIR_HASH:
        raise ValueError('The public ZIP directory has changed.')
    j=0
    result={}
    # This parser is specific to this pinned ZIP64 central directory.
    # Each member is small. Only the local file offset can require 64 bits.
    while data[j:j+4]==b'PK\x01\x02':
        crc,compressed,original=struct.unpack_from('<III',data,j+16)
        n,e,c=struct.unpack_from('<HHH',data,j+28)
        offset=struct.unpack_from('<I',data,j+42)[0]
        name=data[j+46:j+46+n].decode()
        if offset==0xffffffff:
            if data[j+46+n:j+50+n]!=b'\x01\x00\x08\x00':
                raise ValueError('Unexpected offset encoding')
            offset=struct.unpack_from('<Q',data,j+50+n)[0]
        result[name]=(offset,compressed,original,crc)
        j+=46+n+e+c
    if len(result)!=95666:
        raise ValueError('Unexpected ZIP directory')
    return result


def batch(entries,names,get):
    start=entries[names[0]][0]
    i,n,_,_=entries[names[-1]]
    if i+n+127-start>6_000_000:
        raise ValueError('Unexpected archive layout')
    buf=get(TEST,start,i+n+127)
    for name in names:
        offset,compressed,original,crc=entries[name]
        o=offset-start
        n,e=struct.unpack_from('<HH',buf,o+26)
        if buf[o:o+4]!=b'PK\x03\x04' or buf[o+30:o+30+n].decode()!=name:
            raise ValueError('Unexpected member name')
        p=o+30+n+e
        data=zlib.decompressobj(-15).decompress(buf[p:p+compressed],original+1)
        if len(data)!=original or zlib.crc32(data)!=crc:
            raise ValueError('Member verification failed for '+name)
        yield name,data


def build(out,get=fetch):
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    dest=out/'tudl_576.zip'
    mesh=out/'tudl_models.zip'
    if dest.exists():
        raise FileExistsError(dest)
    if mesh.exists():
        data=mesh.read_bytes()
    else:
        data=get(MODELS)
    if sha256(data).hexdigest()!=MESH_HASH:
        raise ValueError('Mesh archive checksum mismatch')
    entries=directory(get(TEST,DIRECTORY,LENGTH-1))
    payload=BytesIO()
    with ZipFile(payload,'w',compression=ZIP_DEFLATED) as result:
        for s in (1,2,3):
            folder=f'test/{s:06d}/'
            info=[folder+'scene_'+tag+'.json' for tag in ['camera','gt','gt_info']]
            meta=dict(batch(entries,info,get))
            camera=json.loads(meta[info[0]])
            kept=[]
            for light in range(1,9):
                seq=sorted(int(k) for k,c in camera.items() if c['light']==light)
                for slot in (1,2,3):
                    center=len(seq)*slot//4
                    ids=seq[center-4:center+4]
                    names=[folder+f'depth/{i:06d}.png' for i in ids]
                    for name,blob in batch(entries,names,get):
                        result.writestr(name,blob)
                    kept.extend(ids)
                print('Verified',s,light,flush=True)
            if len(set(kept))!=192:
                raise ValueError('Unexpected sample size')
            # Preserve the full camera list for selecting the specified windows.
            result.writestr(info[0],meta[info[0]])
            for name in info[1:]:
                table=json.loads(meta[name])
                result.writestr(name,json.dumps({str(j):table[str(j)] for j in kept}))
    if not mesh.exists():
        with mesh.open('xb') as h:
            h.write(data)
    with dest.open('xb') as h:
        h.write(payload.getvalue())
    print('Read the BOP TUD-L attribution in NOTICE.md. Local data:',dest,mesh)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path,help='Output directory outside the project tree')
    args=p.parse_args()
    build(args.out)
