"""One-time final checkpoint: require complete evidence and verified live native user deployment."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import time

ROOT=Path(__file__).resolve().parents[1]
state_path=ROOT/'state/queue-state.json'
state=json.loads(state_path.read_text())
assert state['phase']=='paused' and state['current'] is None
assert len(state['runs'])==16 and all(r['phase']=='complete' and r.get('reviewed') for r in state['runs'].values())
for name in ('confirm-new-reference','confirm-pipe-b'):
    assert state['runs'][name]['sanity']=={'passed':7,'total':7}
assert state['runs']['confirm-pipe-b']['cache_smoke']=={'passed':2,'total':2}
validation=json.loads((ROOT/'results/native-deployment-validation.json').read_text())
assert validation['key_unchanged'] and validation['unauthenticated_models_status']==401
assert validation['metrics']['engine']['version']=='0.1.67'
query='Get-CimInstance Win32_Process | Where-Object { $_.Name -match "^(python|strata.*|betterbench).*\\.exe$" } | Select-Object ProcessId,ParentProcessId,Name,CommandLine | ConvertTo-Json'
processes=json.loads(subprocess.check_output(['powershell.exe','-NoProfile','-Command',query],text=True))
engines=[p for p in processes if p['Name']=='strata.exe']
old_engine=next(p for p in validation['processes'] if p['Name']=='strata.exe')
assert len(engines)==1 and engines[0]['ProcessId']==old_engine['ProcessId']
assert '0.1.67-windows-x86_64-cuda-cuda12' in engines[0]['CommandLine']
assert not any('betterbench' in p['Name'].lower() or str(ROOT/'configs/private') in p.get('CommandLine','') for p in processes)
assert any('strata.py' in p.get('CommandLine','') and 'launch --preset' in p['CommandLine'] for p in processes)
capture=json.loads((ROOT/'results/capture.json').read_text())
for row in capture['originals']:
    if row['backup'] in ('original-launch-profile.json','original-startup.bat','original-default.ps1'):
        assert hashlib.sha256(Path(row['path']).read_bytes()).hexdigest()==row['sha256'],row['path']
for row in capture['files']:
    assert hashlib.sha256(Path(row['path']).read_bytes()).hexdigest()==row['sha256'],row['path']
for row in capture['model_files']:
    st=Path(row['path']).stat()
    assert (st.st_size,st.st_mtime_ns)==(row['size'],row['mtime_ns'])
record=dict(finished=time.strftime('%Y-%m-%d %H:%M:%S'),completed_benchmarks=16,
            selected_run='confirm-pipe-b',test_processes_stopped=True,native_user_deployment_running=True,
            native_ui_attached_without_restart=True,processes=processes,original_key_startup_selector_preserved=True,
            software_hashes_model_metadata_unchanged=True)
output=ROOT/'results/completion.json'
assert not output.exists()
output.write_text(json.dumps(record,indent=2),encoding='utf-8')
state.update(phase='complete',current=None,finished=record['finished'],selected_run='confirm-pipe-b',
             recommended_profile='recommended.json',test_processes_stopped=True,native_user_deployment_running=True)
manifest=json.loads((ROOT/'manifest.json').read_text())
manifest.update(status='complete',completed_phase='complete',recommended_profile='recommended.json',
                completed_benchmarks=16,rejected_configurations=0,reviewed_run_pauses=2)
(ROOT/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
spec=importlib.util.spec_from_file_location('campaign_runner',ROOT/'scripts/run.py')
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
runner.checkpoint(state)
print('Campaign complete:16 valid benchmarks; quality7/7 each, candidate reuse2/2; no test jobs; native0.1.67 user server/UI running.')
