"""Sequential, resumable local campaign. Owns each spawned process, not the installed Strata service."""
import argparse
import csv
import ctypes as ct
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import re
import statistics
import subprocess as sp
import sys
import threading
import time

from report import reference, render
from workload import MODEL, deep, depth_sample, parking, request, save, screen, tools

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent.parent
BUILD = REPO.parent / 'Mistral/p100-20261220-101306'
EXE = BUILD / 'build-sm60/strata-nemochonk.exe'
WEIGHTS = BUILD / 'weights/NemoChonk-Nano-95B-A7B-Preview'
TOK = WEIGHTS / 'tekken.json'
CUDA = Path(os.environ['ProgramFiles']) / 'NVIDIA GPU Computing Toolkit/CUDA/v12.9/bin'
BB = Path.home() / 'BetterBench/.venv/Scripts/betterbench.exe'
GPU = ['GPU-bab5c751-1e02-b6a7-cf6f-b6256c3a5999', 'GPU-3b23cf72-6f23-5588-2e4f-a4fdb0140fa6']
STATE, RESULTS = ROOT/'state', ROOT/'results'
CHECKPOINT = STATE/'queue-state.json'
PORT = 18122
CTX = 262144
FLAGS = dict(gpus=2, gpu_ids='0,1', split=21, ctx=CTX, elastic=0, chunk=2048,
             conversation_cache_mib=0, promote=0, expert_profile='off', vram_reserve_gb=.22,
             cpu_threads=10, mtp=1, mtp_depth=2, overlap=1, lookup=0, peer_direct=0)
NCENV = dict(HGEMM_SM60=1, MOE_HGEMM_MIN=8, CPU_Q8=1, BF16_AS_F16=1, PIN_HOST_ARENA=1, OUTPUT_Q8=1)
# One variable at a time; no target weights, routing or cache precision changes.
SPLITS = [('split18', {'split':18}), ('split24', {'split':24})]
DRAFTS = [('mtp-off', {'mtp':0}), *[(f'mtp{i}', {'mtp_depth':i}) for i in (1,3,4,5)]]
KNOBS = [('cpu6', {'cpu_threads':6}, {}), ('cpu12', {'cpu_threads':12}, {}),
         ('promote2', {'promote':2}, {}), ('promote4', {'promote':4}, {}),
         ('chunk512', {'chunk':512}, {}), ('chunk256', {'chunk':256}, {}),
         ('reserve640', {'vram_reserve_gb':.625}, {}), ('overlap-off', {'overlap':0}, {}),
         ('lookup4', {'lookup':4}, {}), ('cpu-f32', {}, {'CPU_Q8':0})]
FIELDS = ('timestamp,index,temperature.gpu,memory.free,clocks.sm,power.draw,utilization.gpu,'
          'pcie.link.gen.current,pcie.link.width.current,clocks_event_reasons.sw_thermal_slowdown,'
          'clocks_event_reasons.hw_thermal_slowdown')
HOST_FIELDS = ('available_phys_MiB','process_ws_MiB','process_peak_ws_MiB')
MB = 1024**2


class MemoryStatus(ct.Structure):
    _fields_ = [('size',ct.c_uint32),('load',ct.c_uint32)] + [(n,ct.c_uint64) for n in (
        'total','available','total_page','avail_page','total_virtual','avail_virtual','avail_extended')]


class ProcessMemory(ct.Structure):
    _fields_ = [('size',ct.c_uint32),('page_faults',ct.c_uint32)] + [(n,ct.c_size_t) for n in (
        'peak_ws','ws','peak_paged','paged','peak_nonpaged','nonpaged','pagefile','peak_pagefile','private')]


def host_memory(proc=None):
    m = MemoryStatus(size=ct.sizeof(MemoryStatus))
    if not ct.windll.kernel32.GlobalMemoryStatusEx(ct.byref(m)):
        raise OSError('GlobalMemoryStatusEx failed')
    info = ProcessMemory(size=ct.sizeof(ProcessMemory))
    if proc is not None and not ct.windll.psapi.GetProcessMemoryInfo(ct.c_void_p(int(proc._handle)),ct.byref(info),info.size):
        if proc.poll() is None:
            raise OSError('GetProcessMemoryInfo failed')
    return [m.available//MB,info.ws//MB,info.peak_ws//MB]


PROFILE = ROOT/'configs/nemochonk-code-train.eprof'


def gpu(fields):
    p = sp.check_output(['nvidia-smi', '-i', ','.join(GPU), '--query-gpu='+fields,
                         '--format=csv,noheader,nounits'], text=True, timeout=15)
    return [[v.strip() for v in r] for r in csv.reader(p.splitlines())]


def listeners():
    # TIME_WAIT sockets from a previous owned HTTP run are not listeners.
    raw = sp.check_output(['netstat.exe','-ano','-p','TCP'], text=True, timeout=15)
    ports = (8080,18121,PORT)
    found = []
    for line in raw.splitlines():
        parts = line.split()
        if len(parts) != 5 or parts[0] != 'TCP' or parts[3] != 'LISTENING':
            continue
        endpoint = parts[1]
        if int(endpoint.rsplit(':',1)[1]) in ports:
            found.append((endpoint,int(parts[-1])))
    return found


def idle():
    if found := listeners():
        raise RuntimeError(f'Existing listener; refusing to compete: {found}')
    temps = None
    for _ in range(36):
        rows = gpu('name,driver_model.current,memory.free,temperature.gpu')
        if len(rows) != 2 or any(r[0] != 'Tesla P100-PCIE-16GB' or r[1] != 'TCC' or int(r[2]) < 14884 for r in rows):
            raise RuntimeError(f'Both TCC P100s must be free: {rows}')
        temps = [int(r[3]) for r in rows]
        if max(temps) <= 61:
            break
        time.sleep(10)
    else:
        raise RuntimeError(f'Cards did not cool: {temps}')
    available, *_ = host_memory()
    if available < 50 * 1024:
        raise RuntimeError(f'Less than 50 GiB free RAM ({available} MiB)')
    return temps


def environment(overrides):
    env = {k:v for k,v in os.environ.items() if not k.startswith('STRATA_NC_') and k not in (
        'STRATA_PEER_DIRECT_SIGNAL','BETTERBENCH_API_KEY','CUDA_MODULE_LOADING','CUDA_LAUNCH_BLOCKING')}
    env.update(PATH=str(CUDA)+';'+env['PATH'], CUDA_VISIBLE_DEVICES=','.join(GPU), CUDA_DEVICE_ORDER='PCI_BUS_ID',
               PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1', BETTERBENCH_NO_UPDATE_CHECK='1')
    env.update({'STRATA_NC_'+k:str(v) for k,v in (NCENV|overrides).items()})
    return env


def command(flags):
    model = WEIGHTS/'UD-Q8_K_XL/NemoChonk-Nano-95B-A7B-Preview-UD-Q8_K_XL-00001-of-00002.gguf'
    mtp = WEIGHTS/'mtp-NemoChonk-Nano-95B-A7B-Preview-Q8_0.gguf'
    args = [str(EXE),'--model',str(model),'--tokenizer',str(TOK),'--mtp-dir',str(mtp)]
    for key, value in (FLAGS|flags).items():
        args += ['--'+key.replace('_','-'), str(value)]
    return args


def monitor(proc, path, stop, issues):
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(FIELDS.split(',')+list(HOST_FIELDS))
        while not stop.is_set() and proc.poll() is None:
            try:
                rows = gpu(FIELDS)
                host = host_memory(proc)
                w.writerows([r+host for r in rows])
                f.flush()
                if host[0] < 3*1024 or any(int(r[2]) >= 85 or 'Active' in r[-2:] for r in rows):
                    issues.append('Resource safety stop: under 3 GiB available RAM, 85 C or active thermal throttle')
                    if proc.poll() is None:
                        proc.kill()
                    return
            except (OSError, sp.SubprocessError, ValueError) as e:
                issues.append(f'Telemetry error: {e}')
                if proc.poll() is None:
                    proc.kill()
                return
            stop.wait(10)


def med(values):
    return round(statistics.median(values), 3) if values else None


class ScreenInvalid(RuntimeError):
    """The request succeeded but was too short/cached for comparison."""


def metrics(samples):
    t = {name:r['timings'] for name,r in samples.items()}
    short = [r for n,r in t.items() if not n.startswith('code-16k') and r['predicted_n'] > 32]
    if len(short) < (3 if len(t) == 4 else 6) or t['code-16k']['predicted_n'] <= 32:
        raise ScreenInvalid(f'Insufficient generated tokens: {t}')
    if t['code-16k']['prompt_n'] < 8000:
        raise ScreenInvalid(f'Long screen was too short or cached: {t["code-16k"]}')
    return dict(decode=med([r['predicted_per_second'] for r in short]),
                long_decode=t['code-16k']['predicted_per_second'], prefill=t['code-16k']['prompt_per_second'],
                long_prompt_n=t['code-16k']['prompt_n'],
                expert_hit=med([r['vram_hit_pct'] for r in short]), mtp=med([r['mtp_accept_pct'] for r in short]))


def betterbench(directory, env):
    with (directory/'betterbench.log').open('w', encoding='utf-8') as log:
        p = sp.run([str(BB),'run','--endpoint',f'http://127.0.0.1:{PORT}/v1','--model',MODEL,
                    '--quick','--decode','--categories','code','--prefill','--no-concurrency','--config',
                    str(REPO/'workloads/betterbench-16k.json'),'--out',str(directory/'betterbench.json')],
                   env=env, stdout=log, stderr=sp.STDOUT, timeout=3600)
    if p.returncode:
        raise RuntimeError(f'BetterBench exit {p.returncode}; see log')
    r = json.loads((directory/'betterbench.json').read_text(encoding='utf-8'))
    decode = [x['decode_tps'] for x in r.get('single_stream',{}).get('code',[]) if x.get('ok') and x.get('decode_tps')]
    prefill = r['prefill'][0]['pp_tps'] if r.get('prefill') else []
    return dict(decode=med(decode), prefill=med(prefill), decode_n=len(decode), prefill_n=len(prefill))


def run_one(state, name, flags=None, overrides=None, kind='screen'):
    flags, overrides = flags or {}, overrides or {}
    if (r := state['runs'].get(name)):
        if r['phase'] in ('complete','invalid','reviewed-invalid'):
            return r
        raise RuntimeError(f'Unresolved {name}: {r["phase"]}. Review evidence before resuming.')
    if (STATE/'STOP').exists():
        raise SystemExit('Paused by state/STOP (no child active).')
    temps = idle()
    directory = RESULTS/name
    directory.mkdir(exist_ok=False)
    env = environment(overrides)
    args = command(flags)
    if kind == 'train':
        args += ['--bench','--pp','2048,8192','--tg','192']
    else:
        args += ['--host','127.0.0.1','--port',str(PORT),'--served-model-name',MODEL]
    save(directory/'config.json', dict(argv=args, env={k:v for k,v in env.items() if k.startswith('STRATA_NC_') or k.startswith('CUDA_')}))
    r = dict(phase='launching', flags=flags, env_overrides=overrides, kind=kind,
             start_time=time.strftime('%Y-%m-%d %H:%M:%S'), idle_temp_c=temps)
    state['runs'][name] = r
    save(CHECKPOINT, state)
    render()
    print(f'{name} {kind}: {flags} {overrides}', flush=True)
    stop, issues = threading.Event(), []
    with (directory/'engine.log').open('wb') as log:
        proc = sp.Popen(args, cwd=BUILD, env=env, stdout=log, stderr=sp.STDOUT,
                        stdin=sp.DEVNULL, creationflags=sp.CREATE_NEW_PROCESS_GROUP)
        watcher = threading.Thread(target=monitor, args=(proc,directory/'gpu.csv',stop,issues), daemon=True)
        try:
            r.update(pid=proc.pid, phase='loading')
            save(CHECKPOINT, state)
            watcher.start()
            if kind == 'train':
                if proc.wait(timeout=900) or not PROFILE.is_file() or PROFILE.stat().st_size != 114704:
                    raise RuntimeError('Profile training failed, or invalid profile size')
                r['profile_sha256'] = hashlib.sha256(PROFILE.read_bytes()).hexdigest()
            else:
                until = time.monotonic() + 420
                while time.monotonic() < until:
                    if proc.poll() is not None:
                        raise RuntimeError(f'engine exited {proc.returncode} during load')
                    try:
                        h = request(PORT, '/health', timeout=2)
                    except OSError:
                        time.sleep(2)
                        continue
                    if h['status'] != 'ok' or h['gpus'] != 2 or h['max_ctx'] != CTX or h['model'] != MODEL or h['mtp'] != bool(flags.get('mtp',1)):
                        raise RuntimeError(f'Engine health does not match test configuration: {h}')
                    if h['mtp'] and h['mtp_depth'] != flags.get('mtp_depth',2):
                        raise RuntimeError(f'Unexpected draft depth: {h}')
                    if (f'127.0.0.1:{PORT}',proc.pid) not in listeners():
                        raise RuntimeError('Campaign listener does not belong to the spawned engine')
                    save(directory/'health.json',h)
                    break
                else:
                    raise RuntimeError('Startup timeout')
                r['phase'] = 'measuring'
                save(CHECKPOINT, state)
                if kind in ('screen','confirm'):
                    r['metrics'] = metrics(screen(PORT,directory/'samples.json',kind == 'confirm'))
                if kind == 'depth':
                    r['depth_metrics'] = depth_sample(PORT,directory/'depth.json')
                if kind == 'park':
                    park = parking(PORT,directory/'park.json')
                    r['park_metrics'] = dict(passed=park['passed'], reused=park['resumed']['timings']['cache_n'],
                                              cold=park['first']['timings']['prompt_n'], resumed_s=park['resumed']['elapsed_s'])
                if kind in ('bb','bb-final'):
                    r['metrics'] = betterbench(directory, env)
                if kind in ('sanity','bb-final'):
                    r['tools_ok'] = tools(PORT, directory/'tool-roundtrip.json')
                    save(CHECKPOINT, state)
                    r['phase'] = 'deep-recall'
                    save(CHECKPOINT, state)
                    check = deep(PORT,directory/'near-256k.json',TOK,258500)
                    r['near_256k'] = dict(recall=check['recall_ok'], reuse=check['reuse_ok'],
                                          prompt_n=check['recall']['response']['usage']['prompt_tokens'],
                                          timing=check['recall']['timings'], followup=check['followup']['timings'])
                if proc.poll() is not None:
                    raise RuntimeError(f'Engine exited unexpectedly: {proc.returncode}')
            if issues:
                raise RuntimeError('; '.join(issues))
            r['phase'] = 'complete'
        except ScreenInvalid as e:
            if issues or proc.poll() is not None:
                r.update(phase='failed', error=repr(e), telemetry_issues=issues)
                raise
            r.update(phase='invalid', error=repr(e))
        except BaseException as e:
            r.update(phase='failed', error=repr(e), telemetry_issues=issues)
            raise
        finally:
            stop.set()
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=30)
            if watcher.ident is not None:
                watcher.join(timeout=16)
            r['end_time'] = time.strftime('%Y-%m-%d %H:%M:%S')
            save(CHECKPOINT, state)
            render()
    print(f'{name}: {r.get("metrics", r.get("near_256k", r["phase"]))}', flush=True)
    return r


def score(r):
    m = r.get('metrics')
    return .65*m['decode'] + .35*m['long_decode'] if m else float('-inf')


def campaign(state):
    base = run_one(state, 'reference-a')
    if not base.get('metrics'):
        raise RuntimeError('Reference screened invalid; no valid comparison baseline')
    split = max([base, *[run_one(state,n,f) for n,f in SPLITS]],key=score)
    s = split['flags'].get('split',21)
    neighbors = [run_one(state,f'split{x}',{'split':x}) for x in (s-1,s+1)]
    split = max([split,*neighbors],key=score)
    f0 = split['flags']
    draft = max([split, *[run_one(state,n,f0|f) for n,f in DRAFTS]],key=score)
    f1 = draft['flags']
    knobs = [(n,f,e,run_one(state,n,f1|f,e)) for n,f,e in KNOBS]
    PROFILE.parent.mkdir(exist_ok=True)
    run_one(state,'train-profile',f1|dict(expert_profile=str(PROFILE)),kind='train')
    # Freeze training file: HTTP inference does not gracefully unload; a freshly
    # cloned, explicit profile path prevents touching the model directory.
    prof = dict(expert_profile=str(PROFILE))
    knobs.append(('profile',prof,{},run_one(state,'profile',f1|prof)))
    settings, envs = dict(f1), {}
    groups = [('cpu6','cpu12'), ('promote2','promote4'), ('chunk512','chunk256'),
              ('reserve640',), ('overlap-off',), ('lookup4',), ('cpu-f32',), ('profile',)]
    for group in groups:
        n,f,e,r = max((x for x in knobs if x[0] in group),key=lambda x:score(x[3]))
        if score(r) >= score(draft)*1.025 and r['metrics']['prefill'] >= draft['metrics']['prefill']*.85:
            settings.update(f); envs.update(e)
    standalone = max([draft,*[r for _,_,_,r in knobs]],key=score)
    combined = run_one(state,'combined-a',settings,envs,kind='confirm')
    incumbent = max((combined, standalone), key=score)
    ref2 = run_one(state,'reference-b',kind='confirm')
    again = run_one(state,'candidate-b',incumbent['flags'],incumbent['env_overrides'],kind='confirm')
    # Conservative: don't ship a noisy improvement or a long-prompt regression >20%.
    if not ref2.get('metrics'):
        raise RuntimeError('Confirmation reference screened invalid')
    if score(again) < score(ref2)*1.025 or again['metrics']['prefill'] < ref2['metrics']['prefill']*.8:
        winner = ref2
    else:
        winner = again
    dref = run_one(state,'reference-at-65k',kind='depth')['depth_metrics']
    if winner['flags'] or winner['env_overrides']:
        dc = run_one(state,'candidate-at-65k',winner['flags'],winner['env_overrides'],kind='depth')['depth_metrics']
        if (min(dc['prompt_n'],dref['prompt_n']) < 63000 or min(dc['predicted_n'],dref['predicted_n']) < 64 or
            dc['predicted_per_second'] < .97*dref['predicted_per_second'] or dc['prompt_per_second'] < .8*dref['prompt_per_second']):
            winner = ref2
    def bb_valid(m):
        return m['decode_n'] == 5 and m['prefill_n'] == 8 and m['decode'] and m['prefill']
    bb_ref = reference()
    bb_w = bb_ref
    if winner['flags'] or winner['env_overrides']:
        bb_ref = run_one(state, 'reference-betterbench', kind='bb')['metrics']
        bb_w = run_one(state,'candidate-betterbench',winner['flags'],winner['env_overrides'],kind='bb')['metrics']
        if (not bb_valid(bb_ref) or not bb_valid(bb_w) or bb_w['decode'] < .97*bb_ref['decode']
            or bb_w['prefill'] < .8*bb_ref['prefill']):
            state['selection_note'] = 'Reverted to reference after exact BetterBench comparator.'
            winner, bb_w = ref2, bb_ref
    elif not bb_valid(bb_ref):
        bb_ref = bb_w = run_one(state,'reference-betterbench',kind='bb')['metrics']
    state['selected'] = dict(flags=winner['flags'],env_overrides=winner['env_overrides'])
    save(CHECKPOINT,state)
    final = run_one(state,'selected-256k',winner['flags'],winner['env_overrides'],kind='sanity')
    def passes(r, m):
        return bool(r['tools_ok'] and r['near_256k']['recall'] and r['near_256k']['reuse'] and bb_valid(m))
    if not passes(final, bb_w) and (winner['flags'] or winner['env_overrides']):
        fallback = run_one(state,'reference-fallback-256k',kind='sanity')
        if passes(fallback, bb_ref):
            final, bb_w = fallback, bb_ref
            state['selected'] = dict(flags={},env_overrides={})
            state['selection_note'] = 'Reverted to reference after near-256K or tool qualification.'
    state['deployment_gate'] = passes(final, bb_w)
    save(CHECKPOINT,state)
    if state['deployment_gate']:
        s = state['selected']
        run_one(state,'parking-4gb-check',s['flags']|dict(conversation_cache_mib=4096),s['env_overrides'],kind='park')
    state['complete'] = True
    state['phase'] = 'complete'
    save(CHECKPOINT,state)
    manifest_file = ROOT/'manifest.json'
    manifest = json.loads(manifest_file.read_text(encoding='utf-8'))
    manifest.update(status='complete' if state['deployment_gate'] else 'complete-gate-failed',
                    completed_benchmarks=sum(r['phase']=='complete' for r in state['runs'].values()),
                    rejected_configurations=sum(r['phase'] in ('failed','invalid','sanity-failed') for r in state['runs'].values()))
    save(manifest_file,manifest)
    render()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan', action='store_true')
    p.add_argument('--early-sanity', action='store_true', help='Run 258.5K recall and tools on 256K reference before screen')
    a = p.parse_args()
    if a.plan:
        print(json.dumps(dict(baseline=FLAGS, env=NCENV, split=SPLITS, draft=DRAFTS, tuning=KNOBS),indent=2))
        return
    STATE.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    with (STATE/'runner.lock').open('a+b') as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        try:
            signature = dict(binary=hashlib.sha256(EXE.read_bytes()).hexdigest(), context=CTX, gpu=GPU)
            state = json.loads(CHECKPOINT.read_text(encoding='utf-8')) if CHECKPOINT.exists() else {'runs':{},'signature':signature}
            if state['signature'] != signature:
                raise RuntimeError('Campaign binary/context/GPU signature mismatch')
            if any(r['phase'] not in ('complete','invalid','reviewed-invalid') for r in state['runs'].values()):
                raise RuntimeError('Unresolved prior attempt; review checkpoint and live processes')
            if a.early_sanity:
                run_one(state,'reference-256k',kind='sanity')
            campaign(state)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)


if __name__ == '__main__':
    main()
