"""Paired 60 ms audit of the 8 mm carton replay. Run after check_gate.py."""
from pathlib import Path
import argparse,sys,csv
from collections import Counter,defaultdict
import numpy as np
if __name__=='__main__':
 ap=argparse.ArgumentParser()
 ap.add_argument('--code',type=Path,default=Path(__file__).resolve().parents[1])
 ap.add_argument('--output',type=Path,default=Path.cwd())
 args=ap.parse_args()
 sys.path.insert(0,str(args.code/'src'))
 import crossing as ex
 from choose_tile import select
 counters=defaultdict(Counter);groups=[]; overall=Counter(); indexes=ex.WALKS[:,2]-ex.Y[0]
 for phase in range(8):
  ex.PHASE=phase
  for i,cam in enumerate(ex.CAMERAS):
   raw=ex.record_tops(8)
   for app in ex.APPROACH:
    for visible,side,depth in zip(ex.exposure(cam,app,8),ex.NAMES,raw):
     hs=sorted((h for h in ex.build_headers(visible,side,8)if h.time_ms<0),key=ex.rank_address)
     models=tuple((h,ex.support(h)[0])for h in hs)
     now=ex.indices(depth[ex.Y-82][:,visible[2]]) if visible[2].any()else np.zeros(len(ex.Y),int)
     current=now[indexes]
     planned=[]
     for code in np.unique(now):
      ys=np.flatnonzero(now==code)
      w,wr=select(ys,ex.CUT,models,(40,80))
      t,tr=select(ys,ex.CUT,models,(60,60))
      w=w.header if w else None;t=t.header if t else None
      assert not t or w
      sw={z.header:z.coverage for z in wr}
      sp={z.header:z.coverage for z in tr}
      wt=[h for h in hs if w and sw[h]==sw[w]]
      tt=[h for h in hs if t and sp[h]==sp[t]]
      planned.append((int(code),ys,w,t,sw,sp,wt,tt))
     before=ex.group_min(current,ex.TRUTH)
     post={None:before}
     joint=current.copy()
     for h in hs:
      col=np.searchsorted(ex.points(8),np.array(h.rays)[:,1])
      code=ex.indices(depth[ex.WALKS[:,ex.LAGS.index(h.time_ms)]-82][:,col])
      post[h]=ex.group_min(ex.paircode(current,code),ex.TRUTH)
      joint=np.unique(ex.paircode(joint,code),return_inverse=True)[1].ravel()
     full=ex.group_min(joint,ex.TRUTH)
     for code,ys,w,t,sw,sp,wt,tt in planned:
      mask=current==code
      eligible=(before<=60)&(full>60)&mask
      wyes=(post[w]>60)&mask&(before<=60)
      tyes=(post[t]>60)&mask&(before<=60)
      assert np.all(~(wyes|tyes)|eligible)
      if w==t: cat='same' if t else 'skip_both'
      elif not t:cat='skip_60'
      elif w in tt:cat='tie_at_60'
      elif t in wt:cat='tie_in_window'
      else:cat='strict_switch'
      counter=Counter(dict(groups=1,n=int(mask.sum()),reads_w=int(mask.sum()) if w else 0,reads_60=int(mask.sum()) if t else 0,eligible=int(eligible.sum()),window=int(wyes.sum()),at_60=int(tyes.sum()),lost=int((wyes&~tyes).sum()),gained=int((tyes&~wyes).sum()),both=int((tyes&wyes).sum())))
      if w!=t and w and t:
       r=dict(phase=phase,camera=i,app=app,side=side,view=code,lo=ex.Y[ys[0]],hi=ex.Y[ys[-1]],positions=len(ys),old=ex.address(w),new=ex.address(t),ww=sw[w],wt=sp[w],tw=sw[t],tt=sp[t],nw=len(wt),nt=len(tt),oldties='|'.join(map(ex.address,wt)),newties='|'.join(map(ex.address,tt)),windowtie_recovery='|'.join(str(int((eligible&(post[h]>60)).sum()))for h in wt),singletie_recovery='|'.join(str(int((eligible&(post[h]>60)).sum()))for h in tt),category=cat,**counter)
       groups.append(r)
      overall.update(counter)
      for key in [(phase,cat),('all',cat)]:
       counters[key].update(counter)
  print(phase,overall,flush=True)
 ex.PHASE=None
 for row in [dict(phase=k[0],category=k[1],**v)for k,v in counters.items()if k[0]=='all']:print(row)
 assert [overall[k]for k in ['n','reads_w','reads_60','eligible','window','at_60']]==[9486720,1451277,1061505,202865,200132,199726]
 assert len(groups)==35 and all(z['nw']==z['nt']==1 and z['category']=='strict_switch' for z in groups)
 assert overall['lost']==1550 and overall['gained']==1144
 assert counters[('all','skip_60')]['eligible']==0
 for fname, fields in [('gate_check.csv',{'n':'requests','reads_w':'ray','eligible':'eligible60','window':'ray60'}),('gate_check_60.csv',{'n':'requests','reads_60':'ray_reads','eligible':'eligible60','at_60':'ray_recovered60'})]:
  with (args.code/'results'/'crossing'/fname).open(encoding='utf-8-sig') as fh:
   rows=list(csv.DictReader(fh))
  assert len(rows)==9 and rows[-1]['phase']=='all'
  for row in rows:
   ph='all' if row['phase']=='all' else int(row['phase'])
   for metric,field in fields.items():
    assert sum(k[metric] for (i,g),k in counters.items() if i==ph)==int(row[field]),(ph,metric)
 args.output.mkdir(exist_ok=True,parents=True)
 for f,table in [('dispatch_cases',groups),('dispatch_by_phase',[dict(phase=k[0],category=k[1],**v)for k,v in counters.items()])]:
  with (args.output/(f+'.csv')).open('w',encoding='utf-8',newline='')as stream:
   out=csv.DictWriter(stream,list(table[0]),lineterminator='\n')
   out.writeheader()
   out.writerows(table)
