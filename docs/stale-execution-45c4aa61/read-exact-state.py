import sqlite3,json,datetime
TASK='8096dddf-62d8-4418-b0e2-6be6229942d9';SESSION='713ffaf0-0a21-41bc-a3f6-6bfd023b102c';WS='25f53734-5aea-490e-b7ba-d5da6fe821dd';ROOT='8ace1738-e080-47a8-85f4-f4d2e0f133db'
c=sqlite3.connect('file:/data/data/kandev.db?mode=ro',uri=True,timeout=5);c.row_factory=sqlite3.Row;c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
assert c.execute('SELECT workspace_id FROM tasks WHERE id=?',(ROOT,)).fetchone()[0]==WS
assert c.execute('SELECT workspace_id FROM tasks WHERE id=?',(TASK,)).fetchone()[0]==WS
s=c.execute('SELECT id,task_id,agent_profile_id,state,is_primary,started_at,completed_at,updated_at,route_generation,route_state,route_reason,downstream_acp_session_id,queue_incarnation_id FROM task_sessions WHERE id=? AND task_id=?',(SESSION,TASK)).fetchone();assert s and s['agent_profile_id']=='c06ad00e-0da1-429a-8174-54f97164a289'
r={'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'session':dict(s)}
r['execution']=[dict(x) for x in c.execute('SELECT id,session_id,task_id,executor_id,runtime,status,resumable,agent_execution_id,container_id,agentctl_url,agentctl_port,pid,local_pid,last_seen_at,created_at,updated_at,idle_suspension_state FROM executors_running WHERE session_id=? AND task_id=?',(SESSION,TASK))]
r['turns']=[dict(x) for x in c.execute('SELECT id,started_at,completed_at,created_at,updated_at,route_generation FROM task_session_turns WHERE task_session_id=? AND task_id=? ORDER BY created_at DESC LIMIT 3',(SESSION,TASK))]
r['latest_message_metadata']=[dict(x) for x in c.execute('SELECT id,turn_id,author_type,type,created_at,updated_at,prompt_seq,payload_size FROM task_session_messages WHERE task_session_id=? AND task_id=? ORDER BY created_at DESC LIMIT 3',(SESSION,TASK))]
r['queue']=[dict(x) for x in c.execute('SELECT id,session_id,task_id,position,queued_at,queued_by,length(content) AS content_characters,metadata_json FROM queued_messages WHERE session_id=? AND task_id=? ORDER BY position LIMIT 10',(SESSION,TASK))]
for row in r['queue']:
 meta=json.loads(row.pop('metadata_json') or '{}');row['metadata_keys']=sorted(meta)
 row['safe_metadata']={k:v for k,v in meta.items() if k in {'dispatch_state','dispatch_execution_id','dispatch_turn_id','prompt_generation','route_generation','origin','delivery_mode','sender_task_id','sender_session_id','user_message_recorded','queued_from_message_id'} and isinstance(v,(str,int,bool,type(None)))}
r['queue_state']=[dict(x) for x in c.execute('SELECT * FROM queue_session_state WHERE session_id=?',(SESSION,))]
r['queue_lock_row_exists']=bool(c.execute('SELECT 1 FROM queue_session_locks WHERE session_id=?',(SESSION,)).fetchone())
r['pending_moves']=[dict(x) for x in c.execute('SELECT id,move_id,session_id,task_id,workflow_id,workflow_step_id,queued_at FROM pending_moves WHERE session_id=? AND task_id=? LIMIT 3',(SESSION,TASK))]
c.rollback();c.close();print(json.dumps(r,indent=2))
