"""Live native deployment integration checks. No benchmark and no generated tool execution."""
import json
import os
from pathlib import Path
import subprocess
import urllib.error
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
LOCAL=Path(os.environ['LOCALAPPDATA'])/'Strata'
profile=LOCAL/'launch/dual-p100-tuned-256k.json'
cfg=json.loads(profile.read_text())
original=json.loads((ROOT/'configs/private/original-native-runtime.json').read_text())
assert cfg['api_key']==original['api_key']
assert cfg['host']=='0.0.0.0' and cfg['port']==8080 and cfg['gpu']==[0,1]
assert cfg['drafting']=='mtp' and cfg['split_engine']=='off'


def request(route,body=None,auth=True):
    headers={'Content-Type':'application/json'}
    if auth: headers['Authorization']='Bearer '+cfg['api_key']
    req=urllib.request.Request('http://127.0.0.1:8080'+route,data=json.dumps(body).encode() if body is not None else None,headers=headers)
    with urllib.request.urlopen(req,timeout=120) as response:
        return response.status,json.load(response)


record={'key_unchanged':True}
for route,name in (('/health','health'),('/v1/models','models'),('/metrics','metrics')):
    code,data=request(route);assert code==200
    record[name]=data
assert record['health']['loaded'] and record['health']['max_context']==262144
assert record['metrics']['engine']['version']=='0.1.67'
assert record['metrics']['engine']['kv']=='int8'
try:
    request('/v1/models',auth=False)
    raise AssertionError('Unauthenticated request accepted')
except urllib.error.HTTPError as error:
    assert error.code==401
    record['unauthenticated_models_status']=error.code
payload=dict(model=cfg['model_name'],messages=[dict(role='user',content='Reply with just OK.')],temperature=0,max_tokens=256)
code,response=request('/v1/chat/completions',payload)
assert code==200 and 'OK' in response['choices'][0]['message'].get('content','')
record['chat']=response
payload.update(messages=[dict(role='user',content='Use lookup_issue to retrieve issue 42. Do not invent its contents; make the tool call now.')],
 tools=[dict(type='function',function=dict(name='lookup_issue',description='Retrieve an issue by numeric ID.',parameters=dict(type='object',properties={'issue_id':{'type':'integer'}},required=['issue_id'])))])
code,response=request('/v1/chat/completions',payload)
calls=response['choices'][0]['message'].get('tool_calls',[])
assert code==200 and len(calls)==1 and calls[0]['function']['name']=='lookup_issue'
assert json.loads(calls[0]['function']['arguments'])=={'issue_id':42}
record['tool_call']=response
command='Get-CimInstance Win32_Process | Where-Object { $_.Name -match "^(python|strata|strata-vision)\\.exe$" } | Select-Object ProcessId,ParentProcessId,Name,CommandLine | ConvertTo-Json'
raw=subprocess.check_output(['powershell.exe','-NoProfile','-Command',command],text=True)
processes=json.loads(raw)
engines=[p for p in processes if p['Name']=='strata.exe']
assert len(engines)==1
cmd=engines[0]['CommandLine']
assert '0.1.67-windows-x86_64-cuda-cuda12' in cmd
for setting in ('--layer-split 24','--pipeline-windows 2','--prefill-pipe 1','--prompt-cache-spread','--max-context 262144','--cvec-mode project'):
    assert setting in cmd,setting
assert not any(str(ROOT/'configs/private') in p.get('CommandLine','') for p in processes)
record['processes']=processes
output=ROOT/'results/native-deployment-validation.json'
assert not output.exists()
output.write_text(json.dumps(record,indent=2),encoding='utf-8')
print('Native deployment validated: pinned0.1.67, correct tuning/projection,256K,int8; authenticated models/chat/tool200, unauthenticated401, usual key unchanged. No tool executed.')
