"""One-time isolated baselines; captures are required and never overwritten."""
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def save(path, data):
    if path.exists():
        raise SystemExit(f'Refusing overwrite: {path}')
    path.write_text(json.dumps(data, indent=2), encoding='utf-8')


def main():
    capture = json.loads((ROOT / 'results/capture.json').read_text())
    original = json.loads((ROOT / 'configs/private/original-native-runtime.json').read_text())
    for key in ('user_args', 'args_written', 'args_derived', 'launch_set'):
        original.pop(key, None)
    original.update(host='127.0.0.1', port=8080, open_browser=False, cwd=capture['control'], parallel=1,
                    drafting='mtp', split_engine='off', prompt_cache_spread=False)
    original.setdefault('env', {}).update(STRATA_ROUTE_PRIOR='0', STRATA_ROUTE_TAIL_SKIP='0', STRATA_MTP_STAGE0='0')
    # Explicitly exclude the display card, preserving CUDA0/1 hardware order.
    original['env']['CUDA_VISIBLE_DEVICES'] = '0,1'
    save(ROOT / 'configs/private/original-projected.json', original)
    baseline = copy.deepcopy(original)
    a = baseline['args']
    for flag, count in (('--control-vector-scaled', 1), ('--control-vector-layer-range', 2), ('--cvec-mode', 1), ('--cvec-dir', 1)):
        if a.count(flag) != 1:
            raise SystemExit(f'Projection flags changed: {flag}')
        at = a.index(flag)
        del a[at:at+count+1]
    save(ROOT / 'configs/private/old-full.json', baseline)
    baseline['exe'] = capture['engine']
    save(ROOT / 'configs/private/baseline.json', baseline)
    frozen = copy.deepcopy(capture)
    frozen['baselines'] = [{'path': str(p), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                           for p in (ROOT / 'configs/private').glob('*.json')]
    save(ROOT / 'results/frozen-inputs.json', frozen)
    manifest = json.loads((ROOT / 'manifest.json').read_text())
    manifest.update(status='paused', hardware=dict(gpu=['P100 16GB TCC GPU0 bab5c751', 'P100 16GB TCC GPU1 3b23cf72'],
                    cpu='Intel Core i5-11400F 6C/12T', ram_gib=63.89, pcie='PCIe 3.0 x8/x8; GTX1080Ti display card excluded'),
                    software=dict(engine='0.1.67 CUDA12; separate 0.1.59 upgrade references',control='0.1.68',betterbench='0.6.1',os='Windows11 26300; NVIDIA576.57'),
                    model=dict(name='qwen3.8-flash-next-iq3_s',context=262144,kv='int8',kv_resident=32768),
                    report='REPORT.md',resume_script='scripts/run.py',related_campaigns=['2026-11-13-dual-p100-decode-tuning'])
    (ROOT / 'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    state = dict(phase='paused',current=None,runs={})
    (ROOT / 'state/queue-state.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
    print('Isolated projected/old-full/new-full profiles frozen. No installed profile changed; no server started.')


if __name__ == '__main__':
    main()
