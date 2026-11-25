"""User-requested LAN + existing projection deployment; not a benchmark profile.
--check validates paths/key without writing files or starting the server.
Never modifies the projection-free recommendation, original preset or Startup itself.
"""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT.parents[1]
sys.path.insert(0,str(REPO/'tools'))
import launch


def resolve():
    root,control,cfg=launch.resolve(ROOT.name)
    # Use the usual installed key, not a new key or a command-line argument.
    installed=Path(os.environ['LOCALAPPDATA'])/'Strata/launch/iq3_s-128k.json'
    original=json.loads(installed.read_text(encoding='utf-8'))
    key=original.get('api_key')
    if not isinstance(key,str) or not key.strip() or key.strip().lower() in ('none','<redacted>'):
        raise SystemExit('Refusing network binding without the existing installed API key.')
    cfg['api_key']=key
    a=cfg['args']
    if '--expert-profile' in a:
        at=a.index('--expert-profile')+1
        profile=Path(a[at])
        if not profile.is_file():
            replacement=control/'data'/profile.name
            if not replacement.is_file():
                raise SystemExit(f'Expert profile not found: {profile}; also checked {replacement}')
            a[at]=str(replacement)
            print(f'Expert profile path repaired for this launch: {replacement}')
    if any('control-vector' in v or 'cvec' in v for v in a):
        raise SystemExit('Scientific recommendation unexpectedly has projection; inspect before launch.')
    # Copy the exact existing vector, strength, layer range and mode.
    source=original.get('args',[])
    for flag,count in (('--control-vector-scaled',1),('--control-vector-layer-range',2),('--cvec-mode',1),('--cvec-dir',1)):
        if source.count(flag)!=1:
            raise SystemExit('Existing projection flags missing/ambiguous; no substitute vector selected.')
        at=source.index(flag)
        group=source[at:at+count+1]
        if len(group)!=count+1 or any(v.startswith('--') for v in group[1:]):
            raise SystemExit('Invalid installed projection arguments.')
        a.extend(group)
    vector=Path(a[a.index('--control-vector-scaled')+1].rsplit(':',1)[0])
    if not vector.is_file():
        # Updates can remove the old Control directory embedded in the profile.
        # Keep the exact vector filename and projection strength, using the
        # deployment's pinned Control data directory rather than another model.
        replacement=control/'data/experimental-speed-projection'/vector.name
        if not replacement.is_file():
            raise SystemExit(f'Existing projection vector not found: {vector}; also checked {replacement}')
        at=a.index('--control-vector-scaled')+1
        strength=a[at].rsplit(':',1)[1]
        a[at]=f'{replacement}:{strength}'
        print(f'Projection path repaired for this launch: {replacement}')
    if a[a.index('--cvec-mode')+1]!='project':raise SystemExit('Installed vector is not projection mode; inspect first.')
    # Validate all absolute argument paths, not only the projection, before boot.
    for value in a:
        path=Path(value.rsplit(':',1)[0] if '.gguf:' in value else value)
        if path.is_absolute() and not path.exists():
            raise SystemExit(f'Required argument path not found: {path}')
    for stale in ('user_args','args_written','args_derived','launch_set'):cfg.pop(stale,None)
    cfg.update(host='0.0.0.0',port=8080,open_browser=False)
    cfg['log']=str(root/'state/network-deployment.engine.log')
    return root,control,cfg


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    root,control,cfg=resolve()
    if args.check:
        print('LAN deployment validated: 0.0.0.0:8080, existing installed API key, existing experimental projection; tuned 24/24 + pipeline2, 256K. No files written or server started.')
        return 0
    with socket.socket() as sock:
        if sock.connect_ex(('127.0.0.1',8080))==0:
            raise SystemExit('Port 8080 occupied. Stop your existing server first; nothing was stopped.')
    runtime=root/'configs/private/network-deployment.runtime.json'
    runtime.parent.mkdir(parents=True,exist_ok=True)
    runtime.write_text(json.dumps(cfg,indent=2),encoding='utf-8')
    env=os.environ.copy()
    env.update(STRATA_NO_PRESET='1',PYTHONIOENCODING='utf-8')
    # Read-only attachment restores the graphs without the preset launch/merge path.
    # Keep server logs in this console; closing the dashboard does not stop serving.
    try:
        subprocess.Popen(['cmd.exe','/c',str(REPO/'launchers/Strata-Dashboard.cmd')],
                         cwd=REPO, creationflags=subprocess.CREATE_NEW_CONSOLE)
    except OSError:
        print('Dashboard could not open; server will still start. Use Strata-Dashboard.cmd to retry.')
    return subprocess.call([str(control/'python/python.exe'),str(control/'serve/server.py'),'--engine','strata','--config',str(runtime),'--host','0.0.0.0','--port','8080'],cwd=control,env=env)

if __name__=='__main__':raise SystemExit(main())
