"""Check the five-bit scheme against raw transcripts, including every null."""
from itertools import product,combinations
import unittest
import numpy as np
from anchor import confirm, primary_trial, four_pass, fit, play
from tracks import execute


class Anchor(unittest.TestCase):
    def test_branch_lengths(self):
        # Enumerate all leaf depths arising with nonempty replies.
        words=('00','01','10','110','111')
        self.assertFalse(any(x!=y and x.startswith(y) for x,y in product(words,repeat=2)))
        self.assertEqual(sum(2**-len(x) for x in words),1)
        for idx,x in enumerate(words):
            self.assertEqual(len(x)+1+(2 if idx<3 else 1),5)

    def test_primary_exact(self):
        for m in (1,2,3,4):
            for pos in combinations(range(5),m):
                for x,y in product(range(6),range(-1,5)):
                    self.assertEqual(execute(x,y,pos),four_pass(x,y,pos))
                    if m==4:continue
                    for right in (False,True):
                        v,blocked=primary_trial(y if right else x,x if right else y,pos,right)
                        self.assertEqual(v,execute(x,y,pos))
                        self.assertEqual(blocked,y<min(pos) if right else x>max(pos))

    def test_recovers_on_null_only(self):
        for m in (1,2,3):
            for positions in combinations(range(3),m):
                for x,y,u,v in product(range(4),range(-1,3),range(4),range(-1,3)):
                    for k in [0,2]:
                        cond=y<min(positions) if k==2 else x>max(positions)
                        data=np.array([(u,v),(x,y),(u,v)])
                        ref=execute(x,y,positions)
                        for z in range(3):
                            value,blocked,_=confirm(data,(1,positions),(0,k,z,0))
                            self.assertEqual(blocked,cond)
                            self.assertEqual(value,int(ref or (cond and u<=z<=v)))

    def test_public_score(self):
        # Minima can take any values. On the reference menu the added
        # branch always preserves every successful old transcript.
        rng=np.random.default_rng(31)
        for r in range(6):
            for _ in range(12):
                info=rng.integers(-r-1,r+2,size=(16,4,2))
                z=fit(info,np.array([(-r,r)]*4),r)
                for trial in info:play(z,trial,r)


if __name__=='__main__':unittest.main()
