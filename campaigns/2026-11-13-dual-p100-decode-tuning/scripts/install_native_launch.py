"""Install the existing deployment as a native launch preset, with private backups.
Run with the installed Terminal Python. No downloads, benchmarks or server starts.
"""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
from datetime import datetime

CAMPAIGN = Path(__file__).resolve().parents[1]
REPO = CAMPAIGN.parents[1]
TERMINAL = Path(os.environ['LOCALAPPDATA']) / 'Strata/terminal/current'
# strata.py hands over to the active Control; use that same version's preset schema.
control_root = Path(os.environ['LOCALAPPDATA']) / 'Strata/components/control'
active = json.loads((control_root / 'active.json').read_text(encoding='utf-8'))
sys.path.insert(0, str(control_root / active['folder']))
spec = importlib.util.spec_from_file_location('network_deployment', CAMPAIGN / 'scripts/launch_network.py')
network = importlib.util.module_from_spec(spec)
spec.loader.exec_module(network)


def main():
    from strata_cli.launch.catalog import Catalog
    from strata_cli.launch import store
    from strata_cli.launch.settings import LaunchSettings
    from strata_cli.launch.runner import desc_matches, files_present, derive_config, cards_for_launch, write_private
    from strata_control import tune_knobs

    _, _, cfg = network.resolve()
    catalog = Catalog()
    base = catalog.installed_config(catalog.tag_of('qwen', 'IQ3_S'))
    if base is None:
        raise SystemExit('Installed IQ3_S model config not found; refusing setup/download.')
    # No stale user_args/args_written, no automatic layer placement or new drafter.
    cfg.update(gpu=[0, 1], gpus_asked=True, layer_split='24', mtp=True,
               drafting='mtp', split_engine='off', prompt_cache_spread=False)
    cfg.pop('gpu_roles', None)
    cfg.pop('gpu_cards', None)
    cfg['log'] = str(base.with_suffix('.log'))
    extra = dict(cfg.get('env') or {})
    for flag in ('--layer-split', '--pipeline-windows', '--vram-reserve-mib', '--vram-reserve-later-mib',
                 '--kv-resident', '--spec', '--spec-min-p', '--prefill', '--pool-tasks', '--adapt-every'):
        if flag in cfg['args']:
            extra[flag] = cfg['args'][cfg['args'].index(flag) + 1]
    extra['--trim-stage-weights'] = 'on'
    settings = LaunchSettings.from_dict(dict(
        name='Dual P100 Tuned 256K', family='qwen', model='IQ3_S', context=262144,
        kv='int8', vision='cpu', mtp='on', drafting='mtp', split_engine='off',
        gpus=[0, 1], parallel=1, access='lan', port=8080, api_key=cfg['api_key'],
        tune='skip', tune_allow_small=False, extra=extra))
    # Refuse anything that would send native launch through setup.py again.
    desc = catalog.strata.describe_config  # reads a config; never starts an engine
    missing = files_present(cfg)
    if missing:
        raise SystemExit(f'Required model files missing: {missing}')
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    backup = CAMPAIGN / 'configs/private' / f'before-native-launch-{stamp}'
    backup.mkdir(parents=True, exist_ok=False)
    shutil.copy2(base, backup / 'installed-model.json')
    saved_preset = store.preset_dir() / 'dual-p100-tuned-256k.json'
    if saved_preset.exists():
        shutil.copy2(saved_preset, backup / 'launch-preset.json')
    write_private(base, cfg)
    if not desc_matches(desc(base), settings):
        shutil.copy2(backup / 'installed-model.json', base)
        raise SystemExit('Native model choices do not match; restored model config.')
    saved = store.save(settings)
    # Validate the native derivation, including its card ordering, without serving.
    derived = derive_config(cfg, saved, bool_flags=tune_knobs.BOOL_FLAGS,
                            gpus=cards_for_launch(saved, catalog, base=cfg))
    assert derived['gpu'] == [0, 1]
    assert derived['drafting'] == 'mtp' and derived['split_engine'] == 'off'
    assert '--prompt-cache-spread' not in derived['args']
    for flag, value in (('--layer-split', '24'), ('--pipeline-windows', '2'), ('--max-context', '262144')):
        assert derived['args'][derived['args'].index(flag)+1] == value
    assert derived['api_key'] == cfg['api_key']
    assert derived['env']['STRATA_MTP_STAGE0'] == '0'
    assert '--control-vector-scaled' in derived['args']
    # New Control stamps fresh argument metadata; validate the effective merge, not its absence.
    from strata_control import user_args
    user_args.apply(derived)
    for flag, value in (('--layer-split', '24'), ('--pipeline-windows', '2')):
        assert derived['args'][derived['args'].index(flag)+1] == value
    installed_ps = Path(os.environ['LOCALAPPDATA']) / 'Strata/tuning/Strata-Default.ps1'
    installed_ps.parent.mkdir(parents=True, exist_ok=True)
    if installed_ps.exists():
        shutil.copy2(installed_ps, backup / 'Strata-Default.ps1')
    shutil.copy2(REPO / 'launchers/Strata-Default.ps1', installed_ps)
    # Both Windows PowerShell and PowerShell 7, all hosts; preserve unrelated profile content.
    documents = Path.home() / 'Documents'
    line = ". (Join-Path $env:LOCALAPPDATA 'Strata\\tuning\\Strata-Default.ps1')"
    for folder in ('WindowsPowerShell', 'PowerShell'):
        profile = documents / folder / 'profile.ps1'
        profile.parent.mkdir(parents=True, exist_ok=True)
        text = profile.read_text(encoding='utf-8-sig') if profile.exists() else ''
        if line not in text:
            if profile.exists():
                shutil.copy2(profile, backup / f'{folder}-profile.ps1')
            profile.write_text(text + '\n# Default native Strata launch (dual P100 tuning).\n' + line + '\n', encoding='utf-8-sig')
    startup = Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs/Startup/strata-start.bat'
    if startup.exists():
        shutil.copy2(startup, backup / 'strata-start.bat')
    shutil.copy2(REPO / 'launchers/Startup-Dual-P100-Tuned.cmd', startup)
    print('Installed native preset: Dual P100 Tuned 256K; model/derivation verified; no server started.')
    print(f'Private rollback backups: {backup}')


if __name__ == '__main__':
    main()
