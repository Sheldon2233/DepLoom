"""Generate vector figures and an editable diagrams.net version of Figure 1."""
from pathlib import Path
import argparse,base64,csv,math,sys
from html import escape
import xml.etree.ElementTree as ET
from PIL import ImageFont
import numpy as np
from scene import DATA

NAVY='#182F44'
BLUE='#2F628A'
PALE='#EAF1F6'
GREEN='#006C63'
MINT='#DDF1EB'
ORANGE='#B54E17'
GOLD='#E29446'
GRAY='#506476'
MID='#8094A5'
HAIR='#CAD5DF'
FAINT='#F2F5F8'
WHITE='#FFFFFF'
BLACK='#152735'
HERE=Path(__file__).resolve().parent
ART=HERE.parent/'figures'/'fork'
def rows(name):
    folder=DATA/'retimed' if name in ('confirm','compact-strata','lateral','budget','meter-1') else DATA
    with (folder/(name+'.csv')).open(encoding='ascii') as f:return list(csv.DictReader(f))
def one(name,**filters):
    a=[r for r in rows(name) if all(r[k]==str(v) for k,v in filters.items())]
    if len(a)!=1:raise ValueError((name,filters,len(a)))
    return a[0]
class Page:
    def __init__(self,title,w,h):
        self.w,self.h=w,h
        self.buf=[f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
                  f'<title>{escape(title)}</title>']
        self.doc=ET.Element('mxfile',host='app.diagrams.net')
        page=ET.SubElement(self.doc,'diagram',name=title,id='DepLoom')
        model=ET.SubElement(page,'mxGraphModel',grid='0',page='1',pageWidth=str(w),pageHeight=str(h),math='0',shadow='0')
        self.root=ET.SubElement(model,'root')
        ET.SubElement(self.root,'mxCell',id='0')
        ET.SubElement(self.root,'mxCell',id='1',parent='0')
        self.box(0,0,w,h,WHITE)
    def node(self,x,y,w,h,style,label=''):
        cell=ET.SubElement(self.root,'mxCell',id=str(len(self.root)),value=label,style=style,parent='1',vertex='1')
        return ET.SubElement(cell,'mxGeometry',x=str(x),y=str(y),width=str(w),height=str(h),**{'as':'geometry'})
    def box(self,x,y,w,h,c=WHITE,stroke='none',s=0,r=0):
        self.buf.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}" stroke="{stroke}" stroke-width="{s}"/>')
        self.node(x,y,w,h,f'rounded={int(r>0)};arcSize=8;fillColor={c};strokeColor={stroke};strokeWidth={s};')
    def dot(self,x,y,r,c,stroke='none',s=0):
        self.buf.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke="{stroke}" stroke-width="{s}"/>')
        self.node(x-r,y-r,2*r,2*r,f'ellipse;fillColor={c};strokeColor={stroke};strokeWidth={s};')
    def text(self,x,y,t,sz=20,c=BLACK,a='start',bold=False,maxw=None):
        t=str(t);wt=700 if bold else 400
        try:
            font=ImageFont.truetype('arialbd.ttf' if bold else 'arial.ttf',4*sz)
            w=font.getlength(t)/4
            if maxw and w>maxw+.2:raise ValueError((t,w,maxw))
            dx={'start':0,'middle':.5,'end':1}[a]
            if x-dx*w<-.2 or x+(1-dx)*w>self.w+.2:raise ValueError((t,x,w))
        except OSError:pass
        self.buf.append(f'<text x="{x}" y="{y}" fill="{c}" font-family="Arial, Liberation Sans, sans-serif" font-weight="{wt}" font-size="{sz}" text-anchor="{a}">{escape(t)}</text>')
        align={'start':'left','middle':'center','end':'right'}[a]
        w=maxw or (min(self.w-x,490) if a=='start' else (min(x,490) if a=='end' else min(450,2*x,2*(self.w-x))))
        ox=x-{'start':0,'middle':.5,'end':1}[a]*w
        self.node(ox,y-sz*1.035,w,sz*1.38,f'text;html=0;whiteSpace=nowrap;strokeColor=none;fillColor=none;align={align};verticalAlign=middle;spacing=0;spacingLeft=0;spacingRight=0;fontFamily=Arial;fontColor={c};fontSize={sz};fontStyle={int(bold)};',t)
    def poly(self,pt,c=GRAY,s=2,arrow=False,dash=False):
        a=' '.join(f'{x},{y}' for x,y in pt)
        d=' stroke-dasharray="8,6"' if dash else ''
        self.buf.append(f'<polyline points="{a}" fill="none" stroke="{c}" stroke-width="{s}" stroke-linejoin="round" stroke-linecap="round"{d}/>')
        if arrow:
            (x,y),(u,v)=pt[-2:]
            theta=math.atan2(v-y,u-x)
            w=max(9,s*2.45)
            pts=[(u+w*.3*math.cos(theta),v+w*.3*math.sin(theta))]+[(u-w*math.cos(theta+t),v-w*math.sin(theta+t)) for t in (.53,-.53)]
            self.buf.append(f'<polygon points="{" ".join(f"{a},{b}" for a,b in pts)}" fill="{c}"/>')
        style=f'edgeStyle=none;rounded=0;html=0;strokeWidth={s};strokeColor={c};dashed={int(dash)};dashPattern=3 2;endFill=1;endArrow={"block" if arrow else "none"};endSize=6;'
        k=ET.SubElement(self.root,'mxCell',id=str(len(self.root)),edge='1',parent='1',style=style)
        g=ET.SubElement(k,'mxGeometry',relative='1',**{'as':'geometry'})
        for key,(x,y) in zip(['sourcePoint','targetPoint'],[pt[0],pt[-1]]):
            ET.SubElement(g,'mxPoint',x=str(x),y=str(y),**{'as':key})
        if len(pt)>2:
            a=ET.SubElement(g,'Array',**{'as':'points'})
            for x,y in pt[1:-1]:ET.SubElement(a,'mxPoint',x=str(x),y=str(y))
    def line(self,x,y,u,v,c=GRAY,s=2,arrow=False,dash=False):
        self.poly([(x,y),(u,v)],c,s,arrow,dash)
    def pic(self,x,y,w,file):
        b=base64.b64encode((ART/file).read_bytes()).decode()
        h=w*.75
        self.buf.append(f'<image x="{x}" y="{y}" width="{w}" height="{h}" xlink:href="data:image/png;base64,{b}"/>')
        self.node(x,y,w,h,'shape=image;aspect=fixed;imageAspect=1;image=data:image/png,'+b+';')
    def save(self,root,n,edit=False):
        root.mkdir(exist_ok=True,parents=True)
        (root/(n+'.svg')).write_text('\n'.join(self.buf+['</svg>'])+'\n',encoding='utf8',newline='\n')
        if edit:
            out=root.parent/'editable'
            out.mkdir(exist_ok=True)
            ET.indent(self.doc)
            ET.ElementTree(self.doc).write(out/(n+'.drawio'),encoding='utf-8',xml_declaration=True)

def mechanism(root):
    # Both records use the same fully occluded free preview, grid, and due
    # time. Interval endpoints of slider 2 determine the useful partner.
    from visual import trajectories
    trials=trajectories()
    p=trials[3]
    assert (p['slider'],p['follow'],p['due'],p['fixed'],p['service'])==(2,3,1902,1866,235)
    assert (trials[17]['slider'],trials[17]['follow'])==(2,1)
    assert trials[10]['y']==-231
    c=Page('Which tile should follow the first return?',1152,536)
    c.text(8,27,'A   Transfer',24,NAVY,bold=True)
    c.text(294,27,'B   Free preview',24,NAVY,bold=True)
    c.box(577,1,570,297,WHITE,GREEN,2.5,12)
    c.text(596,30,'C   Next read',24,NAVY,bold=True)
    c.box(772,8,78,29,GREEN,r=5)
    c.text(811,29,'OURS',19,WHITE,'middle',True,74)
    c.text(1051,30,'Replay',22,NAVY,'middle',True)
    c.pic(5,48,262,'full-3-start.png')
    c.dot(24,275,10,ORANGE)
    c.text(43,282,'Load',20)
    c.dot(133,275,10,BLUE)
    c.text(151,282,'Sliders',20)
    c.text(422,70,'Goal',20,GRAY,'middle')
    c.box(299,137,245,52,FAINT,HAIR,1,5)
    c.poly([(422,228),(285,228),(285,94),(407,94)],GRAY,3.6,True,True)
    c.dot(422,94,10,WHITE,GREEN,4)
    c.poly([(422,223),(397,223),(397,110),(418,110)],GREEN,3.4,True)
    c.poly([(422,223),(447,223),(447,110),(426,110)],GREEN,3.4,True)
    for t in range(5):
        x=322+t*50
        y=163
        c.box(x-19,y-21,38,42,GREEN if t==2 else WHITE,GREEN if t==2 else MID,1.7,5)
        c.text(x,y+8,t,23,WHITE if t==2 else GRAY,'middle',True,35)
    c.dot(422,228,11,ORANGE)
    c.text(422,282,'Read shared tile 2',21,GREEN,'middle',True,265)
    c.line(548,163,573,163,GREEN,5,True)
    for num,(z,i,tag) in enumerate([(17,1,'Right'),(3,3,'Left')]):
        y=100+num*127
        tr=trials[z]
        off=int(tr['track'][2,0])
        assert off==(7 if num==0 else -17)
        c.text(601,y-29,f'Slider 2 on the {tag.lower()}',20,BLACK,bold=True,maxw=275)
        for j in [1,2,3]:
            x=627+(j-1)*73
            c.box(x-27,y-10,54,36,MINT if j==i else FAINT,GREEN if j==i else HAIR,2,4)
            if j==2:c.dot(x+off*.8,y+8,12,BLUE)
            else:c.text(x,y+15,j,21,GREEN if j==i else MID,'middle',True,50)
        c.line(808,y+7,842,y+7,GREEN,5,True)
        c.text(855,y+14,'Read '+str(i),21,GREEN,bold=True,maxw=90)
        c.pic(976,y-57,152,'bank-'+str(z)+'-pass.png')
    c.line(596,164,1126,164,HAIR,1.5)
    c.line(12,316,57,316,GRAY,3.6,True,True)
    c.text(69,323,'Clear detour',20,GRAY)
    c.line(213,316,258,316,GREEN,3.6,True)
    c.text(271,323,'Candidate gap',20,GRAY)
    c.box(450,306,23,20,MINT,GREEN,2,3)
    c.text(483,323,'Requested tile',20,GRAY)
    c.text(1143,323,'Replay views are hidden from the policy',19,GRAY,'end',False,430)
    c.line(8,342,1144,342,HAIR,1.7)
    c.text(9,375,'D   Same clock, two reads each',23,NAVY,bold=True)
    c.box(530,358,23,18,GRAY)
    c.text(563,374,'Dispatch',19,GRAY)
    c.box(666,358,12,18,BLUE)
    c.box(678,358,11,18,GREEN)
    c.text(699,374,'Motion',19,GRAY)
    c.box(789,358,23,18,GOLD)
    c.text(822,374,'Service',19,GRAY)
    x=lambda t:211+t*.394
    c.text(x(1902),375,'1,902 ms',20,ORANGE,'middle',True,125)
    for k,(label,t,lane,read) in enumerate([('Fixed',p['fixed'],'Exterior','1, 2'),('Adaptive',p['dispatch']+len(p['q'])-1,'Gap 2–3','2, 3')]):
        y=395+k*62
        c.text(10,y+25,label,21,NAVY,bold=True)
        c.text(175,y+25,read,20,GRAY,'end')
        c.box(x(0),y,x(64)-x(0),36,GRAY)
        c.box(x(64),y,x(t)-x(64),36,BLUE if k==0 else GREEN)
        c.text((x(64)+x(t))/2,y+25,lane,20,WHITE,'middle',True)
        c.box(x(t),y,x(t+p['service'])-x(t),36,GOLD)
        c.text(x(t+p['service'])+11,y+25,f"{t+p['service']:,}",21,ORANGE if k==0 else GREEN,bold=True)
    c.line(x(p['due']),383,x(p['due']),506,ORANGE,3,False,True)
    c.text(122,525,'Order',18,GRAY)
    c.text(x(0),525,'0',18,GRAY,'middle')
    c.text(x(64)+5,525,'64',18,GRAY)
    c.text(1144,525,'Elapsed time (ms)',19,GRAY,'end')
    c.save(root,'branch',True)

def effects(root):
    c=Page('Completion advantage over a fixed prefix',1100,384)
    c.text(5,27,'A   Deadline completion',24,NAVY,bold=True)
    c.text(536,27,'B   Gain by comparison (percentage points)',24,NAVY,bold=True,maxw=556)
    c.line(516,9,516,368,HAIR,2)
    c.dot(28,68,8,BLUE)
    c.text(44,75,'Fixed prefix',20,BLUE)
    c.dot(196,68,8,GREEN)
    c.text(212,75,'Adaptive (ours)',20,GREEN,bold=True)
    x=lambda p:175+(p-.38)*689
    for t in (40,50,60,70,80):
        a=x(t/100)
        c.line(a,98,a,338,HAIR,1.3)
        c.text(a,366,str(t)+'%',18,GRAY,'middle')
    for row,rate in enumerate([10,20,40,0]):
        y=124+62*row
        if row==3:c.line(5,y-32,495,y-32,HAIR,2)
        def get(m):return float(one('confirm',job='planar',speed_mm_s=rate,policy=m)['p'])
        a,b=get('fixed'),get('adaptive')
        c.text(8,y+7,(str(rate)+' mm/s') if rate else 'Pooled',21,NAVY,'start',row==3)
        c.line(x(a),y,x(b),y,MID,4)
        for q,off,col,where in [(a,-13,BLUE,'end'),(b,13,GREEN,'start')]:
            c.dot(x(q),y,7.2,col,WHITE,1.4)
            c.text(x(q)+off,y+6,f'{q*100:.1f}',18,col,where,True)
    # The aggregate cap, mandatory pair and matched conditions are
    # distinct estimands. Plot the complete intervals, without clipping.
    x=lambda p:803+p*57
    for tick in range(6):
        a=x(tick)
        c.line(a,63,a,335,HAIR if tick else MID,1.2 if tick else 1.8)
        c.text(a,366,tick,18,GRAY,'middle')
    for j,(name,m,ref) in enumerate([('Exactly two','always_fixed',None),('At most two','fixed',None),
                                     ('Parallel pair','parallel',None),('Matched reads','local','local-fixed'),
                                     ('EC² first test','ec',None),('Adjacent only','neighbor',None)]):
        row=one('confirm',job='planar',policy=m,speed_mm_s=0) if ref is None else one('compact-strata',panel='planar',contrast=ref)
        y=81+j*47
        q,lo,hi=[float(row[k]) for k in ('gain_pp','low_pp','high_pp')]
        col=GREEN if j in (1,3) else NAVY
        c.text(538,y+7,name,20,col,'start',j in (1,3),173)
        c.text(782,y+7,f'{q:.2f}',20,col,'end',True)
        c.line(x(lo),y,x(hi),y,col,3)
        for a in (lo,hi):c.line(x(a),y-6,x(a),y+6,col,2.3)
        c.dot(x(q),y,5.6,col)
    c.save(root,'gain')

def regimes(root):
    c=Page('Access, motion and occlusion change the value of a second address',1100,359)
    c.text(6,27,'A   Occlusion (pp)',23,NAVY,bold=True)
    c.text(388,27,'B   Read limit (pp)',23,NAVY,bold=True)
    c.text(759,27,'C   Motion options',23,NAVY,bold=True)
    for a in (366,737):c.line(a,6,a,350,HAIR,1.5)
    def mark(x,y,col,round=True):
        if round:c.dot(x,y,6,col,WHITE,1)
        else:c.box(x-5.3,y-5.3,10.6,10.6,col,WHITE,1)
    def legend(x,y,labels):
        for j,(txt,f) in enumerate(labels):
            mark(x,y,GREEN if not j else BLUE,j==0)
            c.text(x+13,y+6,txt,18,GRAY)
            x+=f
    legend(37,62,[('Primary',134),('Shifted',128)])
    legend(425,62,[('12 ms',120),('1 ms',103)])
    for m,(a,top,ks) in enumerate([(44,6,range(6)),(424,4,range(1,6))]):
        x=lambda p:a+(p-m)*(275/(5-m))
        y=lambda p:280-182*p/top
        for n in range(0,top+1,2 if not m else 1):
            c.text(a-13,y(n)+6,str(n),18,GRAY,'end')
            c.line(a,y(n),a+275,y(n),HAIR,1.4)
        for k in ks:c.text(x(k),307,k,18,GRAY,'middle')
        for j in (1,0):
            col=GREEN if not j else BLUE
            def gain(k):
                if not m:
                    z=one('subgroups',panel=['primary','shifted'][j],group='width_'+str(k))
                    return 100*(float(z['adaptive'])-float(z['fixed']))
                return float(one(['budget','meter-1'][j],speed_mm_s=0,cap=k,policy='prefix')['gain_pp'])
            pts=[(x(k),y(gain(k))) for k in ks]
            c.poly(pts,col,3.2,False,bool(j))
            for px,py in pts:mark(px,py,col,j==0)
        c.text(a+137.5,343,['Hidden strips','Maximum reads'][m],20,GRAY,'middle')
    c.text(759,69,'Gain over fixed prefix (pp)',18,GRAY)
    for j,(name,key) in enumerate([('Centers','center'),('±8 mm','eight'),('Full width','all'),('Lift allowed','free_z')]):
        if key=='free_z':r=one('confirm',job=key,speed_mm_s=0,policy='fixed')
        else:r=one('lateral',model=key,speed_mm_s=0,policy='fixed')
        y=111+58*j
        v,lo,hi=[float(r[q]) for q in ('gain_pp','low_pp','high_pp')]
        c.text(759,y+6,name,18,GRAY)
        c.box(867,y-10,v*38,20,[GREEN,BLUE,BLUE,MID][j])
        for t in [lo,hi]:c.line(867+t*38,y-5,867+t*38,y+5,BLACK,1.6)
        c.line(867+lo*38,y,867+hi*38,y,BLACK,1.6)
        c.text(1094,y+6,f'{v:.2f}',19,NAVY,'end',True)
    c.text(921,343,'Planar jobs and lift control',18,GRAY,'middle')
    c.save(root,'conditions')

def example(root):
    from visual import trajectories
    records=trajectories()
    c=Page('A second read can still leave the exterior route fastest',1100,347)
    for j,(i,t) in enumerate([(17,'A   Both arrive on time'),(3,'B   The shortcut saves time'),(10,'C   The detour remains')]):
        x=372*j
        p=records[i]
        c.text(x+3,25,t,21,NAVY,bold=True,maxw=352)
        c.pic(x+4,40,344,('plan' if i==10 else 'bank')+f'-{i}-pass.png')
        end=len(p['q'])-1+p['dispatch']+p['service']
        c.text(x+5,328,f"2 then {p['follow']}",20,GRAY)
        c.text(x+346,328,f'{end:,} ms',21,GREEN if end<=p['due'] else ORANGE,'end',True)
    c.save(root,'traces')

def rollout(root):
    c=Page('Counting completed orders with fixed visit order',1100,298)
    c.text(10,30,'A   Three fixtures, one deadline',24,NAVY,bold=True)
    c.text(571,30,'B   Completion gain (pp)',24,NAVY,bold=True)
    c.line(550,5,550,289,HAIR,1.5)
    for i in range(3):
        x=30+181*i
        c.text(x+55,76,'Station '+str(i+1),20,GRAY,'middle')
        c.box(x-10,91,129,124,FAINT,HAIR,1.4,7)
        for k in range(5):
            y=105+24*k
            c.line(x+39,y,x+74,y,HAIR,3)
            c.dot(x+51+(k%2)*10,y,7,BLUE)
        y=[117,165,141][i]
        c.poly([(x+2,152),(x+25,152),(x+25,y),(x+85,y),(x+85,152),(x+104,152)],GREEN,3.4,True)
        if i<2:c.line(x+132,152,x+157,152,MID,4,True)
    c.text(268,258,'One shared deadline for all three transfers',20,GRAY,'middle')
    c.text(268,285,'At most two per station',19,GRAY,'middle')
    for j,(c1,label,xx) in enumerate([(GREEN,'Primary',777),(BLUE,'Shifted',946)]):
        c.box(xx,52,16,16,c1)
        c.text(xx+24,67,label,19,GRAY)
    for i,(s,lab) in enumerate([('all','Up to four'),('112','1 + 1 + 2'),('022','0 + 2 + 2'),('six','2 + 2 + 2')]):
        y=102+i*49
        c.text(568,y+7,lab,19,NAVY,'start',i==0)
        for j,k in enumerate(('primary','shifted')):
            g='all' if s=='six' else s
            v=float(one('order_contrasts',panel=k,group=g,policy='always_adapt' if s=='six' else 'adaptive',
                        reference='always_fixed' if s=='six' else 'fixed')['gain_pp'])
            c.box(734,y-16+17*j,v*56,14,[GREEN,BLUE][j])
            c.text(744+v*56,y-2+17*j,f'{v:.2f}',18,[GREEN,BLUE][j],bold=True)
    c.save(root,'stations')

def curve(root):
    # The compact raster of nonempty bins retains rare events as well as
    # common ties. B=1 has no normalized increment and is excluded.
    with np.load(DATA/'curve.npz') as data:
        b,f,a=np.concatenate([data[k] for k in sorted(data)])[:,:3].T
    idx=b<1-1e-10
    x=((f-b)[idx]/(1-b)[idx]).clip(0,1)
    y=((a-f)[idx]/(1-b)[idx]).clip(0,.5)
    bins=88
    m,*_=np.histogram2d(x,y,bins=(bins,bins//2),range=((0,1),(0,.5)))
    assert m.sum()==71028
    c=Page('A five-slider example and the sharp upper bound on the value of adaptation',1140,450)
    c.text(8,25,'A   Three possible continuations',23,NAVY,bold=True)
    c.text(503,25,'B   Planar arm and worst-case gain',23,NAVY,bold=True)
    c.line(474,6,474,436,HAIR,1.5)
    c.text(8,68,'First read',20,GRAY)
    c.text(194,68,'Second read',20,GRAY)
    c.text(394,68,'Gap',20,GRAY)
    for i,(sign,next_,seg) in enumerate([('+16 mm',0,'0'),('–16 mm',2,'1'),('0 mm',4,'3')]):
        u=115+68*i
        c.box(7,u-23,131,46,PALE,'none',0,8)
        c.text(72,u+7,sign,21,BLUE,'middle',True)
        c.line(149,u,195,u,GREEN,4,True)
        c.box(210,u-23,92,46,MINT,'none',0,8)
        c.text(256,u+7,'Tile '+str(next_),21,GREEN,'middle',True)
        c.line(312,u,368,u,GRAY,3,True,True)
        c.text(410,u+7,seg,22,NAVY,'middle',True)
    c.line(10,296,454,296,HAIR,1.5)
    for j in range(4):
        x0=34+99*j
        c.line(x0+21,351,x0+77,351,HAIR if j==2 else GREEN,4,False,j==2)
        c.text(x0+49,328,'×' if j==2 else str(j),21,GRAY if j==2 else GREEN,'middle',True)
    for j in range(5):
        x0=34+99*j
        c.dot(x0,351,21,BLUE if j==1 else (FAINT if j==3 else MINT),GRAY if j==3 else 'none',1)
        c.text(x0,358,j,20,WHITE if j==1 else NAVY,'middle',True)
    c.text(133,405,'Pivot',20,BLUE,'middle',True)
    c.text(331,405,'Known side',20,GRAY,'middle')
    c.text(551,66,'Scaled gain',20,GRAY)
    c.line(779,59,820,59,ORANGE,4)
    c.text(832,66,'Sharp upper bound',20,NAVY)
    x0=555; y0=345; width=550; scale=520
    for k in range(6):
        v=y0-k*scale/10
        c.line(x0,v,x0+width,v,HAIR,1)
        c.text(x0-12,v+6,f'{k/10:.1f}',18,GRAY,'end')
    colors=['#9DD0C8','#49A396','#087267','#163F50']
    for i,j in zip(*np.nonzero(m)):
        count=int(m[i,j]); level=min(3,int(math.log10(count)))
        c.box(x0+i*width/bins,y0-(j+1)*scale/bins,width/bins+.15,scale/bins+.15,colors[level])
    c.poly([(x0+u*width,y0-scale*min(1-u,2*u*(1-u))) for u in np.linspace(0,1,121)],ORANGE,4)
    for k in range(5):
        c.text(x0+width*k/4,370,['0','0.25','0.5','0.75','1'][k],18,GRAY,'middle')
    c.text(830,399,'Scaled fixed success',20,NAVY,'middle')
    c.text(508,435,'Cases per bin',18,GRAY)
    for i,t in enumerate(('1–9','10–99','100–999','1,000+')):
        u=652+i*120
        c.box(u,420,15,15,colors[i])
        c.text(u+21,435,t,18,NAVY)
    c.save(root,'curve')

def main():
    a=argparse.ArgumentParser()
    a.add_argument('output',type=Path,help='figure directory with editable/ as its sibling')
    args=a.parse_args()
    for f in (mechanism,effects,regimes,example,rollout,curve):f(args.output)

if __name__=='__main__':
    main()
