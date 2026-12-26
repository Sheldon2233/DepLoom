"""Checks for posterior retention, fee controls and address weighting."""
import unittest
import numpy as np
from credit import load_camera
from filtering import Filter,initialize, predict, METHODS
from forecast import priors,motion
from rounds import run
from sensitivity import Sweep
from route import disturbances, XY
from test_joint import moves
from address import class_ids


class Followup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cam=load_camera('repeat',0,1)

    def test_posterior_against_independent_transition(self):
        # Enumerate the observed stream from its very first frame, retaining
        # the previous center, with no four-layer cache or support projection.
        f=Filter(self.cam)
        u,v,idx,_,_,_=motion()
        c=self.cam
        row=disturbances(1,1,51891,1)[0][0].tolist()
        n=len(XY)
        def law(p):
            prob=np.zeros((2,len(u)))
            prob[0,idx[np.arange(n),np.arange(n)]]=(1-p)/n
            prob[1,idx[np.arange(n),np.arange(n)]]=p/n
            return prob

        def advance(P):
            Q=np.zeros_like(P)
            for m in range(2):
                for j in np.flatnonzero(P[m]):
                    for x,z in moves(u[j],v[j],m):
                        Q[m,idx[v[j],x]]+=P[m,j]*z
            return Q

        # Force a retrospective return in the overlap between two windows.
        # The dispatch after that is hypothetical and only advances viewpoints.
        for prior in (1,5):
            f.begin(prior,True)
            t=3
            key=f.start(c.initial[0],int(c.sig[row[t]]))
            evidence={t:c.sig==c.sig[row[t]]}
            for dt in (2,8,2,2):
                post=key[1:]
                for k,bs in f.partition(key)[2]:
                    layer,_,tile,_=c.live[key[0]][k]
                    s=t+layer-3
                    obs=tile.code[row[s]]
                    evidence[s]=evidence.get(s,True)&(tile.code==obs)
                    post=next(g for z,_,g,_ in bs if z==obs)
                    break
                P=law(prior/10.)
                for i in range(t+1):
                    if i:P=advance(P)
                    if i in evidence:P*=evidence[i][v]
                    P/=P.sum()
                ids,w,cols,inv=f.weights(post,f.source)
                Q=np.zeros_like(P)
                for m in range(2):
                    Q[m,cols]=np.bincount(inv,weights=w[m],minlength=len(cols))
                np.testing.assert_allclose(Q,P,atol=2.e-13)
                t+=dt
                evidence[t]=c.sig==c.sig[row[t]]
                key=f.update(key[0],post,0,42 if dt==8 else 0,dt,int(c.sig[row[t]]))

    def test_local_and_nominal(self):
        c=self.cam
        f=Filter(c)
        p=Sweep(c)
        p.reset(2,'mix')
        rows,signs=disturbances(1,0,51491,48)
        for row,s in zip(rows,signs):
            for name in METHODS:
                args=row.tolist(),int(s),0,2,name,lambda *a:None
                f.begin(5,False)
                self.assertEqual(run(p,*args),run(f,*args))

    def test_law_and_edge_weights(self):
        f=Filter(self.cam)
        for key in [f.start(self.cam.initial[0],j) for j in range(len(self.cam.groups))]:
            if not self.cam.live[key[0]]:continue
            ids,_,_,_,weight=class_ids(self.cam,key,(0,1))
            prior=priors()[0][:,ids].sum(0)
            np.testing.assert_allclose(prior/prior.sum(),weight/weight.sum(),atol=1.e-14)
            self.assertAlmostEqual(initialize(5).sum(),1.)
            self.assertAlmostEqual(predict(initialize(5),8).sum(),1.)


if __name__=='__main__':
    unittest.main()
