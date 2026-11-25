"""Reviewed one-time recovery: shared runner writes <run-id>.json; preserve collided runtime.
Does not discard or repeat completed projected baseline. Refuses any unexpected differences.
"""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import socket

ROOT = Path(__file__).resolve().parents[1]
state_path = ROOT / 'state/queue-state.json'
state = json.loads(state_path.read_text())
assert state['phase'] == 'error' and state['current'] is None
assert state['runs']['original-projected']['phase'] == 'complete' and state['runs']['original-projected']['reviewed']
with socket.socket() as sock:
    assert sock.connect_ex(('127.0.0.1',8080)) != 0
frozen = json.loads((ROOT / 'results/frozen-inputs.json').read_text())
source = ROOT / 'configs/private/original-projected.json'
for row in frozen['files'] + frozen['baselines']:
    if Path(row['path']) != source:
        assert hashlib.sha256(Path(row['path']).read_bytes()).hexdigest() == row['sha256'], row['path']
archive = ROOT / 'results/queue-state-profile-collision.json'
if archive.exists():
    assert archive.read_bytes() == state_path.read_bytes()
else:
    shutil.copy2(state_path, archive)
runtime_backup = ROOT / 'configs/private/original-projected.attempt-runtime.json'
if runtime_backup.exists():
    assert runtime_backup.read_bytes() == source.read_bytes()
else:
    shutil.copy2(source, runtime_backup)
cfg = json.loads((ROOT / 'configs/private/original-native-runtime.json').read_text())
for key in ('user_args','args_written','args_derived','launch_set'):
    cfg.pop(key,None)
cfg.update(host='127.0.0.1',port=8080,open_browser=False,cwd=frozen['control'],parallel=1,drafting='mtp',split_engine='off',prompt_cache_spread=False)
cfg.setdefault('env',{}).update(STRATA_ROUTE_PRIOR='0',STRATA_ROUTE_TAIL_SKIP='0',STRATA_MTP_STAGE0='0')
cfg['env']['CUDA_VISIBLE_DEVICES']='0,1'
# The preparation used Windows text mode (CRLF); restore original bytes, not just JSON values.
raw=json.dumps(cfg,indent=2).replace('\n','\r\n').encode('utf-8')
expected=next(r['sha256'] for r in frozen['baselines'] if Path(r['path'])==source)
assert hashlib.sha256(raw).hexdigest()==expected
source.write_bytes(raw)
state.update(phase='paused', recovery='Reviewed shared runtime/base name collision; preserved runtime and error checkpoint; restored byte-identical frozen projected base; future old-full-screen uses distinct ID.')
state.pop('error',None)
state_path.write_text(json.dumps(state,indent=2),encoding='utf-8')
print('Reviewed recovery complete; completed projected measurement retained; frozen hash restored.')
