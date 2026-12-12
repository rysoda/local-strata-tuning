"""One-shot QFN two-vs-three-GPU A/B with fixed 500 W board caps."""
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import msvcrt
import os
from pathlib import Path
import re
import secrets
import statistics
import subprocess as sp
import sys
import threading
import time
import urllib.request as ur

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(REPO/'tools'))
import benchmark as bm

STATE = ROOT/'state/queue-state.json'
RESULTS = ROOT/'results'
STOP = ROOT/'state/STOP'
L = bm.LOCAL
CONTROL = L/'components/control/0.1.78'
ENGINE = L/'components/engine/0.1.72-windows-x86_64-cuda-cuda12/strata.exe'
FROM = L/'launch/dual-p100-tuned-256k.json'
MODEL = 'qwen3.8-flash-next-iq3_s'
POWER_PREFLIGHT = ROOT.parent/'2026-12-12-dual-p100-1080ti-qwen4-500w/results/power-cap-preflight.json'
QFN_REFERENCE = ROOT.parent/'2026-12-12-dual-p100-1080ti-qfn-600w/results/capture.json'
PORT = 8080
CAPS = (180,180,140)
ORIGINAL = (250,250,330)
URL = f'http://127.0.0.1:{PORT}'
BRAKE = 'clocks_event_reasons.hw_power_brake_slowdown'
LIMIT = 'clocks_event_reasons.sw_power_cap'
FIELDS = 'index,uuid,power.limit,power.draw,temperature.gpu,memory.used,memory.free,utilization.gpu,clocks.sm,'+BRAKE+','+LIMIT


def ps(body, timeout=30):
    p = sp.run(['powershell.exe','-NoProfile','-Command',body], capture_output=True, text=True, timeout=timeout)
    if p.returncode: raise RuntimeError(f'PowerShell returned {p.returncode}: {p.stderr.strip()}')
    return p.stdout.strip()


def inventory():
    return json.loads(ps(r'''$ports=@(Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue); $ids=@($ports | Select-Object -ExpandProperty OwningProcess -Unique); $procs=@(Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -in $ids -or $_.Name -match '^betterbench|^strata.*\.exe$' -or ($_.Name -match '^python.*\.exe$' -and $_.CommandLine -match 'serve\.server|serve[\\/]server\.py|strata_control\.runtime|setup\.py|campaigns.*scripts[\\/](run|probe|quick|worker|continue|screen)\.py') } | Select-Object ProcessId,ParentProcessId,Name,ExecutablePath,CommandLine); @{ids=$ids; procs=$procs; binds=@($ports.LocalAddress)} | ConvertTo-Json -Depth 4 -Compress'''))


def competing(inv, allowed):
    return [p for p in inv['procs'] if p['ProcessId'] not in {os.getpid(),*allowed} and not (p['Name'].lower()=='strata.exe' and 'components' not in (p['ExecutablePath'] or '').lower())]


def idle():
    inv=inventory()
    if inv['ids'] or competing(inv,set()): raise RuntimeError('Port or competing process active')


def wait_idle():
    until=time.monotonic()+35
    while True:
        try: return idle()
        except RuntimeError:
            if time.monotonic()>=until: raise
            time.sleep(1)


def gpu():
    p=sp.run(['nvidia-smi','--query-gpu='+FIELDS,'--format=csv,noheader,nounits'],capture_output=True,check=True,text=True,timeout=10)
    return [dict(zip(FIELDS.split(','),r,strict=True)) for r in csv.reader(p.stdout.splitlines(),skipinitialspace=True)]


def limits(rows):
    return tuple(float(x['power.limit']) for x in rows)


def cap(uuid, watts, evidence):
    p=sp.run(['nvidia-smi','-i',uuid,'-pl',str(watts)],capture_output=True,text=True,timeout=15)
    row=dict(uuid=uuid,watts=watts,returncode=p.returncode,stdout=p.stdout,stderr=p.stderr)
    evidence.append(row)
    try: row['after']=gpu()
    finally: bm.save(RESULTS/'cap-transactions.json',evidence)
    if p.returncode: raise RuntimeError(f'Power setter failed for {uuid}: {p.stdout.strip()} {p.stderr.strip()}')
    return row['after']


def end(p):
    if p and p.poll() is None:
        # Only the live process started by this runner and its children.
        sp.run(['taskkill','/PID',str(p.pid),'/T','/F'],capture_output=True,timeout=20,check=True)
        p.wait(timeout=20)


def model_capture(c):
    files={ENGINE,FROM,CONTROL/'python/python.exe',CONTROL/'serve/server.py',Path(c['vision']['exe']),Path(c['vision']['mmproj'])}
    for flag in ('--native','--ple-gguf','--expert-profile'):
        files.add(Path(c['args'][c['args'].index(flag)+1]))
    projection=c['args'][c['args'].index('--control-vector-scaled')+1].rsplit(':',1)[0]
    files.add(Path(projection))
    for flag in ('--mtp','--pack'):
        directory=Path(c['args'][c['args'].index(flag)+1])
        files.update(p for p in directory.rglob('*') if p.is_file())
    return {str(p):[p.stat().st_size,p.stat().st_mtime_ns] for p in sorted(files)}


def checkpoint(st):
    st['updated']=time.strftime('%Y-%m-%d %H:%M:%S%z'); bm.save(STATE,st)


def pair(api, mode, variant):
    gate=threading.Barrier(2); zero=time.monotonic(); epoch=time.time()
    short=[f'Trial {variant} A. Explain ten common design tradeoffs in an in-memory cache to a junior engineer. Use a numbered list and concrete examples.','Trial '+variant+' B. Explain ten common design tradeoffs in a job queue to a junior engineer. Use a numbered list and concrete examples.']
    if mode=='mixed':
        corpus='\n'.join(f'Record {i}: Station {i*373%977} reported a shift in sensor reading against the monthly reference; the planning team logged this observation for review.' for i in range(330))
        short[1]=f'Trial {variant} B. These are fictional sensor notes.\n{corpus}\nSummarize patterns and suggest ten practical audit steps.'
    first=threading.Event()
    def run(i):
        request=dict(model=MODEL,messages=[dict(role='user',content=short[i])],stream=True,stream_options={'include_usage':True},temperature=0,max_tokens=384)
        gate.wait(10)
        if i and mode=='mixed' and not first.wait(35): raise RuntimeError('No initial decode to trigger mixed arrival')
        start=time.monotonic()-zero; events=[]; usage=None; finish=None
        with api('/v1/chat/completions',request,100) as response:
            for line in response:
                if STOP.exists(): raise RuntimeError('Operator STOP')
                if not line.startswith(b'data: '): continue
                raw=line[6:].strip()
                if raw==b'[DONE]': break
                msg=json.loads(raw); usage=msg.get('usage') or usage
                if msg.get('error'): raise RuntimeError(str(msg['error']))
                for choice in msg.get('choices') or []:
                    finish=choice.get('finish_reason') or finish
                    delta=choice.get('delta') or {}
                    kinds=[k for k in ('reasoning_content','reasoning','content') if delta.get(k)]
                    if kinds:
                        events.append([time.monotonic()-zero,kinds]);
                        if not i: first.set()
        if not usage or not usage.get('completion_tokens') or len(events)<2 or not finish: raise RuntimeError('Incomplete stream or no usage')
        a,b=events[0][0],events[-1][0]
        visible=next((t-start for t,k in events if 'content' in k),None)
        return dict(start_s=start,events=events,usage=usage,finish=finish,ttft_s=a-start,first_visible_s=visible,decode_tok_s=(usage['completion_tokens']-1)/(b-a))
    with ThreadPoolExecutor(2) as pool:
        jobs=[pool.submit(run,i) for i in range(2)]; streams=[j.result() for j in jobs]
    starts=[s['events'][0][0] for s in streams]; ends=[s['events'][-1][0] for s in streams]
    overlap=max(0,min(ends)-max(starts)); useful=sum(s['usage']['completion_tokens'] for s in streams)
    if mode=='short' and not overlap: raise RuntimeError('Short streams did not overlap')
    return dict(mode=mode,variant=variant,streams=streams,epoch_start=epoch+min(s['start_s'] for s in streams),epoch_last_token=epoch+max(ends),decode_overlap_s=overlap,aggregate_tok_s=useful/(max(ends)-min(s['start_s'] for s in streams)))


def one(st, label, order, split, reserve, source):
    caps=CAPS
    idle()
    # Match cold-start bounds and cap readback before every arm.
    for _ in range(90):
        if STOP.exists(): raise RuntimeError('Operator STOP')
        initial=gpu()
        if limits(initial)!=caps: raise RuntimeError('Cap drift')
        if max(float(x['temperature.gpu']) for x in initial[:2])<=60: break
        time.sleep(3)
    else: raise RuntimeError('P100s did not cool')
    cfgpath=ROOT/f'configs/private/{label}.json'; out=RESULTS/f'{label}.json'
    if cfgpath.exists() or out.exists(): raise RuntimeError('Ambiguous evidence')
    cfg=dict(source, api_key='sk-strata-'+secrets.token_hex(24),parallel=2,host='127.0.0.1',port=PORT,log=str(RESULTS/f'{label}.engine.log'),open_browser=False,gpu=order,layer_split=split)
    cfg['gpu_roles']={str(i):('main' if i==order[-1] else 'helper' if i in order else 'off') for i in range(3)}
    cfg['gpu_order']='as_given'
    cfg['env']=dict(source['env'],CUDA_VISIBLE_DEVICES=','.join(map(str,order)))
    cfg['args']=source['args']+['--batch','2']
    cfg['user_args']=list(source['user_args'])
    for key in ('args','user_args'):
        args=cfg[key]
        args[args.index('--vram-reserve-mib')+1]=str(reserve)
        args[args.index('--layer-split')+1]=split
    cfg['args_written']=list(cfg['args'])
    bm.save(cfgpath,cfg)
    def api(path, body=None, timeout=8):
        headers={'Authorization':'Bearer '+cfg['api_key'],'Content-Type':'application/json'}
        return ur.urlopen(ur.Request(URL+path, headers=headers,data=json.dumps(body).encode() if body is not None else None),timeout=timeout)
    p=None; monitor=None; quit=threading.Event(); faults=[]; data=dict(order=order,split=split,first_reserve_mib=reserve,power_caps_w=caps,initial_gpu=initial,rounds=[])
    st['current']=label; st['runs'][label]={'phase':'running'}; checkpoint(st)
    print('Starting',label,order,split,flush=True)
    def telemetry():
        overs=0
        try:
            with (RESULTS/f'{label}.telemetry.jsonl').open('x',encoding='utf-8') as f:
                while not quit.is_set():
                    rows=gpu(); power=sum(float(r['power.draw']) for r in rows)
                    f.write(json.dumps(dict(t=time.time(),gpu=rows,total_board_draw_w=power))+'\n'); f.flush()
                    overs=overs+1 if power>sum(caps) else 0
                    if STOP.exists() or limits(rows)!=caps or overs>=2 or max(float(r['temperature.gpu']) for r in rows)>=80 or any(r[BRAKE]=='Active' for r in rows):
                        raise RuntimeError('Operator STOP, cap drift, sustained board-cap overshoot, 80 C GPU, or hardware power brake')
                    quit.wait(1)
        except Exception as e:
            if not quit.is_set():
                faults.append(str(e)); end(p)
    try:
        with (RESULTS/f'{label}.server.log').open('x') as log:
            p=sp.Popen([str(CONTROL/'python/python.exe'),str(CONTROL/'serve/server.py'),'--engine','strata','--config',str(cfgpath),'--host','127.0.0.1','--port',str(PORT),'--offline'],cwd=CONTROL,env=dict(os.environ,STRATA_NO_PRESET='1',PYTHONIOENCODING='utf-8'),stdout=log,stderr=sp.STDOUT,creationflags=sp.CREATE_NEW_PROCESS_GROUP)
        st['runs'][label]['owned_pid']=p.pid; checkpoint(st)
        monitor=threading.Thread(target=telemetry); monitor.start()
        for _ in range(225):
            if faults or p.poll() is not None: raise RuntimeError('Startup failed: '+str(faults or p.returncode))
            try:
                with api('/health') as r: h=json.load(r)
                if h.get('loaded'): break
            except (OSError,ValueError): pass
            time.sleep(1)
        else: raise RuntimeError('Startup health timeout')
        data['health']=h; data['loaded_gpu']=gpu()
        text=Path(cfg['log']).read_text(encoding='utf-8',errors='replace')
        lines=text.splitlines(); starts=[l for l in lines if 'engine started:' in l]; splits=[l for l in lines if 'strata serve: layer split: layers' in l]; slots=[l for l in lines if '2 slot sessions on CUDA' in l]
        data['startup_evidence']=starts+splits+slots
        bm.save(out,data)
        ranges=re.findall(r'(\d+)-(\d+) \(CUDA(\d+)\)',splits[-1]) if splits else []
        expected=[('0','7','0'),('8','27','1'),('28','47','2')] if len(order)==3 else [('0','23','0'),('24','47','1')]
        device_slots={int(x) for l in slots for x in re.findall(r'2 slot sessions on CUDA(\d+)',l)}
        required=('--spec 4','--kv int8','--prefill auto','--prefill-pipe 1',f'--vram-reserve-mib {reserve}','--vram-reserve-later-mib 896','--kv-resident 32768','--batch 2','--cvec-mode project','--pipeline-windows 2')
        if ranges!=expected or device_slots!=set(range(len(order))) or h.get('model')!=MODEL or h.get('max_context')!=262144 or not h.get('images') or len(starts)!=1 or not all(re.search(re.escape(x)+r'(?:\s|$)',starts[0]) for x in required) or '--batch-mtp' in starts[0]:
            raise RuntimeError('Expected layer ranges, two sessions per GPU, and matching engine settings not verified')
        if len(order)==3 and float(data['loaded_gpu'][2]['memory.free'])<1024: raise RuntimeError('Display GPU free VRAM below 1024 MiB')
        for mode,variant in [('short','one'),('mixed','one'),('short','two'),('mixed','two')]:
            r=pair(api,mode,variant); data['rounds'].append(r); bm.save(out,data)
            if faults: raise RuntimeError(str(faults))
        with api('/metrics') as r: bm.save(RESULTS/f'{label}.metrics.json',json.load(r))
        st['runs'][label]['phase']='complete'
    except BaseException as e:
        data['error']=repr(e); st['runs'][label]['phase']='blocked'; raise
    finally:
        quit.set()
        try:
            if monitor: monitor.join(20)
            end(p)
        finally:
            data['telemetry_faults']=faults; bm.save(out,data); checkpoint(st)
    wait_idle(); st['current']=None; checkpoint(st)


def main():
    st=bm.load(STATE)
    if st['phase']!='planned' or st['current'] is not None or STOP.exists() or any(RESULTS.iterdir()):
        raise RuntimeError('Campaign not fresh; no automatic resume')
    idle()
    native_status=ps('strata launch --status; exit $LASTEXITCODE')
    if native_status!="Nothing from `strata launch` is running.": raise RuntimeError('As-found native service not offline')
    source=bm.load(FROM)
    if str(ENGINE)!=source['exe'] or source['model_name']!=MODEL or source['vision']['gpu'] or source['drafting']!='mtp' or source['env'].get('STRATA_ROUTE_TAIL_SKIP')!='0' or source['env'].get('STRATA_ROUTE_PRIOR')!='0' or source['gpu']!=[0,1]: raise RuntimeError('Native QFN model/settings differ')
    original=gpu(); uuids=[r['uuid'] for r in original]
    pre=bm.load(POWER_PREFLIGHT)
    if limits(original)!=ORIGINAL or uuids!=[x['uuid'] for x in pre['before']]: raise RuntimeError('Original GPU settings changed since preflight')
    topo_fields='index,name,uuid,pci.bus_id,driver_model.current,driver_version,pcie.link.gen.current,pcie.link.width.current,power.limit,power.default_limit,power.min_limit,power.max_limit'
    topology=sp.check_output(['nvidia-smi','--query-gpu='+topo_fields,'--format=csv,noheader,nounits'],text=True,timeout=10).strip()
    for before, row in zip(pre['before'],csv.reader(topology.splitlines(),skipinitialspace=True),strict=True):
        if any(before[k]!=v for k,v in zip(topo_fields.split(','),row,strict=True)): raise RuntimeError('Topology or driver changed')
    assets=model_capture(source)
    if assets!=bm.load(QFN_REFERENCE)['model_files']: raise RuntimeError('QFN assets differ from the cap follow-up')
    help_result=sp.run([str(ENGINE),'--help'],capture_output=True,encoding='utf-8',errors='replace',timeout=20)
    help_text=help_result.stdout+help_result.stderr
    if not all(x in help_text for x in ('--batch','--layer-split','--pipeline-windows')): raise RuntimeError('Installed engine help does not advertise batch and layer split')
    (RESULTS/'engine.help.txt').write_text(help_text,encoding='utf-8')
    bm.save(RESULTS/'capture.json',dict(native=native_status,model_files=assets,original_model=source['model_name'],original_gpu=original,topology=topology,topology_fields=topo_fields,caps=CAPS))
    st['original_caps_verified']=st['original_service_offline_verified']=False
    st['phase']='running'; checkpoint(st)
    attempted=[]; evidence=[]; restore_errors=[]
    try:
        target=list(ORIGINAL)
        arms=[('A1',[0,1],'24',640),('B1',[2,0,1],'8,28',1600),('B2',[2,0,1],'8,28',1600),('A2',[0,1],'24',640)]
        for label,order,split,reserve in arms:
            if STOP.exists(): raise RuntimeError('Operator STOP')
            wait_idle()
            if model_capture(source)!=assets or limits(gpu())!=tuple(target): raise RuntimeError('Assets or cap settings changed')
            st['current']=label+'-cap-setup'; checkpoint(st)
            for i in (2,0,1):
                if target[i]==CAPS[i]: continue
                if i not in attempted: attempted.append(i)
                target[i]=CAPS[i]
                if limits(cap(uuids[i],CAPS[i],evidence))!=tuple(target): raise RuntimeError('Unexpected cap readback')
            one(st,label,order,split,reserve,source)
        st['phase']='screen-complete'
    except BaseException as e:
        st['phase']='blocked'; st['error']=repr(e); print('STOP:',repr(e),flush=True)
    finally:
        for i in reversed(attempted):
            try:
                if limits(gpu())[i]!=ORIGINAL[i]: cap(uuids[i],ORIGINAL[i],evidence)
            except Exception as e: restore_errors.append(repr(e))
        try:
            if limits(gpu())!=ORIGINAL: raise RuntimeError('Original caps not restored')
            st['original_caps_verified']=True
            wait_idle()
            if ps('strata launch --status; exit $LASTEXITCODE')!=native_status: raise RuntimeError('Original offline service state not verified')
            st['original_service_offline_verified']=True
        except Exception as e: restore_errors.append(repr(e))
        st['current']=None; st['restore_errors']=restore_errors
        if restore_errors: st['phase']='restore-error'
        checkpoint(st)
    if st['phase']!='screen-complete': sys.exit(1)


if __name__=='__main__':
    if sys.argv[1:]!=['--run']: sys.exit('One-shot 500 W topology screen: requires --run and operator monitoring.')
    with (ROOT/'state/screen.lock').open('a+b') as handle:
        handle.seek(0); msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        main()
