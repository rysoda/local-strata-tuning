"""One-off original-executable single-card comparison, independent of the dual queue."""
import probe as p
import json, msvcrt, time, traceback
state=p.ROOT/'state/single.json'
def checkpoint(s): p.save(state,s)
def main():
 with (p.r.STATE/'runner.lock').open('a+b') as lock:
  lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
  prev=p.read(p.STATE)
  if prev['phase']!='complete' or state.exists() or prev['signature']['original']!=p.v.signatures() or prev['signature']['expert']!=p.digest(p.v.PROFILE):raise RuntimeError('Review state or signatures')
  p.checkpoint=checkpoint
  s={'phase':'planned','current':None,'runs':{},'signature':prev['signature']};checkpoint(s)
  try:
   for name,depth,promo in [('single-profile',1,0),('single-promo',2,3)]:
    if (p.ROOT/'state/STOP').exists():s['phase']='paused';checkpoint(s);return
    p.arm(s,name,0,depth,promo,0,0,single=True)
   s['phase']='complete';checkpoint(s)
  except BaseException:
   s.update(phase='review',error=traceback.format_exc());checkpoint(s);raise
if __name__=='__main__':main()
