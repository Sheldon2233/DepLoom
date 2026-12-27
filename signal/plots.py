"""Generate the SVG panels and editable diagrams.net sources from final tables."""
from pathlib import Path
from itertools import product
import csv
import sys
import numpy as np
from fixtures import FORK
from figures import (Page, BLUE, GREEN, MINT, GOLD, NAVY, MID, FAINT, HAIR,
                     WHITE, GRAY, BLACK, ORANGE, PALE)
ROOT=FORK.parent
OUT=ROOT/'figures'/'signal'
DATA=ROOT/'data'/'signal'
APRICOT='#FBE9D9'
SKY='#8EB3CC'
DARK='#15314B'
COLOR2='#3D789C'
PURPLE='#714C94'


def records(stem):
    with (DATA/(stem+'.csv')).open(encoding='ascii') as f:
        return list(csv.DictReader(f))


def one(stem,**filters):
    a=[row for row in records(stem) if all(row[k]==str(v) for k,v in filters.items())]
    if len(a)!=1:raise ValueError((stem,filters,len(a)))
    return a[0]


def title(c,x,y,l,msg,width):
    c.text(x,y,l,24,NAVY,bold=True,maxw=29)
    c.text(x+34,y,msg,23,NAVY,bold=True,maxw=width-35)


def column(c,x,y,msg,width):
    c.text(x,y,msg,19,GRAY,'middle',True,width)


def middle(c,x,y,msg,width,sz=20,color=GRAY,bold=False):
    c.text(x,y,msg,sz,color,'middle',bold,width)


def legend(c,x,y,col,label,width,mark='box'):
    if mark=='dot':c.dot(x+9,y-7,7,col)
    if mark=='line':c.line(x,y-7,x+22,y-7,col,4,True)
    if mark=='box':c.box(x,y-22+6,18,16,col,r=2)
    if mark=='open':c.dot(x+9,y-7,6,WHITE,col,3)
    c.text(x+29,y,label,19,GRAY,maxw=width-29)


def mechanism():
    trace=records('guarded/trace')
    by_id={(int(r['id']),r['policy']):r for r in trace}
    code=[r for r in records('guarded/trace-map') if r['id']=='3' and r['bit']=='1']
    assert [(int(t['peer']),int(t['peer_min']),int(t['peer_max'])) for t in code]==[(3,7,27),(1,-27,-7)]
    assert [int(by_id[i,'route']['pivot_mm']) for i in (3,17)]==[-17,7]
    c=Page('Can choosing a second reader justify an extra 12 milliseconds?',1160,565)
    title(c,6,29,'A','Transfer',245)
    c.pic(0,47,264,OUT/'full-3-start.png')
    middle(c,131,271,'Five moving sliders',257,20,BLACK,True)
    middle(c,132,299,'All five occluded',244,19)
    c.box(273,2,634,307,WHITE,GREEN,2.5,9)
    title(c,290,30,'B','One bit to select the next test',479)
    c.box(803,9,87,29,GREEN,r=4)
    middle(c,846,30,'OURS',78,20,WHITE,True)
    for x,t,w in [(388,'Tile 2',153),(533,'Bit',70),(657,'Request',142),(816,'Reply',119)]:
        column(c,x,71,t,w)
    # Every cell is one 2 mm historical offset, in increasing order.
    for row,trial in enumerate((3,17)):
        z=by_id[trial,'route']
        y=128+108*row
        lo,hi=int(code[row]['local_min']),int(code[row]['local_max'])
        assert lo<=int(z['pivot_mm'])<=hi and int(z['j'])==int(code[row]['peer'])
        for j in range(28):
            x=301+j*6.2
            c.box(x,y-14,5,28,'#6EB9A9' if lo<=2*j-27<=hi else HAIR)
        c.dot(303.5+(int(z['pivot_mm'])+27)*3.1,y,8,BLUE,WHITE,1.8)
        c.line(387.2,y-20,387.2,y+20,GRAY,2.2)
        middle(c,386,y+44,['−17 mm','+7 mm'][row],163,20,BLACK,True)
        c.line(485,y,505,y,SKY,4.5,True)
        c.box(517,y-19,34,38,PALE,BLUE,1.4,4)
        middle(c,534,y+7,str(row),31,21,BLUE,True)
        c.line(564,y,599,y,GREEN,5.5,True)
        c.box(614,y-19,88,38,MINT,GREEN,1.6,4)
        middle(c,658,y+7,'Tile '+z['j'],81,20,GREEN,True)
        middle(c,658,y+44,['≥ +7 mm','≤ −7 mm'][row],127,19,GRAY)
        c.line(716,y,750,y,SKY,4.8,True)
        color=GREEN if row==0 else ORANGE
        middle(c,817,y+7,['1   Pass','0   Fail'][row],120,21,color,True)
        middle(c,817,y+44,['+17 mm','−5 mm'][row],120,19,BLACK)
    title(c,924,30,'C','Motion',222)
    for j,trial in enumerate([3,17]):
        at=42+136*j
        c.pic(924,at,162,OUT/f'plan-{trial}-top.png')
        if not j:
            middle(c,1125,at+51,'Gap',64,19,GRAY)
            middle(c,1125,at+77,'2–3',64,20,GREEN,True)
        else:middle(c,1126,at+70,'Detour',64,18,ORANGE,True)
    legend(c,9,342,BLUE,'Old offset',166,'dot')
    legend(c,176,342,'#6EB9A9','Pivot range',175)
    legend(c,357,342,SKY,'Answer',134,'line')
    legend(c,499,342,GREEN,'Instruction',157,'line')
    c.text(1151,342,'3 bits = 1 answer + 1 instruction + 1 answer',19,BLACK,'end',True,473)
    c.line(6,362,1154,362,HAIR,1.8)
    for j,trial in enumerate([3,17]):
        off=582*j
        title(c,off+5,394,'DE'[j],['Upper trial','Lower trial'][j],250)
        fixed=by_id[trial,'concurrent'];routed=by_id[trial,'route']
        x=lambda t:off+103+t*.187
        due=int(fixed['due'])
        middle(c,x(due),394,'1,902 ms',124,19,ORANGE,True)
        for k,row in enumerate((fixed,routed)):
            t=425+k*50
            delay=int(row['dispatch'])
            end=int(row['arm_end'])
            total=int(row['total'])
            assert delay==(52,64)[k] and total==int(row['service'])+end
            c.text(off+6,t+7,('Parallel','Routed')[k],20,BLACK,bold=True,maxw=101)
            c.box(x(0),t-16,x(delay)-x(0),32,GRAY)
            c.box(x(delay),t-16,x(end)-x(delay),32,(BLUE,GREEN)[k])
            c.box(x(end),t-16,x(total)-x(end),32,GOLD)
            met=row['win']=='1'
            label='Detour' if row['crossing_mm']=='-231' else ('Gap 2–3' if row['j']=='3' else 'Gap 1–2')
            middle(c,(x(delay)+x(end))/2,t+7,label,166,19,WHITE,True)
            label_x=x(total)+9 if not met else x(due)-11
            c.text(label_x,t+7,f'{total:,}',19,GREEN if met else ORANGE,'end' if met else 'start',True,67)
        c.line(x(due),401,x(due),501,ORANGE,2.6,False,True)
    c.line(576,376,576,512,HAIR,1.6)
    legend(c,10,548,GRAY,'Query time',169)
    legend(c,185,548,BLUE,'Arm after parallel reads',264)
    legend(c,461,548,GREEN,'Arm after routing',230)
    legend(c,701,548,GOLD,'Service',134)
    c.text(1150,548,'Elapsed time (ms)',20,BLACK,'end',True,257)
    c.save(OUT,'replies',True)


def mechanisms():
    c=Page('How the position of one bit changes two decisions',1144,400)
    title(c,4,28,'A','Two neighbors',350)
    title(c,391,28,'B','Three crossings',353)
    title(c,773,28,'C','Three outcomes',366)
    for x in (369,751):c.line(x,7,x,391,HAIR,1.6)
    for rx,(msg,sub,col) in enumerate([('Which neighbor?','2 + 1 over 1 + 2',GREEN),
             ('Which track?','2 + 1 over 1 + 2',GREEN),('How fast?','1 + 2 over 2 + 1',BLUE)]):
        x=181+382*rx
        middle(c,x,66,msg,331,21,BLACK)
        c.box(x-154,299,308,85,MINT if rx!=2 else PALE,r=7)
        middle(c,x,329,sub,287,21,col,True)
        middle(c,x,365,['1/3  vs.  1/6','6/9  vs.  5/9','1/2  vs.  1/3'][rx],287,23,col,True)
    for r,(word,left,right) in enumerate([('Left',True,False),('Neither',False,False),('Right',False,True)]):
        y=113+57*r
        for x,sel,lab in [(55,left,'L'),(307,right,'R')]:
            c.dot(x,y,20,MINT if sel else FAINT,GREEN if sel else HAIR,2)
            middle(c,x,y+7,lab,34,19,GREEN if sel else MID,True)
        c.box(119,y-19,124,38,PALE,BLUE,1.6,4)
        middle(c,181,y+7,word,112,20,NAVY,True)
        if left:c.line(105,y,85,y,GREEN,5,True)
        if right:c.line(257,y,279,y,GREEN,5,True)
    middle(c,181,279,'A shared slider',340,19)
    # Rows indicate the lowest usable crossing. Columns, the highest.
    for k in range(3):
        middle(c,503+k*62,99,str(k),43,18)
        middle(c,448,133+k*48,str(k),36,18)
        for h in range(3):
            x,y=503+h*62,126+k*48
            sel=k<=h
            c.box(x-27,y-21,54,42,MINT if sel else FAINT,HAIR,1,4)
            middle(c,x,y+7,'✓' if sel else '×',45,20,GREEN if sel else MID,True)
    middle(c,564,279,'Row ≤ column',332,19)
    for i,(msg,t,clr) in enumerate([('Blocked',0,GRAY),('Slow',.5,BLUE),('Fast',1,GREEN)]):
        y=110+57*i
        c.text(799,y+7,msg,20,BLACK,maxw=86)
        c.box(895,y-13,157,26,FAINT,r=2)
        if t:c.box(895,y-13,t*157,26,clr,r=2)
        c.text(1106,y+7,('0','½','1')[i],20,clr,'end',True,37)
    middle(c,945,279,'Chance of finishing',335,19)
    c.save(OUT,'mechanisms',True)


def cuts():
    c=Page('Where a contiguous code loses information',1130,326)
    rows=records('guarded/codebooks')
    title(c,7,30,'A','Two ranges share a stop message',640)
    title(c,698,30,'B','Completion probability',426)
    for x,t in [(56,'Reply'),(375,'First observation in position order')]:
        middle(c,x,70,t,120 if x<100 else 490,19,GRAY,True)
    c.line(675,9,675,252,HAIR,1.6)
    for r,(policy,label) in enumerate([('free21','Exact'),('b21','Ordered')]):
        raw=[z for z in rows if z['method']==policy and z['block']=='399']
        maps=[z for z in raw if z['leaf']=='0']
        maps.sort(key=lambda z:z['positions'].index('1'))
        assert len(maps)==4
        score=float(raw[0]['expected'])
        y=109+r*89
        c.text(7,y+8,label,21,BLACK,bold=True,maxw=97)
        for k in range(22):
            q=[j for j,z in enumerate(maps) if z['positions'][k]=='1']
            assert len(q)==1
            j=q[0]
            x=118+24*k
            c.box(x,y-19,22,38,(GRAY,GREEN,BLUE,PURPLE)[j],r=2)
            middle(c,x+11,y+7,'SABC'[j],21,17,WHITE,True)
        c.text(720,y+8,f'{score*100:.4f}%',26,GREEN if not r else BLACK,bold=True,maxw=178)
        if r==0:top=score
        else:delta=top-score
    c.text(718,254,'Exact gain',20,GRAY,maxw=161)
    c.text(1095,254,f'+{100*delta:.4f} pp',22,GREEN,'end',True,216)
    for j,(text,col) in enumerate([('S   Stop at 52 ms',GRAY),('A',GREEN),('B',BLUE),('C',PURPLE)]):
        x=[10,244,299,354][j]
        c.box(x,275,24,24,col,r=3)
        c.text(x+34,295,text,19,BLACK,maxw=195 if j==0 else 20)
    c.text(422,295,'Three tests at tile 2',19,GRAY,maxw=310)
    c.text(1116,295,'Layout 399, trial 7',19,GRAY,'end',False,267)
    c.save(OUT,'cuts',True)


MENUS=('center','offset8','interior','all')
NAMES=('Centers','±8 mm','Interior','All paths')
PANELS=('original','fresh')


def gains():
    c=Page('Effect of moving one reply bit earlier',1148,436)
    title(c,5,28,'A','Two requests and three reply bits',615)
    title(c,621,28,'B','Where the gain arises',512)
    c.line(594,3,594,425,HAIR,1.5)
    legend(c,83,70,GREEN,'Grid A',144,'dot')
    legend(c,252,70,BLUE,'Grid B',132,'open')
    c.text(547,70,'95% interval',19,GRAY,'end',False,147)
    legend(c,650,70,BLUE,'Fixed addresses',219)
    legend(c,876,70,GREEN,'Interaction',211)
    x=lambda a:147+129*a
    u=lambda a:740+119*a
    for t in (0,1,2,3):
        for f in (x,u):
            c.line(f(t),91,f(t),368,HAIR,1.3)
            middle(c,f(t),391,str(t),52,19)
    for i,m in enumerate(MENUS):
        y=121+i*69
        c.text(128,y+7,NAMES[i],20,BLACK,'end',True,123)
        for h,p in enumerate(PANELS):
            t=y-11+h*24
            d=one('guarded/paired-'+p,menu=m,contrast='allocation')
            lo,hi,v=map(float,[d['low'],d['high'],d['expected_pp']])
            color=GREEN if h==0 else BLUE
            c.line(x(lo),t,x(hi),t,color,3.6)
            for z in (lo,hi):c.line(x(z),t-6,x(z),t+6,color,2)
            c.dot(x(v),t,5.7,color if not h else WHITE,color,2.3)
            c.text(x(v)+16,t+6,f'{v:.2f}',18,color,bold=True,maxw=61)
            r=one('guarded/interactions-'+p,purchase='mandatory',menu=m)
            a,b=float(r['fixed_order_pp']),float(r['interaction_pp'])
            assert abs(a+b-v)<1e-6
            c.text(715,t+6,'AB'[h],18,GRAY,'end',True,36)
            c.box(u(0),t-8,u(a)-u(0),16,BLUE)
            c.box(u(a),t-8,u(v)-u(a),16,GREEN)
            if b>.26:
                c.text(u(v)+10,t+6,f'{b:.2f}',18,GREEN,bold=True,maxw=60)
    middle(c,327,425,'2 + 1 minus 1 + 2 (percentage points)',520,20,BLACK)
    middle(c,908,425,'Total gain (percentage points)',450,20,BLACK)
    c.save(OUT,'attribution',True)


def interface():
    c=Page('How long can a complete history transfer take?',1152,446)
    for j,p in enumerate(PANELS):
        a=576*j
        title(c,a+6,30,'AB'[j],'Grid '+('A' if not j else 'B')+'   ·   ±8 mm',495)
        x=lambda f:a+73+(f-12)*4.32
        y=lambda v:374-26*(100*v-60)
        for tick in [60,62,64,66,68,70,72]:
            c.line(x(12),y(tick/100),x(120),y(tick/100),HAIR,1.3)
            c.text(a+58,y(tick/100)+7,str(tick),18,GRAY,'end',False,43)
        for f in [12,36,60,84,108,120]:
            middle(c,x(f),399,str(f),44,18)
        d=[q for q in records('guarded/interface-'+p) if q['menu']=='offset8' and q['tiles']=='free21']
        assert len(d)==9
        for key,col,t in [('tile_p',BLUE,0),('bank_p',GRAY,1),('choice_p',GREEN,2)]:
            xy=[(x(int(s['bulk_ms'])),y(float(s[key]))) for s in d]
            c.poly(xy,col,3.5 if t<2 else 5,False,t==0)
            if t:
                for z,h in xy:
                    if t==1:c.box(z-5,h-5,10,10,WHITE,GRAY,2.6)
                    else:c.dot(z,h,5,GREEN)
        fee=int(one('guarded/crossing-'+p,method='free21',menu='offset8')['crossover_ms'])
        c.line(x(fee),y(float(d[0]['tile_p']))+11,x(fee),y(.61),ORANGE,2.5,False,True)
        middle(c,x(fee),y(.61)+19,str(fee)+' ms',125,18,ORANGE,True)
        c.text(a+554,30,'On time (%)',19,GRAY,'end',False,149)
    c.line(577,8,577,404,HAIR,1.6)
    c.line(4,430,48,430,BLUE,3.5,False,True)
    c.text(62,437,'2 + 1',19,GRAY,maxw=74)
    c.box(170,424,12,12,WHITE,GRAY,2.6)
    c.text(198,437,'Full bank',19,GRAY,maxw=144)
    legend(c,344,437,GREEN,'Select from preview',252,'dot')
    c.text(1140,437,'Full-bank delay (ms)   ·   Single tile costs 12 ms',19,BLACK,'end',True,532)
    c.save(OUT,'interfaces',True)


def stability():
    c=Page('Checks beyond the analytical decision model',1152,404)
    title(c,6,29,'A','Simulated tool clearance',511)
    title(c,587,29,'B','Measured depth records',515)
    c.line(569,10,569,395,HAIR,1.5)
    legend(c,30,71,BLUE,'Nominal force',209,'dot')
    legend(c,272,71,GREEN,'Extra 1.962 N',259,'open')
    x=lambda z:159+490*(z-29.85)
    for z in (29.9,30.,30.2,30.4,30.6):
        c.line(x(z),97,x(z),311,ORANGE if z==30 else HAIR,2 if z==30 else 1.2,False,z==30)
        middle(c,x(z),339,f'{z:.1f}',60,18,ORANGE if z==30 else GRAY,z==30)
    for h,folder in enumerate(('nominal','guarded')):
        y=148+108*h
        c.text(143,y+6,['30.0 mm','30.5 mm'][h],20,NAVY,'end',True,132)
        table=[row for p in PANELS for row in records(folder+'/separation-'+p) if row['policy']=='union']
        for j,mass in enumerate(('0','200')):
            v=min(float(row['min_mm']) for row in table if row['static_g']==mass)
            col=BLUE if not j else GREEN
            t=y-15+30*j
            c.dot(x(v),t,7,WHITE if j else col,col,2.5)
            side=1 if not h else -1
            c.text(x(v)+side*43,t+7,f'{v:.3f}',19,col,'start' if not h else 'end',True,76)
    middle(c,309,384,'Smallest center distance (mm)',466,20,BLACK)
    legend(c,637,71,BLUE,'Held clips',173,'dot')
    legend(c,845,71,GREEN,'Held object',236,'open')
    u=lambda z:768+176*z
    for z in (-.25,0,.5,1,1.5,2):
        c.line(u(z),94,u(z),311,GRAY if not z else HAIR,2 if not z else 1.2)
        middle(c,u(z),339,('−.25' if z<0 else str(z)),53,18)
    for k,(tag,lab) in enumerate([('knn_pivot','Nearest'),('mask_pivot','Mask'),('joint','Pooled')]):
        y=136+68*k
        c.text(690,y+8,lab,20,NAVY,'end',True,102)
        for j,split in enumerate(('temporal','object')):
            row=one('image-paired',split=split,object=0,x=tag)
            lo,hi,v=map(float,[row['low'],row['high'],row['observed_delta_pp']])
            t=y-12+25*j
            col=BLUE if not j else GREEN
            c.line(u(lo),t,u(hi),t,col,3)
            for z in (lo,hi):c.line(u(z),t-5,u(z),t+5,col,2)
            c.dot(u(v),t,6,WHITE if j else col,col,2.5)
    middle(c,867,384,'Extra confirmed pairs (percentage points)',556,20,BLACK)
    c.save(OUT,'checks',True)


def feedback():
    c=Page('When does a routing bit justify a serial read?',1152,411)
    title(c,4,29,'A','Two schedules for three bits',515)
    title(c,547,29,'B','Gain over the best fixed pair',560)
    c.line(523,5,523,399,HAIR,1.5)
    c.text(10,78,'Parallel',22,BLUE,bold=True,maxw=136)
    c.text(486,78,'Dispatch at 52 ms',19,GRAY,'end',False,195)
    c.text(10,235,'Routed',22,GREEN,bold=True,maxw=136)
    c.text(486,235,'Dispatch at 64 ms',19,GRAY,'end',False,195)
    def label(x,y,w,txt,bg,fg):
        c.box(x,y-21,w,42,bg,fg,1.5,6)
        middle(c,x+w/2,y+7,txt,w-10,19,fg,True)
    label(12,115,125,'Tile i',PALE,BLUE)
    label(12,171,125,'Tile j',PALE,BLUE)
    for y,b in [(115,2),(171,1)]:
        c.line(151,y,306,y,BLUE,4,True)
        middle(c,226,y-10,str(b)+(' bits' if b==2 else ' bit'),106,19,BLUE,True)
    c.box(326,95,162,97,FAINT,HAIR,1.5,6)
    middle(c,407,137,'Choose',143,20,BLACK,True)
    middle(c,407,164,'motion',143,20,BLACK,True)
    label(11,285,93,'Pivot',PALE,BLUE)
    label(197,285,104,'Control',MINT,GREEN)
    label(394,285,95,'Tile j / k',PALE,BLUE)
    for a,b,col in [(116,180,BLUE),(314,377,GREEN)]:
        c.line(a,285,b,285,col,4.8,True)
        middle(c,(a+b)/2,273,'1 bit',74,19,col,True)
    c.line(442,316,442,346,BLUE,4.5,True)
    c.text(391,339,'1 bit',19,BLUE,'end',True,71)
    label(317,374,190,'Choose motion',FAINT,GRAY)
    legend(c,12,351,BLUE,'Reply',127,'line')
    legend(c,12,384,GREEN,'Instruction',173,'line')
    legend(c,554,75,GREEN,'Grid A',123,'dot')
    legend(c,694,75,BLUE,'Grid B',121,'open')
    c.text(1136,75,'95% intervals',19,GRAY,'end',False,206)
    x=lambda v:707+115*v
    for v in (0,1,2,3):
        c.line(x(v),94,x(v),350,HAIR,1.4)
        middle(c,x(v),370,str(v),27,18)
    for k,m in enumerate(MENUS):
        y=125+62*k
        c.text(677,y+7,NAMES[k],20,BLACK,'end',True,137)
        for h,p in enumerate(PANELS):
            a=one('guarded/overlap-paired-'+p,menu=m,x='choose12',y='concurrent')
            lo,hi,v=[float(a[u]) for u in ('low','high','expected_pp')]
            t=y-11+24*h
            col=BLUE if h else GREEN
            c.line(x(lo),t,x(hi),t,col,3)
            for z in (lo,hi):c.line(x(z),t-6,x(z),t+6,col,2)
            c.dot(x(v),t,5.5,WHITE if h else col,col,2.5)
            c.text(x(hi)+13,t+6,f'{v:.2f}',18,col,bold=True,maxw=61)
    middle(c,849,400,'Extra on-time completions (percentage points)',592,20,BLACK)
    c.save(OUT,'feedback',True)


def tracks():
    c=Page('Using a fifth bit after a local failure',1152,410)
    title(c,5,29,'A','One primary seam and an alternative',545)
    title(c,589,29,'B','Repeat clips, four candidate seams',554)
    c.line(569,6,569,395,HAIR,1.5)
    for j,(label,col,bg) in enumerate([('Adjacent',BLUE,PALE),('Pivot',GREEN,MINT),('Primary',NAVY,FAINT)]):
        x=22+176*j
        c.box(x,58,168,93,bg,col,1.7,4)
        middle(c,x+84,84,label,150,20,col,True)
    for k,v in enumerate((348,370,392)):
        c.box(v-33,94+18*k,66,13,WHITE,NAVY,1.8,1)
    c.box(156,112,68,17,WHITE,BLUE,2)
    for x in (194,370):c.line(x,53,x,157,GRAY,1.4,False,True)
    for x,s,w in [(102,'First reply',182),(283,'Instruction',185),(454,'Last reply',158)]:
        column(c,x,196,s,w)
    for j,(word,ask,reply,col) in enumerate([('00 / 01 / 10','0   Primary','2 bits',GREEN),
                                                ('110 / 111','1   Adjacent','1 bit',BLUE)]):
        y=239+j*62
        c.box(20,y-21,161,42,FAINT,HAIR,1.5,4)
        middle(c,100,y+7,word,150,20,BLACK,True)
        c.line(190,y,211,y,col,4,True)
        middle(c,294,y+7,ask,152,20,col,True)
        c.line(370,y,399,y,col,4,True)
        middle(c,459,y+7,reply,106,20,BLACK,True)
    middle(c,277,358,'If all three primary positions fail locally,',516,20,BLACK)
    middle(c,277,386,'the pivot tests the adjacent window.',526,20,BLACK)
    legend(c,620,75,GREEN,'Held clips',196,'dot')
    legend(c,847,75,BLUE,'Held object',219,'open')
    x=lambda v:728+287*(v+.5)
    for v in (-.5,0,.5):
        col=GRAY if v==0 else HAIR
        c.line(x(v),94,x(v),337,col,1.5,False,v==0)
        middle(c,x(v),358,('−0.5' if v<0 else str(v)),55,18,GRAY,False)
    for k,r in enumerate((0,2,4,8)):
        y=123+k*60
        c.text(677,y+7,str(r)+' px',20,BLACK,'end',True,84)
        for h,p in enumerate(('temporal','object')):
            d=one('repeat/anchor',radius=r,split=p,distance_mm=0,x='choose',y='four')
            a,b,v=[float(d[z]) for z in ('low','high','delta_pp')]
            col=BLUE if h else GREEN
            t=y-11+23*h
            c.line(x(a),t,x(b),t,col,3.4)
            for z in (a,b):c.line(x(z),t-6,x(z),t+6,col,2.2)
            c.dot(x(v),t,5.5,WHITE if h else col,col,2.5)
    middle(c,863,395,'Gain over four fixed positions (percentage points)',549,20,BLACK)
    c.save(OUT,'tracks',True)


def width():
    c=Page('How the usable path range changes the value of routing',1148,454)
    title(c,6,27,'A','Gain from choosing the schedule',553)
    title(c,597,27,'B','Move the stop, keep the same history',550)
    c.line(575,5,575,449,HAIR,1.5)
    legend(c,32,65,GREEN,'Three-bit pair',196,'dot')
    legend(c,236,65,BLUE,'Full pair or skip',210,'open')
    c.text(554,65,'pp',19,GRAY,'end',True,34)
    x=lambda m:54+30*m
    y=lambda v:352-85*v
    for tick in (0,1,2,3):
        c.line(x(0),y(tick),x(16),y(tick),HAIR,1.35)
        c.text(39,y(tick)+7,str(tick),19,GRAY,'end',False,34)
    for m in (0,2,4,6,8,10,12,14,16):
        middle(c,x(m),399,str(m),36,18)
    for k,lab in enumerate(('fixed','ref')):
        color=BLUE if k else GREEN
        d=[(z,True) for z in records('width') if z['y']==lab and int(z['mm'])<=16]
        tag='lossless' if k else 'fixed'
        d.extend((z,False) for z in records('rail') if z['sample']=='fine' and z['y']==tag)
        d.sort(key=lambda q:int(q[0]['mm']))
        data=[(x(int(z['mm'])),y(float(z['gain_pp']))) for z,_ in d]
        c.poly(data,color,3.6,False,bool(k))
        for (a,b),(z,first) in zip(data,d):
            if first:
                top=y(float(z['simultaneous_high']))
                bot=y(float(z['simultaneous_low']))
                bar=a+(4.0 if k else -4.0)
                c.line(bar,top,bar,bot,color,1.9)
                for h in (top,bot):c.line(bar-3.4,h,bar+3.4,h,color,1.9)
            c.dot(a,b,4.9,(WHITE if k else color),color,2.6)
    middle(c,290,439,'Maximum offset from gap center (mm)',557,20,BLACK)
    c.text(599,65,'Inset',19,GRAY,bold=True,maxw=80)
    c.text(1131,65,'Gain (pp)',19,GRAY,'end',True,142)
    x=lambda m:713+67*(m-10)
    for tick in range(10,17):
        c.line(x(tick),79,x(tick),367,HAIR,1.3)
        middle(c,x(tick),399,str(tick),54,18)
    for i,s in enumerate((16,18,20)):
        a=157+i*104
        y=lambda v:a-27*v
        c.text(681,a-22,str(s)+' mm',20,BLACK,'end',True,83)
        c.line(x(10),a,x(16),a,HAIR,1.35)
        pts=[]
        color=(GREEN,BLUE,PURPLE)[i]
        target=31-s
        for cap in range(10,17):
            q=one('rail',sample='matched',inset=s,x='choice',mm=cap)
            pts.append((x(cap),y(float(q['gain_pp']))))
        c.poly(pts,color,3.5)
        for k,(u,v) in enumerate(pts):
            c.dot(u,v,5,color)
            if k+10 in (target,target-1):
                after=k+10==target
                tx=u+12 if after else u-11
                ty=v-12 if after else v+26
                c.text(tx,ty,f'{(a-v)/27:.2f}',18,color,'start' if after else 'end',True,52)
    middle(c,863,439,'Maximum offset from gap center (mm)',526,20,BLACK)
    c.save(OUT,'width',True)


def streams():
    c=Page('Completion under a hard read budget on new transfer sequences',1148,383)
    title(c,6,27,'A','Gain from access to feedback',570)
    title(c,617,27,'B','Read decisions at a cap of 126',527)
    c.line(594,4,594,378,HAIR,1.5)
    legend(c,40,66,BLUE,'Up to 2 sites',172,'open')
    legend(c,244,66,GREEN,'Up to 3 sites',182,'dot')
    c.text(561,66,'pp',19,GRAY,'end',True,34)
    x=lambda j:102+138*j
    y=lambda v:294-63*v
    for tick in range(4):
        if tick==3:
            for j in range(1,4):
                c.line(x(j-1)+(32 if j>1 else -41),y(tick),x(j)-32,y(tick),HAIR,1.4)
        else:c.line(61,y(tick),563,y(tick),HAIR,1.4)
        c.text(42,y(tick)+6,str(tick),19,GRAY,'end',False,32)
    limits=(63,126,189,252)
    for j,b in enumerate(limits):
        middle(c,x(j),328,str(b),58,19,NAVY,b==126)
    for s,color in [(2,BLUE),(3,GREEN)]:
        d=[one('guarded/stream-paired',menu='offset8',cap=b,x=f'choice{s}',y=f'fixed{s}') for b in limits]
        c.poly([(x(i),y(float(o['expected_pp']))) for i,o in enumerate(d)],color,3)
        for i,o in enumerate(d):
            u=x(i)
            v=y(float(o['expected_pp']))
            low=y(float(o['low']))
            high=y(float(o['high']))
            c.line(u,low,u,high,color,2)
            for bar in [low,high]:c.line(u-10,bar,u+10,bar,color,2.5)
            c.dot(u,v,6,WHITE if s==2 else color,color,3)
            middle(c,u,high-13,format(float(o['expected_pp']),'.2f'),73,19,color,True)
    middle(c,302,369,'Maximum reads per 126 transfers',533,20,BLACK)
    legend(c,643,66,BLUE,'Parallel only',190)
    legend(c,873,66,GREEN,'With feedback',220)
    a=[one('guarded/stream',menu='offset8',cap=126,policy=t+'3') for t in ['fixed','choice']]
    for j,(key,label) in enumerate([('skip','Skip'),('one','Single'),('pair','Pair'),('three','Triple'),('serial','Serial')]):
        yy=104+56*j
        c.text(718,yy+10,label,19,NAVY,'end',False,94)
        for order,color in enumerate((BLUE,GREEN)):
            n=int(a[order][key])
            w=n/14000*310
            top=yy-14+22*order
            if n:c.box(738,top,w,15,color,r=2)
            c.text(748+w,top+14,f'{n:,}',18,color,'start',True,78)
    c.line(736,84,736,357,GRAY,1.3)
    c.save(OUT,'stream',True)


def queues():
    c=Page('The value of changing the second address with full records',1148,463)
    title(c,5,27,'A','Which decisions are refitted?',569)
    title(c,596,27,'B','Read scarcity and path range',550)
    c.line(571,4,571,454,HAIR,1.5)
    legend(c,10,68,BLUE,'Grid B',125,'dot')
    legend(c,145,68,GREEN,'Sample D',154,'open')
    c.text(550,68,'Expected gain (pp)',19,GRAY,'end',False,225)
    x=lambda v:202+124*v
    for j in range(6):
        pos=x(.5*j)
        c.line(pos,89,pos,371,HAIR,1.4)
        middle(c,pos,397,f'{.5*j:g}',60,18,GRAY)
    for j,label in enumerate(('Change last site','Refit both plans','Match read use','Freeze last site')):
        y=116+j*73
        c.text(183,y+7,label,19,NAVY,'end',j==1,182)
        for k,(d,col) in enumerate([('guarded',BLUE),('holdout',GREEN)]):
            if j==2:r=one(d+'/law-offset8',cap=126,comparison='law')
            else:
                u,v=[('opened','stop'),('route','stop'),None,('route','matched')][j]
                r=one(d+'/integrated-paired-offset8',cap=126,x=u,y=v)
            v=float(r['expected_pp'])
            z=x(v)
            low=x(float(r['low']));hi=x(float(r['high']))
            t=y-13+k*26
            c.box((low-66 if j>=2 else hi+8),t-11,57,22,WHITE)
            c.line(low,t,hi,t,col,3)
            for end in [low,hi]:c.line(end,t-6,end,t+6,col,2)
            c.dot(z,t,5.6,WHITE if k else col,col,2.6)
            c.text(low-12 if j>=2 else hi+12,t+6,f'{v:.2f}',18,col,
                   'end' if j>=2 else 'start',True,62)
    middle(c,363,445,'Cap of 126 reads, ±8 mm',414,19,BLACK)
    c.text(609,68,'Expected gain (pp)',19,GRAY,maxw=213)
    legend(c,828,68,GREEN,'±8 mm',123,'dot')
    legend(c,971,68,BLUE,'All paths',158,'open')
    for k,(name,lab) in enumerate([('guarded','Grid B'),('holdout','Sample D')]):
        x=lambda j:722+j*114
        y=lambda v:207+170*k-78*v
        c.text(704,y(1.20)+5,lab,18,NAVY,'end',True,106)
        for u in (0,.5,1):
            c.line(713,y(u),1071,y(u),HAIR,1.1)
        c.text(690,y(0)+5,'0',18,GRAY,'end',False,40)
        for m,col in [('all',BLUE),('offset8',GREEN)]:
            pts=[]
            for j,cap in enumerate((63,126,189,252)):
                r=one(name+'/integrated-paired-'+m,cap=cap,x='route',y='stop')
                u=float(r['expected_pp'])
                pts.append((x(j),y(u),u))
            c.poly([(a,b) for a,b,_ in pts],col,3.4)
            for j,(a,b,u) in enumerate(pts):
                c.dot(a,b,5.6,col if m=='offset8' else WHITE,col,2.6)
                xx=a+(31 if j==3 else 0)
                yy=b-13 if m=='offset8' else b+22
                if j==0:yy=b-14 if m=='offset8' else b+23
                if j==3:yy=b-9 if m=='offset8' else b+19
                c.box(xx-22,yy-15,46,18,WHITE)
                middle(c,xx+(8 if j==3 else 0),yy,f'{u:.2f}',62,18,col,True)
    for j,cap in enumerate((63,126,189,252)):
        middle(c,x(j),424,str(cap),58,18,NAVY,cap==126)
    middle(c,864,456,'Maximum reads per 126 transfers',530,19,BLACK)
    c.save(OUT,'queues',True)


def commands():
    c=Page('A length code and a four-command code for the second request',1150,435)
    title(c,5,27,'A','What the command can select',545)
    title(c,579,27,'B','Advantage of four commands',566)
    c.line(553,4,553,421,HAIR,1.5)
    eq=records('deadlines/example')
    ex=[r for r in eq if r['x']==r['rank']]
    assert [r['pivot'] for r in ex]==['2','2']
    def cells(m):
        return tuple(j for j in range(5) if int(m) & (1<<j))
    order=[()]+[cells(ex[0]['len'+str(i)]) for i in range(1,5)]
    words=list(dict.fromkeys(cells(r['action']) for r in eq if r['rule']=='four'))
    for k,(label,x0,sets) in enumerate([('One order',5,order),('Four commands',274,words)]):
        middle(c,x0+132,71,label,250,20,NAVY,True)
        for i in range(5):
            middle(c,x0+73+39*i,105,str(i),34,18,GRAY,i==2)
        for j,row in enumerate(sets):
            y=136+j*48
            c.box(x0+3,y-19,251,38,MINT if row==cells(ex[k]['action']) else FAINT,r=5)
            middle(c,x0+27,y+7,format(j,'02b') if k else str(j),43,19,NAVY,True)
            for i in range(5):
                x=x0+73+i*39
                if i==2:c.box(x-8,y-8,16,16,BLUE,r=1)
                else:c.dot(x,y,8,GREEN if i in row else WHITE,GREEN if i in row else SKY,2)
        if k:middle(c,x0+130,335,'Rank 10 selects 01',251,18,GREEN,True)
    legend(c,17,397,BLUE,'First read',148)
    legend(c,168,397,GREEN,'Follow-up',158,'dot')
    legend(c,354,397,SKY,'Unread',139,'open')
    legend(c,595,72,BLUE,'vs. best order',220,'dot')
    legend(c,846,72,GREEN,'vs. adjacent sites',275,'open')
    x=lambda v:681+362*v
    for j in range(6):
        u=j*.2
        c.line(x(u),94,x(u),344,HAIR,1.2)
        middle(c,x(u),371,f'{u:g}',60,18,NAVY)
    for j,(f,lab) in enumerate([('guarded','B'),('holdout','D'),('deadlines','E')]):
        y=132+j*85
        middle(c,624,y+7,lab,69,22,NAVY,True)
        for k,(v,col) in enumerate([('prefix',BLUE),('local',GREEN)]):
            r=one(f+'/menus-route-paired',cap=126,x='four',y=v)
            a,b,d=[float(r[t]) for t in ('observed_low','observed_high','observed_pp')]
            t=y+34*k-17
            c.line(x(a),t,x(b),t,col,3.1)
            for u in (a,b):c.line(x(u),t-6,x(u),t+6,col,2.4)
            c.dot(x(d),t,6,WHITE if k else col,col,2.8)
            c.text(x(b)+10,t+7,f'+{d:.2f}',19,col,bold=True,maxw=78)
    middle(c,855,415,'On-time completion gain (pp)',545,20,BLACK)
    c.save(OUT,'commands',True)


if __name__=='__main__':
    commands()
    queues()
    streams()
    mechanism()
    mechanisms()
    cuts()
    gains()
    width()
    feedback()
    tracks()
    interface()
    stability()
