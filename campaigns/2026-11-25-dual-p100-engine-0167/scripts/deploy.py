"""Prepare selected scientific/LAN profiles, or install native preset after explicit review.
No server starts. --apply updates native model/preset only, with another private backup.
"""
import argparse
import copy
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import sys

ROOT = Path(__file__).resolve().parents[1]
LOCAL = Path(os.environ['LOCALAPPDATA']) / 'Strata'
CONTROL = LOCAL / 'components/control/0.1.68'
sys.path.insert(0, str(CONTROL))


def write_new(path, data):
    if path.exists(): raise SystemExit(f'Refusing overwrite: {path}')
    path.write_text(json.dumps(data,indent=2),encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--select', choices=['confirm-pipe-b'], default='confirm-pipe-b')
    parser.add_argument('--apply',action='store_true')
    args = parser.parse_args()
    state = json.loads((ROOT/'state/queue-state.json').read_text())
    if state['phase'] not in ('paused','complete') or state.get('current'):
        raise SystemExit('Queue must be cleanly paused/completed; inspect actual processes too.')
    if any(r['phase']!='complete' or not r.get('reviewed') for r in state['runs'].values()):
        raise SystemExit('All measured runs must be reviewed/complete before deployment.')
    selected = state['runs'][args.select]
    if selected.get('sanity') != {'passed':7,'total':7} or selected.get('cache_smoke') != {'passed':2,'total':2}:
        raise SystemExit('Selected run lacks passing functional/tool/long-context/reuse checks.')
    ready_path = ROOT/'configs/private/recommended.json'
    deployment_path = ROOT/'configs/private/deployment-projected-base.json'
    if not args.apply:
        cfg = json.loads((ROOT/f'configs/private/{args.select}.json').read_text())
        for key in ('user_args','args_written','args_derived','launch_set'): cfg.pop(key,None)
        cfg.update(host='127.0.0.1',port=8080,open_browser=False)
        cfg['log']=str(ROOT/'results/recommended.engine.log')
        assert '0.1.67-' in cfg['exe'] and not any('cvec' in a or 'control-vector' in a for a in cfg['args'])
        write_new(ready_path,cfg)
        deployment=copy.deepcopy(cfg)
        original=json.loads((ROOT/'configs/private/original-projected.json').read_text())
        for flag,count in (('--control-vector-scaled',1),('--control-vector-layer-range',2),('--cvec-mode',1),('--cvec-dir',1)):
            at=original['args'].index(flag)
            deployment['args']+=original['args'][at:at+count+1]
        deployment.update(host='0.0.0.0',port=8080)
        deployment['log']=str(ROOT/'state/native-deployment.engine.log')
        assert deployment['api_key']==original['api_key']
        write_new(deployment_path,deployment)
        manifest=json.loads((ROOT/'manifest.json').read_text())
        manifest['recommended_profile']='recommended.json'
        (ROOT/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
        print('Scientific recommendation and separate original-projection deployment profiles prepared; installed native profile unchanged.')
        return
    if (ROOT/'results/native-deployment-install.json').exists():
        raise SystemExit('Native deployment was already installed; inspect the recorded checkpoint, do not repeat.')
    with socket.socket() as sock:
        if sock.connect_ex(('127.0.0.1',8080))==0:
            raise SystemExit('Port8080 occupied: stop the verified test server first; nothing stopped.')
    from strata_cli.launch import store
    from strata_cli.launch.settings import LaunchSettings
    from strata_cli.launch.catalog import Catalog
    from strata_cli.launch.runner import derive_config, cards_for_launch, desc_matches, files_present, write_private
    from strata_control import tune_knobs,user_args
    cfg=json.loads(deployment_path.read_text())
    original_preset=json.loads((ROOT/'configs/private/original-native-preset.json').read_text())
    extra=dict(original_preset.get('extra') or {})
    extra.update(cfg['env'])
    extra['--prefill-pipe']='1'
    extra['--prompt-cache-spread']='on'
    # Only the selected new options survive. No rejected experiment gets inherited.
    for key in ('STRATA_PATTN_SM60','STRATA_DOWN_WS','STRATA_ARENA_PIN_GIB','STRATA_PREFILL_CPU_SHARE_AUTO','STRATA_POOL_DEP'):
        extra.pop(key,None)
        if key in cfg['env']: extra[key]=cfg['env'][key]
    original_preset.update(extra=extra,drafting='mtp',split_engine='off',tune='skip',tune_allow_small=False,
                           tuned_preset=None,tuned_at='2026-11-25',api_key=cfg['api_key'],gpus=[0,1],gpu_roles=None,
                           mtp='on',context=262144,kv='int8',parallel=1,access='lan',port=8080)
    settings=LaunchSettings.from_dict(original_preset)
    catalog=Catalog()
    base=catalog.installed_config(catalog.tag_of('qwen','IQ3_S'))
    if base is None or files_present(cfg): raise SystemExit('Installed base or model files missing; refusing setup/download.')
    derived=derive_config(cfg,settings,bool_flags=tune_knobs.BOOL_FLAGS,gpus=cards_for_launch(settings,catalog,base=cfg))
    user_args.apply(derived)
    for flag,value in (('--layer-split','24'),('--pipeline-windows','2'),('--max-context','262144'),('--prefill-pipe','1')):
        assert derived['args'][derived['args'].index(flag)+1]==value
    assert derived['gpu']==[0,1] and derived['exe']==cfg['exe'] and derived['api_key']==cfg['api_key']
    assert '--prompt-cache-spread' in derived['args'] and '--control-vector-scaled' in derived['args']
    assert derived['env']['STRATA_ROUTE_TAIL_SKIP']==derived['env']['STRATA_ROUTE_PRIOR']=='0'
    backup=ROOT/'configs/private'/('before-native-0167-'+datetime.now().strftime('%Y%m%d-%H%M%S'))
    backup.mkdir(exist_ok=False)
    shutil.copy2(base,backup/'installed-model.json')
    preset_file=store.preset_dir()/'dual-p100-tuned-256k.json'
    shutil.copy2(preset_file,backup/'native-preset.json')
    write_private(base,cfg)
    if not desc_matches(catalog.strata.describe_config(base),settings):
        shutil.copy2(backup/'installed-model.json',base)
        raise SystemExit('Native choices mismatch; restored model base.')
    store.save(settings)
    record=dict(selected_run=args.select,engine=cfg['exe'],control=str(CONTROL),backup=str(backup),
                model_config=str(base),preset_name=settings.name,projection=True,
                ready_sha256=hashlib.sha256(ready_path.read_bytes()).hexdigest())
    write_new(ROOT/'results/native-deployment-install.json',record)
    print('Native default preset installed: engine0.1.67, balanced prefill, spread cache; LAN/usual key/original projection retained.')
    print('Normal command unchanged: strata launch. Startup/default-selector unchanged.')


if __name__=='__main__': main()
