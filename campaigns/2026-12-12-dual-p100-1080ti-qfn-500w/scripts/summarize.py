"""Read-only summary of finished two-slot screen arms; no network or process control."""
import json
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT/'results'


def load(p):
    return json.loads(p.read_bytes())


def summary():
    state = load(ROOT/'state/queue-state.json')
    print('Phase:', state['phase'], 'Current:', state['current'])
    if state.get('error'): print('Error:', state['error'])
    if state.get('restore_errors'): print('Restoration errors:', state['restore_errors'])
    for label in ('A1','B1','B2','A2'):
        if state['runs'].get(label, {}).get('phase') != 'complete':
            continue
        d = load(RESULTS/f'{label}.json')
        rows = [json.loads(l) for l in (RESULTS/f'{label}.telemetry.jsonl').read_text(encoding='utf-8').splitlines()]
        print(label, 'startup/whole-arm sampled GPU draw max', round(max(r['total_board_draw_w'] for r in rows),1), 'W, per-GPU peak utilization', [max(int(r['gpu'][i]['utilization.gpu']) for r in rows) for i in range(3)])
        for mode in ('short','mixed'):
            pairs = [r for r in d['rounds'] if r['mode'] == mode]
            if not pairs: continue
            busy = [r for r in rows if any(x['epoch_start'] <= r['t'] <= x['epoch_last_token'] for x in pairs)]
            if busy:
                print(' ', mode, 'timed board draw avg/max', *(round(f(r['total_board_draw_w'] for r in busy),1) for f in (mean,max)), 'W; power-cap flag counts', [sum(r['gpu'][i]['clocks_event_reasons.sw_power_cap']=='Active' for r in busy) for i in range(3)], 'of', len(busy), 'samples')
            streams = list(zip(*(x['streams'] for x in pairs)))
            def samples(index, key):
                return [round(s[key],2) for s in streams[index]]
            def stats(index,key):
                return round(median(s[key] for s in streams[index]),2)
            print(' ', mode, 'pair avg aggregate tok/s', round(mean(x['aggregate_tok_s'] for x in pairs),2), 'decode overlap s', [round(x['decode_overlap_s'],2) for x in pairs])
            for i, group in enumerate(streams):
                print('   stream', i+1, 'decode med',stats(i,'decode_tok_s'),'TTFT med',stats(i,'ttft_s'),'decode samples',samples(i,'decode_tok_s'),'TTFT samples',samples(i,'ttft_s'),'usage', [s['usage'] for s in group], 'first visible sec', [s['first_visible_s'] for s in group])


if __name__ == '__main__':
    summary()
