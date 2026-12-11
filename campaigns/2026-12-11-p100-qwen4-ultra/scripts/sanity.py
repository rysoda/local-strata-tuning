"""Qwen4 near-256K smoke, plus the shared structured response/tool/recall cases."""
import runpy
import sys
from pathlib import Path
import urllib.request

repo = Path(__file__).resolve().parents[3]
# ~85 tok/s at 12K makes the standalone path much slower than Flash-Next.
# Retain the same content depths; only allow more wall time for the response.
request = urllib.request
original_urlopen = request.urlopen
request.urlopen = lambda *a, **k: original_urlopen(*a, **{**k, 'timeout': 7200})
checks = runpy.run_path(str(repo/'tools/sanity.py'), run_name='__main__')
tok, chat, records, save = (checks[k] for k in ('tok','chat','records','save'))
rng = checks['random'].Random(45173)
words = 'module value context index branch cache state result token window thread buffer memory request response function class method static input output'.split()
ids = tok.encode(' '.join(rng.choices(words,k=260000)))
depth = 230000
assert len(ids)>=depth
expected = {'KEY_1':'ALDER-628','KEY_2':'ASPEN-419','KEY_3':'WILLOW-853'}
pieces=[]
prev=0
for i,f in enumerate((.1,.5,.9),1):
    n=int(depth*f)
    pieces.extend([tok.decode(ids[prev:n]),f'\nThe recorded value of KEY_{i} is {expected[f"KEY_{i}"]}.\n'])
    prev=n
pieces.append(tok.decode(ids[prev:depth]))
prompt='Report the recorded KEY values only, as JSON.\n'+''.join(pieces)+'\nReturn exactly a JSON object with KEY_1, KEY_2, KEY_3 and their recorded values.'
try:
    chat('recall-near-256k',prompt,expected)
finally:
    request.urlopen = original_urlopen
r=records[-1]
r['input_content_tokens']=len(tok.encode(prompt))
r['passed']=bool(r.get('passed') and r.get('response',{}).get('usage',{}).get('prompt_tokens',0)>131072)
save()
sys.exit(0 if all(case['passed'] for case in records) else 1)
