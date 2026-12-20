"""Render the campaign checkpoint and retained evidence without starting inference."""
import argparse
import csv
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]


def load(p, default=None):
    return json.loads(p.read_text(encoding='utf-8')) if p.is_file() else default


def f(x):
    return f'{x:.2f}' if x is not None else '—'


def reference():
    data = load(ROOT/'results/feasibility.betterbench.json',{})
    dec = [r['decode_tps'] for r in data.get('single_stream',{}).get('code',[]) if r.get('ok') and r.get('decode_tps')]
    pp = data['prefill'][0]['pp_tps'] if data.get('prefill') else []
    return dict(decode=statistics.median(dec) if dec else None, prefill=statistics.median(pp) if pp else None,
                decode_n=len(dec), prefill_n=len(pp))


def render():
    state = load(ROOT/'state/queue-state.json',{'runs':{}})
    runs = state['runs']
    done = sum(r['phase']=='complete' for r in runs.values())
    errors = [name for name,r in runs.items() if r['phase']=='failed']
    invalid = [name for name,r in runs.items() if r['phase'] in ('invalid','reviewed-invalid')]
    status = ('Complete; deployment checks passed.' if state.get('deployment_gate') else
              'Complete; deployment checks not satisfied.' if state.get('complete') else
              f'Paused for review: {", ".join(errors)}.' if errors else 'In progress.')
    out = ['# Dual P100 NemoChonk 256K — results','',f'**{status}** {done} completed owned runs.', '',
           'All inference arms use native Windows CUDA, two Tesla P100s, 262,144-token fixed KV, '
           'the same UD-Q8_K_XL weights and 1080 Ti excluded. MTP settings vary. Engine-owned timings '
           'in the screening table are not interchangeable with BetterBench client timings.', '',
           '## BetterBench (5 coding decode and 8 prefill samples expected)','',
           '| Run | Decode tok/s | Prefill tok/s | Valid samples (decode/prefill) |', '|---|---:|---:|---:|']
    ref = reference()
    if ref['decode_n'] or ref['prefill_n']:
        out.append(f'| NemoChonk feasibility reference | {f(ref["decode"])} | {f(ref["prefill"])} | {ref["decode_n"]}/{ref["prefill_n"]} |')
    for name,r in runs.items():
        if r.get('kind') in ('bb','bb-final') and (m := r.get('metrics')):
            out.append(f'| {name} | {f(m["decode"])} | {f(m["prefill"])} | {m["decode_n"]}/{m["prefill_n"]} |')
    out += ['| QFN IQ3_S historical 0.1.72 (projection-free mean of two medians) | 53.86 | 419.73 | 5/8 each |', '',
            'QFN numbers are historical on the same dual-P100 topology, not a contemporaneous A/B. '
            'Different tokenizers, model answers and reasoning mean token rates are not answer-throughput or quality parity.', '',
            '## Decode-first screen','',
            '| Run | State | Short decode median | Long decode | Long prefill | Actual long tokens | Short expert hit % | Peak °C |',
            '|---|---|---:|---:|---:|---:|---:|---:|']
    for name,r in runs.items():
        if r.get('kind') not in ('screen','confirm'):
            continue
        m = r.get('metrics',{})
        telemetry = ROOT/'results'/name/'gpu.csv'
        temps = []
        if telemetry.is_file():
            with telemetry.open(newline='',encoding='utf-8') as fp:
                for row in csv.DictReader(fp):
                    if (value := row.get('temperature.gpu','')) and value.isdigit():
                        temps.append(int(value))
        out.append(f'| {name} | {r["phase"]} | {f(m.get("decode"))} | {f(m.get("long_decode"))} | {f(m.get("prefill"))} | {m.get("long_prompt_n","—")} | {f(m.get("expert_hit"))} | {max(temps) if temps else "—"} |')
    if errors or invalid:
        out += ['', '## Rejected / interrupted']
        for name in errors + invalid:
            out += [f'- `{name}`: `{runs[name].get("error", "reviewed locally")}`']
    out += ['', '## Selection and daily-use checks', '']
    if 'selected' in state:
        out += ['Overrides to the frozen reference settings:', '', '```json',json.dumps(state['selected'],indent=2),'```','']
    if state.get('selection_note'):
        out += [state['selection_note'], '']
    for name,r in runs.items():
        if d := r.get('depth_metrics'):
            out += [f'- `{name}`: {d["prompt_n"]:,} actual uncached prompt tokens at {f(d["prompt_per_second"])} tok/s; '
                    f'{d["predicted_n"]} reported decode tokens at {f(d["predicted_per_second"])} tok/s.']
        if p := r.get('park_metrics'):
            out += [f'- `{name}`: switch-away/resume at {p["cold"]:,} initial tokens; '
                    f'{p["reused"]:,} reused; **{"pass" if p["passed"] else "fail"}**.']
        if 'tools_ok' in r:
            out += [f'- `{name}` mocked tool-call/return round trip: **{"pass" if r["tools_ok"] else "fail"}**.']
        if n := r.get('near_256k'):
            follow = n['followup']
            out += [f'- `{name}`: {n["prompt_n"]:,} actual prompt tokens; three-key recall **{"pass" if n["recall"] else "fail"}**. '
                    f'Cold prefill {f(n["timing"]["prompt_per_second"])} tok/s; '
                    f'follow-up reused {follow["cache_n"]:,} tokens and decoded at {f(follow["predicted_per_second"])} tok/s '
                    f'over {follow["predicted_n"]} reported decode tokens; reuse + answer **{"pass" if n["reuse"] else "fail"}**.']
    out += ['', 'The native HTTP endpoint is localhost-only and serializes chat requests. No LAN exposure, vision helper, '
            'auth changes, power-limit changes, Strata startup changes, or unattended installation. The existing QFN launcher is the rollback.', '',
            'See `results/` for exact arguments, raw completions/samples and GPU telemetry, and `state/supervisor.log` for progress.']
    result = '\n'.join(out)+'\n'
    tmp = ROOT/'REPORT.md.tmp'
    tmp.write_text(result,encoding='utf-8')
    tmp.replace(ROOT/'REPORT.md')
    return status


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.parse_args()
    print(render())


if __name__ == '__main__':
    main()
