"""Read-only installed Strata dashboard; never launches or changes the engine."""
import argparse
import json
import os
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    installed = Path(os.environ['LOCALAPPDATA']) / 'Strata'
    terminal = installed / 'terminal/current'
    python = terminal / 'python/python.exe'
    app = terminal / 'strata.py'
    original = json.loads((installed / 'launch/iq3_s-128k.json').read_text(encoding='utf-8'))
    key = original.get('api_key')
    if not isinstance(key, str) or not key.strip() or key.strip().lower() in ('none', '<redacted>'):
        raise SystemExit('Existing installed API key is unavailable.')
    if not python.is_file() or not app.is_file():
        raise SystemExit('Installed Strata Terminal runtime is missing.')
    if args.check:
        print('Installed read-only dashboard and credential source validated; nothing started.')
        return 0
    env = os.environ.copy()
    env.update(STRATA_DASHBOARD_KEY=key, PYTHONUTF8='1', PYTHONNOUSERSITE='1')
    env.pop('PYTHONHOME', None)
    env.pop('PYTHONPATH', None)
    command = [str(python), str(app), 'monitor', '--url', 'http://127.0.0.1:8080',
               '--credential-env', 'STRATA_DASHBOARD_KEY']
    if args.once:
        command.append('--once')
    return subprocess.call(command, cwd=terminal, env=env)


if __name__ == '__main__':
    raise SystemExit(main())
