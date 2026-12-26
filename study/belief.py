"""Finite sets for the route. Hidden disk state IDs never enter a decision."""
from itertools import product
from functools import lru_cache
import numpy as np

from route import XY, CUT, DATA, geometry, CAMS, APPS, PHASES
from fixtures import signature
from envelope import Tile

N=len(XY)
FULL=(1<<N)-1
RIGHT=sum(1<<i for i in range(N) if i%35==34)
LEFT=sum(1<<i for i in range(N) if i%35==0)
BITS=tuple(1<<i for i in range(N))
_,REST,APP,EXC=geometry()


def mask(x):
    return int.from_bytes(np.packbits(x,bitorder='little').tobytes(),'little')


def members(bits):
    while bits:
        low=bits & -bits
        yield low.bit_length()-1
        bits^=low


def adj(x):
    return (x | ((x & ~RIGHT)<<1) | ((x & ~LEFT)>>1) | ((x<<35)&FULL) | (x>>35))


@lru_cache(None)
def reach(x,n):
    while n>0:
        x=adj(x)
        n-=1
    return x


CLEAR={(side,h):mask(CUT[:,side]>h) for side in (0,1) for h in range(40,81)}


class Camera:
    """An observed state stores the two oldest live sets and the latest set.

    The penultimate layer is unconstrained at a fresh decision. Its live set
    is the intersection of the neighborhoods of the second and fourth sets.
    At a wait it becomes the new oldest layer. At an excursion it expires.
    """
    def __init__(self,views,image):
        self.image=image
        self.views=views
        self.sig=signature(image[:,views[REST]])
        self.groups=tuple(mask(self.sig==j) for j in range(int(self.sig.max())+1))
        self.live={}
        self.branch={}
        self.group_by={}
        self.tiles={}
        self.index={}
        self.history={}
        self.initial=[self.menu(a) for a in APP]
        self.after={(side,h):self.menu(EXC[side,(h-40)//2,-4:-1])
                    for side in (0,1) for h in (40,42,44,60,80)}
        self.after_wait={i:self.menu([w[-1],REST,REST]) for i,w in tuple(self.history.items())}
        self.still=self.menu([REST]*3)
        for i in tuple(self.history):
            self.after_wait.setdefault(i,self.still)
        self.walk_counts={}
        self.splits={}

    def menu(self,w):
        key=self.views[list(w)].tobytes()
        if key in self.index:
            return self.index[key]
        i=len(self.index)
        self.history[i]=tuple(int(j) for j in w)
        self.index[key]=i
        addr=[]
        for t,v in enumerate(w):
            for j,sel in enumerate(self.views[v]):
                if not sel.any():
                    continue
                name=(j,sel.tobytes())
                if name not in self.tiles:
                    tile=Tile.make(0,str(j),self.image[:,j,:][:,sel])
                    split=tuple(mask(tile.code==z) for z in range(tile.patterns))
                    self.tiles[name]=(tile,split)
                tile,split=self.tiles[name]
                addr.append((-t,tile.bits.shape[1],j,tile,split))
        self.live[i]=tuple((-t,j,tile,split) for t,n,j,tile,split in sorted(addr))
        return i

    def possible(self,s):
        if s not in self.group_by:
            self.group_by[s]=tuple((j,u&s) for j,u in enumerate(self.groups) if u&s)
        return self.group_by[s]

    def future(self,c,x,action):
        """Pre-observation sets at the next epoch, (oldest, second, predicted)."""
        if not action:
            return c,x,reach(x,2)
        return reach(x,5),reach(x,6),reach(x,8)

    @staticmethod
    def condition(a,b,x):
        b=b&reach(x,2)
        return (a&adj(b),b,x)

    def start(self,z):
        return self.condition(FULL,FULL,self.groups[z])

    def responses(self,key):
        if key in self.branch:
            return self.branch[key]
        idx,a,b,x=key
        c=adj(b)&adj(x)
        options=[]
        for k,(t,j,tile,sp) in enumerate(self.live[idx]):
            relevant=(a,b,c)[t]
            possible=[(z0,z&relevant) for z0,z in enumerate(sp) if z&relevant]
            if len(possible)==1:
                continue
            branches=[]
            for code,u in possible:
                if t==0:
                    old=u
                    mid=adj(u)&b
                    pen=adj(mid)&c
                elif t==1:
                    old=a&adj(u)
                    mid=u
                    pen=c&adj(u)
                else:
                    pen=u
                    mid=b&adj(u)
                    old=a&adj(mid)
                now=x&adj(pen)
                assert now
                branches.append((code,old,mid,pen,now))
            options.append((k,tuple(branches)))
        self.branch[key]=tuple(options)
        return self.branch[key]

    def weights(self,key):
        """Local prior: uniform over feasible four-frame walks.

        All past evidence constrains the sets. Older likelihoods are not
        carried across decisions. Counts are used only for ranking.
        """
        i,a,b,x=key
        tag=a,b,x
        if tag not in self.walk_counts:
            c=adj(b)&adj(x)
            layers=[a,b,c,x]
            def counts(seq):
                out=[]
                w=None
                for g in seq:
                    if w is None:
                        w={j:1 for j in members(g)}
                    else:
                        w={j:sum(w.get(k,0) for k in NEIGHBORS[j]) for j in members(g)}
                    out.append(w)
                return out
            forward=counts(layers)
            backward=counts(layers[::-1])[::-1]
            rows=tuple(tuple((k,w*backward[t][k]) for k,w in forward[t].items())
                       for t in (0,1,2))
            size=sum(forward[3].values())
            self.walk_counts[tag]=size,rows
        return self.walk_counts[tag]

    def options(self,key):
        if key in self.splits:return self.splits[key]
        i,a,b,x=key
        out=[]
        if x.bit_count()>1:
            pen=adj(b)&adj(x)
            for k,bs in self.responses(key):
                if all(y==x and p==pen for _,_,_,p,y in bs):
                    continue
                size,rows=self.weights(key)
                t,j,tile,split=self.live[i][k]
                masses=[0]*len(split)
                for u,v in rows[t]:masses[int(tile.code[u])]+=v
                tr=tuple((z,masses[z],p,y) for z,old,mid,p,y in bs)
                assert sum(c for z,c,p,y in tr)==size and min(c for z,c,p,y in tr)>0
                out.append((k,tr))
        self.splits[key]=tuple(out)
        return self.splits[key]


NEIGHBORS=tuple(tuple(members(adj(u))) for u in BITS)
