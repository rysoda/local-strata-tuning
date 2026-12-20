"""Deterministic, local HTTP workloads. Nothing generated is executed."""
import base64
import hashlib
import json
from pathlib import Path
import random
import re
import time
import urllib.error
import urllib.request

MODEL = 'nemochonk-nano-95b-ud-q8-k-xl'
WORD = re.compile(rb' [a-z]{4,8}\Z')
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def save(path, data):
    p = Path(path)
    t = p.with_suffix(p.suffix + '.tmp')
    t.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    t.replace(p)


def request(port, route, body=None, timeout=10):
    payload = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f'http://127.0.0.1:{port}{route}', payload,
                                 {'Content-Type': 'application/json'})
    try:
        with HTTP.open(req, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f'{route}: HTTP {error.code} {error.read(4096).decode(errors="replace")}') from error


def chat(port, messages, *, timeout=720, **options):
    if isinstance(messages, str):
        messages = [{'role': 'user', 'content': messages}]
    body = dict(model=MODEL, messages=messages, temperature=0, max_tokens=192, reasoning_effort='low')
    body.update(options)
    start = time.perf_counter()
    r = request(port, '/v1/chat/completions', body, timeout)
    wall = time.perf_counter() - start
    return dict(response=r, elapsed_s=wall, timings=request(port, '/v1/status')['last_timings'])


SCREEN = [
    ('code', 'Write complete Python code with docstrings and tests for an in-memory LRU cache with capacity, get, put, and eviction. Use a dictionary and a doubly linked list. Include edge cases. Do not elide code.'),
    ('agent', 'A desktop note-taking app sometimes loses edits after an unexpected restart. Plan a careful investigation, propose instrumentation, and design a reversible migration to atomic writes. Give specific checks and a short rollout plan.'),
    ('sampled', 'Write a small TypeScript module that calculates calendar availability from half-open time intervals. Include explicit input validation and several illustrative tests. Explain two tradeoffs.'),
]


def corpus(n):
    # Varied source-like records; do not execute. More realistic than one repeated benchmark seed.
    rng = random.Random(4808)
    parts = ['Review the following draft library modules and their comments.\n']
    terms = ['queue', 'ledger', 'window', 'segment', 'journal', 'snapshot', 'index', 'counter', 'batch', 'table']
    for i in range(n):
        name, kind = rng.sample(terms, 2)
        parts.append(f'\n# MODULE {i}: Track {kind} entries in the {name}.\n'
                     f'def read_{name}_{i}(records, minimum={rng.randrange(512)}):\n'
                     f'    """Return the {kind} entries above the selected lower bound."""\n'
                     '    return [(index, row) for index, row in enumerate(records) if row >= minimum]\n')
    parts.append('\nPropose a refactor to avoid repeated implementation. Provide reusable Python code, edge cases and tests. Do not elide code.')
    return ''.join(parts)


def screen(port, path, confirm=False):
    samples = {}
    def add(name, r):
        samples[name] = r
        save(path, samples)
    for name, prompt in SCREEN:
        add(name, chat(port, prompt, temperature=0.25 if name == 'sampled' else 0, seed=521))
    add('code-16k', chat(port, corpus(210)))
    if confirm:
        for name, prompt in reversed(SCREEN):
            add(name + '-repeat', chat(port, prompt, temperature=0.25 if name == 'sampled' else 0, seed=521))
    return samples


def long_prompt(tekken, n):
    # In this ASCII-only filler each lowercase English word with leading space
    # is a vocabulary entry, and the Tekken regex splits on word boundaries.
    # The API's usage is still the authoritative count (headers/markers add tokens).
    data = json.loads(Path(tekken).read_text(encoding='utf-8'))
    words = sorted({b.decode('ascii') for x in data['vocab']
                    if (b := base64.b64decode(x['token_bytes'])) and WORD.fullmatch(b)
                    and x['rank'] + data['config']['default_num_special_tokens'] < 262144})
    if len(words) < 100:
        raise ValueError('Insufficient single-token filler vocabulary')
    rng = random.Random(78572)
    # Place records as coherent full sentences so they stand apart from the filler.
    expected = {'KEY_1': 'ALDER-628', 'KEY_2': 'ASPEN-419', 'KEY_3': 'WILLOW-853'}
    prev = 0
    parts = ['This is a document retrieval test. The filler is random and irrelevant.\n']
    for i, fraction in enumerate((.1, .5, .9), 1):
        at = int(n * fraction)
        parts.extend((''.join(rng.choices(words, k=at-prev)),
                      f'\nThe recorded value of KEY_{i} is {expected[f"KEY_{i}"]}.\n'))
        prev = at
    parts.extend((''.join(rng.choices(words, k=n-prev)),
                  '\nReturn only a JSON object giving the recorded values of KEY_1, KEY_2 and KEY_3.'))
    return ''.join(parts), expected


def depth_sample(port, path):
    # Same positional + HTTP behavior across settings, at ~65K actual tokens.
    r = chat(port, corpus(1140), timeout=7200, max_tokens=256)
    save(path,r)
    return r['timings']


def parking(port, path):
    # One 12K chat and an unrelated short one, then resume the first history.
    # Compare /v1/status reuse, not content equality across new contexts.
    prompt = corpus(210) + '\nUse the label WALNUT-739 in your short refactoring summary.'
    a = chat(port,prompt,max_tokens=96,reasoning_effort='none')
    b = chat(port,'Unrelated session: what is 2 + 2?',max_tokens=12,reasoning_effort='none')
    ms = [dict(role='user',content=prompt),
          dict(role='assistant',content=message(a).get('content') or ''),
          dict(role='user',content='What was the label I gave? Answer with only the label.')]
    c = chat(port,ms,max_tokens=32,reasoning_effort='none')
    r = dict(first=a, intervening=b, resumed=c,
             passed=(c['timings']['cache_n'] >= a['timings']['prompt_n'] - 256 and
                     'WALNUT-739' in (message(c).get('content') or '')))
    save(path,r)
    return r


def message(r):
    return r['response']['choices'][0]['message']


def deep(port, out, tekken, depth):
    prompt, expected = long_prompt(tekken, depth)
    ms = [{'role': 'user', 'content': prompt}]
    checks = {'target_filler_tokens': depth, 'expected': expected,
              'prompt_sha256': hashlib.sha256(prompt.encode()).hexdigest()}
    save(out, checks)
    r = chat(port, ms, timeout=10800, max_tokens=96, reasoning_effort='none')
    checks['recall'] = r
    save(out, checks)
    msg = message(r)
    txt = msg.get('content') or ''
    try:
        parsed = json.loads(re.sub(r'^```(?:json)?\s*|\s*```$', '', txt.strip()))
    except ValueError:
        parsed = None
    usage = r['response']['usage']['prompt_tokens']
    checks['recall_ok'] = parsed == expected and depth - 512 <= usage < 262144
    second = chat(port, ms + [dict(role='assistant', content=txt),
                               dict(role='user', content='Start with the exact recorded value of KEY_2. Then write a numbered checklist of eight concrete steps for reviewing the quality of a document-retrieval test like this one. Give at least one full sentence per step.')],
                  timeout=10800, max_tokens=192, reasoning_effort='none')
    checks['followup'] = second
    checks['reuse_ok'] = (second['timings']['cache_n'] >= usage - 256 and
                          expected['KEY_2'] in (message(second).get('content') or ''))
    save(out, checks)
    return checks


def tools(port, out):
    tool = dict(type='function', function=dict(name='get_inventory', description='Look up stock count for a SKU',
                parameters={'type': 'object', 'properties': {'sku': {'type': 'string'}}, 'required': ['sku']}))
    ms = [dict(role='user', content='Use get_inventory to look up SKU MARBLE-102. Then tell me the stock count.')]
    turn = chat(port, ms, tools=[tool], reasoning_effort='none', max_tokens=192)
    record = dict(first=turn, passed=False)
    save(out, record)
    msg = message(turn)
    calls = msg.get('tool_calls') or []
    if len(calls) == 1:
        call = calls[0]
        try:
            args = json.loads(call['function']['arguments'])
        except (KeyError, ValueError, TypeError):
            args = None
        if call['function']['name'] == 'get_inventory' and args == {'sku':'MARBLE-102'}:
            followup = ms + [dict(role='assistant', content=msg.get('content'), tool_calls=calls),
                            dict(role='tool', tool_call_id=call['id'], content='{"stock": 17}')]
            turn2 = chat(port, followup, tools=[tool], reasoning_effort='none', max_tokens=96)
            record.update(second=turn2, passed=bool(re.search(r'\b17\b', message(turn2).get('content') or '')))
            save(out, record)
    return record['passed']
