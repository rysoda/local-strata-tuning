"""Sequential research-led screens. No args: status only. Incomplete/error runs refuse resume.
STOP pauses between runs. One Windows byte lock; never auto-kill competing processes.
"""
import copy
import csv
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(REPO / 'tools'))
import benchmark as bm

STATE = ROOT / 'state/queue-state.json'
ARMS = {
    'original-projected': {'base': 'original-projected.json', 'version': '0.1.59', 'projection': True},
    'old-full-screen': {'base': 'old-full.json', 'version': '0.1.59'},
    'new-full': {},
    'mtp-first': {'env': {'STRATA_MTP_STAGE0': '1'}},
    'pattn': {'env': {'STRATA_PATTN_SM60': '1'}},
    'downws': {'env': {'STRATA_DOWN_WS': '1'}},
    'prefill-pipe': {'args': ['--prefill-pipe', '1']},
    'cpu-share': {'env': {'STRATA_PREFILL_CPU_SHARE_AUTO': '1'}},
    'full-pin': {'env': {'STRATA_ARENA_PIN_GIB': '0'}},
    'combo-pipe-pattn': {'args': ['--prefill-pipe', '1'], 'env': {'STRATA_PATTN_SM60': '1'}},
    'pooldep-off': {'env': {'STRATA_POOL_DEP': '0'}},
    'confirm-pipe-a': {'args': ['--prefill-pipe', '1', '--prompt-cache-spread'], 'config': {'prompt_cache_spread': True}},
    'confirm-pipe-b': {'args': ['--prefill-pipe', '1', '--prompt-cache-spread'], 'config': {'prompt_cache_spread': True}, 'sanity': True},
    'confirm-combo-a': {'args': ['--prefill-pipe', '1', '--prompt-cache-spread'], 'config': {'prompt_cache_spread': True}, 'env': {'STRATA_PATTN_SM60': '1'}},
    'confirm-combo-b': {'args': ['--prefill-pipe', '1', '--prompt-cache-spread'], 'config': {'prompt_cache_spread': True}, 'env': {'STRATA_PATTN_SM60': '1'}, 'sanity': True},
    'confirm-new-reference': {'sanity': True},
    'confirm-old-reference': {'base': 'old-full.json', 'version': '0.1.59'},
    'deployment-projected': {'base': 'deployment-projected-base.json', 'projection': True},
}
GPU_FIELDS = 'timestamp,index,uuid,temperature.gpu,clocks.sm,power.draw,utilization.gpu,memory.used,memory.free,pcie.link.gen.current,pcie.link.width.current,clocks_event_reasons.sw_thermal_slowdown,clocks_event_reasons.hw_thermal_slowdown'


def checkpoint(state):
    current = state.get('current')
    if current and state['runs'].get(current, {}).get('phase') == 'benchmark-running':
        arm = ARMS[current]
        text = (ROOT / f'results/{current}.engine.log').read_text(encoding='utf-8', errors='replace')
        command = next((line for line in text.splitlines() if 'engine started:' in line), '')
        if not command:
            raise RuntimeError('Effective engine command missing; refusing benchmark')
        projected = 'control-vector' in command or 'cvec' in command
        if projected != bool(arm.get('projection')):
            raise RuntimeError('Unexpected projection state; refusing benchmark')
        for flag, value in (('--layer-split', '24'), ('--pipeline-windows', '2'), ('--max-context', '262144')):
            if f'{flag} {value}' not in command:
                raise RuntimeError('Effective setting missing: ' + flag)
        if arm.get('version', '0.1.67') not in command:
            raise RuntimeError('Unexpected executable version')
        for flag in ('--prompt-cache-spread', '--prefill-pipe'):
            if flag in arm.get('args', []) and flag not in command:
                raise RuntimeError('Experimental argument not effective: ' + flag)
    state['updated'] = time.strftime('%Y-%m-%d %H:%M:%S')
    bm.save(STATE, state)
    lines = ['# Engine 0.1.67 tuning — live results', '', 'IQ3_S,256K,int8,full experts. Original-projected is separate; all other arms have NO projection.', '',
             '| Run | Phase | Decode tok/s | Prefill tok/s |', '|---|---|---:|---:|']
    for name, run in state['runs'].items():
        m = run.get('metrics', {})
        lines.append(f"| {name} | {run['phase']} | {m.get('decode', '—')} | {m.get('prefill', '—')} |")
    (ROOT / 'RESULTS.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    manifest = bm.load(ROOT / 'manifest.json')
    manifest.update(status=state['phase'], completed_benchmarks=sum(r['phase']=='complete' for r in state['runs'].values()),
                    rejected_configurations=sum(r['phase'] in ('invalid','failed','sanity-failed') for r in state['runs'].values()))
    bm.save(ROOT / 'manifest.json', manifest)


def verify_frozen():
    frozen = bm.load(ROOT / 'results/frozen-inputs.json')
    for row in frozen['files'] + frozen['baselines']:
        if hashlib.sha256(Path(row['path']).read_bytes()).hexdigest() != row['sha256']:
            raise RuntimeError('Frozen input changed: ' + row['path'])
    for row in frozen['model_files']:
        st = Path(row['path']).stat()
        if (st.st_size, st.st_mtime_ns) != (row['size'], row['mtime_ns']):
            raise RuntimeError('Model changed: ' + row['path'])
    raw = subprocess.check_output(['nvidia-smi', '--query-gpu=index,uuid,name,driver_model.current,pcie.link.gen.current,pcie.link.width.current', '--format=csv,noheader,nounits'], text=True)
    rows = [[x.strip() for x in line.split(',')] for line in raw.strip().splitlines()]
    for index, prefix in ((0, 'GPU-bab5c751'), (1, 'GPU-3b23cf72')):
        row = rows[index]
        if row[0] != str(index) or not row[1].startswith(prefix) or row[2:] != ['Tesla P100-PCIE-16GB', 'TCC', '3', '8']:
            raise RuntimeError('Hardware/order/topology changed: ' + raw)


def idle():
    with socket.socket() as sock:
        if sock.connect_ex(('127.0.0.1', 8080)) == 0:
            raise RuntimeError('Port8080 occupied; no automatic kill')
    command = 'Get-CimInstance Win32_Process | Where-Object { $_.Name -match "^strata.*\\.exe$|^betterbench" -or ($_.Name -match "^python.*\\.exe$" -and $_.CommandLine -match "serve.server|server.py|strata_control.runtime|scripts[\\\\/](run|quick|continue).py") } | Select-Object ProcessId,Name,CommandLine | ConvertTo-Json'
    raw = subprocess.check_output(['powershell.exe', '-NoProfile', '-Command', command], text=True).strip()
    rows = json.loads(raw) if raw else []
    rows = [rows] if isinstance(rows, dict) else rows
    if any(row['ProcessId'] != os.getpid() for row in rows):
        raise RuntimeError('Competing process; nothing stopped: ' + raw)


def make_config(arm):
    cfg = bm.load(ROOT / 'configs/private' / arm.get('base', 'baseline.json'))
    cfg['env'].update(arm.get('env', {}))
    cfg['args'] += arm.get('args', [])
    return cfg


def inspect(label, arm, state):
    run = state['runs'][label]
    if run['phase'] != 'complete' or not run['metrics']['valid']:
        raise RuntimeError(f'Invalid/incomplete benchmark {label}: ' + run.get('error', run['phase']))
    text = (ROOT / f'results/{label}.engine.log').read_text(encoding='utf-8', errors='replace')
    if re.search(r'non-finite logits|fatal\s*:|out of memory|engine stopped unexpectedly', text, re.I):
        raise RuntimeError('Engine error requires review')
    if text.count('engine started:') != 1:
        raise RuntimeError('Unexpected engine restart/fallback')
    for required in ('draft layer loaded', 'layers 0-23 (CUDA0), 24-47 (CUDA1)'):
        if required not in text:
            raise RuntimeError('Missing effective setting: ' + required)
    health = bm.load(ROOT / f'results/{label}.health.json')
    if health.get('max_context') != 262144:
        raise RuntimeError('Actual context changed')
    with (ROOT / f'results/{label}.hardware.csv').open() as f:
        rows = list(csv.DictReader(f, skipinitialspace=True))
    # Quality stress runs are after the timed benchmark. Keep their thermal limits
    # visible, but do not misclassify later thermal flags as benchmark contamination.
    sanity_path = ROOT / f'results/{label}.sanity.standard.json'
    quality_start = None
    if sanity_path.exists():
        checks = bm.load(sanity_path).get('checks', [])
        if checks: quality_start = checks[0].get('started')
    summary = {}
    for card in ('0', '1'):
        samples = [row for row in rows if row.get('index') == card]
        if not samples:
            raise RuntimeError('Missing P100 telemetry')
        maximum = max(float(row['temperature.gpu']) for row in samples)
        thermal = sum(row['clocks_event_reasons.sw_thermal_slowdown']=='Active' or row['clocks_event_reasons.hw_thermal_slowdown']=='Active' for row in samples)
        timed_samples = [row for row in samples if quality_start is None or row['timestamp'].replace('/', '-') < quality_start]
        timed_thermal = sum(row['clocks_event_reasons.sw_thermal_slowdown']=='Active' or row['clocks_event_reasons.hw_thermal_slowdown']=='Active' for row in timed_samples)
        if maximum >= 85 or timed_thermal:
            raise RuntimeError('Thermal condition during benchmark or >=85C requires review')
        summary[card] = dict(max_temp_c=maximum, min_free_mib=min(float(row['memory.free [MiB]'].split()[0]) for row in samples),
                             thermal_active_samples=thermal, benchmark_thermal_active_samples=timed_thermal,
                             benchmark_max_temp_c=max(float(row['temperature.gpu']) for row in timed_samples),
                             quality_start=quality_start, smoke_thermal_active_samples=thermal-timed_thermal)
    run.update(hardware=summary, reviewed=True)
    bm.save(ROOT / f'results/{label}.summary.json', run)


class ProcessTools:
    def __init__(self, state): self.state = state
    def __getattr__(self, name): return getattr(subprocess, name)
    def run(self, cmd, *args, **kwargs):
        if isinstance(cmd, list) and len(cmd)>1 and Path(cmd[1]) == REPO / 'tools/sanity.py':
            cmd = [cmd[0], str(ROOT / 'scripts/sanity_combo.py'), *cmd[2:]]
            kwargs.pop('timeout', None)
            p = subprocess.Popen(cmd, *args, **kwargs)
            self.state['runs'][self.state['current']]['sanity_pid'] = p.pid
            checkpoint(self.state)
            try:
                code = p.wait(timeout=10800)
                if code == 0:
                    cache_output = Path(cmd[3]).with_suffix('.cache.json')
                    cache = subprocess.run([cmd[0], str(ROOT/'scripts/cache_smoke.py'), cmd[2], str(cache_output)], *args, **kwargs, timeout=1800)
                    summary = bm.load(cache_output)
                    self.state['runs'][self.state['current']]['cache_smoke'] = {k:summary[k] for k in ('passed','total')}
                    checkpoint(self.state)
                    code = cache.returncode
                return subprocess.CompletedProcess(cmd, code)
            finally:
                if p.poll() is None:
                    subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    p.wait(timeout=30)
        return subprocess.run(cmd, *args, **kwargs)


def main():
    state = bm.load(STATE)
    if not sys.argv[1:]:
        print(json.dumps(state, indent=2)); return
    if state['phase'] == 'complete':
        print('Complete; no work started'); return
    if state['phase'] in ('error', 'running') or any(r['phase'] not in ('complete','invalid') or not r.get('reviewed') for r in state['runs'].values()):
        raise RuntimeError('Ambiguous/error run needs explicit review; refusing resume')
    labels = sys.argv[1:]
    if any(label not in ARMS for label in labels): raise RuntimeError('Unknown arm')
    with open(ROOT / 'state/runner.lock', 'a+b') as lock:
        lock.write(b'0'); lock.flush(); lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        bm.configure(ROOT, bm.load(ROOT / 'results/capture.json')['control'])
        bm.checkpoint = checkpoint
        original_load, original_process = bm.load, bm.subprocess
        active = {}
        bm.load = lambda p: copy.deepcopy(active['cfg']) if Path(p)==ROOT/'configs/private/baseline.json' else original_load(p)
        bm.subprocess = ProcessTools(state)
        try:
            for label in labels:
                if label in state['runs']:
                    continue  # all existing runs passed the reviewed/completed gate above
                if (ROOT / 'state/STOP').exists():
                    state.update(phase='paused',current=None); checkpoint(state); return
                idle(); verify_frozen()
                if list((ROOT / 'results').glob(label + '.*')):
                    raise RuntimeError('Orphan evidence requires review: ' + label)
                arm = ARMS[label]
                # Read baseline before intercept is installed for this arm.
                base_path = ROOT / 'configs/private' / arm.get('base', 'baseline.json')
                if base_path == ROOT / 'configs/private' / f'{label}.json':
                    raise RuntimeError('Run ID would overwrite frozen base profile; choose another ID')
                base = original_load(base_path)
                base.update(arm.get('config', {}))
                base['env'].update(arm.get('env', {})); base['args'] += arm.get('args', [])
                active['cfg'] = base
                bm.save(ROOT / f'results/{label}.definition.json', {**arm, 'source_profile': str(base_path), 'source_profile_sha256': hashlib.sha256(base_path.read_bytes()).hexdigest()})
                state.update(phase='running',current=label,supervisor_pid=os.getpid()); checkpoint(state)
                with open(ROOT / f'results/{label}.hardware.csv', 'x') as f:
                    sampler = subprocess.Popen(['nvidia-smi','--query-gpu='+GPU_FIELDS,'--format=csv','--loop=2'], stdout=f, stderr=subprocess.STDOUT)
                    try:
                        bm.run_one(dict(id=label,args=[],env={},sanity=arm.get('sanity',False)), state)
                    finally:
                        if sampler.poll() is None: sampler.terminate()
                        sampler.wait(timeout=15)
                inspect(label,arm,state)
                state.update(phase='paused',current=None); checkpoint(state)
                print(label,json.dumps(state['runs'][label]['metrics']),flush=True)
        except BaseException as error:
            state.update(phase='error',error=str(error)); checkpoint(state); raise
        finally:
            bm.load, bm.subprocess = original_load, original_process


if __name__ == '__main__': main()
