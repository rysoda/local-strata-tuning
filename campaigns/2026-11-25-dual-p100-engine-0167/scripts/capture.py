"""One-time read-only machine/upstream capture; refuses existing capture evidence."""
import concurrent.futures
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
LOCAL = Path(os.environ['LOCALAPPDATA']) / 'Strata'
CONTROL = LOCAL / 'components/control/0.1.68'
ENGINE = LOCAL / 'components/engine/0.1.67-windows-x86_64-cuda-cuda12/strata.exe'


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'local-strata-tuning-research'})
    return urllib.request.urlopen(req, timeout=90).read()


def main():
    out = ROOT / 'results'
    if (out / 'capture.json').exists():
        raise SystemExit('Capture already exists; never overwrite evidence.')
    private = ROOT / 'configs/private'
    originals = {
        'original-installed-model.json': LOCAL / 'install/strata-iq3_s.json',
        'original-native-runtime.json': LOCAL / 'launch/dual-p100-tuned-256k.json',
        'original-native-preset.json': Path(os.environ['APPDATA']) / 'Strata/launch-presets/dual-p100-tuned-256k.json',
        'original-launch-profile.json': LOCAL / 'launch/iq3_s-128k.json',
        'original-startup.bat': Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs/Startup/strata-start.bat',
        'original-default.ps1': LOCAL / 'tuning/Strata-Default.ps1',
    }
    for name, source in originals.items():
        target = private / name
        if target.exists():
            if target.read_bytes() != source.read_bytes():
                raise SystemExit(f'Original changed since partial capture: {source}')
        else:
            shutil.copy2(source, target)
    commands = {
        'hardware.txt': ['nvidia-smi', '-q'],
        'topology.txt': ['nvidia-smi', 'topo', '-m'],
        'processes.json': ['powershell.exe', '-NoProfile', '-Command', 'Get-CimInstance Win32_Process | Where-Object { $_.Name -match "python|strata|betterbench" } | Select-Object ProcessId,ParentProcessId,Name,CommandLine | ConvertTo-Json'],
        'system.json': ['powershell.exe', '-NoProfile', '-Command', 'Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors | ConvertTo-Json; Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,TotalVisibleMemorySize,FreePhysicalMemory | ConvertTo-Json'],
        'engine-0167-help.txt': [str(ENGINE), '--help'],
        'betterbench-version.txt': [str(Path.home() / 'BetterBench/.venv/Scripts/betterbench.exe'), '--version'],
    }
    for name, cmd in commands.items():
        if (out / name).exists():
            continue
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
        (out / name).write_bytes(r.stdout)
    release_file = out / 'github-releases.json'
    raw = release_file.read_bytes() if release_file.exists() else fetch('https://api.github.com/repos/Niko1221/Strata/releases?per_page=50')
    if not release_file.exists():
        release_file.write_bytes(raw)
    releases = json.loads(raw)
    selected = []
    for r in releases:
        tag = r['tag_name']
        parts = tag.lstrip('v').split('.')
        if re.fullmatch(r'v0\.2\.(?:1[3-9]|2[01])(?:\.\d+)?', tag):
            target = out / f'release-{tag}.md'
            if not target.exists():
                target.write_text(r['body'], encoding='utf-8')
            selected.append({'tag': tag, 'url': r['html_url'], 'published_at': r['published_at']})
    docs = ['SETTINGS.md', 'OLDER_GPUS.md', 'MULTI_GPU.md', 'DETAILS.md', 'SPLIT_ENGINE.md']
    def document(name):
        data = fetch(f'https://raw.githubusercontent.com/Niko1221/Strata/v0.2.21/docs/{name}')
        (out / f'upstream-v0.2.21-{name}').write_bytes(data)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(document, docs))
    files = [ENGINE, LOCAL / 'components/engine/0.1.59-windows-x86_64-cuda-cuda12/strata.exe',
             CONTROL / 'serve/server.py', CONTROL / 'serve/runconfig.py',
             Path.home() / 'BetterBench/.venv/Scripts/betterbench.exe',
             ROOT.parents[1] / 'workloads/betterbench-16k.json']
    original = json.loads((private / 'original-native-runtime.json').read_text())
    model_files = []
    for flag in ('--native', '--ple-gguf'):
        p = Path(original['args'][original['args'].index(flag) + 1]); st = p.stat()
        model_files.append({'path': str(p), 'size': st.st_size, 'mtime_ns': st.st_mtime_ns})
    data = {'control': str(CONTROL), 'engine': str(ENGINE), 'releases': selected,
            'files': [{'path': str(p), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in files],
            'model_files': model_files,
            'originals': [{'path': str(p), 'backup': n, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for n,p in originals.items()]}
    (out / 'capture.json').write_text(json.dumps(data, indent=2), encoding='utf-8')
    print('Captured machine, originals privately, installed help, release notes and pinned docs.')
    print('Release tags:', ', '.join(r['tag'] for r in selected))


if __name__ == '__main__':
    main()
