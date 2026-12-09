"""Sequential engine A/B, option screens and conditional confirmation. No arguments: status."""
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
OLD, NEW = '0.1.72', '0.1.73'
OPTIONS = {'inherited': [], 'pipe-off': ['--prefill-pipe', '0'], 'windows-1': ['--pipeline-windows', '1']}
ARMS = {'old-a': (OLD, False, 'inherited'), 'new-a': (NEW, False, 'inherited'),
        'new-b': (NEW, True, 'inherited'), 'old-b': (OLD, True, 'inherited'),
        'pipe-off': (NEW, False, 'pipe-off'), 'windows-1': (NEW, False, 'windows-1')}
CONFIRM = ('ref-c', 'option-c', 'option-d', 'ref-d')


def means(state, labels):
    return {k: statistics.mean(state['runs'][label]['metrics'][k] for label in labels) for k in ('decode','prefill')}


def ratios(candidate, ref):
    return tuple(candidate[k]/ref[k] for k in ('decode','prefill'))


def score(r):
    return 0.6*r[0] + 0.4*r[1]


def extend(state):
    if not all(state['runs'].get(k, {}).get('reviewed') for k in ('new-a','new-b','pipe-off','windows-1')):
        return
    ref = means(state, ('new-a','new-b'))
    r = {k: ratios(means(state, (k,)), ref) for k in ('pipe-off','windows-1')}
    candidates = [k for k in r if min(r[k]) >= 0.95 and score(r[k]) >= 1.03]
    if candidates:
        option = max(candidates, key=lambda k: score(r[k]))
        ARMS.update({k: (NEW, k=='option-d', option if k.startswith('option') else 'inherited') for k in CONFIRM})


def select(state):
    choice = 'inherited'
    old = means(state, ('old-a','old-b'))
    new = means(state, ('new-a','new-b'))
    chosen_runs = ('new-a','new-b')
    if all(k in state['runs'] for k in CONFIRM):
        ref = means(state, ('ref-c','ref-d'))
        option = means(state, ('option-c','option-d'))
        r = ratios(option, ref)
        blocks = [ratios(means(state, (a,)), means(state, (b,))) for a,b in [('option-c','ref-c'),('option-d','ref-d')]]
        if min(r) >= 0.97 and score(r) >= 1.025 and all(score(b) > 1 for b in blocks):
            choice = ARMS['option-c'][2]; new = option; chosen_runs = ('option-c','option-d')
    r = ratios(new, old)
    upgrade = r[0] >= 0.95 and r[1] >= 0.97 and score(r) >= 0.98
    return dict(engine=NEW if upgrade else OLD, option=choice if upgrade else 'inherited', old=old, tested_new=new,
                ratios=r, weighted=score(r), selected_runs=chosen_runs if upgrade else ('old-a','old-b'))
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
    return ps(f'[Console]::OutputEncoding=[Text.Encoding]::UTF8; $env:PYTHONIOENCODING="utf-8"; $env:STRATA_NO_PRESET="1"; strata launch {args}; exit $LASTEXITCODE', 1800 if name=='start' else 60)


def assert_native_owner(version):
    data = inventory()
    if len(data['ports']) != 1:
        raise RuntimeError('Expected exactly one serving native Strata listener')
    pid = data['ports'][0]
    procs = {p['ProcessId']:p for p in data['procs']}
    server = procs.get(pid, {})
    if str(SOURCES['native-runtime']).lower() not in (server.get('CommandLine') or '').lower():
        raise RuntimeError('Listener does not belong to the named deployment')
    engines = [p for p in procs.values() if p['Name'].lower()=='strata.exe']
    if len(engines)!=1 or engines[0]['ParentProcessId']!=pid or Path(engines[0]['ExecutablePath'])!=ENGINES[version]:
        raise RuntimeError(f'Expected native {version} inference process')
    if any(p['ProcessId'] not in (pid, os.getpid(), server['ParentProcessId']) and p['ParentProcessId'] != pid for p in procs.values()):
        raise RuntimeError('Unexpected active Strata or benchmark process; refusing to interrupt')
    if 'dual-p100-tuned-256k: ready' not in native('status'):
        raise RuntimeError('Control does not report the expected native deployment as ready')
    return {'listener_pid':pid,'engine_pid':engines[0]['ProcessId'],'engine':version}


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
    lines = ['# Qwen engine 0.1.72 vs 0.1.73', '', 'Projection-free, dual P100 24/24 split, IQ3_S, 256K, full routing, int8 KV and MTP. Fixed Control 0.1.78 and BetterBench 0.6.1.', '', '| Run | Engine | Option | Decode tok/s | Prefill tok/s | Quality |', '|---|---|---|---:|---:|---|']
    for label,run in state['runs'].items():
        m=run.get('metrics',{}); q=run.get('sanity'); d=m.get('decode'); p=m.get('prefill')
        lines.append(f"| {label} | {ARMS[label][0]} | {ARMS[label][2]} | {d if d is None else round(d,2)} | {p if p is None else round(p,2)} | {str(q['passed'])+'/'+str(q['total']) if q else '—'} |")
    if all(state['runs'].get(k,{}).get('reviewed') for k in ('old-a','old-b','new-a','new-b')):
        lines+=['','Engine-only means (two run medians each):']
        old, new = means(state, ('old-a','old-b')), means(state, ('new-a','new-b'))
        for m in ('decode','prefill'):
            lines.append(f'- {m.capitalize()}: {old[m]:.2f} → {new[m]:.2f} tok/s ({100*(new[m]/old[m]-1):+.1f}%).')
    if state.get('decision'):
        s=state['decision']; d,p = s['ratios']
        lines += ['',f"Recommendation: **{s['engine']} / {s['option']}**. Tested new selection versus old: decode {100*(d-1):+.1f}%, prefill {100*(p-1):+.1f}%."]
    lines+=['','Quick runs are screening, not proof of significance. Smoke checks are not comprehensive quality equivalence. The native projection is kept separate; no projection-enabled performance claim. Raw JSON retains token counts and sample timings.']
    lines+=['',f"Queue: **{state['phase']}**. Native deployment: **{state.get('deployment','not interrupted')}**."]
    if state.get('error'): lines+=['',f"Needs review: {state['error']}"]
    (ROOT/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')


def run(state):
    capture = bm.load(RESULTS/'capture.json')
    verify_inputs(capture)
    for p in ('installed','native-preset'):
        if sha(SOURCES[p])!=capture['installed_snapshots'][p]: raise RuntimeError('Native deployment settings changed since capture')
    active = inventory()
    if active['ports']:
        state['original_native'] = assert_native_owner(OLD)
    else:
        idle()
        state['original_native'] = None
    extend(state)
    bm.configure(ROOT,CONTROL)
    bm.checkpoint = checkpoint
    original_load,original_process=bm.load,bm.subprocess
    bm.subprocess=QualitySubprocess()
    stop_requested=False
    try:
        state.update(phase='running',deployment='offline for maintenance',supervisor_pid=os.getpid()); checkpoint(state)
        if state['original_native']:
            stop_requested=True
            print(native('stop'),flush=True)
        idle()
        while True:
            extend(state)
            label = next((k for k in ARMS if k not in state['runs']), None)
            if label is None: break
            version,quality,option=ARMS[label]
            if (ROOT/'state/STOP').exists(): break
            if list(RESULTS.glob(label+'.*')) or (ROOT/f'configs/private/{label}.json').exists():
                raise RuntimeError('Existing artifacts require review: '+label)
            idle(); verify_inputs(capture)
            start_temps = cool(); idle()
            if (ROOT/'state/STOP').exists(): break
            state['current']=label; checkpoint(state)
            bm.save(RESULTS/f'{label}.definition.json',dict(version=version,quality=quality,option=option,args=OPTIONS[option],start_temp_c=start_temps,baseline_sha256=capture['static'][str(ROOT/'configs/private/baseline.json')]))
            bm.load = lambda p: dict(original_load(p),exe=str(ENGINES[version])) if p==bm.CONFIGS/'baseline.json' else original_load(p)
            print(f'Starting {label} ({version}); idle temperatures {start_temps}',flush=True)
            with (RESULTS/f'{label}.hardware.csv').open('x') as out:
                sample = subprocess.Popen(['nvidia-smi','--query-gpu='+FIELDS,'--format=csv','--loop=2'],stdout=out,stderr=subprocess.STDOUT)
                auto_cache = os.environ.get('STRATA_NO_AUTO_CONVERSATION_CACHE')
                os.environ['STRATA_NO_AUTO_CONVERSATION_CACHE']='1'
                try: bm.run_one(dict(id=label,args=OPTIONS[option],env={},sanity=quality),state)
                finally:
                    if auto_cache is None: os.environ.pop('STRATA_NO_AUTO_CONVERSATION_CACHE',None)
                    else: os.environ['STRATA_NO_AUTO_CONVERSATION_CACHE']=auto_cache
                    if sample.poll() is None: sample.terminate()
                    sample.wait(timeout=15)
            inspect(label,state['runs'][label]); idle()
            state['current']=None; checkpoint(state); report(state)
            print(label,state['runs'][label]['metrics'],flush=True)
        state['phase']='complete' if len(state['runs'])==len(ARMS) else 'paused'
        if state['phase']=='complete':
            from finish import deploy
            state['decision']=select(state); checkpoint(state)
            deploy(state, idle, native, assert_native_owner, OPTIONS)
            stop_requested=False
    except BaseException as ex:
        state.update(phase='error',error=str(ex)); raise
    finally:
        bm.load,bm.subprocess=original_load,original_process
        try:
            if stop_requested:
                state['deployment']='restoring'; checkpoint(state)
                try: assert_native_owner(OLD)
                except RuntimeError:
                    idle()
                    native('start')
                    state['restored_native']=assert_native_owner(OLD)
                state['deployment']=f'restored on {OLD}'
            elif state['phase']=='error' and state.get('deployment')=='offline for maintenance':
                state['deployment']='left offline (as found)'
        except BaseException as ex:
            state.update(phase='error',deployment='restore/verification needs review',restore_error=str(ex)); raise
        finally:
            checkpoint(state); report(state)
            manifest=bm.load(ROOT/'manifest.json')
            manifest.update(status=state['phase'],completed_phase=state['phase'],completed_benchmarks=sum(r.get('reviewed',False) for r in state['runs'].values()),rejected_configurations=sum(r.get('phase') in ('failed','invalid','sanity-failed') for r in state['runs'].values()))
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
        if state['phase']=='complete':
            from finish import publish
            publish(state)


if __name__=='__main__': main()
