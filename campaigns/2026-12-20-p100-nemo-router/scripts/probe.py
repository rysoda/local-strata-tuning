import base64, hashlib, json, msvcrt, os, shutil, subprocess as sp, sys, threading, time, traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
VISION=ROOT.parents[2]/'Mistral/p100-20261220-101306/vision'
sys.path.insert(0,str(VISION))
import launch_vision as v
from workload import request,save,screen,chat,message,tools
r=v.run
STATE=ROOT/'state/queue-state.json'
PATCH=VISION.parent/'router/vision/build-sm60-vision/strata-nemochonk.exe'
PORT=r.PORT
# label, compact, depth, promotion, diagnostics, BetterBench
ARMS=[('reference',0,1,0,0,0),('compact',1,1,0,0,0),('diagnostic',0,1,0,1,0),('depth2',1,2,0,0,0),('depth2-promo',1,2,3,0,0),('depth1-promo',1,1,3,0,0),('compact-repeat',1,1,0,0,1),('reference-repeat',0,1,0,0,1)]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def checkpoint(s):
 save(STATE,s)
 lines=['# 256K router tests','',f"Phase: {s['phase']}; current: {s['current']}. No automatic deployment.",'','Arm | Sampled tok/s | Output | MTP % | VRAM hit % | Short decode | 12K decode | BetterBench decode','---|---:|---:|---:|---:|---:|---:|---:']
 for name,x in s['runs'].items():
  t=x.get('coding',{}); m=x.get('screen',{}); b=x.get('betterbench',{})
  vals=[name,t.get('predicted_per_second'),t.get('predicted_n'),t.get('mtp_accept_pct'),t.get('vram_hit_pct'),m.get('decode'),m.get('long_decode'),b.get('decode')]
  lines.append(' | '.join(str(i if i is not None else '-') for i in vals))
 lines+=['','Diagnostic forces stream synchronizations; exclude from speed comparisons. Raw responses are stored, never executed.']
 (ROOT/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
 manifest=read(ROOT/'manifest.json');manifest.update(status=s['phase'],completed_benchmarks=len(s['runs']),completed_phase='complete' if s['phase']=='complete' else None);save(ROOT/'manifest.json',manifest)
def arm(s,name,compact,depth,promo,prof,bench,*,single=False):
 out=ROOT/'results'/name
 if out.exists():raise RuntimeError('Existing evidence, review '+name)
 r.idle();s.update(phase='running',current=name);checkpoint(s);out.mkdir(); print(time.ctime(),name,flush=True)
 args,env=v.engine_args(); args[0]=str(PATCH if compact else v.ENGINE)
 seed=out/'runtime.eprof';shutil.copyfile(v.PROFILE,seed)
 for k,val in {'port':PORT,'expert-profile':seed,'mtp-depth':depth,'promote':promo}.items():args[args.index('--'+k)+1]=str(val)
 if single:
  args[args.index('--gpus')+1]='1';args[args.index('--gpu-ids')+1]='0'
  i=args.index('--split');del args[i:i+2]
  env['CUDA_VISIBLE_DEVICES']=r.GPU[0]
 if promo:env['STRATA_NC_PROMO_MAX_PER_STEP']='4'
 if prof:env['STRATA_NC_DECODE_PROF']='1'
 save(out/'config.json',{'argv':args,'env':{k:x for k,x in env.items() if k.startswith(('STRATA_NC_','CUDA_'))},'sha256':digest(Path(args[0]))})
 issues=[]; stop=threading.Event(); metrics={}
 with (out/'engine.log').open('wb') as log:
  p=sp.Popen(args,cwd=VISION,env=env,stdout=log,stderr=sp.STDOUT,stdin=sp.DEVNULL)
  watcher=threading.Thread(target=r.monitor,args=(p,out/'gpu.csv',stop,issues),daemon=True);watcher.start()
  try:
   s['pid']=p.pid;checkpoint(s)
   for _ in range(160):
    if p.poll() is not None:raise RuntimeError(f'exit {p.returncode}, {issues}')
    try:h=request(PORT,'/health',timeout=2)
    except OSError:time.sleep(2);continue
    if h['gpus']!=(1 if single else 2) or h['max_ctx']!=262144 or h['mtp_depth']!=depth or not h['mtp'] or request(PORT,'/v1/status')['engine']['images']!=1: raise RuntimeError(h)
    save(out/'health.json',h);break
   else:raise RuntimeError('startup timeout')
   body=read(ROOT/'configs/coding.json')['request'];body['seed']=42
   if prof:body['max_tokens']=384
   response=request(PORT,'/v1/chat/completions',body,timeout=360);save(out/'coding.json',response)
   t=response['timings'];metrics['coding']=t;print(name,t,flush=True)
   if t['predicted_n']<128 or t['mtp_accept_pct']<=0:raise RuntimeError('Invalid coding sample')
   if not prof:
    samples=screen(PORT,out/'screen.json');metrics['screen']=r.metrics(samples)
    if compact and not promo and depth==1:
     ref=read(ROOT/'results/reference/screen.json'); metrics['matches']={k:message(x)==message(ref[k]) for k,x in samples.items()}
    if name in ('compact','depth2'):
     img=base64.b64encode((VISION/'logs/red-on-white.png').read_bytes()).decode()
     res=chat(PORT,[dict(role='user',content=[dict(type='image_url',image_url={'url':'data:image/png;base64,'+img}),dict(type='text',text='What color is the central rectangle? One word.')])],reasoning_effort='none',max_tokens=12)
     save(out/'image.json',res)
     if 'red' not in message(res)['content'].lower():raise RuntimeError('image check')
    if bench:metrics['betterbench']=r.betterbench(out,env)
    if name=='compact-repeat' and not tools(PORT,out/'tools.json'):raise RuntimeError('Tool check failed')
  finally:
   stop.set()
   if p.poll() is None:p.kill()
   p.wait(timeout=30);watcher.join(timeout=16);s.pop('pid',None)
   if issues:save(out/'issues.json',issues)
 if issues:raise RuntimeError(issues)
 save(out/'summary.json',metrics);s['runs'][name]=metrics;s['current']=None;checkpoint(s)
def main():
 with (r.STATE/'runner.lock').open('a+b') as lock:
  lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
  s=read(STATE)
  if s['current'] or s['phase'] not in ('planned','paused','running'):raise RuntimeError('Review checkpoint first')
  sig=dict(original=v.signatures(),candidate=digest(PATCH),expert=digest(v.PROFILE),coding=digest(ROOT/'configs/coding.json'))
  if s.get('signature',sig)!=sig or sig['original']!=read(VISION/'logs/validated.json')['binaries']:raise RuntimeError('Signature drift')
  s['signature']=sig; v.selected()
  try:
   for a in ARMS:
    if a[0] in s['runs']:continue
    if (ROOT/'state/STOP').exists():s['phase']='paused';checkpoint(s);return
    arm(s,*a)
   s['phase']='complete';checkpoint(s)
  except BaseException:
   s['phase']='review';s['error']=traceback.format_exc();checkpoint(s);raise
if __name__=='__main__':main()
