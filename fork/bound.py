"""Rational verification of a physical family approaching the envelope.

No policy or clearance routines from the C++ solver. Enumerate every root
and every permitted fixed partner, including the first dispatch and stops.
"""
from fractions import Fraction as Q
from math import ceil,pi,sqrt
import unittest
from scene import track,code,bits


def family(p,eps):
    assert 0<p<1 and 0<eps<min(p,1-p) and (p>=Q(1,2) or eps<1-2*p)
    u=1-eps
    x=p/u if p!=Q(1,2) else Q(1,2)
    y=x if p<Q(1,2) else 1-x
    assert x+y<=1
    return [{-16:u,16:eps},{k:v for k,v in [(-16,y),(0,1-x-y),(16,x)] if v},
            {-16:eps,16:u},{-16:Q(1)},{-16:1-p,16:p}]


def test_value(P,Z,k):
    # Gap at (g - 1/2) * 80. Each compatible current center is at most
    # two mm from its old position. Test hundredths of a millimeter.
    for g in range(4):
        y=abs(80*g-40)
        d=2*ceil(max(pi*y/4,pi*sqrt(y/.16))/2)
        m=4000-3404-4*(40+12*k+d)
        u=Z.get(g,max(P[g]))+2
        v=Z.get(g+1,min(P[g+1]))-2
        if 100*u<m and -100*v<m:
            assert 40+12*k+2*d+200<=600
            return Q(1)
    assert 40+12*k+2*200+200>600
    return Q(0)


def values(P,forced):
    adaptive=fixed=Q(0) if forced else test_value(P,{},0)
    roots=[]
    for i,dist in enumerate(P):
        partners=[j for j in range(5) if j!=i]
        pay={j:Q(0) for j in partners}
        opt=Q(0)
        for z,w in dist.items():
            stop=Q(0) if forced else test_value(P,{i:z},1)
            row=[]
            for j in partners:
                val=sum(m*test_value(P,{i:z,j:o},2) for o,m in P[j].items())
                val=max(val,stop)
                pay[j]+=w*val
                row.append(val)
            opt+=w*max(row)
        roots.append(opt)
        adaptive=max(adaptive,opt)
        fixed=max(fixed,*pay.values())
    return adaptive,fixed,roots


class Sharpness(unittest.TestCase):
    def test_rail(self):
        grid=track(80)
        patterns=dict(zip(map(int,grid),code(bits(80,2,0))))
        self.assertEqual(len({patterns[k] for k in (-16,0,16)}),3)
        self.assertTrue({z+d for z in (-16,0,16) for d in (-2,0,2)}<=set(grid))
    def test_envelope(self):
        for p in [Q(j,20) for j in range(1,20)]:
            for eps in (Q(1,100),Q(1,1000),Q(1,100000)):
                bank=family(p,eps)
                self.assertTrue(all(sum(q.values())==1 for q in bank))
                goal=min(1,3*p-2*p*p)
                lower=2*p+(1-2*p/(1-eps))*p if p<Q(1,2) else 1-eps
                for forced in (True,False):
                    a,f,v=values(bank,forced)
                    self.assertEqual(f,p)
                    self.assertEqual(v[1],a)
                    self.assertEqual(a,lower)
                    self.assertTrue(0<=goal-a<=eps)
                    # A common success branch gives any attainable B.
                    for b in [Q(0),Q(1,4),Q(1,2),Q(9,10)]:
                        A,F=b+(1-b)*a,b+(1-b)*f
                        self.assertLessEqual((A-F)*(1-b),2*(F-b)*(1-F))
                        self.assertLessEqual(A-F,(1-b)/2)


if __name__=='__main__':
    unittest.main()
