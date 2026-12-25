"""Rebuild analytical figures from tables and actual compatible states."""
from html import escape
from pathlib import Path
from math import log10
import argparse
import numpy as np
from fixtures import ROOT,DATA,records,bowl
from compare import support_score,possible_sets
from envelope import plan

NAVY='#1D3B55'
TEAL='#007469'
GRAY='#52687B'
BLUE='#476F9F'
RUST='#A94C21'
GOLD='#D89C47'
MID='#B4C5D3'
LINE='#CFDCE5'
LIGHT='#EFF4F8'
AQUA='#E2F3F0'
PAPER='#FFFFFF'
INK='#112536'
BLACK='#172939'
WHITE='#FFFFFF'


class Canvas:
    def __init__(self,title,w,h):
        self.buf=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
                  f'<title>{escape(title)}</title>']
        self.box(0,0,w,h,WHITE)
    def box(self,x,y,w,h,c,stroke='none',s=0,rx=0):
        self.buf.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{c}" stroke="{stroke}" stroke-width="{s}" rx="{rx}"/>')
    def text(self,x,y,t,sz=20,c=INK,a='start',bold=False):
        weight=700 if bold else 400
        self.buf.append(f'<text x="{x:.2f}" y="{y:.2f}" font-family="Arial, Liberation Sans, sans-serif" font-size="{sz}" font-weight="{weight}" text-anchor="{a}" fill="{c}">{escape(str(t))}</text>')
    def line(self,x,y,u,v,c=LINE,s=2,dash='none'):
        self.buf.append(f'<line x1="{x:.2f}" y1="{y:.2f}" x2="{u:.2f}" y2="{v:.2f}" stroke="{c}" stroke-width="{s}" stroke-dasharray="{dash}"/>')
    def poly(self,pts,c,s=2,dash='none',fill='none'):
        p=' '.join(f'{x:.2f},{y:.2f}' for x,y in pts)
        self.buf.append(f'<polyline points="{p}" fill="{fill}" stroke="{c}" stroke-linejoin="round" stroke-width="{s}" stroke-dasharray="{dash}"/>')
    def circle(self,x,y,r,c,stroke='none',s=0):
        self.buf.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{c}" stroke="{stroke}" stroke-width="{s}"/>')
    def arrow(self,x,y,w,c):
        self.poly([(x,y-3),(x+w-12,y-3),(x+w-12,y-10),(x+w,y),(x+w-12,y+10),(x+w-12,y+3),(x,y+3),(x,y-3)],c,1,fill=c)
    def end(self):
        return '\n'.join(self.buf+['</svg>'])+'\n'


def teaser():
    import xml.etree.ElementTree as ET
    s=next(z for z in bowl() if z.config=='68')
    cur=s.now==0
    ids=np.flatnonzero(cur)
    p=plan(s.graph,s.tiles,cur,s.cut)
    walks=s.sessions[cur[s.sessions[:,-1]]]
    supports=possible_sets(s,p.tiles)
    chosen=[5,1]
    assert p.choice['mean']==chosen[0] and len(walks)==6330 and len(ids)==80
    v=Canvas('Read one historical tile under wrist occlusion. Mask 68.',1020,435)
    v.box(2,2,1016,431,WHITE,LINE,2,10)
    for x,label in [(19,'1   Wrist occlusion'),(347,'2   Two of six tiles'),(700,'3   Mean gain per history')]:
        v.text(x,37,label,23,NAVY,bold=True)
    # Use the same unmodified simulation render as the original rail diagram.
    item=ET.parse(ROOT/'figures/editable/selection.drawio').find('.//mxCell[@id="mj_fr3"]')
    png=item.get('style').split('image=data:image/png,')[1].split(';')[0]
    v.buf.append(f'<image x="19" y="53" width="175" height="140" preserveAspectRatio="xMidYMid meet" href="data:image/png;base64,{png}"/>')
    v.text(208,83,'Bowl',19,RUST,bold=True)
    v.text(208,106,'on rail',18,GRAY)
    v.text(208,149,'Cup',19,BLUE,bold=True)
    v.text(208,172,'in hand',18,GRAY)
    # Positions compatible with the current all-background signature.
    X=lambda i:20+(i+112)*1.17
    for i in range(-112,113):
        v.box(X(i),207,1.22,14,TEAL if cur[i+112] else LIGHT)
    v.text(19,248,'80 possible centers',20,INK)
    v.text(19,275,'6,330 motion histories',20,INK)
    for x in (313,666):
        v.line(x,54,x,122)
        v.arrow(x-20,150,40,BLUE)
        v.line(x,178,x,280)
    header=next(x for x in records(ROOT/'data/visibility.csv') if x['mask']=='68')
    ticks=np.arange(-158,159,4)
    def visible(key):
        return np.repeat([v=='1' for v in header[key]],4)
    for i,j in enumerate(chosen):
        q=p.tiles[j]
        Q,T=support_score(ids,s.cut[ids],supports[j][0])
        assert Q==2091 and T==41
        y=74+i*112
        v.text(347,y,('A at −80 ms','A at −40 ms')[i],21,TEAL if i==0 else BLUE,bold=True)
        v.text(633,y,f'{q.bits.shape[1]} rays',19,GRAY,'end')
        a=visible(('older','prior')[i])[ticks<-24]
        for k,flag in enumerate(a):
            v.box(347+k*8.5,y+14,7,22,(TEAL if i==0 else BLUE) if flag else '#E1E9EF')
        v.text(347,y+65,'Position score',19,GRAY)
        v.text(633,y+65,f'{Q:,}',20,INK,'end',True)
        z=q.code[walks[:,q.frame]]
        gain=(p.deadlines[j][z]-p.base).sum(axis=1)
        assert set(gain)<=set([41,55,0])
        v.text(700,y,f'{p.totals[j]:,} / {len(walks):,}',20,NAVY)
        v.text(998,y,f'{p.totals[j]/len(walks):.2f}',22,TEAL if i==0 else BLUE,'end',True)
        left=700
        for g,c in [(41,TEAL),(55,GOLD),(0,'#DFE7EF')]:
            count=int((gain==g).sum())
            if not count:
                continue
            w=count*298/len(walks)
            v.box(left,y+14,w,31,c)
            if w>65:
                v.text(left+w/2,y+37,f'{count:,}',18,INK if g==0 else WHITE,'middle',True)
            left+=w
    v.text(700,265,'Gain',18,GRAY)
    for x,c,label in [(770,TEAL,41),(850,GOLD,55),(930,'#DFE7EF',0)]:
        v.box(x,251,17,15,c)
        v.text(x+24,265,label,19,INK)
    v.line(20,295,1000,295)
    row=next(z for z in records(DATA/'challenges.csv') if z['scene']=='bowl1' and z['config']=='68' and z['label']=='0')
    trace=list(map(int,row['witness_state_ids'].split()))
    v.text(20,321,'Separate replays',19,GRAY,bold=True)
    v.text(346,321,'Measured tile',19,GRAY,bold=True)
    v.text(700,321,'Extra requests released',19,GRAY,bold=True)
    for i,j in enumerate(chosen):
        yo=351+48*i
        q=p.tiles[j]
        bits=q.bits[trace[q.frame]]
        extra=int((p.verify(j,bits)-p.base).sum())
        assert extra==(0,55)[i]
        col=(TEAL,BLUE)[i]
        v.box(19,yo-19,257,39,(AQUA,LIGHT)[i],rx=5)
        v.text(32,yo+7,('Selected   A at −80 ms','Alternative   A at −40 ms')[i],19,col,bold=True)
        v.arrow(292,yo,37,col)
        for k,bit in enumerate(bits):
            v.box(347+k*16,yo-10,12,21,TEAL if bit else WHITE,TEAL if bit else GRAY,1.4,1)
        v.arrow(646,yo,37,col)
        v.text(700,yo+7,('0    Wait','55    Motion available')[i],21,(RUST,TEAL)[i],bold=True)
    return v.end()


def losses():
    v=Canvas('Where one-read recoveries are lost',1020,310)
    rows=list(records(DATA/'gaps.csv'))
    legend=[('per_ray','Per ray',NAVY,23),('ranking_and_gate','Ranking and gate',TEAL,180),
            ('hidden_history','Hidden history','#A7BDD4',422),('shared_request_choice','Shared tile',RUST,637),
            ('requires_combination','Multiple tiles',GOLD,814)]
    for key,label,c,x in legend:
        v.box(x,10,18,18,c)
        v.text(x+26,26,label,20,INK)
    X=lambda x:145+x*8.29
    for i,r in enumerate(rows):
        y=54+i*53
        v.text(22,y+23,('Bowl 1','Bowl 2','Cartons','Plane')[i],21,INK,bold=True)
        total=0
        for k,label,c,x in legend:
            percent=int(r[k])*100/int(r['eligible'])
            v.box(X(total),y,percent*8.29,33,c)
            if percent>=8:
                v.text(X(total+percent/2),y+24,f'{percent:.2f}',19,WHITE if c in [NAVY,TEAL] else INK,'middle',True)
            total+=percent
        assert abs(100-total)<1e-5
    v.line(X(0),262,X(100),262,GRAY,1.5)
    for x in (0,20,40,60,80,100):
        v.line(X(x),262,X(x),270,GRAY,1.5)
        v.text(X(x),295,str(x)+'%',19,GRAY,'middle')
    return v.end()


def costs():
    v=Canvas('Complexity of the selector and sensitivity to the transfer model',1020,421)
    v.text(6,27,'A   Exact scoring time (ms)',23,NAVY,bold=True)
    v.text(526,27,'B   Waits recovered (%)',23,NAVY,bold=True)
    v.line(501,7,501,411)
    X=lambda d:70+(d-1)*73
    Y=lambda ms:332-(log10(ms)+1)*53
    for i,label in enumerate(('0.1','1','10','100','1k','10k')):
        y=332-i*53
        v.line(70,y,436,y)
        v.text(59,y+6,label,18,GRAY,'end')
    rows=[r for r in records(DATA/'timing.csv') if int(r['depth'])<=6]
    for j,(key,c,name,off) in enumerate([('enumerate',BLUE,'Enumeration',26),('graph',TEAL,'Graph',11)]):
        pts=[(X(int(r['depth'])),Y(float(r['median_us'])/1000)) for r in rows if r['method']==key]
        v.poly(pts,c,3.5)
        for x,y in pts:
            v.circle(x,y,5,c,WHITE,1.2)
        if j==0:
            v.text(164,95,name,19,c,'middle',True)
        else:
            v.text(367,309,name,19,c,'middle',True)
    for i in range(1,7):
        v.text(X(i),360,str(i),19,GRAY,'middle')
    v.text(252,402,'Historical exposures',21,INK,'middle')
    X=lambda t:580+t*50
    Y=lambda r:332-r*1.69
    for i in range(0,101,20):
        v.line(X(0),Y(i),X(8),Y(i))
        v.text(567,Y(i)+6,i,18,GRAY,'end')
    rows=[r for r in records(DATA/'budget.csv') if int(r['tau_ms'])<=8]
    for j,(k,c,name,dash) in enumerate([('packed',NAVY,'Batch all','8,5'),('adaptive',TEAL,'Up to two','none'),
                                     ('one',BLUE,'One','none'),('serial',RUST,'Serial all','8,4')]):
        pts=[(X(int(r['tau_ms'])),Y(int(r[k])*100/int(r['eligible_40']))) for r in rows]
        v.poly(pts,c,3,dash)
        for x,y in pts:
            if j%2==0:
                v.circle(x,y,4.6,c,WHITE,1.2)
            else:
                v.box(x-4.3,y-4.3,8.6,8.6,c,WHITE,1)
        tx,ty=[(581,101),(804,101),(581,135),(804,135)][j]
        v.line(tx,ty-6,tx+39,ty-6,c,3,dash)
        v.text(tx+51,ty,name,19,c,'start',True)
    for i in range(0,9,2):
        v.text(X(i),360,i,19,GRAY,'middle')
    v.text(776,402,'Assumed ms per transaction',21,INK,'middle')
    return v.end()

def layout():
    v=Canvas('Plane geometry and actual historical visibility for camera 1',1020,375)
    v.text(10,28,'A   Top view (mm)',23,NAVY,bold=True)
    v.text(491,28,'B   Visible samples by exposure',23,NAVY,bold=True)
    v.line(463,0,463,366)
    v.text(492,61,'Camera 1, central approach, phase 0',20,GRAY)
    def xy(x,y):
        return 66+(y+92)*1.87,275-x*1.87
    # Position grid shown to scale, positive x upwards.
    x0,y0=xy(56,-68)
    v.box(x0,y0-37.4,136*1.87,37.4,LIGHT)
    for x in range(56,77,4):
        for y in range(-68,69,4):
            v.circle(*xy(x,y),1.6,BLUE)
    v.line(x0,108,x0,91,GRAY,1.5)
    v.line(x0+136*1.87,108,x0+136*1.87,91,GRAY,1.5)
    v.line(x0,94,x0+136*1.87,94,GRAY,1.5)
    v.text(234,79,'Disk center grid',20,GRAY,'middle')
    v.circle(*xy(68,24),22*1.87,'#F9DCB8',RUST,2)
    v.text(*xy(65,24),'Disk',18,RUST,'middle',True)
    for sign in [-1,1]:
        v.circle(*xy(18,22*sign),19*1.87,WHITE,TEAL,2.5)
    v.circle(*xy(0,0),19*1.87,AQUA,TEAL,2.5)
    for k in [-1,1]:
        x,y=xy(18,22*k)
        v.line(*xy(0,0),x,y,TEAL,3)
        v.circle(x,y,4,TEAL)
    v.circle(*xy(0,0),4,TEAL)
    v.text(238,343,'Load and two target poses',20,TEAL,'middle',True)
    for j,(u,lab) in enumerate([((0,0),'0'),((56,0),'56'),((76,0),'76')]):
        y=xy(*u)[1]
        v.line(46,y,58,y,GRAY,1.5)
        v.text(40,y+6,lab,17,GRAY,'end')
    v.line(53,89,53,280,GRAY,1.8)
    v.text(53,76,'x',19,GRAY,'middle')
    v.line(75,306,140,306,GRAY,2)
    v.poly([(132,300),(140,306),(132,312)],GRAY,2)
    v.text(149,312,'y',19,GRAY)
    with np.load(DATA/'plane.npz',allow_pickle=False) as f:
        i=int(np.flatnonzero((f['ids']==[1,0,0]).all(axis=1))[0])
        vis=f['visibility'][i]
    for col in range(3):
        v.text(635+col*146,103,f'Strip {col+1}',19,GRAY,'middle',True)
    for r in range(4):
        y=120+49*r
        v.text(548,y+23,('−120','−80','−40','0')[r],20,INK,'end',r==3)
        for t in range(3):
            cells=vis[r,t].reshape(8,2)
            x=568+t*146
            for xi in range(2):
                for yi in range(8):
                    v.box(x+yi*17,y+(1-xi)*17,15,15,TEAL if cells[yi,xi] else '#D8E1EB',rx=2)
    v.text(548,103,'ms',19,GRAY,'end')
    for x,c,t in ((568,TEAL,'Visible ray'),(759,'#D8E1EB','Self-occluded')):
        v.box(x,329,19,17,c)
        v.text(x+29,345,t,20,INK)
    return v.end()


def offsets():
    v=Canvas('What changes between tested offsets? Exact conditional rates.',1020,344)
    rows=list(records(DATA/'intervals.csv'))
    def lines(tag):
        r=[row for row in rows if row['model']==tag]
        cuts=sorted({float(z[k]) for z in r for k in ('lo','hi')})
        out=[]
        for lo,hi in zip(cuts,cuts[1:]):
            keep=[z for z in r if float(z['lo'])<(lo+hi)/2<float(z['hi'])]
            assert len(keep)==4
            def total(col):
                return sum(int(z[col]) for z in keep)
            out.append((lo,hi,100*total('wrong')/total('allowed'),100*total('correct')/total('clear')))
        return out
    for i,(label,color,txt) in enumerate([('nominal',RUST,'Nominal only'),('three',BLUE,'Three offsets'),('interval',TEAL,'All 23 cells')]):
        x=115+i*300
        v.line(x,22,x+42,22,color,4)
        v.text(x+57,29,txt,20,INK)
    for j,(name,lo,hi,step) in enumerate([('A   Wrong / released (%)',0,4,1),('B   Correct / feasible (%)',40,100,15)]):
        start=69+j*518
        v.text(start-39,78,name,22,NAVY,bold=True)
        X=lambda x:start+(x+2)*99
        Y=lambda y:268-(y-lo)*164/(hi-lo)
        for i in range(lo,hi+1,step):
            v.line(X(-2),Y(i),X(2),Y(i),LINE,1.5)
            v.text(start-12,Y(i)+6,i,18,GRAY,'end')
        for tag,c in [('nominal',RUST),('three',BLUE),('interval',TEAL)]:
            ps=[]
            for a,b,*r in lines(tag):
                y=r[j]
                assert lo<=y<=hi
                ps.extend([(X(a),Y(y)),(X(b),Y(y))])
            v.poly(ps,c,3.4)
        for x in range(-2,3):
            v.text(X(x),296,str(x).replace('-','−'),18,GRAY,'middle')
        v.text(X(0),332,'Registration offset (mm)',20,INK,'middle')
    return v.end()


def route():
    v=Canvas('Task completion relative to per-ray, 2 ms per transaction',1020,408)
    rows=list(records(DATA/'comparisons.csv'))
    labels=[('mean','Single tile'),('matched','Single, same gate'),('adaptive','Up to two')]
    v.text(12,28,'Change in four-visit completion (percentage points)',23,NAVY,bold=True)
    for j,(side,tag) in enumerate([('uniform','Uniform transitions'),('persistent','Persistent motion')]):
        X=lambda t:334+400*j+t*175
        v.text(407+400*j,79,tag,21,INK,'middle',True)
        for x in (-.5,0,.5,1,1.5):
            u=X(x)
            v.line(u,103,u,314,GRAY if not x else LINE,2)
            v.text(u,344,str(x).replace('-','−'),18,GRAY,'middle')
        for i,(key,title) in enumerate(labels):
            if not j:
                v.text(14,143+74*i,title,21,INK)
            a=next(z for z in rows if z['fixture']==side and z['analysis']=='2ms'
                   and z['method']==key and z['reference']=='per_ray')
            y=135+74*i
            c=[TEAL,BLUE,NAVY][i]
            low,mid,high=[float(a[k]) for k in ('q025','delta_pp','q975')]
            v.line(X(low),y,X(high),y,c,3.4)
            for x in [low,high]:
                v.line(X(x),y-7,X(x),y+7,c,2)
            v.circle(X(mid),y,7,c,WHITE,1.4)
            v.text(X(mid),y-17,(f'{mid:+.2f}' if mid else '0.00').replace('-','−'),19,c,'middle',True)
    v.text(14,393,'Reference: per-ray coverage. Whiskers resample 12 camera blocks within each motion model.',19,GRAY)
    return v.end()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    for name,draw in [('choice',teaser),('plane',layout),('gap',losses),('cost',costs),
                      ('offset',offsets),('visits',route)]:
        f=ROOT/'figures'/(name+'.svg')
        s=draw()
        if args.write:
            f.write_text(s,encoding='utf8',newline='\n')
        assert f.read_text('utf8')==s,name
        print(name,len(s),'characters')
