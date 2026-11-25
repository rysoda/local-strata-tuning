"""Solo repeated-prefix integration smoke, not a timing benchmark or quality-equivalence test."""
import json
from pathlib import Path
import random
import sys
import time
import urllib.request

cfg = json.loads(Path(sys.argv[1]).read_text())
out = Path(sys.argv[2])
rng = random.Random(11921)
words = 'module buffer cache function input output index value window branch state memory result token'.split()
prefix = 'Agent document. The record code is CYPRESS-517.\n' + ' '.join(rng.choices(words, k=36000))
# Must cross multiple 16384-token checkpoints: a shorter prefix has only an end
# snapshot, which cannot be reused when its last question is edited.
checks = []


def request(route, body=None):
    payload = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request('http://127.0.0.1:8080' + route, data=payload,
        headers={'Authorization': 'Bearer ' + cfg['api_key'], 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=1200) as response:
        return json.load(response)


for n, tail in enumerate(('What is the record code?', 'Return the record code again, with no extra text.')):
    before = {r['id'] for r in request('/metrics').get('requests', [])}
    started = time.monotonic()
    record = {'name': f'prefix-reuse-{n+1}', 'passed': False}
    try:
        response = request('/v1/chat/completions', dict(model=cfg['model_name'], messages=[dict(role='user',content=prefix+'\n'+tail)], temperature=0,max_tokens=512))
        metrics = request('/metrics')
        recent = [r for r in metrics.get('requests',[]) if r['id'] not in before]
        record.update(response=response, requests=recent, elapsed_s=time.monotonic()-started)
        text = response['choices'][0]['message'].get('content') or ''
        record['passed'] = 'CYPRESS-517' in text and (n == 0 or any(r.get('reused',0)>0 for r in recent))
    except Exception as error:
        record.update(error=str(error), elapsed_s=time.monotonic()-started)
    checks.append(record)
    out.write_text(json.dumps(dict(checks=checks,passed=sum(r['passed'] for r in checks),total=len(checks)),indent=2),encoding='utf-8')
    print(record['name'],record['passed'],flush=True)
raise SystemExit(0 if len(checks)==2 and all(r['passed'] for r in checks) else 1)
