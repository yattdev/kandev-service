import pathlib,json,datetime
from collections import deque
b=json.load(open('/dev/stdin'))['delivery_prompt_turn_binding'];assert b['execution_id']=='cd570b33-e004-42cd-b42a-b6d2ea126f78' and b['session_id']=='713ffaf0-0a21-41bc-a3f6-6bfd023b102c'
i=b['original_runtime'];boot=pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip()
def info(pid):
 d=pathlib.Path('/proc')/str(pid);raw=(d/'stat').read_text();s=raw[raw.rfind(')')+2:].split()
 return dict(pid=pid,comm=(d/'comm').read_text().strip(),state=s[0],ppid=int(s[1]),pgrp=int(s[2]),sid=int(s[3]),utime_ticks=int(s[11]),stime_ticks=int(s[12]),start_ticks=int(s[19]))
result=dict(observed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),execution_id=b['execution_id'],original_runtime=i,processes=[],current_boot_matches=boot in i['birth_token'])
controller=info(i['pid']);assert i['birth_token']=='linux:'+boot+':'+str(controller['start_ticks']);result['controller_birth_matches']=True
try:
 leader=info(i['agent_group_id']);assert i['agent_birth_token']=='linux:'+boot+':'+str(leader['start_ticks']);assert leader['pgrp']==i['agent_group_id'];result['agent_group_birth_matches']=True
except FileNotFoundError:result['agent_group_leader_absent']=True
if result.get('agent_group_birth_matches'):
 todo=deque([i['agent_group_id']]);seen=set()
 while todo and len(seen)<48:
  pid=todo.popleft()
  if pid in seen:continue
  seen.add(pid)
  try:
   d=pathlib.Path('/proc')/str(pid);item=info(pid);result['processes'].append(item)
   for thread in (d/'task').iterdir():
    try:todo.extend(int(x) for x in (thread/'children').read_text().split())
    except FileNotFoundError:pass
  except FileNotFoundError:result['processes'].append(dict(pid=pid,exited_during_read=True))
 result['bound_reached']=bool(todo)
print(json.dumps(result,indent=2))
