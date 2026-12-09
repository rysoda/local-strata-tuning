"""Freeze an engine-only comparison and privately back up the running deployment."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
sys.path.insert(0, str(REPO / 'tools'))
import benchmark as bm

LOCAL = Path(os.environ['LOCALAPPDATA']) / 'Strata'
ROAM = Path(os.environ['APPDATA']) / 'Strata'
CONTROL = LOCAL / 'components/control/0.1.78'
ENGINES = {v: LOCAL / f'components/engine/{v}-windows-x86_64-cuda-cuda12/strata.exe' for v in ('0.1.72', '0.1.73')}
PRESET = 'Dual P100 Tuned 256K'
SOURCES = {'installed': LOCAL / 'install/strata-iq3_s.json', 'native-runtime': LOCAL / 'launch/dual-p100-tuned-256k.json', 'native-preset': ROAM / 'launch-presets/dual-p100-tuned-256k.json'}
GPU_QUERY = 'index,uuid,name,memory.total,driver_model.current,driver_version,pcie.link.gen.current,pcie.link.width.current'


def gpu():
    return subprocess.check_output(['nvidia-smi', '--query-gpu='+GPU_QUERY, '--format=csv,noheader,nounits'], text=True, timeout=15).strip()


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    private, results = ROOT/'configs/private', ROOT/'results'
    if list(private.iterdir()) or list(results.iterdir()):
        raise RuntimeError('Preparation is one-time; preserve/review existing evidence')
    cfg = json.loads((REPO/'campaigns/2026-11-25-dual-p100-engine-0167/configs/shareable/recommended.json').read_bytes())
    cfg.update(exe=str(ENGINES['0.1.72']), cwd=str(CONTROL), api_key='sk-strata-'+secrets.token_hex(24), log=str(results/'unused-base.engine.log'), draft_costs=False)
    profile = CONTROL/'data/expert-profile.bin'
    # Keep the original data content fixed across both arms, even if Control ships a replacement.
    args = cfg['args']
    prior_profile = LOCAL/'components/control/0.1.72/data/expert-profile.bin'
    profile = profile if sha(profile) == sha(prior_profile) else prior_profile
    args[args.index('--expert-profile')+1] = str(profile)
    cfg['vision']['exe'] = str(ENGINES['0.1.72'].with_name('strata-vision.exe'))
    assert not any('control-vector' in arg or 'projection' in arg for arg in args)
    def param(flag): return Path(args[args.index(flag)+1])
    files = [*ENGINES.values(), CONTROL/'python/python.exe', CONTROL/'serve/server.py', profile, Path(cfg['vision']['exe']), bm.BB, bm.WORKLOAD, Path(__file__), ROOT/'scripts/run.py', ROOT/'scripts/finish.py', ROOT/'scripts/sanity_combo.py', ROOT/'scripts/sanity256.py', REPO/'tools/benchmark.py', REPO/'tools/sanity.py']
    model = [param('--native'), param('--ple-gguf'), Path(cfg['vision']['mmproj'])]
    for folder in (param('--pack'), param('--mtp')):
        model.extend(sorted(p for p in folder.rglob('*') if p.is_file()))
    betterbench = subprocess.check_output([str(bm.BB), '--version'], text=True, timeout=20).strip()
    assert betterbench == 'BetterBench 0.6.1', betterbench
    topology = gpu()
    assert all(row.split(',')[1].strip().startswith(prefix) and row.endswith(', 3, 8') for row, prefix in zip(topology.splitlines()[:2], ('GPU-bab5c751', 'GPU-3b23cf72'), strict=True)), topology
    public_help = {}
    for version, exe in ENGINES.items():
        p = subprocess.run([str(exe), '--help'], capture_output=True, text=True, timeout=25)
        public_help[version] = p.stdout + p.stderr
        assert all(flag in public_help[version] for flag in ('--prefill-pipe','--prompt-cache-spread','--pipeline-windows','--trim-stage-weights'))
    for name,p in SOURCES.items():
        (private/f'original-{name}.json').write_bytes(p.read_bytes())
    baseline = private/'baseline.json'
    bm.save(baseline, cfg)
    bm.save(results/'capture.json', dict(topology=topology, gpu_columns=GPU_QUERY, betterbench=betterbench, control=str(CONTROL), installed_engine=bm.load(SOURCES['installed'])['exe'], windows=sys.getwindowsversion().build,
        host=json.loads(subprocess.check_output(['powershell.exe','-NoProfile','-Command','[pscustomobject]@{CPU=(Get-CimInstance Win32_Processor).Name;RAM=(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory} | ConvertTo-Json'], text=True, timeout=20)),
        static={str(p):sha(p) for p in files+[baseline]}, large_inputs={str(p):[p.stat().st_size,p.stat().st_mtime_ns] for p in model},
        installed_snapshots={name:sha(private/f'original-{name}.json') for name in SOURCES}))
    for version,text in public_help.items():
        (results/f'engine-{version}.help.txt').write_text(text, encoding='utf-8')
    print('Captured topology, frozen inputs and private deployment backups; no inference started.')


if __name__ == '__main__':
    main()
