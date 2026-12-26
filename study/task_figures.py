"""Task figures generated from paired counts and selected development cases."""
import argparse
from collections import Counter
import numpy as np
from figures import Canvas, NAVY, TEAL, GRAY, BLUE, RUST, GOLD, MID, LINE, LIGHT, AQUA, INK, WHITE
from fixtures import ROOT, DATA, records
from route import XY

ORANGE='#A94315'
SAND='#FAE8DA'
FILL='#E6EDF7'


def read(tag):
    return list(records(DATA/(tag+'.csv')))


def decision():
    ex=read('task_examples')
    win=[r for r in ex if r['case']=='gain' and r['method']=='limited' and r['t_ms']=='1040'][0]
    assert (win['ready'],win['after'],win['bits'])==('A','AB','010000')
    v=Canvas('One paid read changes the order of the last two visits',1080,447)
    v.box(1,1,1078,445,WHITE,LINE,2,9)
    v.text(22,33,'A   Decision at 1,040 ms',25,NAVY,bold=True)
    v.text(546,33,'B   Same disturbance, different order',25,NAVY,bold=True)
    v.line(522,17,522,312,LINE,2)
    # Positions from the actual support, preserving both distances and axes.
    for x,stage,label in [(23,'before','Before read'),(366,'after','After read')]:
        keys=[int(k) for k in win[stage+'_states'].split()]
        v.text(x+66,72,label,21,INK,'middle',True)
        for i in range(6):
            for j in range(10):
                sid=i*35+24+j-1
                X,Y=x+27+i*16,235-j*15
                v.circle(X,Y,5.75,LINE if sid not in keys else (NAVY if stage=='before' else TEAL))
        assert all(23<=key%35<=32 for key in keys)
        v.text(x+66,270,str(len(keys))+' centers',20,GRAY,'middle')
        v.text(x+66,301,'A only' if stage=='before' else 'A and B',22,NAVY if stage=='before' else TEAL,'middle',True)
    v.text(259,109,'Tile at 1,000 ms',20,INK,'middle',True)
    for n,b in enumerate(win['bits']):
        v.box(188+n*24,132,19,26,TEAL if b=='1' else WHITE,TEAL,2,1)
    v.arrow(157,184,204,TEAL)
    v.text(259,227,'One hit',20,TEAL,'middle',True)
    v.text(259,254,'Six visible rays',19,GRAY,'middle')
    # Each blue or green slot is 320 ms, a gray wait lasts 80 ms.
    t0=737
    scale=307/880
    time=lambda t:t0+(t-1040)*scale
    for t in [1040,1360,1680,1920]:
        v.text(time(t),82,f'{t:,}',19,GRAY,'middle')
        v.line(time(t),92,time(t),247,LINE,1.6,'5 4')
    for tag,y,txt,sub in [('pend',103,'Read if blocked','3 of 4 visits'),('limited',197,'Joint decision','4 of 4 visits')]:
        v.text(547,y+14,txt,20,NAVY,bold=True)
        v.text(547,y+42,sub,19,GRAY if tag=='pend' else TEAL)
        rows=[r for r in ex if r['case']=='gain' and r['method']==tag and int(r['t_ms'])>=1040]
        for r in rows:
            t=int(r['t_ms'])
            x=time(t)
            if r['action']=='wait':
                v.box(x+1,y,scale*80-2,45,LIGHT,MID,1.2,2)
                v.line(x+10,y+16,x+10,y+29,GRAY,2.5)
                v.line(x+16,y+16,x+16,y+29,GRAY,2.5)
            else:
                w=scale*320
                v.box(x+1,y,w-2,45,TEAL if r['action']=='B' else BLUE,rx=3)
                v.text(x+w/2,y+30,r['action'],24,WHITE,'middle',True)
                if r['frame_ms']:
                    v.circle(x+13,y+12,6,GOLD,WHITE,1.6)
        if tag=='pend':
            v.text(time(1520),175,'B still blocked',18,ORANGE,'middle')
        else:
            v.line(time(1680),y-5,time(1680),y+50,TEAL,3)
            v.text(time(1680),275,'Finish',19,TEAL,'middle',True)
    v.text(1049,306,'Time (ms)',18,GRAY,'end')
    v.line(21,324,1059,324,LINE)
    v.circle(34,354,6,GOLD)
    v.text(52,361,'Read',20,INK)
    v.box(158,343,24,21,BLUE,rx=2)
    v.text(192,361,'Visit A',20,INK)
    v.box(319,343,24,21,TEAL,rx=2)
    v.text(353,361,'Visit B',20,INK)
    v.box(473,343,24,21,LIGHT,MID,1)
    for j in (482,488):v.line(j,348,j,359,GRAY,2.3)
    v.text(506,361,'Wait 80 ms',20,INK)
    v.text(1054,361,'Each visit takes 320 ms',20,GRAY,'end')
    v.box(21,384,1038,45,AQUA,rx=5)
    v.text(39,414,'Estimated completion before seeing the tile',21,NAVY,bold=True)
    v.text(1034,414,f'Best free action   {100*float(win["free_value"]):.2f}%     |     Read   {100*float(win["best_eligible_or_free"]):.2f}%',21,TEAL,'end',True)
    return v.end()


def path_loss():
    z=Counter()
    for r in read('divergence'):
        if r['a']=='mean' and r['b']=='per_ray' and r['persistent']=='1':
            z.update({k:int(x) for k,x in r.items() if k not in ('a','b')})
    assert z['same_schedule']==3002 and z['first_win']==11 and z['second_lose']==4
    v=Canvas('Why seven extra tasks remain after 3,072 paired episodes',1070,247)
    v.text(12,28,'All persistent-motion trials',23,NAVY,bold=True)
    v.text(1057,28,'3,072',23,NAVY,'end',True)
    v.box(13,49,1044,38,GOLD)
    v.box(13,49,1044*3002/3072,38,LIGHT)
    v.text(25,75,'Same release schedule in 3,002 trials',22,NAVY,bold=True)
    v.poly([(1033,91),(13,145),(1057,145),(1057,91)],'none',0,fill='#FBF3E5')
    v.text(13,129,'70 different schedules',21,NAVY,bold=True)
    v.text(1037,129,'15 different outcomes',21,NAVY,'end',True)
    colors=[MID,BLUE,TEAL,ORANGE]
    labels=['Both miss','Both finish','Mean only','Per ray only']
    x=13
    for j,n in enumerate((45,10,11,4)):
        w=n/70*1044
        v.box(x,146,w-2,40,colors[j])
        v.text(x+w/2,174,n,22,INK if not j else WHITE,'middle',True)
        x+=w
    for x,c,t in zip((14,260,510,774),colors,labels):
        v.box(x,207,20,20,c,rx=2)
        v.text(x+31,225,t,21,INK)
    return v.end()


def access():
    """Completion for the same routes with and without historical reads."""
    v=Canvas('The contribution of reading with two action policies',1080,306)
    data=read('task_totals')
    rows=[r for r in data if r['split']!='dev' and r['clock']=='pair'
          and r['pop']=='both' and r['cap']=='2']
    def done(name):
        r=[q for q in rows if q['method']==name]
        assert len(r)==2 and all(int(z['runs'])==49152 for z in r)
        return sum(int(z['done']) for z in r)
    def x(n):return 240+(n-38)*79
    v.text(15,31,'Task completion (%)',24,NAVY,bold=True)
    for t in range(38,47,2):
        v.line(x(t),75,x(t),230,LINE,1.6)
        v.text(x(t),63,t,21,GRAY,'middle')
    v.text(990,63,'Read gain',21,NAVY,'middle',True)
    for j,(name,a,b) in enumerate([('Immediate','hold','weighted'),('Order and wait','blind','limited')]):
        y=122+j*93
        n0,n1=done(a),done(b)
        pct=100/98304
        l,r=x(n0*pct),x(n1*pct)
        v.text(15,y+7,name,22,INK,bold=True)
        v.line(l,y,r,y,TEAL,5)
        v.circle(l,y,8,WHITE,NAVY,4)
        v.circle(r,y,9,TEAL)
        v.text(l,y-18,f'{n0*pct:.2f}',21,NAVY,'middle',True)
        v.text(r,y-18,f'{n1*pct:.2f}',21,TEAL,'middle',True)
        v.text(990,y+7,f'+{(n1-n0)*pct:.2f} pp',23,TEAL,'middle',True)
    v.line(15,248,1065,248,LINE,1.6)
    v.circle(28,278,7,WHITE,NAVY,3)
    v.text(47,285,'Current views only',20,INK)
    v.circle(315,278,8,TEAL)
    v.text(334,285,'Up to two reads per route',20,INK)
    v.text(1062,285,'Same 98,304 routes in all four cells',20,GRAY,'end')
    return v.end()


def first_decisions():
    """Counts refer to outcome pairs, grouped by their first different request."""
    rows=read('first_summary')
    tab={}
    for r in rows:
        c=tab.setdefault(r['first'],Counter())
        c.update({f:int(r[f]) for f in ('runs','wins','losses','take_new','take_new_wins','take_new_losses')})
    same=tab['same']
    assert same['wins']==same['losses']==0 and sum(z['runs'] for z in tab.values())==98304
    assert sum(z['wins'] for z in tab.values())==368 and sum(z['losses'] for z in tab.values())==91
    v=Canvas('First difference between Joint and Separate on the same routes',1080,278)
    zero=566
    for x,t,a in [(12,'First difference','start'),(407,'Routes','end'),(518,'Losses','middle'),
                  (725,'Wins for Joint','middle'),(1065,'Net','end')]:
        v.text(x,29,t,23,NAVY,a,True)
    v.line(12,44,1065,44,LINE,2)
    v.line(zero,54,zero,209,MID,2)
    for j,(k,t) in enumerate([('read_while_clear','Read with one side clear'),
                              ('skip_while_blocked','Skip while blocked'),
                              ('different_address','Read a different tile')]):
        r=tab[k]
        y=78+j*54
        a,b=r['losses'],r['wins']
        l=zero-a*1.25
        h=zero+b*1.25
        v.text(12,y+8,t,22,INK,bold=(j==0))
        v.text(407,y+8,f"{r['runs']:,}",22,INK,'end')
        v.box(l,y-11,zero-l,22,ORANGE)
        v.box(zero,y-11,h-zero,22,TEAL)
        v.text(l-10,y+8,a,22,ORANGE,'end',True)
        v.text(h+9,y+8,b,22,TEAL,'start',True)
        v.text(1065,y+8,f'{b-a:+}',24,NAVY,'end',True)
    v.line(12,220,1065,220,LINE,1.7)
    v.text(12,257,f"{same['runs']:,} routes had identical decisions throughout.",21,GRAY)
    v.text(1065,257,'368 wins, 91 losses',22,NAVY,'end',True)
    return v.end()


def contrasts():
    v=Canvas('Two reads per route. Paired completion gain in percentage points.',1090,462)
    stats=read('task_pairs')
    colors=[TEAL,BLUE]
    labels=['New paths','Shifted cameras']
    v.text(14,26,'A   Order and waiting',24,NAVY,bold=True)
    v.text(550,26,'B   Read decisions with planning held fixed',24,NAVY,bold=True)
    for px,names,desc,lower,upper,ticks in [
        (0,['weighted','urgent','order','blind'],['Immediate','Earliest cutoff','Plan order','No reads'],0,6.2,[0,2,4,6]),
        (548,['separate','pend','unlock','screen'],['Separate','Blocked only','Open-side score','Screen one'], -.08,.48,[0,.2,.4])]:
        val=lambda x:px+191+244*(x-lower)/(upper-lower)
        for tick in ticks:
            x=val(tick)
            v.line(x,75,x,361,MID if not tick else LINE,2 if not tick else 1.4)
            v.text(x,62,f'{tick:g}',19,GRAY,'middle')
        for j,k in enumerate(names):
            y=107+72*j
            v.text(px+12,y+8,desc[j],20,INK)
            for s,split in enumerate(('newpaths','newviews')):
                r=next(z for z in stats if z['split']==split and z['pop']=='both' and z['cap']=='2' and
                       z['clock']=='pair' and z['method']=='limited' and z['reference']==k)
                lo,d,hi=[float(r[h]) for h in ('lo','delta_pp','hi')]
                assert lo>lower and hi<upper
                X,Y=val(d),y+12*(2*s-1)
                v.line(val(lo),Y,val(hi),Y,colors[s],3.3)
                for u in [lo,hi]:v.line(val(u),Y-6,val(u),Y+6,colors[s],2.4)
                if s:v.box(X-5.5,Y-5.5,11,11,colors[s])
                else:v.circle(X,Y,6,colors[s])
                value=f'{d:+.2f}' if px==0 else f'{d:+.3f}'
                v.text(px+510,Y+7,value.replace('-','−'),19,colors[s],'end',True)
    v.line(10,377,1080,377,LINE,1.6)
    v.circle(22,407,6,TEAL)
    v.text(39,414,labels[0],20,INK)
    v.box(214,401,12,12,BLUE)
    v.text(237,414,labels[1],20,INK)
    v.text(1075,414,'Whiskers show 95% camera bootstrap intervals',20,GRAY,'end')
    v.text(13,449,'Joint policy minus the named comparator (percentage points). The two panels use different scales.',20,GRAY)
    return v.end()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    opt=p.parse_args()
    for name,draw in [('schedules',path_loss),('order',decision),('outcomes',contrasts),('access',access),('first',first_decisions)]:
        f=ROOT/'figures'/(name+'.svg')
        s=draw()
        if opt.write:f.write_text(s,encoding='utf8',newline='\n')
        assert f.read_text('utf8')==s
        print(name,len(s),'characters')
