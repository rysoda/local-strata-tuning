"""Launch only the deployment-validated result of this local campaign."""
import argparse
import hashlib
import json
import msvcrt
import socket
import subprocess as sp

from run import BUILD, CHECKPOINT, EXE, MODEL, STATE, command, environment, idle


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check',action='store_true',help='Check the deployment gate without touching GPUs')
    p.add_argument('--park-conversations',action='store_true',help='Enable the optional tested 4 GiB host cache')
    a = p.parse_args()
    if not CHECKPOINT.is_file():
        p.exit(2, 'The campaign has not started yet.\n')
    s = json.loads(CHECKPOINT.read_text(encoding='utf-8'))
    if not s.get('deployment_gate'):
        p.exit(2, 'No deployment-validated configuration yet; see REPORT.md. Qwen startup is unchanged.\n')
    if hashlib.sha256(EXE.read_bytes()).hexdigest() != s['signature']['binary']:
        p.exit(2, 'The installed benchmark executable changed; do not launch against this result.\n')
    sel = s['selected']
    flags = sel['flags'].copy()
    if a.park_conversations:
        parked = s['runs'].get('parking-4gb-check',{}).get('park_metrics',{})
        if not parked.get('passed'):
            p.exit(2, 'The optional switch-away/resume check has not passed. Omit --park-conversations.\n')
        flags['conversation_cache_mib'] = 4096
    port = 18120
    url = f'http://127.0.0.1:{port}/v1'
    print(f'NemoChonk: verified dual P100, 262144 context, {url}',flush=True)
    print(json.dumps(sel|{'flags':flags},indent=2),flush=True)
    if a.check:
        return
    with (STATE/'runner.lock').open('a+b') as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            p.exit(2, 'Campaign worker or launcher already running.\n')
        idle()
        with socket.socket() as test:
            test.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            test.bind(('127.0.0.1',port))
        args = command(flags) + ['--host','127.0.0.1','--port',str(port),'--served-model-name',MODEL]
        print('Localhost only; no authentication on this engine. Ctrl+C to stop.',flush=True)
        proc = sp.Popen(args,cwd=BUILD,env=environment(sel['env_overrides']))
        try:
            raise SystemExit(proc.wait())
        except KeyboardInterrupt:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=30)


if __name__ == '__main__':
    main()
