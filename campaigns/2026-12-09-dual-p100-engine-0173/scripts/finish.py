"""Verify native deployment, publish redacted evidence and push only this campaign."""
import json
from pathlib import Path
import subprocess
import sys
import urllib.request

from prepare import ROOT, REPO, ROAM, ENGINES, SOURCES, bm

STARTUP = ROAM.parent/'Microsoft/Windows/Start Menu/Programs/Startup/strata-start.bat'
MIRROR = REPO/'launchers/Startup-Native-Dual-P100.bat'
PRIVATE = ROOT/'configs/private'


def apply_options(args, extra):
    for i in range(0,len(extra),2):
        flag, value = extra[i:i+2]
        if flag in args:
            args[args.index(flag)+1]=value
        else:
            args.extend((flag,value))


def check_native(cfg):
    models = bm.request('/v1/models',cfg)
    if cfg['model_name'] not in {row['id'] for row in models['data']}:
        raise RuntimeError('Native authenticated model listing differs')
    data = dict(model=cfg['model_name'],messages=[dict(role='user',content='Reply with the single word READY.')],temperature=0,max_tokens=256)
    req = urllib.request.Request('http://127.0.0.1:8080/v1/chat/completions', json.dumps(data).encode(),
                                 {'Authorization':'Bearer '+cfg['api_key'],'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=90) as response:
        result=json.load(response)
    if 'READY' not in (result['choices'][0]['message'].get('content') or '').upper():
        raise RuntimeError('Native authenticated chat did not return READY')


def deploy(state, idle, native, owner, options):
    decision=state['decision']; version=decision['engine']
    sample = decision['selected_runs'][-1]
    bm.save(PRIVATE/'recommended.json',bm.load(PRIVATE/f'{sample}.json'))
    if version=='0.1.72' and not state['original_native']:
        state['deployment']='older engine retained; startup unchanged and service left offline as found'
        return
    idle()
    backups = {path:path.read_bytes() for path in SOURCES.values()}
    backups[STARTUP]=STARTUP.read_bytes()
    (PRIVATE/'original-startup.bat').write_bytes(backups[STARTUP])
    if version!='0.1.72':
        for name,path in SOURCES.items():
            prev=json.loads((PRIVATE/f'original-{name}.json').read_bytes())
            now=json.loads(backups[path]); prev.pop('last_used',None); now.pop('last_used',None)
            if prev!=now:
                raise RuntimeError(f'{name} changed during campaign; refusing to overwrite')
    try:
        if version!='0.1.72':
            for name in ('installed','native-runtime'):
                path=SOURCES[name]; cfg=json.loads(backups[path]); cfg['exe']=str(ENGINES[version]); extra=options[decision['option']]
                for key in ('args','user_args','args_written'):
                    if isinstance(cfg.get(key),list): apply_options(cfg[key],extra)
                bm.save(path,cfg)
            # Use the same overlay guard as the Startup/PowerShell entry point.
        native('start')
        confirmed=owner(version)
        cfg=bm.load(SOURCES['native-runtime'])
        original=json.loads(backups[SOURCES['native-runtime']]); extra=options[decision['option']]
        for key in ('host','port','model_name','api_key','gpu','mtp'):
            if cfg.get(key)!=original.get(key): raise RuntimeError(f'Native {key} changed')
        expected=list(original['args']); apply_options(expected,extra)
        if cfg['args']!=expected: raise RuntimeError('Native runtime arguments changed unexpectedly')
        log=Path(cfg['log']).read_text(encoding='utf-8',errors='replace')
        last=next(line for line in reversed(log.splitlines()) if 'engine started:' in line)
        if not last.endswith(' --serve '+' '.join(cfg['args'])):
            raise RuntimeError('Native effective command differs from runtime arguments')
        check_native(cfg)
        if version!='0.1.72':
            b=backups[STARTUP]; newline=b'\r\n' if b'\r\n' in b else b'\n'
            first,sep,rest=b.partition(newline)
            startup=first+sep+f'rem Verified Qwen CUDA12 engine {version}; options: {decision["option"]}.'.encode()+newline+rest
            STARTUP.write_bytes(startup)
            MIRROR.write_bytes(startup)
        bm.save(ROOT/'results/native-verification.json',dict(engine=version, option=decision['option'], listener=confirmed,
            effective_args_verified=True, authenticated_models=True, authenticated_chat=True, startup_updated=version!='0.1.72'))
        state['deployment']=f'native {version} running; authenticated model listing and chat verified'
    except BaseException:
        # Stop only by preset name, and only if the owned runtime matches the listener/engine.
        from run import inventory
        active=inventory()
        if active['ports']:
            pid=active['ports'][0]
            proc=next((p for p in active['procs'] if p['ProcessId']==pid),{})
            if len(active['ports'])==1 and str(SOURCES['native-runtime']).lower() in (proc.get('CommandLine') or '').lower():
                native('stop')
        for path, data in backups.items(): path.write_bytes(data)
        if MIRROR.exists() and version!='0.1.72': MIRROR.unlink()
        state['deployment']='native verification failed; original files restored'
        raise


def publish(state):
    def call(*args, **kwargs):
        return subprocess.run(args,cwd=REPO,check=True,**kwargs)
    manifest=bm.load(ROOT/'manifest.json'); manifest['recommended_profile']='recommended.json'; bm.save(ROOT/'manifest.json',manifest)
    call(sys.executable,'tools/publish_configs.py','--campaign',ROOT.name)
    call(sys.executable,'tools/launch.py',ROOT.name,'--check')
    entry=f'**Latest measured campaign:** [Qwen engine 0.1.72 → 0.1.73](campaigns/{ROOT.name}/REPORT.md). '
    readme=REPO/'README.md'; text=readme.read_text(encoding='utf-8')
    if entry not in text:
        s=state['decision']; old=s['old']; new=s['tested_new']
        summary=entry+f"{old['decode']:.2f} → {new['decode']:.2f} decode and {old['prefill']:.2f} → {new['prefill']:.2f} prefill tok/s (projection-free). Selected **{s['engine']} / {s['option']}**. {state['deployment']}. The older results below are historical."
        readme.write_text(text.replace('## Current setup at a glance',summary+'\n\n## Previous setup at a glance',1),encoding='utf-8')
    call(sys.executable,'tools/validate_repository.py')
    # Artifacts use synthetic keys. Additionally exclude accidental leaks of real keys from raw evidence.
    needles=set()
    for key in ('installed','native-runtime','native-preset'):
        secret=bm.load(PRIVATE/f'original-{key}.json').get('api_key')
        if secret: needles.add(secret.encode())
    needles.add(bm.load(PRIVATE/'baseline.json')['api_key'].encode())
    for directory in (ROOT/'results', ROOT/'configs/shareable'):
        for p in directory.iterdir():
            if p.is_file() and any(key in p.read_bytes() for key in needles):
                raise RuntimeError(f'Credential detected in {p.name}; not staging or publishing')
    if subprocess.check_output(['git','diff','--cached','--name-only'],cwd=REPO).strip():
        raise RuntimeError('Unrelated staged changes; refusing to commit')
    paths=['README.md',ROOT.relative_to(REPO).as_posix()]
    if MIRROR.is_file(): paths.append(MIRROR.relative_to(REPO).as_posix())
    call('git','add','--',*paths)
    call('git','diff','--cached','--check')
    call('git','commit','-m','Benchmark Strata Qwen 0.1.73 on dual P100s')
    call('git','push','origin','HEAD:main',timeout=120)
