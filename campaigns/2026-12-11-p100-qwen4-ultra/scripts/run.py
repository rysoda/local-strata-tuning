"""Wait for the user's Ultra setup, then run one isolated benchmark at a time."""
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

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(REPO/'tools'))
import benchmark as bm

CONTROL = bm.LOCAL/'components/control/0.1.78'
ENGINE = bm.LOCAL/'components/shapes/q4_lite/engine/0.1.77-windows-x86_64-cuda-cuda12/strata-q4-lite.exe'
DATA = Path('C:/Strata-data/models/qwen4-35b-a3b')
TAG = 'qwen4-35b-a3b-ultra'
INSTALLED = bm.LOCAL/f'install/strata-{TAG}.json'
SOURCE_PRESET = Path(os.environ['APPDATA'])/'Strata/launch-presets/q4-ultra-256k-default.json'
RESULTS = ROOT/'results'
PRIVATE = ROOT/'configs/private'
STATE = ROOT/'state/queue-state.json'
STOP = ROOT/'state/STOP'
FIELDS = 'timestamp,index,name,pcie.link.gen.current,pcie.link.width.current,temperature.gpu,clocks.sm,power.draw,utilization.gpu,memory.free,clocks_event_reasons.sw_thermal_slowdown,clocks_event_reasons.hw_thermal_slowdown'
TOPO = 'index,uuid,name,memory.total,driver_model.current,driver_version,pci.bus_id,pcie.link.gen.current,pcie.link.width.current'
BASE = 'default'


def ps(text, timeout=30):
    p = sp.run(['powershell.exe','-NoProfile','-Command','[Console]::OutputEncoding=[Text.Encoding]::UTF8; $env:PYTHONIOENCODING="utf-8"; '+text], capture_output=True, encoding='utf-8', errors='replace', timeout=timeout)
    if p.returncode:
        raise RuntimeError(f'PowerShell returned {p.returncode}: {p.stderr.strip()}')
    return p.stdout.strip()


def smi(fields):
    return sp.check_output(['nvidia-smi','--query-gpu='+fields,'--format=csv,noheader,nounits'], text=True, timeout=15).strip()


def sysstate():
    return json.loads(ps(r'''$ids=@(Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique); $procs=@(Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -in $ids -or $_.Name -match '^strata.*\.exe$|^betterbench' -or ($_.Name -match '^python.*\.exe$' -and $_.CommandLine -match 'serve[\\/](server\.py|server)|serve\.server|strata_control\.runtime|setup\.py|[\\/]campaigns[\\/].+[\\/]scripts[\\/](run|quick|continue|worker)\.py') } | Select-Object ProcessId,ParentProcessId,Name,CommandLine,ExecutablePath); @{ports=$ids;procs=$procs} | ConvertTo-Json -Depth 4 -Compress'''))


def busy(inv):
    return inv['ports'] or any(p['ProcessId'] != os.getpid() and not p['Name'].lower()=='strata.exe' for p in inv['procs']) or any(p['Name'].lower()=='strata.exe' and (p['ExecutablePath'] or '').lower().endswith('\\strata.exe') and 'components' in (p['ExecutablePath'] or '').lower() for p in inv['procs'])


def idle():
    if busy(sysstate()):
        raise RuntimeError('Port 8080 or a competing setup/inference/benchmark process is active; refusing to start')


def checkpoint(state):
    state['updated'] = time.strftime('%Y-%m-%d %H:%M:%S%z')
    bm.save(STATE,state)


def sha(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def fingerprint(p):
    st = Path(p).stat()
    return [st.st_size, st.st_mtime_ns]


def latest_cfg():
    paths = [INSTALLED, bm.LOCAL/'launch/q4-ultra-256k-default.json']
    if not any(p.is_file() for p in paths):
        paths += [p for p in (bm.LOCAL/'launch').glob('*.json') if not p.name.endswith(('.choices.json','.tune.json')) and p.stat().st_mtime > time.time()-14400]
    for p in paths:
        if p.is_file():
            c = bm.load(p)
            if c.get('model_name','').lower()==TAG and c.get('arch')=='qwen4exp_q4_lite': return p
    return None


def model_arg(args, key):
    return args[args.index(key)+1] if key in args else None


def opts(args, changes):
    for flag, value in changes.items():
        while flag in args:
            i = args.index(flag)
            del args[i:i+2]
        if value is not None: args.extend([flag,str(value)])


def wait_for_model(state):
    deadline = time.monotonic()+4*3600
    state.update(phase='waiting',supervisor_pid=os.getpid()); checkpoint(state)
    while time.monotonic()<deadline and not STOP.exists():
        inv = sysstate()
        p = latest_cfg()
        seen = {f.name:f.stat().st_size for f in DATA.glob('*.part') if f.exists()}
        preparing = any('setup.py' in (x['CommandLine'] or '').lower() for x in inv['procs'])
        native = ps('strata launch --status; exit $LASTEXITCODE')
        print(time.strftime('%H:%M:%S'), 'native:', native, 'config:', bool(p), 'setup:', preparing, 'partial bytes:', seen,flush=True)
        state['availability'] = dict(config=bool(p), setup=preparing, partial_bytes=seen, listening=bool(inv['ports'])); checkpoint(state)
        if p and not preparing and not seen:
            cfg = bm.load(p)
            assets = [model_arg(cfg['args'],k) for k in ('--model','--ple-gguf')]
            tok = Path(cfg.get('tokenizer',''))
            if ENGINE.is_file() and all(v and Path(v).is_file() for v in assets) and all((tok/n).is_file() for n in ('tokenizer.json','vocab.json','merges.txt','token_type.json')):
                # Give the launch that owns setup time to stage its own server. Stop only an explicitly identified Q4 native launch.
                if not inv['ports']:
                    time.sleep(20)
                    inv = sysstate()
                if inv['ports']:
                    p = stop_native(state, inv, p)
                idle()
                return p
        time.sleep(30)
    if STOP.exists(): return None
    raise RuntimeError('Four-hour readiness deadline: Ultra config/weights/tokenizer incomplete')


def stop_native(state, inv, fallback):
    if len(inv['ports']) != 1: raise RuntimeError('Multiple listener owners on port 8080')
    pid = inv['ports'][0]
    p = next((x for x in inv['procs'] if x['ProcessId']==pid), {})
    cmd = p.get('CommandLine') or ''
    matches = [f for f in (bm.LOCAL/'launch').glob('*.json') if str(f).lower() in cmd.lower() and f.is_file()]
    if len(matches)!=1 or bm.load(matches[0]).get('model_name','').lower()!=TAG:
        raise RuntimeError('Port 8080 is not a verified native Ultra launch; not stopping it')
    native_path = matches[0]
    owners = [x for x in inv['procs'] if x['ParentProcessId']==pid and (x['ExecutablePath'] or '').lower()==str(ENGINE).lower()]
    if len(owners)!=1: raise RuntimeError('The Ultra native launch is not ready or uses a different engine; no automatic stop')
    for line in ps('strata launch --status; exit $LASTEXITCODE').splitlines():
        if line.strip().lower().startswith(native_path.stem.lower()+': ready'):
            break
    else: raise RuntimeError('Native status does not identify this Ultra instance as ready')
    original_log = Path(bm.load(native_path)['log'])
    if original_log.is_file() and not (RESULTS/'native-start.engine.log').exists():
        (RESULTS/'native-start.engine.log').write_bytes(original_log.read_bytes())
    state['interrupted_native'] = native_path.stem; checkpoint(state)
    print(ps(f'strata launch --stop --preset "{native_path.stem}"; exit $LASTEXITCODE'),flush=True)
    for _ in range(12):
        if not busy(sysstate()): return native_path if native_path.exists() else fallback
        time.sleep(5)
    raise RuntimeError('Identified native Ultra did not shut down cleanly')


def prepare(source, state):
    source_cfg = bm.load(source)
    assert source_cfg['arch']=='qwen4exp_q4_lite' and source_cfg['model_name'].lower()==TAG
    cfg = copy.deepcopy(source_cfg)
    args = cfg['args']
    assert (model_arg(args,'--max-ctx') or model_arg(args,'--max-context')) == '262144', args
    assert model_arg(args,'--kv') in ('int8','k8v8',None), args
    assert not any('loop' in a or 'projection' in a or 'skip' in a or a=='--vision' for a in args), args
    assert not cfg.get('qwen4_loop') and cfg.get('effort','high')=='high'
    (PRIVATE/'original-installed.json').write_bytes(source.read_bytes())
    (PRIVATE/'original-preset.json').write_bytes(SOURCE_PRESET.read_bytes())
    cfg.pop('user_args',None)
    cfg.update(exe=str(ENGINE), cwd=str(CONTROL), host='127.0.0.1', port=8080, parallel=1, api_key='sk-strata-'+secrets.token_hex(24), open_browser=False, draft_costs=False)
    cfg.setdefault('env',{}).update(CUDA_DEVICE_ORDER='PCI_BUS_ID',STRATA_NO_AUTO_CONVERSATION_CACHE='1')
    # The standalone server uses a scalar --device; role arrays do not reach the engine. With no explicit device preserve CUDA default (0).
    cfg.pop('gpu_roles',None); cfg.pop('layer_split',None)
    cfg['gpu'] = int(model_arg(args,'--device') or model_arg(args,'--gpu') or '0')
    if cfg['gpu'] not in (0,1): raise RuntimeError('As-found device was not a P100')
    opts(args,{'--kv':'int8','--parallel':'1'})
    files = [Path(model_arg(args,k)) for k in ('--model','--ple-gguf')]
    sidecar = Path(cfg.get('qwen4_mtp') or DATA/'Qwen4-35B-A3B-MTP.strata')
    if sidecar.is_file(): files.append(sidecar)
    state['sidecar'] = str(sidecar) if sidecar.is_file() else None
    state['base_device'] = cfg['gpu']
    state['base_reserve'] = model_arg(args,'--vram-reserve')
    bm.save(PRIVATE/'baseline.json',cfg)
    probes = {}
    for flag in ('--features','--help'):
        x = sp.run([str(ENGINE),flag],capture_output=True,text=True,timeout=30)
        probes[flag] = dict(exit=x.returncode,text=x.stdout+x.stderr)
    topo = smi(TOPO)
    cards = topo.splitlines()
    assert all(f'Tesla P100' in cards[i] and cards[i].endswith(', 3, 8') and ', TCC,' in cards[i] for i in (0,1)),topo
    host = json.loads(ps('Get-CimInstance Win32_ComputerSystem | Select-Object TotalPhysicalMemory,@{n="CPU";e={(Get-CimInstance Win32_Processor).Name}} | ConvertTo-Json -Compress'))
    frozen = [ENGINE, CONTROL/'python/python.exe', CONTROL/'serve/server.py', CONTROL/'serve/qwen4_kind.py', CONTROL/'strata_control/qwen4_family.py', bm.BB, bm.WORKLOAD, PRIVATE/'baseline.json', *Path(cfg['tokenizer']).glob('*')]
    capture = dict(source=str(source), files={str(f):fingerprint(f) for f in files}, static={str(f):sha(f) for f in frozen if f.is_file()}, topology=topo, fields=TOPO, host=host, windows=sys.getwindowsversion().build, betterbench=sp.check_output([str(bm.BB),'--version'],text=True,timeout=20).strip(), probes=probes)
    bm.save(RESULTS/'capture.json',capture)
    state['phase']='running'; checkpoint(state)


def assert_frozen(cap, hashes=False):
    for p, fp in cap['files'].items():
        if fingerprint(p)!=fp: raise RuntimeError('Model bytes/mtime changed: '+p)
    if hashes:
        for p, digest in cap['static'].items():
            if sha(p)!=digest: raise RuntimeError('Frozen input changed: '+p)
    if smi(TOPO)!=cap['topology']: raise RuntimeError('GPU topology or driver changed')


def decide_arms(state):
    arms = {BASE:{}}
    if BASE not in state['runs'] or not state['runs'][BASE].get('reviewed'): return arms
    defaults = state['runs'][BASE]['effective']
    # Native progress advances by 512 tokens. Test two larger chunks to amortize offload, and MTP early for decode.
    chunk = defaults.get('chunk')
    if chunk != 1024: arms['chunk-1024']={'args':{'--chunk':1024}}
    if state.get('sidecar'):
        arms['mtp-off' if defaults.get('mtp') else 'mtp-2']={'mtp':0 if defaults.get('mtp') else 2}
    if chunk != 2048: arms['chunk-2048']={'args':{'--chunk':2048}}
    if state.get('sidecar') and not state['runs'].get('mtp-2',{}).get('ineffective'):
        arms['mtp-3']={'mtp':3}
    arms['other-p100'] = {'gpu':1-state['base_device']}
    reserve = defaults.get('reserve') or 640
    v = 512 if reserve > 512 else 896
    arms[f'reserve-{v}']={'args':{'--vram-reserve':v}}
    if not all(state['runs'].get(k,{}).get('reviewed') for k in arms): return arms
    screens = eligible(state, arms)
    if len(screens)>=2:
        a,b = screens[:2]
        aopts,bopts = arms[a],arms[b]
        if not (aopts.keys() & bopts.keys() - {'args'}) and not (aopts.get('args',{}).keys() & bopts.get('args',{}).keys()):
            arms['combined'] = {**aopts,**bopts,'args':{**aopts.get('args',{}),**bopts.get('args',{})}}
            if not state['runs'].get('combined',{}).get('reviewed'): return arms
            screens = eligible(state,arms)
    if screens:
        chosen = screens[0]
        arms.update({'ref-a':{'quality':True},'candidate-a':arms[chosen], 'candidate-b':{**arms[chosen],'quality':True}, 'ref-b':{}})
        state['challenger'] = chosen
    else:
        arms.update({'ref-a':{'quality':True},'ref-b':{}})
    return arms


def ratios(m, ref): return tuple(m[k]/ref[k] for k in ('decode','prefill'))

def score(pair): return .6*pair[0]+.4*pair[1]


def eligible(state, arms):
    base=state['runs'][BASE]['metrics']
    def r(k): return ratios(state['runs'][k]['metrics'],base)
    return sorted((k for k in arms if k!=BASE and not state['runs'][k].get('ineffective') and min(r(k))>=.95 and score(r(k))>=1.03),key=lambda k:score(r(k)),reverse=True)


def choose(state):
    def mean(*ks):
        return {f:statistics.mean(state['runs'][k]['metrics'][f] for k in ks) for f in ('decode','prefill')}
    ref=mean('ref-a','ref-b')
    if 'candidate-b' not in state['runs']: return dict(selected='ref-a',reference=ref)
    cand=mean('candidate-a','candidate-b')
    r=ratios(cand,ref)
    blocks=[score(ratios(mean(f'candidate-{s}'),mean(f'ref-{s}'))) for s in ('a','b')]
    good = min(r)>=.95 and score(r)>=1.03 and min(blocks)>1 and not any(state['runs'][f'candidate-{s}'].get('ineffective') for s in ('a','b'))
    return dict(selected='candidate-b' if good else 'ref-a',reference=ref,candidate=cand,ratios=r,block_scores=blocks)


def cooldown():
    for _ in range(90):
        temps=[int(x) for x in smi('temperature.gpu').splitlines()[:2]]
        if max(temps)<=60: return temps
        time.sleep(10)
    raise RuntimeError('P100s did not cool below 61°C within 15 min')


def log_info(label):
    engine = (RESULTS/f'{label}.engine.log').read_text(encoding='utf-8',errors='replace')
    server = (RESULTS/f'{label}.server.log').read_text(encoding='utf-8',errors='replace')
    return engine+'\n'+server


def inspect_run(label, run, cfg, definition):
    if run['phase']!='complete' or not run.get('metrics',{}).get('valid'):
        raise RuntimeError(f'{label}: '+run.get('error',run['phase']))
    if definition.get('quality') and (run.get('sanity')!={'passed':7,'total':7}):
        raise RuntimeError(f'{label}: expected seven passed checks')
    log=log_info(label)
    h=bm.load(RESULTS/f'{label}.health.json')
    if h.get('max_context')!=262144: raise RuntimeError(f'{label}: did not report 262144 context')
    if re.search(r'non-finite logits|fatal\s*:|out of memory|engine stopped unexpectedly',log,re.I): raise RuntimeError(f'{label}: startup/runtime errors need review')
    args=dict(definition.get('args',{}))
    if definition.get('mtp'): args['--spec']=definition['mtp']
    for flag,value in args.items():
        if value is not None and not re.search(re.escape(f'{flag} {value}')+r'(?:\s|$)',log):
            raise RuntimeError(f'{label}: no proof of effective {flag} {value}')
    mtp_lines=[x.strip() for x in log.splitlines() if re.search(r'\bmtp\b',x,re.I) and not re.search(r'Qwen4-35B-A3B-MTP.strata.*--|"args"',x,re.I)]
    # Capture the observed engine startup lines separately, including any MTP fallback notice.
    run['effective']={'mtp': any(re.search(r'\bmtp\b.*(?:loaded|accept|enabled|ready|depth|drafted)|(?:loaded|accept|enabled|ready).*\bmtp\b',x,re.I) and not re.search('off|disabled|not |unavailable',x,re.I) for x in mtp_lines),
                      'chunk': int(model_arg(cfg['args'],'--chunk')) if '--chunk' in cfg['args'] else None,
                      'reserve': int(model_arg(cfg['args'],'--vram-reserve')) if '--vram-reserve' in cfg['args'] else None}
    run['mtp_log']=list(dict.fromkeys(mtp_lines))[:20]
    if definition.get('mtp') and not run['effective']['mtp']:
        run['ineffective']='MTP not proven active in engine logs; excluded from selection'
    with (RESULTS/f'{label}.hardware.csv').open() as f:
        records=list(csv.DictReader(f,skipinitialspace=True))
    quality=bm.load(RESULTS/f'{label}.sanity.json') if definition.get('quality') else None
    qstart=quality['checks'][0]['started'] if quality else None
    def thermal(r): return any(r[f'clocks_event_reasons.{s}_thermal_slowdown']=='Active' for s in ('hw','sw'))
    usage={}
    for card in ('0','1','2'):
        rs=[x for x in records if x['index']==card]
        timed=[x for x in rs if not qstart or x['timestamp'].replace('/','-')<qstart]
        if not rs or not timed: raise RuntimeError('Incomplete telemetry')
        usage[card]=dict(peak_c=max(int(x['temperature.gpu']) for x in rs), min_free_mib=min(int(x['memory.free [MiB]'].split()[0]) for x in rs), max_util=max(int(x['utilization.gpu [%]'].split()[0]) for x in timed), thermal_timed=sum(thermal(x) for x in timed), thermal_all=sum(thermal(x) for x in rs))
    dev=str(cfg['gpu'])
    if usage[dev]['max_util']<15 or usage[str(1-int(dev))]['min_free_mib']<15000:
        raise RuntimeError(f'{label}: observed GPU placement disagrees with device {dev}')
    if usage[dev]['thermal_timed'] or usage[dev]['peak_c']>=85: raise RuntimeError(f'{label}: thermal conditions need review')
    if definition.get('quality') and usage[dev]['min_free_mib'] < 128:
        raise RuntimeError(f'{label}: less than 128 MiB of sampled GPU headroom under validation')
    run.update(hardware=usage,reviewed=True)


class QualityProcess:
    def __getattr__(self,key): return getattr(sp,key)
    def run(self, cmd, *args, **kwargs):
        if len(cmd)>1 and Path(cmd[1])==REPO/'tools/sanity.py':
            cmd=[cmd[0],str(ROOT/'scripts/sanity.py'),*cmd[2:]]
            kwargs['timeout']=14400
        return sp.run(cmd,*args,**kwargs)


def run_one(state,label,arm,cap):
    if list(RESULTS.glob(label+'.*')) or (PRIVATE/f'{label}.json').exists(): raise RuntimeError('Ambiguous artifacts exist for '+label)
    idle(); assert_frozen(cap)
    temps=cooldown(); idle()
    if STOP.exists(): return
    cfg=bm.load(PRIVATE/'baseline.json'); opts(cfg['args'],arm.get('args',{}))
    if 'gpu' in arm:
        cfg['gpu']=arm['gpu']
        # Control masks CUDA to that physical GPU; it is now CUDA ordinal 0, not ordinal cfg['gpu'].
        opts(cfg['args'],{'--device':None,'--gpu':None})
    if 'mtp' in arm:
        k=arm['mtp']; cfg.update(qwen4_mtp_mode='on' if k else 'off', drafting='mtp' if k else 'off',mtp=bool(k))
        if k:
            cfg['qwen4_mtp']=state['sidecar']
            opts(cfg['args'],{'--mtp':state['sidecar'],'--spec':k})
        else:
            opts(cfg['args'],{'--mtp':None,'--spec':None})
    state['current']=label; checkpoint(state)
    bm.save(RESULTS/f'{label}.definition.json',dict(arm, card=cfg['gpu'], start_c=temps))
    print('Starting',label,arm,temps,flush=True)
    real_load=bm.load; bm.load=lambda p: cfg if p==PRIVATE/'baseline.json' else real_load(p)
    bm.subprocess=QualityProcess()
    try:
        with (RESULTS/f'{label}.hardware.csv').open('x') as out:
            sampler=sp.Popen(['nvidia-smi','--query-gpu='+FIELDS,'--format=csv','--loop=2'],stdout=out,stderr=sp.STDOUT)
            try: bm.run_one(dict(id=label,args=[],env={},sanity=arm.get('quality',False)),state)
            finally:
                if sampler.poll() is None: sampler.terminate()
                sampler.wait(timeout=15)
    finally: bm.load=real_load; bm.subprocess=sp
    inspect_run(label,state['runs'][label],cfg,arm)
    state['current']=None; checkpoint(state)
    print(label,state['runs'][label]['metrics'],state['runs'][label]['effective'],flush=True)


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--run',action='store_true'); cli=ap.parse_args()
    if not cli.run: print(STATE.read_text()); return
    bm.configure(ROOT,CONTROL); bm.checkpoint=checkpoint
    with (ROOT/'state/runner.lock').open('a+b') as lock:
        lock.seek(0); msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        state=bm.load(STATE)
        if state['phase'] in ('complete','stopped'): return
        if state.get('current') or state['phase']=='error' or any(not r.get('reviewed') for r in state['runs'].values()):
            raise RuntimeError('Unreviewed/incomplete attempt; inspect artifacts before resuming')
        if STOP.exists(): return
        from finish import finish, report
        try:
            if not (RESULTS/'capture.json').exists():
                p=wait_for_model(state)
                if p is None: state['phase']='paused'; return
                prepare(p,state)
            cap=bm.load(RESULTS/'capture.json'); assert_frozen(cap,hashes=True)
            state.update(phase='running',supervisor_pid=os.getpid()); checkpoint(state)
            while not STOP.exists():
                arms=decide_arms(state)
                label=next((k for k in arms if k not in state['runs']),None)
                if label is None:
                    idle()
                    state['decision']=choose(state); checkpoint(state)
                    finish(state); break
                run_one(state,label,arms[label],cap)
                report(state)
            if STOP.exists() and state['phase']!='complete': state['phase']='paused'
        except Exception as e:
            state.update(phase='error',error=str(e)); raise
        finally:
            checkpoint(state); report(state)


if __name__=='__main__': main()
