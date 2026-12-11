"""Isolated dual-P100 Qwen4 GGUF tuning; defaults to a status read."""
import argparse
import copy
import csv
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import re
import secrets
import statistics
import subprocess as sp
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
sys.path.insert(0,str(REPO/'tools'))
import benchmark as bm

PRIVATE=ROOT/'configs/private'; RESULTS=ROOT/'results'; STATE=ROOT/'state/queue-state.json'
STOP=ROOT/'state/STOP'; MANIFEST=ROOT/'manifest.json'
CONTROL=bm.LOCAL/'components/control/0.1.78'
ENGINE=bm.LOCAL/'components/shapes/q4_lite/engine/0.1.77-windows-x86_64-cuda-cuda12/strata.exe'
NATIVE_NAME='Qwen4 Default UD-Q6 256K'; NATIVE_SLUG='qwen4-default-ud-q6-256k'
NATIVE=bm.LOCAL/f'launch/{NATIVE_SLUG}.json'; ROAM=Path(os.environ['APPDATA'])/'Strata'
PRESET=ROAM/f'launch-presets/{NATIVE_SLUG}.json'; PREFIX='qwen4-35b-a3b-ud-q6_k_xl'
PROFILE='qwen4-ud-q6-dual-p100-tuned-256k'
TOPO='index,name,uuid,driver_model.current,driver_version,pci.bus_id,pcie.link.gen.current,pcie.link.width.current'
TELEM='timestamp,index,temperature.gpu,clocks.sm,memory.free,utilization.gpu,power.draw,clocks_event_reasons.sw_thermal_slowdown,clocks_event_reasons.hw_thermal_slowdown'
CHECKS={'default':{},'prefill-pipe':{'args':{'--prefill-pipe':'1'}},'split-20':{'split':'20'},'mtp-2':{'mtp':2},'mtp-4':{'mtp':4},'prefill-8192':{'args':{'--prefill':'8192'}},'reserve-1024':{'args':{'--vram-reserve-mib':'1024'}},'pipeline-2':{'args':{'--pipeline-windows':'2'}}}


def ps(body,timeout=45):
    p=sp.run(['powershell.exe','-NoProfile','-Command','[Console]::OutputEncoding=[Text.Encoding]::UTF8; $env:PYTHONIOENCODING="utf-8"; '+body],capture_output=True,encoding='utf-8',errors='replace',timeout=timeout)
    if p.returncode: raise RuntimeError(f'PowerShell returned {p.returncode}: {p.stderr.strip()}')
    return p.stdout.strip()


def native(action):
    args={'status':'--status','stop':f'--stop --preset "{NATIVE_NAME}"','start':f'--preset "{NATIVE_NAME}" --no-tui'}[action]
    return ps(f'strata launch {args}; exit $LASTEXITCODE',1800 if action=='start' else 120)


def smi(fields):
    return sp.check_output(['nvidia-smi','--query-gpu='+fields,'--format=csv,noheader,nounits'],text=True,timeout=15).strip()


def inventory():
    return json.loads(ps(r'''$ids=@(Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique); $procs=@(Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -in $ids -or $_.Name -match '^strata.*\.exe$|^betterbench' -or ($_.Name -match '^python.*\.exe$' -and $_.CommandLine -match 'serve[\\/](server\.py|server)|serve\.server|strata_control\.runtime|setup\.py|[\\/]campaigns[\\/].+[\\/]scripts[\\/](run|quick|continue|worker)\.py') } | Select-Object ProcessId,ParentProcessId,Name,CommandLine,ExecutablePath); @{ports=$ids;procs=$procs} | ConvertTo-Json -Depth 4 -Compress'''))


def other(p):
    return p['ProcessId']!=os.getpid() and not (p['Name'].lower()=='strata.exe' and 'components' not in (p['ExecutablePath'] or '').lower())


def idle():
    inv=inventory()
    if inv['ports'] or any(other(p) for p in inv['procs']): raise RuntimeError('Port 8080 or a competing setup/inference/benchmark process is active')


def native_owner():
    inv=inventory()
    if len(inv['ports'])!=1: raise RuntimeError('Expected exactly one native listener')
    pid=inv['ports'][0]
    server=next((x for x in inv['procs'] if x['ProcessId']==pid),{})
    eng=[x for x in inv['procs'] if x['ParentProcessId']==pid and (x['ExecutablePath'] or '').lower()==str(ENGINE).lower()]
    if str(NATIVE).lower() not in (server.get('CommandLine') or '').lower() or len(eng)!=1: raise RuntimeError('Listener is not the expected pinned native Q6')
    allowed_parent={x['ProcessId'] for x in inv['procs'] if x['ProcessId']==server.get('ParentProcessId') and '-m strata_control.runtime' in (x['CommandLine'] or '') and (x['ExecutablePath'] or '').lower()==str(CONTROL/'python/python.exe').lower()}
    if any(other(x) and x['ProcessId'] not in {pid,*allowed_parent} and x['ParentProcessId']!=pid for x in inv['procs']): raise RuntimeError('Competing Strata or benchmark activity')
    if not any(x.startswith(NATIVE_SLUG+': ready') for x in native('status').splitlines()): raise RuntimeError('Native Q6 not ready')
    return {'pid':pid,'engine_pid':eng[0]['ProcessId']}


def checkpoint(s):
    s['updated']=time.strftime('%Y-%m-%d %H:%M:%S%z'); bm.save(STATE,s)


def sha(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def stat(path):
    st=Path(path).stat(); return [st.st_size,st.st_mtime_ns]


def arg(args,k):
    return args[args.index(k)+1] if k in args else None


def prepare(active):
    cfg=bm.load(NATIVE); args=cfg['args']; base_log=Path(cfg['log']).read_text(encoding='utf-8',errors='replace')
    assert cfg['model_name']==PREFIX and cfg['gpu']==[0,1] and cfg['layer_split']=='auto'
    assert arg(args,'--max-context')=='262144' and arg(args,'--kv')=='int8' and cfg['effort']=='high' and cfg.get('vision')
    assert not any('projection' in x or 'control-vector' in x or 'expert-skip' in x for x in args)
    lines=[x for x in base_log.splitlines() if 'engine started:' in x or 'strata serve: layer split:' in x or 'draft layer loaded' in x or 'experts resident' in x]
    if not lines or '--spec 3' not in lines[0] or '--vram-reserve-mib 1280' not in lines[0] or 'layer split: layers 0-20 (CUDA0), 21-39 (CUDA1)' not in base_log: raise RuntimeError('Native effective baseline changed; inspect first')
    (RESULTS/'native-effective.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (PRIVATE/'original-native.json').write_bytes(NATIVE.read_bytes()); (PRIVATE/'original-preset.json').write_bytes(PRESET.read_bytes())
    cfg.update(exe=str(ENGINE),cwd=str(CONTROL),host='127.0.0.1',port=8080,api_key='sk-strata-'+secrets.token_hex(24),open_browser=False,parallel=1)
    cfg.setdefault('env',{}).update(STRATA_ROUTE_TAIL_SKIP='0')
    bm.save(PRIVATE/'baseline.json',cfg)
    engine_help=sp.run([str(ENGINE),'--help'],capture_output=True,text=True,errors='replace',timeout=35)
    text=engine_help.stdout+engine_help.stderr
    assert all(f in text for f in ('--prefill-pipe','--pipeline-windows','--prefill','--spec','--trim-stage-weights'))
    (RESULTS/'engine.help.txt').write_text(text,encoding='utf-8')
    files={Path(arg(args,k)) for k in ('--native','--ple-gguf','--expert-profile')}; files.add(Path(cfg['vision']['mmproj']))
    for folder in (arg(args,'--pack'),cfg['qwen4_mtp']): files.update(f for f in Path(folder).rglob('*') if f.is_file())
    for f in Path(arg(args,'--native')).parent.glob('Qwen4-35B-A3B-UD-Q6_K_XL-*.gguf*'):
        if f.name.endswith(('.gguf','.done')): files.add(f)
    topo=smi(TOPO)
    if not all('Tesla P100' in x and ', TCC,' in x and x.endswith(', 3, 8') for x in topo.splitlines()[:2]): raise RuntimeError('Expected Pascal TCC x8/x8')
    frozen=[ENGINE,Path(cfg['vision']['exe']),CONTROL/'python/python.exe',CONTROL/'serve/server.py',CONTROL/'serve/qwen4_kind.py',bm.BB,bm.WORKLOAD,PRIVATE/'baseline.json',*ROOT.glob('scripts/*.py'),REPO/'tools/benchmark.py',REPO/'tools/sanity.py']
    cap=dict(active=active,topology=topo,fields=TOPO,betterbench=sp.check_output([str(bm.BB),'--version'],text=True,timeout=20).strip(),files={str(f):stat(f) for f in sorted(files)},hashes={str(p):sha(p) for p in frozen},preset_hash=sha(PRESET),windows=sys.getwindowsversion().build)
    assert cap['betterbench']=='BetterBench 0.6.1'
    bm.save(RESULTS/'capture.json',cap); return cap


def verify(cap,hashes=False):
    if sha(PRESET)!=cap['preset_hash']: raise RuntimeError('Original preset changed')
    if smi(TOPO)!=cap['topology']: raise RuntimeError('GPU topology or driver changed')
    for p,s in cap['files'].items():
        if stat(p)!=s: raise RuntimeError('Frozen model asset changed: '+p)
    if hashes:
        for p,h in cap['hashes'].items():
            if sha(p)!=h: raise RuntimeError('Frozen code/config changed: '+p)


def means(s,*ids):
    return {f:statistics.mean(s['runs'][k]['metrics'][f] for k in ids) for f in ('decode','prefill')}


def ratios(m,r): return tuple(m[f]/r[f] for f in ('decode','prefill'))
def score(r): return .6*r[0]+.4*r[1]
def reviewed(s,k): return s['runs'].get(k,{}).get('reviewed',False)


def eligible(s,arms):
    base=means(s,'default')
    def r(k): return ratios(means(s,k),base)
    return sorted((k for k in arms if k!='default' and min(r(k))>=.95 and score(r(k))>=1.03 and not s['runs'][k].get('ineffective')), key=lambda k:score(r(k)),reverse=True)


def definitions(s):
    arms=copy.deepcopy(CHECKS)
    if not all(reviewed(s,k) for k in arms): return arms
    win=eligible(s,arms)
    for i,a in enumerate(win):
        x=arms[a]
        for b in win[i+1:]:
            y=arms[b]
            if (x.keys()&y.keys())-{'args'} or x.get('args',{}).keys()&y.get('args',{}).keys(): continue
            arms['combined']={**x,**y,'args':{**x.get('args',{}),**y.get('args',{})}}
            break
        if 'combined' in arms: break
    if 'combined' in arms and not reviewed(s,'combined'): return arms
    win=eligible(s,arms)
    arms['ref-a']={'quality':True}
    if win:
        s['challenger']=win[0]; a=arms[win[0]]
        arms.update({'candidate-a':a,'candidate-b':{**a,'quality':True}})
    arms['ref-b']={}; return arms


def choose(s):
    ref=means(s,'ref-a','ref-b'); d={'selection':'ref-a','reference':ref}
    if 'candidate-b' in s['runs']:
        cand=means(s,'candidate-a','candidate-b'); r=ratios(cand,ref)
        blocks=[score(ratios(means(s,f'candidate-{b}'),means(s,f'ref-{b}'))) for b in ('a','b')]
        d.update(candidate=cand,ratios=r,block_scores=blocks)
        if min(r)>=.95 and score(r)>=1.03 and min(blocks)>1 and not any(s['runs'][f'candidate-{b}'].get('ineffective') for b in ('a','b')): d['selection']='candidate-b'
    return d


class QualityProcess:
    def __getattr__(self,k): return getattr(sp,k)
    def run(self,cmd,*a,**kw):
        if len(cmd)>1 and Path(cmd[1])==REPO/'tools/sanity.py':
            cmd=[cmd[0],str(ROOT/'scripts/sanity.py'),*cmd[2:]]; kw['timeout']=10800
        return sp.run(cmd,*a,**kw)


def effective(label,arm,r):
    log=(RESULTS/f'{label}.engine.log').read_text(encoding='utf-8',errors='replace')
    starts=[x for x in log.splitlines() if 'engine started:' in x]; h=bm.load(RESULTS/f'{label}.health.json')
    if len(starts)!=1 or str(ENGINE)+' --serve ' not in starts[0] or h.get('max_context')!=262144 or not h.get('images') or 'draft layer loaded' not in log or re.search(r'non-finite logits|fatal GPU error|illegal memory access|out of memory',log,re.I): raise RuntimeError(label+': engine, capabilities or startup error require review')
    split=re.search(r'strata serve: layer split: layers 0-(\d+) \(CUDA0\), (\d+)-39 \(CUDA1\)',log)
    expected={**arm.get('args',{}),'--max-context':'262144','--kv':'int8','--spec':str(arm.get('mtp',3)),'--layer-split':arm.get('split','auto')}
    if not split or int(split[1])+1!=int(split[2]) or ('split' in arm and split[2]!=arm['split']): raise RuntimeError(label+': dual split verification failed')
    if not all(re.search(re.escape(f'{k} {v}')+r'(?:\s|$)',starts[0]) for k,v in expected.items()): raise RuntimeError(label+': requested arguments not in resolved engine command')
    if label=='default' and split[2]!='21': raise RuntimeError('Baseline auto placement differs from native startup (21/19)')
    if arm.get('args',{}).get('--pipeline-windows') and not re.search(r'pipeline.windows.*(?:enabled|active|depth|\bon\b)|speculative pipeline',log,re.I):
        r['ineffective']='Pipeline activity not proven in engine diagnostics'
    r['split']=int(split[2]); r['engine_command']=starts[0]


def one(s,label,arm,cap):
    if list(RESULTS.glob(label+'.*')) or (PRIVATE/f'{label}.json').exists(): raise RuntimeError('Ambiguous existing artifacts for '+label)
    verify(cap); idle()
    for _ in range(90):
        temps=[int(x) for x in smi('temperature.gpu').splitlines()[:2]]
        if max(temps)<=60: break
        if STOP.exists(): return
        time.sleep(10)
    else: raise RuntimeError('P100s did not cool')
    idle()
    if STOP.exists(): return
    cfg=bm.load(PRIVATE/'baseline.json'); cfg.update(layer_split=arm.get('split','auto'),qwen4_mtp_spec=arm.get('mtp',3))
    s['current']=label; checkpoint(s); bm.save(RESULTS/f'{label}.definition.json',dict(arm,initial_c=temps))
    print('Starting',label,arm,flush=True)
    real=bm.load; bm.load=lambda p: cfg if p==PRIVATE/'baseline.json' else real(p); bm.subprocess=QualityProcess()
    flatten=[k for flag,v in arm.get('args',{}).items() for k in (flag,v)]
    try:
        with (RESULTS/f'{label}.hardware.csv').open('x') as out:
            tel=sp.Popen(['nvidia-smi','--query-gpu='+TELEM,'--format=csv','--loop=2'],stdout=out,stderr=sp.STDOUT)
            try: bm.run_one(dict(id=label,args=flatten,env={},sanity=arm.get('quality',False)),s)
            finally:
                if tel.poll() is None: tel.terminate()
                tel.wait(timeout=15)
    finally: bm.load=real; bm.subprocess=sp
    r=s['runs'][label]
    if r['phase']!='complete' or not r.get('metrics',{}).get('valid') or (arm.get('quality') and r.get('sanity')!={'passed':7,'total':7}): raise RuntimeError(label+': '+r.get('error',r['phase']))
    effective(label,arm,r)
    raw=bm.load(RESULTS/f'{label}.json')
    r['prefill_tokens']=[n for row in raw.get('prefill',[]) for n in row.get('prompt_tokens',[]) if n]
    r['max_prefill_cached']=max((n for row in raw.get('prefill',[]) for n in row.get('cached_tokens',[]) if n is not None),default=None)
    if (r['max_prefill_cached'] or 0)>256: raise RuntimeError(label+': cached prompt prefill contamination')
    q=bm.load(RESULTS/f'{label}.sanity.json') if arm.get('quality') else None
    qstart=q['checks'][0]['started'] if q else None
    def thermal(x):return any(x[f'clocks_event_reasons.{k}_thermal_slowdown']=='Active' for k in ('sw','hw'))
    with (RESULTS/f'{label}.hardware.csv').open() as f: rows=list(csv.DictReader(f,skipinitialspace=True))
    r['hardware']={}
    for gpu in ('0','1'):
        a=[x for x in rows if x['index']==gpu]; t=[x for x in a if not qstart or x['timestamp'].replace('/','-')<qstart]
        info={'peak_c':max(int(x['temperature.gpu']) for x in a),'min_free_mib':min(int(x['memory.free [MiB]'].split()[0]) for x in a),'max_util':max(int(x['utilization.gpu [%]'].split()[0]) for x in t),'timed_thermal_flags':sum(thermal(x) for x in t),'all_thermal_flags':sum(thermal(x) for x in a)}
        r['hardware'][gpu]=info
        if info['max_util']<15 or info['timed_thermal_flags'] or info['peak_c']>=85 or info['min_free_mib']<128: raise RuntimeError(label+': GPU placement, thermal or memory guard failed')
    if q: r['long_prompt_tokens']=q['checks'][-1].get('response',{}).get('usage',{}).get('prompt_tokens')
    idle(); r['reviewed']=True; s['current']=None; checkpoint(s); print(label,r['metrics'],flush=True)


def report(s):
    m=bm.load(MANIFEST); m.update(status=s['phase'],completed_phase=s['phase'] if s['phase']=='complete' else None,completed_benchmarks=sum(r['phase']=='complete' for r in s['runs'].values()),rejected_configurations=sum(r['phase'] in ('failed','invalid','sanity-failed') for r in s['runs'].values()),recommended_profile='recommended.json' if s['phase']=='complete' else None); bm.save(MANIFEST,m)
    lines=['# Dual P100 Qwen4 UD-Q6_K_XL tuning','',f"Status: **{s['phase']}**. Native Q6: **{s.get('deployment','unchanged')}**.",'','Qwen4 GGUF, 256K, int8 KV, full routing, high default effort, CPU vision, Q8_0 PLE, Windows CUDA 12 engine 0.1.77 / Control 0.1.78. Both P100s at PCIe 3 x8. [Research and selection criteria](PLAN.md).','','| Run | Decode tok/s | 16K-target prefill tok/s | Split layer | Smokes | Min free MiB GPU0/1 | Status |','|---|---:|---:|---:|---|---|---|']
    def fmt(x): return f'{x:.2f}' if x is not None else '—'
    for k,r in s['runs'].items():
        b=r.get('metrics',{}); q=r.get('sanity'); hw=r.get('hardware',{}); mem='/'.join(str(v['min_free_mib']) for v in hw.values())
        lines.append(f"| {k} | {fmt(b.get('decode'))} | {fmt(b.get('prefill'))} | {r.get('split','—')} | {str(q['passed'])+'/'+str(q['total']) if q else '—'} | {mem or '—'} | {r.get('ineffective',r['phase'])} |")
    if 'decision' in s:
        d=s['decision']; ref=d['reference']; chosen=d['selection']; lines+=['',f"Selected **{chosen}**. Confirmation reference mean of run medians: **{ref['decode']:.2f} decode / {ref['prefill']:.2f} prefill tok/s**."]
        if 'candidate' in d:
            c=d['candidate']; p=[100*(r-1) for r in d['ratios']]; lines.append(f"Challenger `{s['challenger']}`: **{c['decode']:.2f} / {c['prefill']:.2f} tok/s** ({p[0]:+.1f}% / {p[1]:+.1f}%).")
        quality={k:v['long_prompt_tokens'] for k,v in s['runs'].items() if v.get('long_prompt_tokens')}; lines.append(f'Longest recall actual API tokens: `{quality}`.')
        if s.get('profile'): lines+=['',f'Manual profile: `{PROFILE}`. Stop the already-running server on 8080 before using it. In PowerShell:', '', '```powershell', '$env:STRATA_NO_PRESET="1"',f'strata serve --profile {PROFILE} --host 127.0.0.1 --port 8080','```', '', 'No Startup or default changes.']
    if s.get('error'): lines+=['',f"Paused for review: {s['error']}"]
    if s.get('publication_error'): lines+=['',f"Publication needs review: {s['publication_error']}"]
    tokens=[n for v in s['runs'].values() for n in v.get('prefill_tokens',[])]; cache=[v['max_prefill_cached'] for v in s['runs'].values() if v.get('max_prefill_cached') is not None]
    if tokens: lines+=['',f'Actual prefill tokens: {min(tokens):,}–{max(tokens):,}. Maximum reported reuse: {max(cache) if cache else "not reported"}.']
    lines+=['','Quick screens are descriptive, not significance claims. Structured output/tool/needle smokes are not comprehensive quality equivalence. Generated code is not executed.']
    (ROOT/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')


def profile(s):
    cfg=bm.load(PRIVATE/f"{s['decision']['selection']}.json"); cfg['log']=str(bm.LOCAL/f'runtime/{PROFILE}.engine.log')
    src=bm.LOCAL/f'tuning/{PROFILE}.json'; registry=ROAM/f'profiles/{PROFILE}.json'
    if src.exists() or registry.exists(): raise RuntimeError('Manual profile already exists; refusing overwrite')
    bm.save(PRIVATE/'recommended.json',cfg)
    with src.open('x',encoding='utf-8') as f: json.dump(cfg,f,indent=2)
    ps(f'strata profile create {PROFILE} --from-config "{src}"; exit $LASTEXITCODE',90)
    ps(f'strata profile validate {PROFILE}; exit $LASTEXITCODE',90)
    ps(f'$env:STRATA_NO_PRESET="1"; strata serve --profile {PROFILE} --host 127.0.0.1 --port 8080 --plan; exit $LASTEXITCODE',90)
    s['profile']=PROFILE


def publish():
    env=dict(os.environ,GIT_TERMINAL_PROMPT='0')
    def git(*x):return sp.check_output(['git',*x],text=True,cwd=REPO,timeout=45).strip()
    def cmd(*x):sp.run(x,cwd=REPO,check=True,env=env,timeout=240)
    if git('branch','--show-current')!='main' or git('diff','--cached','--name-only'): raise RuntimeError('Expected main and clean index')
    cmd(sys.executable,'tools/publish_configs.py','--campaign',ROOT.name); cmd(sys.executable,'tools/validate_repository.py')
    cmd('git','add','--',str(ROOT.relative_to(REPO)))
    if any('/private/' in k or not k.startswith('campaigns/'+ROOT.name+'/') for k in git('diff','--cached','--name-only').splitlines()): raise RuntimeError('Unexpected staged paths')
    cmd('git','commit','-m','Tune Qwen4 UD-Q6_K_XL on dual P100s'); cmd('git','push','origin','HEAD:main')


def main():
    p=argparse.ArgumentParser(); p.add_argument('--run',action='store_true'); a=p.parse_args()
    if not a.run: print(STATE.read_text()); return
    bm.configure(ROOT,CONTROL); bm.checkpoint=checkpoint
    with (ROOT/'state/runner.lock').open('a+b') as lock:
        lock.seek(0); msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        s=bm.load(STATE)
        if s['phase']=='complete' or STOP.exists(): return
        if s.get('current') or s['phase']=='error' or any(not r.get('reviewed') for r in s['runs'].values()): raise RuntimeError('Incomplete attempt: review before continuing')
        restoring=False
        try:
            active=native_owner(); cap=bm.load(RESULTS/'capture.json') if (RESULTS/'capture.json').exists() else prepare(active)
            verify(cap,hashes=True); s.update(phase='running',deployment='entering maintenance',supervisor_pid=os.getpid()); checkpoint(s); report(s)
            restoring=True; print(native('stop'),flush=True)
            for i in range(16):
                try: idle(); break
                except RuntimeError:
                    if i==15: raise
                    time.sleep(4)
            s['deployment']='isolated tests; original temporarily stopped'; checkpoint(s); report(s)
            while not STOP.exists():
                arms=definitions(s); label=next((k for k in arms if k not in s['runs']),None)
                if label is None:
                    s['decision']=choose(s); checkpoint(s); profile(s); s['phase']='complete'; break
                one(s,label,arms[label],cap); report(s)
            if s['phase']!='complete': s['phase']='paused'
        except Exception as e:
            s.update(phase='error',error=str(e)); raise
        finally:
            try:
                if restoring:
                    try: native_owner()
                    except RuntimeError:
                        idle(); native('start'); native_owner()
                    s['deployment']='original preset restored; Startup unchanged'
            except Exception as e:
                s.update(phase='error',deployment='restoration requires review',error=str(e)); raise
            finally: checkpoint(s); report(s)
        if s['phase']=='complete':
            try: publish()
            except Exception as e:
                s['publication_error']=str(e); checkpoint(s); report(s); raise


if __name__=='__main__': main()
