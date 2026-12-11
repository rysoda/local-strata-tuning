"""Summarize, install a manual-only run profile and publish only this campaign."""
import os
from pathlib import Path
import subprocess as sp
import sys

from run import bm, REPO, ROOT, PRIVATE, RESULTS, SOURCE_PRESET, ENGINE

MANIFEST=ROOT/'manifest.json'
PROFILE_NAME='q4-ultra-pascal-tuned-256k'
PROFILE=Path(os.environ['APPDATA'])/f'Strata/profiles/{PROFILE_NAME}.json'
SOURCE=bm.LOCAL/f'tuning/{PROFILE_NAME}.json'


def report(state):
    m=bm.load(MANIFEST)
    m.update(status=state['phase'],completed_phase=state['phase'] if state['phase']=='complete' else None,
             completed_benchmarks=sum(r.get('phase')=='complete' for r in state['runs'].values()),
             rejected_configurations=sum(r.get('phase') in ('failed','invalid','sanity-failed') for r in state['runs'].values()))
    if m['status']=='complete': m['recommended_profile']='recommended.json'
    if (RESULTS/'capture.json').exists():
        c=bm.load(RESULTS/'capture.json'); h=c['host']
        m['hardware'].update(cpu=h['CPU'],ram_gib=round(h['TotalPhysicalMemory']/2**30,1))
        m['software'].update(os=f"Windows build {c['windows']}",betterbench=c['betterbench'])
    bm.save(MANIFEST,m)
    lines=['# Qwen4 Ultra on Pascal', '',f"Campaign status: **{state['phase']}**.", '',
           'Ultra `.strata`, Q8_0 PLE, 256K max context, int8 KV, full routing, high default effort, pictures and Loop off. Stock standalone `strata-q4-lite` 0.1.77 (CUDA 12), Control 0.1.78. [Research and selection criteria](PLAN.md).', '',
           'Two Tesla P100 16 GiB TCC cards on PCIe 3 x8 are present; the standalone engine uses one. The 1080 Ti display card is excluded. No target precision, context or reasoning tradeoffs were tested.', '',
           'Native Ultra was started by Strata before the test and stopped after verifying its owner. The benchmark starts isolated localhost copies; the original presets and Windows Startup are left unchanged.', '',
           '| Run | Decode tok/s | 16K-target prefill tok/s | Smokes | GPU / min free MiB / peak °C | Status |',
           '|---|---:|---:|---|---|---|']
    def fmt(x): return '—' if x is None else f'{x:.2f}'
    for key,r in state['runs'].items():
        h=r.get('hardware',{}); q=r.get('sanity'); b=r.get('metrics',{})
        dev=bm.load(RESULTS/f'{key}.definition.json').get('card')
        card=h.get(str(dev),{})
        res=f"{dev} / {card['min_free_mib']} / {card['peak_c']}" if card else str(dev)
        status=r.get('ineffective') or r['phase']
        lines.append(f"| {key} | {fmt(b.get('decode'))} | {fmt(b.get('prefill'))} | {str(q['passed'])+'/'+str(q['total']) if q else '—'} | {res} | {status} |")
    actual=[]; cached=[]
    for key,r in state['runs'].items():
        raw=RESULTS/f'{key}.json'
        if r.get('reviewed') and raw.is_file():
            for row in bm.load(raw).get('prefill',[]):
                actual.extend(v for v in row.get('prompt_tokens',[]) if v is not None)
                cached.extend(v for v in row.get('cached_tokens',[]) if v is not None)
    if actual:
        lines+=['',f'16K-target runs used {min(actual):,}–{max(actual):,} actual prompt tokens; BetterBench reports prompt tokens divided by stream time to first token. Maximum reported prompt reuse: {max(cached):,} tokens.' if cached else f'16K-target runs used {min(actual):,}–{max(actual):,} actual prompt tokens; BetterBench reports prompt tokens divided by stream time to first token. No cached-token field in samples.']
    if 'decision' in state:
        d=state['decision']; ref=d['reference']; chosen=d['selected']
        lines+=['',f"Reference confirmation, mean of run medians: **{ref['decode']:.2f} decode / {ref['prefill']:.2f} prefill tok/s**."]
        if 'candidate' in d:
            cand=d['candidate']; pc=[(r-1)*100 for r in d['ratios']]
            lines+=[f"Challenger `{state['challenger']}` confirmation: **{cand['decode']:.2f} decode / {cand['prefill']:.2f} prefill tok/s** ({pc[0]:+.1f}% / {pc[1]:+.1f}%)."]
        config=bm.load(PRIVATE/f'{chosen}.json')
        tuned=[f'{a} {b}' for a,b in zip(config['args'],config['args'][1:]) if a in ('--device','--chunk','--spec','--vram-reserve')]
        if config.get('qwen4_mtp_mode')=='off' or not config.get('qwen4_mtp'): tuned+=['MTP off']
        params=', '.join([f"physical GPU {config['gpu']}",*tuned])
        lines+=['',f"Selection: **{chosen}** ({params})."]
        for label in dict.fromkeys(('ref-a',chosen)):
            raw=RESULTS/f'{label}.sanity.json'
            if raw.is_file():
                s=bm.load(raw)
                last=s['checks'][-1]
                n=last.get('response',{}).get('usage',{}).get('prompt_tokens',0)
                lines.append(f"- `{label}`: {s['passed']}/{s['total']} smokes, including {n:,} actual API prompt tokens in the longest recall test.")
        if state['phase']=='complete':
            lines+=['',f'Manual serving profile `{PROFILE_NAME}` registered with Control (`strata profile`). From PowerShell:', '', '```powershell',
                    r'$env:STRATA_NO_PRESET="1"',f'strata serve --profile {PROFILE_NAME} --host 127.0.0.1 --port 8080', '```',
                    '', 'No startup entry, default change or automatic launch was made. Stop a server already on 8080 before starting the manual profile.']
    if state.get('error'): lines+=['',f"Paused for review: {state['error']}"]
    if state.get('publish_error'): lines+=['',f"Publication: {state['publish_error']}"]
    lines+=['','BetterBench quick results are descriptive screens, not significance claims. Raw benchmark JSON retains all timings, errors and actual token counts. Smoke tests check structured answers, tools and recall, not comprehensive quality equivalence. Generated code is not executed.']
    (ROOT/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')


def finish(state):
    selected=state['decision']['selected']
    cfg=bm.load(PRIVATE/f'{selected}.json')
    cfg['log']=str(bm.LOCAL/'runtime/q4-ultra-pascal-tuned-256k.engine.log')
    assert cfg['exe']==str(ENGINE) and cfg['host']=='127.0.0.1'
    if SOURCE_PRESET.read_bytes()!=(PRIVATE/'original-preset.json').read_bytes(): raise RuntimeError('Original preset changed')
    if PROFILE.exists() or SOURCE.exists(): raise RuntimeError('Refusing to overwrite an existing tuned profile')
    bm.save(PRIVATE/'recommended.json',cfg)
    from run import ps
    ps(f'$env:STRATA_NO_PRESET="1"; strata serve --profile "{PRIVATE / "recommended.json"}" --host 127.0.0.1 --port 8080 --plan; exit $LASTEXITCODE',90)
    with SOURCE.open('x',encoding='utf-8') as f:
        import json
        json.dump(cfg,f,indent=2)
    ps(f'strata profile create {PROFILE_NAME} --from-config "{SOURCE}"; exit $LASTEXITCODE',90)
    ps(f'strata profile validate {PROFILE_NAME}; exit $LASTEXITCODE',90)
    ps(f'$env:STRATA_NO_PRESET="1"; strata serve --profile {PROFILE_NAME} --host 127.0.0.1 --port 8080 --plan; exit $LASTEXITCODE',90)
    state['phase']='complete'
    state['manual_profile_installed']=True
    print('Manual-only profile installed:',PROFILE,flush=True)


def publish():
    import run
    state=bm.load(run.STATE)
    if state['phase']!='complete': raise RuntimeError('Refusing final publication of incomplete measurements')
    def cmd(*args,timeout=240): return sp.run(args,cwd=REPO,check=True,timeout=timeout,env=dict(os.environ,GIT_TERMINAL_PROMPT='0'))
    def git_text(*args): return sp.check_output(['git',*args],cwd=REPO,text=True,timeout=30).strip()
    if git_text('branch','--show-current')!='main' or git_text('diff','--cached','--name-only'):
        raise RuntimeError('Expected main and an untouched index for autonomous publication')
    cmd(sys.executable,'tools/publish_configs.py','--campaign',ROOT.name)
    report(state); run.checkpoint(state)
    cmd(sys.executable,'tools/validate_repository.py')
    cmd('git','add','--',str(ROOT.relative_to(REPO)))
    lines=git_text('diff','--cached','--name-only').splitlines()
    if not lines or any(not k.startswith('campaigns/'+ROOT.name+'/') or '/private/' in k for k in lines):
        raise RuntimeError('Unexpected staged paths; refusing commit')
    cmd('git','diff','--cached','--check','--','README.md',f'{ROOT.relative_to(REPO).as_posix()}/*.md',f'{ROOT.relative_to(REPO).as_posix()}/scripts/*.py')
    cmd('git','commit','-m','Tune Qwen4 Ultra on Pascal with Strata 0.1.77')
    cmd('git','push','origin','HEAD:main')


if __name__=='__main__': publish()
