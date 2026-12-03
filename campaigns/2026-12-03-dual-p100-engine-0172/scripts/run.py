"""One fixed engine-only A/B queue. No arguments: status. --run: approved outage."""
import argparse
import csv
import json
import msvcrt
import os
from pathlib import Path
import re
import statistics
import subprocess
import time

from prepare import ROOT, REPO, CONTROL, ENGINES, PRESET, SOURCES, bm, gpu, sha

STATE = ROOT/'state/queue-state.json'
RESULTS = ROOT/'results'
ARMS = {'old-a': ('0.1.67', False), 'new-a': ('0.1.72', False), 'new-b': ('0.1.72', True), 'old-b': ('0.1.67', True)}
FIELDS = 'timestamp,index,temperature.gpu,clocks.sm,power.draw,utilization.gpu,memory.free,pcie.link.gen.current,pcie.link.width.current,clocks_event_reasons.sw_thermal_slowdown,clocks_event_reasons.hw_thermal_slowdown'


def ps(command, timeout=30):
    p = subprocess.run(['powershell.exe','-NoProfile','-Command',command], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
    if p.returncode:
        raise RuntimeError(f'PowerShell returned {p.returncode}: {p.stderr.strip()}')
    return p.stdout.strip()


def inventory():
    # Return command lines only to this process to check ownership; never persist them.
    raw = ps(r'''$ids=@(Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique); $procs=@(Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -in $ids -or $_.Name -match '^strata.*\.exe$|^betterbench' -or ($_.Name -match '^python.*\.exe$' -and $_.CommandLine -match 'serve[\\/](server\.py|server)|serve\.server|strata_control\.runtime|[\\/]campaigns[\\/].+[\\/]scripts[\\/](run|quick|continue)\.py') } | Select-Object ProcessId,ParentProcessId,Name,CommandLine,ExecutablePath); @{ports=$ids;procs=$procs} | ConvertTo-Json -Depth 4 -Compress''')
    return json.loads(raw)


def idle():
    data = inventory()
    if data['ports'] or any(p['ProcessId'] != os.getpid() for p in data['procs']):
        raise RuntimeError('Port 8080 or a competing Strata/benchmark process is still active; no automatic kill')


def native(name):
    args = {'status': '--status', 'stop': f'--stop --preset "{PRESET}"', 'start': f'--preset "{PRESET}" --no-tui'}[name]
    return ps(f'[Console]::OutputEncoding=[Text.Encoding]::UTF8; $env:PYTHONIOENCODING="utf-8"; strata launch {args}; exit $LASTEXITCODE', 1800 if name=='start' else 60)


def assert_native_owner():
    data = inventory()
    if len(data['ports']) != 1:
        raise RuntimeError('Expected exactly one serving native Strata listener')
    pid = data['ports'][0]
    procs = {p['ProcessId']:p for p in data['procs']}
    server = procs.get(pid, {})
    if str(SOURCES['native-runtime']).lower() not in (server.get('CommandLine') or '').lower():
        raise RuntimeError('Listener does not belong to the named deployment')
    engines = [p for p in procs.values() if p['Name'].lower()=='strata.exe']
    if len(engines)!=1 or engines[0]['ParentProcessId']!=pid or Path(engines[0]['ExecutablePath'])!=ENGINES['0.1.67']:
        raise RuntimeError('Expected native 0.1.67 inference process')
    if any(p['ProcessId'] not in (pid, os.getpid(), server['ParentProcessId']) and p['ParentProcessId'] != pid for p in procs.values()):
        raise RuntimeError('Unexpected active Strata or benchmark process; refusing to interrupt')
    if 'dual-p100-tuned-256k: ready' not in native('status'):
        raise RuntimeError('Control does not report the expected native deployment as ready')
    return {'listener_pid':pid,'engine_pid':engines[0]['ProcessId'],'engine':'0.1.67'}


def verify_inputs(capture, *, hashes=True):
    if hashes:
        for path, digest in capture['static'].items():
            if sha(path)!=digest: raise RuntimeError('Frozen input changed: '+path)
    for path, (size, mtime) in capture['large_inputs'].items():
        st = Path(path).stat()
        if (st.st_size,st.st_mtime_ns)!=(size,mtime): raise RuntimeError('Model/pack changed: '+path)
    if gpu()!=capture['topology']: raise RuntimeError('GPU placement, topology or driver changed')


def cool():
    deadline = time.monotonic()+900
    while time.monotonic()<deadline:
        rows = subprocess.check_output(['nvidia-smi','--query-gpu=temperature.gpu','--format=csv,noheader,nounits'], text=True, timeout=10).splitlines()
        temps = [int(x) for x in rows[:2]]
        if temps[0]<=60 and temps[1]<=64: return temps
        time.sleep(10)
    raise RuntimeError('P100s did not cool to baseline entry window within 15 minutes')


def checkpoint(state):
    state['updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
    bm.save(STATE,state)
    label = state.get('current')
    run = state['runs'].get(label, {})
    if label and run.get('phase')=='benchmark-running':
        log = (RESULTS/f'{label}.engine.log').read_text(encoding='utf-8',errors='replace')
        w = [line.split('engine started:',1)[1].strip() for line in log.splitlines() if 'engine started:' in line]
        if len(w)!=1 or not w[0].lower().startswith((str(ENGINES[ARMS[label][0]])+' --serve ').lower()):
            raise RuntimeError('Unexpected effective engine executable')
        cfg = bm.load(ROOT/f'configs/private/{label}.json')
        expected = ' '.join(cfg['args'])
        if not w[0].endswith(' --serve '+expected):
            raise RuntimeError('Effective engine command differs from frozen args; inspect raw engine log')
        h = bm.load(RESULTS/f'{label}.health.json')
        if h.get('max_context')!=262144 or 'layers 0-23 (CUDA0), 24-47 (CUDA1)' not in log or 'draft layer loaded' not in log:
            raise RuntimeError('Effective context, GPU split or MTP differs from plan')


class QualitySubprocess:
    def __getattr__(self, name): return getattr(subprocess,name)
    def run(self, cmd, *args, **kwargs):
        if len(cmd)>1 and Path(cmd[1])==REPO/'tools/sanity.py':
            cmd = [cmd[0],str(ROOT/'scripts/sanity_combo.py'),*cmd[2:]]
        return subprocess.run(cmd,*args,**kwargs)


def inspect(label, run):
    log = (RESULTS/f'{label}.engine.log').read_text(encoding='utf-8',errors='replace')
    if log.count('engine started:') != 1 or re.search(r'non-finite logits|fatal\s*:|out of memory|engine stopped unexpectedly',log,re.I):
        raise RuntimeError('Engine restart or failure requires review')
    if run['phase']!='complete' or not run['metrics']['valid'] or (ARMS[label][1] and run.get('sanity')!={'passed':7,'total':7}):
        raise RuntimeError(f'Invalid {label}: '+run.get('error',run['phase']))
    with (RESULTS/f'{label}.hardware.csv').open() as f:
        samples = list(csv.DictReader(f,skipinitialspace=True))
    q = RESULTS/f'{label}.sanity.standard.json'
    quality_start = bm.load(q)['checks'][0]['started'] if q.exists() else None
    summary = {}
    for card in ('0','1'):
        rows = [r for r in samples if r['index']==card]
        timed = [r for r in rows if quality_start is None or r['timestamp'].replace('/','-')<quality_start]
        def thermal(xs): return sum(any(r[f'clocks_event_reasons.{s}_thermal_slowdown']=='Active' for s in ('sw','hw')) for r in xs)
        peak = max(int(r['temperature.gpu']) for r in rows)
        summary[card] = {'peak_c':peak, 'benchmark_peak_c':max(int(r['temperature.gpu']) for r in timed), 'min_free_mib':min(int(r['memory.free [MiB]'].split()[0]) for r in rows), 'benchmark_thermal_flags':thermal(timed), 'all_thermal_flags':thermal(rows)}
    run['hardware'] = summary
    if any(r['benchmark_thermal_flags'] or r['peak_c']>=85 for r in summary.values()):
        raise RuntimeError('Thermal conditions require review; raw samples retained')
    run['reviewed'] = True
    bm.save(RESULTS/f'{label}.summary.json',run)


def report(state):
    lines = ['# Engine 0.1.67 vs 0.1.72', '', 'Projection-free, otherwise matched dual P100 24/24 split, IQ3_S, 256K, full routing, int8 KV, MTP. Same Control 0.1.72 and BetterBench 0.6.1.', '', '| Run | Engine | Decode tok/s | Prefill tok/s | Quality |', '|---|---|---:|---:|---|']
    for label,run in state['runs'].items():
        m=run.get('metrics',{}); q=run.get('sanity'); d=m.get('decode'); p=m.get('prefill')
        lines.append(f"| {label} | {ARMS[label][0]} | {d if d is None else round(d,2)} | {p if p is None else round(p,2)} | {str(q['passed'])+'/'+str(q['total']) if q else '—'} |")
    if len(state['runs'])==len(ARMS) and all(r.get('reviewed') for r in state['runs'].values()):
        lines+=['','Means of the two per-run medians per arm:']
        for m in ('decode','prefill'):
            old,new = [statistics.mean(r['metrics'][m] for k,r in state['runs'].items() if k.startswith(arm)) for arm in ('old','new')]
            lines.append(f'- {m.capitalize()}: {old:.2f} → {new:.2f} tok/s ({100*(new/old-1):+.1f}%).')
        lines+=['','Quick runs are screening; compare the two individual medians per engine before attributing small differences. Smoke checks are not comprehensive quality equivalence. No projection-enabled performance or quality claim.']
    lines+=['',f"Queue: **{state['phase']}**. Native deployment: **{state.get('deployment','not interrupted')}**."]
    if state.get('error'): lines+=['',f"Needs review: {state['error']}"]
    (ROOT/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')


def run(state):
    capture = bm.load(RESULTS/'capture.json')
    verify_inputs(capture)
    for p in ('installed','native-preset'):
        if sha(SOURCES[p])!=capture['installed_snapshots'][p]: raise RuntimeError('Native deployment settings changed since capture')
    state['original_native'] = assert_native_owner()
    bm.configure(ROOT,CONTROL)
    bm.checkpoint = checkpoint
    original_load,original_process=bm.load,bm.subprocess
    bm.subprocess=QualitySubprocess()
    stop_requested=False
    try:
        state.update(phase='running',deployment='stop requested',supervisor_pid=os.getpid()); checkpoint(state)
        stop_requested=True
        print(native('stop'),flush=True)
        idle()
        state['deployment']='offline for maintenance'; checkpoint(state)
        for label,(version,quality) in ARMS.items():
            if label in state['runs']: continue
            if (ROOT/'state/STOP').exists(): break
            if list(RESULTS.glob(label+'.*')) or (ROOT/f'configs/private/{label}.json').exists():
                raise RuntimeError('Existing artifacts require review: '+label)
            idle(); verify_inputs(capture)
            start_temps = cool(); idle()
            if (ROOT/'state/STOP').exists(): break
            state['current']=label; checkpoint(state)
            bm.save(RESULTS/f'{label}.definition.json',dict(version=version,quality=quality,start_temp_c=start_temps,baseline_sha256=capture['static'][str(ROOT/'configs/private/baseline.json')]))
            bm.load = lambda p: dict(original_load(p),exe=str(ENGINES[version])) if p==bm.CONFIGS/'baseline.json' else original_load(p)
            print(f'Starting {label} ({version}); idle temperatures {start_temps}',flush=True)
            with (RESULTS/f'{label}.hardware.csv').open('x') as out:
                sample = subprocess.Popen(['nvidia-smi','--query-gpu='+FIELDS,'--format=csv','--loop=2'],stdout=out,stderr=subprocess.STDOUT)
                auto_cache = os.environ.get('STRATA_NO_AUTO_CONVERSATION_CACHE')
                os.environ['STRATA_NO_AUTO_CONVERSATION_CACHE']='1'
                try: bm.run_one(dict(id=label,args=[],env={},sanity=quality),state)
                finally:
                    if auto_cache is None: os.environ.pop('STRATA_NO_AUTO_CONVERSATION_CACHE',None)
                    else: os.environ['STRATA_NO_AUTO_CONVERSATION_CACHE']=auto_cache
                    if sample.poll() is None: sample.terminate()
                    sample.wait(timeout=15)
            inspect(label,state['runs'][label]); idle()
            state['current']=None; checkpoint(state); report(state)
            print(label,state['runs'][label]['metrics'],flush=True)
        state['phase']='complete' if len(state['runs'])==len(ARMS) else 'paused'
    except BaseException as ex:
        state.update(phase='error',error=str(ex)); raise
    finally:
        bm.load,bm.subprocess=original_load,original_process
        try:
            if stop_requested:
                state['deployment']='restoring'; checkpoint(state)
                try: assert_native_owner()
                except RuntimeError:
                    idle()
                    # No --restart; refuses to touch other processes or listeners.
                    native('start')
                    state['restored_native']=assert_native_owner()
                state['deployment']='restored on 0.1.67'
                for name in ('installed','native-preset'):
                    if sha(SOURCES[name])!=capture['installed_snapshots'][name]: raise RuntimeError(name+' settings changed unexpectedly')
        except BaseException as ex:
            state.update(phase='error',deployment='restore/verification needs review',restore_error=str(ex)); raise
        finally:
            checkpoint(state); report(state)
            manifest=bm.load(ROOT/'manifest.json')
            manifest.update(status=state['phase'],completed_benchmarks=sum(r.get('reviewed',False) for r in state['runs'].values()),rejected_configurations=sum(r.get('phase') in ('failed','invalid','sanity-failed') for r in state['runs'].values()))
            bm.save(ROOT/'manifest.json',manifest)


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--run',action='store_true'); args=p.parse_args()
    if not args.run:
        print(STATE.read_text()); return
    with (ROOT/'state/runner.lock').open('a+b') as f:
        f.write(b'0'); f.flush(); f.seek(0); msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        state=bm.load(STATE)
        if state['phase']=='complete': print('Complete; no work started'); return
        if state['phase'] not in ('planned','paused') or state.get('current') or any(r.get('phase')!='complete' or not r.get('reviewed') for r in state['runs'].values()):
            raise RuntimeError('Ambiguous/incomplete state requires manual review')
        if (ROOT/'state/STOP').exists(): print('STOP set; no work started'); return
        run(state)


if __name__=='__main__': main()
