"""One-time reviewed test-design exclusion, preserving failed reuse result and raw samples.
Core benchmark + all seven quality smokes completed successfully; the optional prefix
was 16075 tokens, below the first periodic16384 checkpoint, so editing its question
cannot reuse the only end checkpoint. This is not evidence of a caching-engine bug.
"""
import importlib.util
import json
from pathlib import Path
import shutil
import socket

ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'state/queue-state.json'
state=json.loads(path.read_text())
assert state['phase']=='error' and state['current']=='confirm-new-reference'
r=state['runs']['confirm-new-reference']
assert r['phase']=='sanity-failed' and r['sanity']=={'passed':7,'total':7}
assert r['cache_smoke']=={'passed':1,'total':2}
raw=json.loads((ROOT/'results/confirm-new-reference.sanity.cache.json').read_text())
assert raw['checks'][0]['response']['usage']['prompt_tokens']<16384
assert raw['checks'][1]['response']['usage']['prompt_tokens']<16384
assert all('CYPRESS-517' in check['response']['choices'][0]['message']['content'] for check in raw['checks'])
assert raw['checks'][1]['response']['timings']['cache_n']==0
with socket.socket() as sock: assert sock.connect_ex(('127.0.0.1',8080))!=0
archive=ROOT/'results/queue-state-cache-test-design.json'
if archive.exists():
    assert archive.read_bytes()==path.read_bytes()
else:
    shutil.copy2(path,archive)
r['phase']='complete'
r['cache_smoke_exclusion']='Invalid optional reuse expectation: prefix16075<16384 checkpoint interval, only an end snapshot; edited question falls before it. Raw1/2 result preserved. Core7/7 quality and valid speed measurements retained. Corrected future test uses36000-word prefix across two periodic checkpoints.'
spec=importlib.util.spec_from_file_location('campaign_runner',ROOT/'scripts/run.py')
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
runner.inspect('confirm-new-reference',runner.ARMS['confirm-new-reference'],state)
state.update(phase='paused',current=None,recovery_cache_test=r['cache_smoke_exclusion'])
state.pop('error',None)
runner.checkpoint(state)
print('Retained valid benchmark and7/7 core quality; optional invalid cache-test expectation excluded with raw failure preserved.')
