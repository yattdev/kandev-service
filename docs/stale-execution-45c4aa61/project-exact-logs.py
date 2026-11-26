import subprocess,json,re,pathlib,hashlib
TASK='8096dddf-62d8-4418-b0e2-6be6229942d9';SESSION='713ffaf0-0a21-41bc-a3f6-6bfd023b102c';EXEC='cd570b33-e004-42cd-b42a-b6d2ea126f78'
source=pathlib.Path('/home/ayattara/Code/kandev-source/apps/backend/internal')
public=set()
for parent in ('orchestrator','agent/runtime','agentctl/server'):
 for f in (source/parent).rglob('*.go'):
  if f.name.endswith('_test.go'):continue
  public.update(re.findall(r'\.(?:Debug|Info|Warn|Error)\(\s*"([^"\n]+)"',f.read_text()))
windows=[('2026-11-25T23:34:45Z','2026-11-25T23:36:10Z'),('2026-11-26T02:15:20Z','2026-11-26T02:16:10Z')]
result=[]
for start,end in windows:
 p=subprocess.Popen(['docker','logs','--since',start,'--until',end,'--tail','100000','kandev'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 records=[];total=0;matched=0
 for raw in p.stdout:
  total+=len(raw)
  if total>32*1024*1024:p.terminate();raise RuntimeError('bounded log read exceeded')
  if not any(x.encode() in raw for x in (TASK,SESSION,EXEC)):continue
  pos=raw.find(b'{')
  if pos<0:continue
  try:d=json.loads(raw[pos:])
  except (ValueError,UnicodeDecodeError):continue
  if not isinstance(d,dict):continue
  matched+=1
  safe={k:v for k,v in d.items() if k in {'ts','time','timestamp','level','component','task_id','session_id','execution_id','agent_execution_id','turn_id','message_id','queued_message_id','status','state','previous_status','new_status','previous_state','new_state','prompt_generation','generation','pending','queue_size','count','duration','exit_code','stream_type'} and isinstance(v,(str,int,float,bool,type(None)))}
  prefix=re.sub(r'\x1b\[[0-9;]*m','',raw[:pos].decode('utf-8',errors='replace')).strip()
  timestamp=re.search(r'\d{4}-\d{2}-\d{2}T[0-9:.]+(?:Z|[+-][0-9:]+)',prefix)
  if timestamp:safe['timestamp']=timestamp.group()
  known=[x for x in public if prefix.endswith(x)]
  message=d.get('msg',d.get('message','')) or (max(known,key=len) if known else '')
  if message in public:safe['public_source_event']=message
  else:safe['unprojected_message_sha256']=hashlib.sha256(str(message).encode()).hexdigest()
  safe['error_present']=bool(d.get('error'))
  records.append(safe)
 assert p.wait(timeout=10)==0
 result.append(dict(window=[start,end],matched_records=matched,records=records[-100:]))
print(json.dumps(result,indent=2))
